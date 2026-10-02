"""
OCR Debug Mode — visualise what PaddleOCR sees before any extraction.

Generates per-document:
  1. Original image
  2. Image with bounding boxes, line numbers, and confidence overlaid
  3. Structured OCR JSON (OcrResult as plain dict)
  4. Standalone HTML viewer combining the annotated image + data table

Enabled via OCR_DEBUG_ENABLED=True in settings. No production perf impact when off.
"""

import json
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

from PIL import Image, ImageDraw, ImageFont

from app.services.ocr.ocr_types import OcrResult

logger = logging.getLogger(__name__)

# ── Colours for bounding boxes (cycling) ──────────────────────────────
BOX_COLORS = [
    (0, 180, 255),    # amber
    (0, 255, 120),    # green
    (255, 100, 100),  # red
    (180, 100, 255),  # purple
    (100, 200, 255),  # sky
    (255, 200, 50),   # orange
]


class OcrDebugger:
    """Generates visual and structured debug artifacts for OCR results."""

    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)

    # ── Public entry point ──────────────────────────────────────────

    def save_debug_data(
        self,
        image: Image.Image,
        ocr_result: OcrResult,
        filename: str = "",
        doc_id: str = "",
    ) -> Dict[str, Any]:
        """
        Save all debug artifacts for one document.

        Returns dict with paths to generated files:
          { "original": "...", "annotated": "...", "json": "...", "html": "..." }
        """
        tag = doc_id or uuid.uuid4().hex[:12]
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in filename)
        prefix = f"{ts}_{tag}_{safe_name}" if safe_name else f"{ts}_{tag}"

        session_dir = self.output_dir / prefix
        session_dir.mkdir(parents=True, exist_ok=True)

        # 1. Original image
        orig_path = session_dir / "original.png"
        image.save(orig_path)
        logger.info("[OCR_DEBUG] saved original: %s", orig_path)

        # 2. Annotated image
        annotated = self._annotate_image(image, ocr_result)
        ann_path = session_dir / "annotated.png"
        annotated.save(ann_path)
        logger.info("[OCR_DEBUG] saved annotated: %s", ann_path)

        # 3. Structured JSON
        json_data = self._build_json(ocr_result)
        json_path = session_dir / "ocr_result.json"
        json_path.write_text(json.dumps(json_data, indent=2, default=str), encoding="utf-8")
        logger.info("[OCR_DEBUG] saved JSON: %s", json_path)

        # 4. HTML viewer
        html = self._generate_html(json_data, ann_path.name, session_dir)
        html_path = session_dir / "viewer.html"
        html_path.write_text(html, encoding="utf-8")
        logger.info("[OCR_DEBUG] saved viewer: %s", html_path)

        return {
            "original": str(orig_path),
            "annotated": str(ann_path),
            "json": str(json_path),
            "html": str(html_path),
            "session_dir": str(session_dir),
        }

    # ── Annotated image ──────────────────────────────────────────────

    def _annotate_image(self, image: Image.Image, ocr_result: OcrResult) -> Image.Image:
        """Overlay bounding boxes, line numbers, and confidence on the image."""
        img = image.convert("RGB").copy()
        draw = ImageDraw.Draw(img)

        try:
            font = ImageFont.truetype("segoeui.ttf", 14)
            small_font = ImageFont.truetype("segoeui.ttf", 11)
        except (IOError, OSError):
            font = ImageFont.load_default()
            small_font = font

        for page in ocr_result.get("pages", []):
            for line in page.get("lines", []):
                polygon = line.get("polygon", [])
                bbox = line.get("bbox", {})
                conf = line.get("confidence", 0.0)
                idx = line.get("line_index", 0)

                colour = BOX_COLORS[idx % len(BOX_COLORS)]

                # Draw polygon outline (or bbox rectangle)
                if polygon and len(polygon) >= 4:
                    pts = tuple((x, y) for x, y in polygon)
                    draw.polygon(pts, outline=colour, width=2)
                elif bbox:
                    draw.rectangle(
                        [bbox["xmin"], bbox["ymin"], bbox["xmax"], bbox["ymax"]],
                        outline=colour, width=2,
                    )

                # Determine anchor for labels (top-left of bbox or polygon)
                anchor_x = bbox.get("xmin", polygon[0][0] if polygon else 0)
                anchor_y = bbox.get("ymin", polygon[0][1] if polygon else 0)

                # Line number badge
                label = f"#{idx}"
                draw.rounded_rectangle(
                    [anchor_x - 2, anchor_y - 18, anchor_x + 22, anchor_y - 2],
                    radius=3, fill=colour,
                )
                draw.text((anchor_x, anchor_y - 17), label, fill="black", font=small_font)

                # Confidence score
                conf_label = f"{conf:.0%}"
                tw = draw.textlength(conf_label, font=small_font)
                draw.rounded_rectangle(
                    [anchor_x - 2, anchor_y - 34, anchor_x + tw + 4, anchor_y - 20],
                    radius=3, fill=(0, 0, 0, 180) if conf < 0.5 else colour,
                )
                draw.text((anchor_x + 1, anchor_y - 33), conf_label, fill="white" if conf < 0.5 else "black", font=small_font)

        # Header overlay
        draw.rectangle([0, 0, img.width, 28], fill=(0, 0, 0, 200))
        total_lines = sum(p.get("num_lines", 0) for p in ocr_result.get("pages", []))
        avg_conf = ocr_result.get("avg_confidence", 0.0)
        header = f"OCR Debug  |  lines: {total_lines}  |  avg conf: {avg_conf:.0%}  |  engine: {ocr_result.get('engine', '?')}"
        draw.text((8, 6), header, fill="white", font=font)

        return img

    # ── Structured JSON ──────────────────────────────────────────────

    def _build_json(self, ocr_result: OcrResult) -> Dict[str, Any]:
        """Convert OcrResult to a clean JSON-serialisable dict."""
        return {
            "engine": ocr_result.get("engine", ""),
            "avg_confidence": round(ocr_result.get("avg_confidence", 0.0), 4),
            "num_pages": ocr_result.get("num_pages", 0),
            "flat_text_length": len(ocr_result.get("text", "")),
            "flat_text_preview": ocr_result.get("text", "")[:500],
            "pages": [
                {
                    "page_number": p.get("page_number"),
                    "num_lines": p.get("num_lines", 0),
                    "avg_confidence": round(p.get("avg_confidence", 0.0), 4),
                    "lines": [
                        {
                            "line_index": ln.get("line_index"),
                            "text": ln.get("text", ""),
                            "confidence": round(ln.get("confidence", 0.0), 4),
                            "bbox": ln.get("bbox", {}),
                            "polygon": ln.get("polygon", []),
                        }
                        for ln in p.get("lines", [])
                    ],
                }
                for p in ocr_result.get("pages", [])
            ],
        }

    # ── HTML viewer ─────────────────────────────────────────────────

    def _generate_html(self, json_data: Dict[str, Any], ann_image_name: str, session_dir: Path) -> str:
        """Generate a standalone HTML viewer page."""
        json_str = json.dumps(json_data, indent=2, default=str)

        lines_html = ""
        for page in json_data.get("pages", []):
            for ln in page.get("lines", []):
                bbox = ln.get("bbox", {})
                bbox_str = f"({bbox.get('xmin',0):.0f},{bbox.get('ymin',0):.0f},{bbox.get('xmax',0):.0f},{bbox.get('ymax',0):.0f})"
                conf_pct = f"{ln.get('confidence', 0)*100:.0f}%"
                colour_idx = ln.get("line_index", 0) % len(BOX_COLORS)
                c = BOX_COLORS[colour_idx]
                swatch = f"rgb({c[0]},{c[1]},{c[2]})"
                lines_html += f"""<tr>
                  <td style="border-left:4px solid {swatch};padding:4px 8px;text-align:center;font-weight:bold">#{ln.get("line_index")}</td>
                  <td style="padding:4px 8px">{conf_pct}</td>
                  <td style="padding:4px 8px;font-family:monospace;font-size:12px">{bbox_str}</td>
                  <td style="padding:4px 8px">{ln.get("text","")}</td>
                </tr>"""

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>OCR Debug Viewer</title>
<style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; background:#111; color:#eee; padding:20px; }}
h1 {{ font-size:18px; margin-bottom:12px; }}
.grid {{ display:flex; gap:20px; flex-wrap:wrap; }}
.panel {{ background:#1a1a1a; border-radius:8px; padding:16px; }}
.panel-image {{ flex:1 1 55%; min-width:400px; }}
.panel-data {{ flex:1 1 35%; min-width:350px; }}
img {{ width:100%; border-radius:4px; border:1px solid #333; }}
.summary {{ display:flex; gap:16px; margin-bottom:12px; flex-wrap:wrap; }}
.summary-item {{ background:#222; padding:8px 14px; border-radius:6px; font-size:13px; }}
.summary-item span {{ color:#888; }}
table {{ width:100%; border-collapse:collapse; font-size:13px; }}
th {{ text-align:left; padding:6px 8px; border-bottom:1px solid #333; color:#888; font-weight:500; position:sticky; top:0; background:#1a1a1a; }}
td {{ border-bottom:1px solid #222; }}
tr:hover {{ background:#222; }}
.scroll {{ max-height:70vh; overflow-y:auto; border-radius:4px; }}
pre {{ background:#0d0d0d; padding:12px; border-radius:6px; font-size:11px; overflow-x:auto; max-height:300px; margin-top:12px; }}
.tab-bar {{ display:flex; gap:4px; margin-bottom:10px; }}
.tab {{ padding:6px 16px; background:#222; border-radius:6px 6px 0 0; cursor:pointer; font-size:13px; border:0; color:#888; }}
.tab.active {{ background:#333; color:#eee; }}
.tab-content {{ display:none; }}
.tab-content.active {{ display:block; }}
</style>
</head>
<body>
<h1>OCR Debug</h1>
<div class="summary">
  <div class="summary-item">engine: <b>{json_data.get("engine","?")}</b></div>
  <div class="summary-item">avg conf: <b>{json_data.get("avg_confidence",0)*100:.0f}%</b></div>
  <div class="summary-item">lines: <b>{sum(p.get("num_lines",0) for p in json_data.get("pages",[]))}</b></div>
  <div class="summary-item">pages: <b>{json_data.get("num_pages",0)}</b></div>
  <div class="summary-item">flat text: <b>{json_data.get("flat_text_length",0)} chars</b></div>
</div>

<div class="grid">
  <div class="panel panel-image">
    <img src="{ann_image_name}" alt="Annotated OCR" />
  </div>
  <div class="panel panel-data">
    <div class="tab-bar">
      <button class="tab active" onclick="switchTab('table')">Lines</button>
      <button class="tab" onclick="switchTab('json')">JSON</button>
    </div>
    <div id="tab-table" class="tab-content active">
      <div class="scroll">
        <table>
          <thead><tr><th>#</th><th>Conf</th><th>BBox</th><th>Text</th></tr></thead>
          <tbody>{lines_html}</tbody>
        </table>
      </div>
    </div>
    <div id="tab-json" class="tab-content">
      <pre>{json_str}</pre>
    </div>
  </div>
</div>

<script>
function switchTab(name) {{
  document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(el => el.classList.remove('active'));
  document.getElementById('tab-'+name).classList.add('active');
  event.target.classList.add('active');
}}
</script>
</body>
</html>"""


def build_ocr_debugger() -> Optional[OcrDebugger]:
    """Factory: returns OcrDebugger if debug mode is enabled, else None."""
    from app.config import get_settings
    settings = get_settings()
    if not settings.OCR_DEBUG_ENABLED:
        return None
    return OcrDebugger(settings.OCR_DEBUG_DIR)


ocr_debugger = build_ocr_debugger()
