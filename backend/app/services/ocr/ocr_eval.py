"""
OCR Evaluation Report Generator.

Scans a folder of OCR debug outputs (from OcrDebugger), aggregates
statistics across all documents, and exports HTML + JSON reports.

Usage:
    from app.services.ocr.ocr_eval import OcrEvaluator
    report = OcrEvaluator("./storage/ocr_debug").generate()
    report.save("./eval_report")

Or from CLI:
    python -m app.services.ocr_eval --input ./storage/ocr_debug --output ./eval_report
"""

import json
import logging
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

CONFIDENCE_BUCKETS = [
    (0.0, 0.3, "0-30% (unreadable)"),
    (0.3, 0.5, "30-50% (very low)"),
    (0.5, 0.7, "50-70% (low)"),
    (0.7, 0.85, "70-85% (medium)"),
    (0.85, 0.95, "85-95% (high)"),
    (0.95, 1.01, "95-100% (very high)"),
]


# ── Data classes ──────────────────────────────────────────────────────

@dataclass
class LineRecord:
    """A single OCR line from a specific document."""
    doc_id: str
    filename: str
    line_index: int
    text: str
    confidence: float
    bbox: Dict[str, float]


@dataclass
class DocumentStats:
    """Per-document OCR statistics."""
    doc_id: str
    filename: str
    engine: str
    num_pages: int
    num_lines: int
    avg_confidence: float
    flat_text_length: int
    low_conf_lines: int                     # confidence < 0.5
    very_low_conf_lines: int                # confidence < 0.3
    empty_text_lines: int                   # text is empty/whitespace
    min_confidence: float
    max_confidence: float


@dataclass
class AggregateReport:
    """Full aggregate report across all documents."""
    num_documents: int = 0
    total_lines: int = 0
    avg_confidence_all: float = 0.0
    min_doc_confidence: float = 1.0
    max_doc_confidence: float = 0.0
    total_empty_lines: int = 0
    total_low_conf_lines: int = 0
    total_very_low_conf_lines: int = 0
    docs_below_threshold: List[DocumentStats] = field(default_factory=list)
    confidence_distribution: Dict[str, int] = field(default_factory=dict)
    per_doc_stats: List[DocumentStats] = field(default_factory=list)
    top_100_lowest_lines: List[LineRecord] = field(default_factory=list)
    documents: List[Dict[str, Any]] = field(default_factory=list)


# ── Evaluator ─────────────────────────────────────────────────────────

class OcrEvaluator:
    """Scan a folder of OCR debug outputs and produce aggregate reports."""

    def __init__(self, debug_dir: str, low_conf_threshold: float = 0.5):
        self.debug_dir = Path(debug_dir)
        self.low_conf_threshold = low_conf_threshold

    def generate(self) -> AggregateReport:
        """Scan all debug sessions and compute aggregate statistics."""
        if not self.debug_dir.is_dir():
            logger.warning("Debug dir not found: %s", self.debug_dir)
            return AggregateReport()

        sessions = sorted(self.debug_dir.iterdir())
        if not sessions:
            logger.warning("No debug sessions found in %s", self.debug_dir)
            return AggregateReport()

        all_line_records: List[LineRecord] = []
        doc_stats_list: List[DocumentStats] = []
        conf_bucket_counts: Dict[str, int] = {label: 0 for _, _, label in CONFIDENCE_BUCKETS}

        for session_path in sessions:
            if not session_path.is_dir():
                continue
            json_path = session_path / "ocr_result.json"
            if not json_path.exists():
                logger.warning("Skipping %s (no ocr_result.json)", session_path.name)
                continue

            try:
                data = json.loads(json_path.read_text("utf-8"))
            except Exception as e:
                logger.warning("Failed to parse %s: %s", json_path, e)
                continue

            doc_stats = self._analyze_document(session_path.name, data, all_line_records)
            doc_stats_list.append(doc_stats)

            # Bucket this doc's average confidence
            for lo, hi, label in CONFIDENCE_BUCKETS:
                if lo <= doc_stats.avg_confidence < hi:
                    conf_bucket_counts[label] += 1
                    break

        if not doc_stats_list:
            return AggregateReport()

        # Aggregate
        total_lines = sum(ds.num_lines for ds in doc_stats_list)
        total_empty = sum(ds.empty_text_lines for ds in doc_stats_list)
        total_low = sum(ds.low_conf_lines for ds in doc_stats_list)
        total_very_low = sum(ds.very_low_conf_lines for ds in doc_stats_list)
        avg_conf = (
            sum(ds.avg_confidence * ds.num_lines for ds in doc_stats_list) / total_lines
            if total_lines else 0.0
        )

        docs_below = [ds for ds in doc_stats_list if ds.avg_confidence < self.low_conf_threshold]

        # Top 100 lowest-confidence lines across dataset
        all_line_records.sort(key=lambda r: r.confidence)
        top_100 = all_line_records[:100]

        max_doc_conf = max(ds.avg_confidence for ds in doc_stats_list)
        min_doc_conf = min(ds.avg_confidence for ds in doc_stats_list)

        return AggregateReport(
            num_documents=len(doc_stats_list),
            total_lines=total_lines,
            avg_confidence_all=round(avg_conf, 4),
            min_doc_confidence=round(min_doc_conf, 4),
            max_doc_confidence=round(max_doc_conf, 4),
            total_empty_lines=total_empty,
            total_low_conf_lines=total_low,
            total_very_low_conf_lines=total_very_low,
            docs_below_threshold=docs_below,
            confidence_distribution=conf_bucket_counts,
            per_doc_stats=doc_stats_list,
            top_100_lowest_lines=top_100,
            documents=[asdict(ds) for ds in doc_stats_list],
        )

    def _analyze_document(
        self,
        doc_id: str,
        data: Dict[str, Any],
        all_line_records: List[LineRecord],
    ) -> DocumentStats:
        """Analyze a single document's OCR result."""
        pages = data.get("pages", [])
        num_pages = len(pages)
        engine = data.get("engine", "?")
        filename = doc_id

        all_lines = []
        for page in pages:
            all_lines.extend(page.get("lines", []))

        num_lines = len(all_lines)
        flat_text_length = data.get("flat_text_length", 0)

        if not all_lines:
            return DocumentStats(
                doc_id=doc_id, filename=filename, engine=engine,
                num_pages=num_pages, num_lines=0, avg_confidence=0.0,
                flat_text_length=flat_text_length,
                low_conf_lines=0, very_low_conf_lines=0, empty_text_lines=0,
                min_confidence=0.0, max_confidence=0.0,
            )

        confidences = [ln.get("confidence", 0.0) for ln in all_lines]
        avg_conf = float(sum(confidences)) / len(confidences) if confidences else 0.0
        low_conf = sum(1 for c in confidences if c < 0.5)
        very_low = sum(1 for c in confidences if c < 0.3)
        empty_lines = sum(1 for ln in all_lines if not ln.get("text", "").strip())

        # Populate global line records
        for ln in all_lines:
            all_line_records.append(LineRecord(
                doc_id=doc_id,
                filename=filename,
                line_index=ln.get("line_index", 0),
                text=ln.get("text", "")[:100],
                confidence=ln.get("confidence", 0.0),
                bbox=ln.get("bbox", {}),
            ))

        return DocumentStats(
            doc_id=doc_id, filename=filename, engine=engine,
            num_pages=num_pages, num_lines=num_lines,
            avg_confidence=round(avg_conf, 4),
            flat_text_length=flat_text_length,
            low_conf_lines=low_conf,
            very_low_conf_lines=very_low,
            empty_text_lines=empty_lines,
            min_confidence=round(min(confidences), 4),
            max_confidence=round(max(confidences), 4),
        )

    # ── Export ─────────────────────────────────────────────────────

    def export_json(self, report: AggregateReport, output_path: str) -> str:
        """Export the aggregate report as JSON."""
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        def _serialise(obj):
            if isinstance(obj, (DocumentStats, LineRecord)):
                return asdict(obj)
            if isinstance(obj, AggregateReport):
                d = asdict(obj)
                d["docs_below_threshold"] = [asdict(x) for x in obj.docs_below_threshold]
                d["per_doc_stats"] = [asdict(x) for x in obj.per_doc_stats]
                d["top_100_lowest_lines"] = [asdict(x) for x in obj.top_100_lowest_lines]
                d["documents"] = obj.documents
                return d
            return str(obj)

        data = json.loads(json.dumps(report, default=_serialise))
        path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        logger.info("Exported JSON report: %s", path)
        return str(path)

    def export_html(self, report: AggregateReport, output_path: str) -> str:
        """Export the aggregate report as a standalone HTML page."""
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        # Distribution bar chart data
        dist_labels = json.dumps(list(report.confidence_distribution.keys()))
        dist_values = json.dumps(list(report.confidence_distribution.values()))

        # Per-doc table rows
        doc_rows = ""
        for ds in sorted(report.per_doc_stats, key=lambda x: x.avg_confidence):
            alert = "🔴" if ds.avg_confidence < self.low_conf_threshold else "🟢"
            doc_rows += f"""<tr>
              <td style="padding:4px 8px">{alert}</td>
              <td style="padding:4px 8px;font-family:monospace;font-size:12px">{ds.doc_id[:60]}</td>
              <td style="padding:4px 8px">{ds.engine}</td>
              <td style="padding:4px 8px;text-align:center">{ds.num_lines}</td>
              <td style="padding:4px 8px;text-align:center">{ds.num_pages}</td>
              <td style="padding:4px 8px;text-align:center;font-weight:bold">{ds.avg_confidence*100:.0f}%</td>
              <td style="padding:4px 8px;text-align:center">{ds.low_conf_lines}</td>
              <td style="padding:4px 8px;text-align:center">{ds.empty_text_lines}</td>
              <td style="padding:4px 8px;text-align:center;font-size:11px;color:#888">{ds.min_confidence*100:.0f}% / {ds.max_confidence*100:.0f}%</td>
            </tr>"""

        # Top-100 lowest lines table
        top_rows = ""
        for i, ln in enumerate(report.top_100_lowest_lines, 1):
            top_rows += f"""<tr>
              <td style="padding:3px 8px;text-align:center;color:#888">{i}</td>
              <td style="padding:3px 8px;font-family:monospace;font-size:11px">{ln.doc_id[:40]}</td>
              <td style="padding:3px 8px;text-align:center">#{ln.line_index}</td>
              <td style="padding:3px 8px;font-weight:bold;color:#ff6b6b">{ln.confidence*100:.0f}%</td>
              <td style="padding:3px 8px;max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{ln.text[:80]}</td>
            </tr>"""

        threshold_pct = int(self.low_conf_threshold * 100)
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>OCR Evaluation Report</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4"></script>
<style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; background:#111; color:#eee; padding:24px; }}
h1 {{ font-size:22px; margin-bottom:4px; }}
h2 {{ font-size:16px; margin:24px 0 12px; color:#aaa; border-bottom:1px solid #222; padding-bottom:6px; }}
.subtitle {{ color:#666; font-size:13px; margin-bottom:20px; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; margin-bottom:24px; }}
.card {{ background:#1a1a1a; border-radius:8px; padding:14px; }}
.card .value {{ font-size:28px; font-weight:bold; }}
.card .label {{ font-size:11px; color:#888; margin-top:2px; }}
.chart-row {{ display:flex; gap:20px; flex-wrap:wrap; margin-bottom:24px; }}
.chart-box {{ background:#1a1a1a; border-radius:8px; padding:16px; flex:1 1 400px; }}
.scroll {{ max-height:60vh; overflow-y:auto; border-radius:6px; }}
table {{ width:100%; border-collapse:collapse; font-size:13px; }}
th {{ text-align:left; padding:8px; border-bottom:1px solid #333; color:#888; font-weight:500; position:sticky; top:0; background:#1a1a1a; }}
td {{ padding:4px 8px; border-bottom:1px solid #222; font-size:12px; }}
tr:hover {{ background:#222; }}
.bar-outer {{ background:#222; border-radius:4px; height:8px; overflow:hidden; width:100%; }}
.bar-inner {{ height:100%; border-radius:4px; }}
.summary-box {{ background:#1a1a1a; border-radius:8px; padding:16px; margin-bottom:24px; }}
.footer {{ text-align:center; color:#444; font-size:11px; margin-top:32px; padding:16px; }}
a {{ color:#5af; }}
</style>
</head>
<body>

<h1>OCR Evaluation Report</h1>
<p class="subtitle">Generated from {report.num_documents} documents, {report.total_lines} total OCR lines. Low-confidence threshold: &lt;{threshold_pct}%</p>

<!-- Summary cards -->
<div class="grid">
  <div class="card"><div class="value" style="color:#5af">{report.num_documents}</div><div class="label">Documents</div></div>
  <div class="card"><div class="value" style="color:#5af">{report.total_lines}</div><div class="label">Total OCR Lines</div></div>
  <div class="card"><div class="value" style="color:#5efb6e">{report.avg_confidence_all*100:.0f}%</div><div class="label">Avg Confidence (line-weighted)</div></div>
  <div class="card"><div class="value" style="color:#ff6b6b">{report.total_low_conf_lines}</div><div class="label">Low-Conf Lines (&lt;50%)</div></div>
  <div class="card"><div class="value" style="color:#ff4444">{report.total_very_low_conf_lines}</div><div class="label">Very Low-Conf Lines (&lt;30%)</div></div>
  <div class="card"><div class="value" style="color:#ffaa44">{report.total_empty_lines}</div><div class="label">Empty Detections</div></div>
  <div class="card"><div class="value" style="color:#ffaa44">{len(report.docs_below_threshold)}</div><div class="label">Docs Below Threshold</div></div>
  <div class="card"><div class="value" style="font-size:20px">{report.min_doc_confidence*100:.0f}% / {report.max_doc_confidence*100:.0f}%</div><div class="label">Min / Max Doc Avg Conf</div></div>
</div>

<!-- Distribution chart -->
<div class="chart-row">
  <div class="chart-box">
    <h2>Document Confidence Distribution</h2>
    <canvas id="distChart" height="200"></canvas>
  </div>
</div>

<!-- Docs below threshold -->
<h2>Documents Below Threshold ({len(report.docs_below_threshold)})</h2>
<div class="summary-box">
<table>
<tr><th></th><th>Document</th><th>Engine</th><th>Lines</th><th>Avg Conf</th><th>Low Conf</th><th>Empty</th></tr>
{self._docs_table_rows(report.docs_below_threshold)}
</table>
</div>

<!-- All documents -->
<h2>All Documents ({report.num_documents})</h2>
<div class="scroll">
<table>
<thead><tr><th></th><th>Document</th><th>Engine</th><th>Lines</th><th>Pages</th><th>Avg Conf</th><th>Low Conf</th><th>Empty</th><th>Min/Max</th></tr></thead>
<tbody>{doc_rows}</tbody>
</table>
</div>

<!-- Top 100 lowest-confidence lines -->
<h2>Top 100 Lowest-Confidence OCR Lines</h2>
<div class="scroll" style="max-height:400px">
<table>
<thead><tr><th>#</th><th>Document</th><th>Line</th><th>Conf</th><th>Text</th></tr></thead>
<tbody>{top_rows}</tbody>
</table>
</div>

<!-- Bucket explanation -->
<h2>Confidence Buckets</h2>
<div class="summary-box">
<table>
<tr><th>Bucket</th><th>Documents</th><th>Bar</th></tr>
"""
        for lo, hi, label in CONFIDENCE_BUCKETS:
            count = report.confidence_distribution.get(label, 0)
            pct = count / max(report.num_documents, 1) * 100
            colours = ["#ff4444", "#ff6644", "#ffaa44", "#88cc44", "#44cc88", "#44ccff"]
            ci = CONFIDENCE_BUCKETS.index((lo, hi, label))
            colour = colours[ci % len(colours)]
            html += f"""<tr><td style="padding:4px 8px">{label}</td><td style="padding:4px 8px;text-align:center">{count}</td><td style="padding:4px 8px"><div class="bar-outer"><div class="bar-inner" style="width:{pct:.0f}%;background:{colour}"></div></div></td></tr>"""

        html += f"""
</table>
</div>

<div class="footer">
  <p>Report generated by Saarthi OCR Evaluation. Open <code>report.json</code> alongside this file for machine-readable data.</p>
</div>

<script>
new Chart(document.getElementById('distChart'), {{
  type: 'bar',
  data: {{
    labels: {dist_labels},
    datasets: [{{ label: 'Documents', data: {dist_values}, backgroundColor: ['#ff4444','#ff6644','#ffaa44','#88cc44','#44cc88','#44ccff'], borderRadius: 4 }}]
  }},
  options: {{
    responsive: true,
    plugins: {{ legend: {{ display: false }} }},
    scales: {{ y: {{ beginAtZero: true, ticks: {{ stepSize: 1, color:'#888' }} }}, x: {{ ticks: {{ color:'#888', maxRotation: 45 }} }} }}
  }}
}});
</script>
</body>
</html>"""

        path.write_text(html, encoding="utf-8")
        logger.info("Exported HTML report: %s", path)
        return str(path)

    @staticmethod
    def _docs_table_rows(docs: List[DocumentStats]) -> str:
        rows = ""
        for ds in sorted(docs, key=lambda x: x.avg_confidence):
            rows += f"""<tr>
              <td style="padding:4px 8px;font-family:monospace;font-size:12px">{ds.doc_id[:60]}</td>
              <td style="padding:4px 8px">{ds.engine}</td>
              <td style="padding:4px 8px;text-align:center">{ds.num_lines}</td>
              <td style="padding:4px 8px;font-weight:bold;color:#ff6b6b">{ds.avg_confidence*100:.0f}%</td>
              <td style="padding:4px 8px;text-align:center">{ds.low_conf_lines}</td>
              <td style="padding:4px 8px;text-align:center">{ds.empty_text_lines}</td>
            </tr>"""
        return rows


# ── CLI entry point ───────────────────────────────────────────────────

def main():
    """CLI entry point: python -m app.services.ocr_eval"""
    import argparse
    parser = argparse.ArgumentParser(description="Generate OCR evaluation report from debug outputs.")
    parser.add_argument("--input", "-i", default="./storage/ocr_debug", help="Folder containing OCR debug sessions")
    parser.add_argument("--output", "-o", default="./eval_report", help="Output path prefix (report.html and report.json)")
    parser.add_argument("--threshold", "-t", type=float, default=0.5, help="Low-confidence threshold (0-1, default 0.5)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    eval_dir = os.path.join(os.path.dirname(__file__), "..", "..", args.input)
    eval_dir = os.path.abspath(eval_dir)

    evaluator = OcrEvaluator(eval_dir, low_conf_threshold=args.threshold)
    report = evaluator.generate()

    if report.num_documents == 0:
        print("No documents found. Nothing to report.")
        return

    out_dir = os.path.join(os.path.dirname(__file__), "..", "..", args.output)
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)

    json_path = os.path.join(out_dir, "report.json")
    evaluator.export_json(report, json_path)

    html_path = os.path.join(out_dir, "report.html")
    evaluator.export_html(report, html_path)

    print("\nReport generated:")
    print(f"  JSON: {json_path}")
    print(f"  HTML: {html_path}")
    print("\nSummary:")
    print(f"  Documents: {report.num_documents}")
    print(f"  Total OCR lines: {report.total_lines}")
    print(f"  Avg confidence: {report.avg_confidence_all*100:.1f}%")
    print(f"  Low-conf lines (<50%): {report.total_low_conf_lines}")
    print(f"  Docs below threshold: {len(report.docs_below_threshold)}")


if __name__ == "__main__":
    main()
