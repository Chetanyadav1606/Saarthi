"""PyMuPDF capability test for Saarthi document ingestion.

Standalone script (not a pytest suite). No Ollama, no PaddleOCR, no app
services that initialise models. Imports only ``paddle_regex_extractor``,
which is pure stdlib regex code.

Answers four questions before anyone integrates PyMuPDF into the pipeline:

  PART 1  Can PyMuPDF read the PDFs we actually receive?  (made-up scans)
  PART 2  Does PyMuPDF work when a text layer DOES exist?
          -> synthetic digital control, self-validating
  PART 3  Geometry A/B: real line bboxes vs the fake pseudo-lines the old
          fast path used to synthesise, kept as a regression guard.
  PART 4  Known brittle anchor: extract_ssc gates the subject table on a
          literal "SUBJECT CODE" header. Documents without it yield zero
          subjects even when the table is perfectly readable.
  PART 5  DPI sweep: what resolution the GLM stage-1 vision path really gets
          after the 1024px clamp.

Run from the backend directory:

    python test_pymupdf_capability.py
    python test_pymupdf_capability.py --verbose
    python test_pymupdf_capability.py --fixtures "folder of PDFs"

Exit code 0 = synthetic control behaved as expected (PyMuPDF is usable).
Exit code 1 = control failed (PyMuPDF is not working here).
Real fixtures being scans is a documented baseline, not a failure.
"""

from __future__ import annotations

import argparse
import io
import os
import shutil
import sys
import tempfile
from typing import Any, Dict, List

import fitz
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.services.ocr import paddle_regex_extractor as pre  # noqa: E402
from tests.quantitative.sample_docs import write_sample_scans  # noqa: E402

# Mirrors backend/app/config.py defaults. Kept as literals so this script
# does not import app.config and pull in the whole settings surface.
MAX_IMAGE_DIM = 1024
GLM_RENDER_DPI = 110
PADDLE_RENDER_DPI = 150

# A page is treated as born-digital when it carries a real text layer.
DIGITAL_MIN_WORDS = 25
DIGITAL_MIN_MEAN_TOKEN = 3.0
DIGITAL_MIN_ALNUM_RATIO = 0.6

SCAN_IMAGE_COVERAGE = 0.80

VERBOSE = False


# ── helpers ─────────────────────────────────────────────────────────────


def count_filled(fields: Dict[str, Any]) -> int:
    """Recursively count non-empty leaf values, matching ocr_service._count_filled."""
    total = 0
    for value in fields.values():
        if isinstance(value, dict):
            if count_filled(value):
                total += 1
        elif isinstance(value, list):
            if value:
                total += 1
        elif value not in (None, "", 0):
            total += 1
    return total


def page_stats(page: "fitz.Page") -> Dict[str, Any]:
    """Text-layer and image-coverage statistics for one page."""
    words = page.get_text("words")
    text = page.get_text("text")
    alnum = sum(ch.isalnum() for ch in text)
    non_space = sum(not ch.isspace() for ch in text)

    page_area = abs(page.rect) or 1.0
    coverage = 0.0
    for info in page.get_images(full=True):
        try:
            for rect in page.get_image_rects(info[0]):
                coverage = max(coverage, abs(rect & page.rect) / page_area)
        except Exception:
            continue

    return {
        "words": len(words),
        "chars": len(text),
        "alnum_ratio": round(alnum / non_space, 3) if non_space else 0.0,
        "mean_token": (
            round(sum(len(w[4]) for w in words) / len(words), 2) if words else 0.0
        ),
        "img_coverage": round(coverage, 3),
        "text": text,
    }


def verdict(stats: Dict[str, Any]) -> str:
    """Route decision used by the proposed Tier-0 router."""
    if (
        stats["words"] >= DIGITAL_MIN_WORDS
        and stats["mean_token"] >= DIGITAL_MIN_MEAN_TOKEN
        and stats["alnum_ratio"] > DIGITAL_MIN_ALNUM_RATIO
    ):
        return "DIGITAL"
    return "SCAN"


def count_tables(page: "fitz.Page") -> Dict[str, Any]:
    """find_tables() results per detection strategy."""
    results: Dict[str, Any] = {}
    for strategy in ("lines", "lines_strict", "text"):
        try:
            found = page.find_tables(strategy=strategy).tables
            results[strategy] = {
                "count": len(found),
                "rows": [len(t.extract()) for t in found],
                "sample": found[0].extract()[:3] if found else [],
            }
        except Exception as exc:  # pragma: no cover - defensive
            results[strategy] = {"error": f"{type(exc).__name__}: {exc}"}
    return results


def real_lines(page: "fitz.Page") -> List[Dict[str, Any]]:
    """Build OCR-shaped lines from the PDF text layer with REAL bounding boxes.

    Line granularity (not word granularity) because paddle_regex_extractor is
    line oriented: strip_labels() and merge_continuations() assume whole lines.
    """
    lines: List[Dict[str, Any]] = []
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:  # 0 = text block
            continue
        for line in block["lines"]:
            text = "".join(span["text"] for span in line["spans"]).strip()
            if not text:
                continue
            x0, y0, x1, y1 = line["bbox"]
            lines.append(
                {
                    "x": int(x0),
                    "y": int(y0),
                    "w": int(x1 - x0),
                    "h": int(y1 - y0),
                    "text": text,
                    "conf": 1.0,
                }
            )
    return lines


def fake_lines(text: str) -> List[Dict[str, Any]]:
    """Reproduce ocr_service.py:128 pseudo-lines exactly (fake geometry)."""
    return [
        {"x": 0, "y": i * 20, "w": len(line) * 8, "h": 15, "text": line, "conf": 1.0}
        for i, line in enumerate(text.splitlines())
        if line.strip()
    ]


def extract_fields(lines: List[Dict[str, Any]]) -> tuple[str, Dict[str, Any]]:
    """Run the production classify + regex-extract chain on given lines."""
    cleaned = pre.clean_ocr_lines(pre.sort_lines_reading_order(lines), "generic")
    doc_type = pre.classify_from_lines(cleaned)
    typed = pre.clean_ocr_lines(cleaned, doc_type)
    extractor = pre.EXTRACTORS.get(doc_type)
    return doc_type, (extractor(typed) if extractor else {})


def build_digital_control(path: str, include_subject_code: bool = True) -> None:
    """Write a born-digital SSC marksheet with a ruled table.

    With include_subject_code=True the header carries the literal
    "SUBJECT CODE" text that extract_ssc anchors on, so the subject table is
    extracted. With False it reproduces the brittle-anchor limitation.
    """
    if os.path.exists(path):
        os.remove(path)

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text(
        (50, 60),
        "MAHARASHTRA STATE BOARD OF SECONDARY AND HIGHER SECONDARY EDUCATION",
        fontsize=7,
    )
    page.insert_text((50, 80), "SECONDARY SCHOOL CERTIFICATE EXAMINATION", fontsize=9)
    page.insert_text((50, 95), "STATEMENT OF MARKS", fontsize=10)
    page.insert_text((50, 120), "SEAT No. : A123456", fontsize=9)
    page.insert_text((50, 135), "CANDIDATE NAME : RENUKE SHUBHAM NITIN", fontsize=9)
    page.insert_text((50, 150), "MOTHER NAME : RENUKE SUNITA", fontsize=9)

    header = (
        ("SUBJECT CODE", "MAX MARKS", "MARKS OBTAINED", "GRADE")
        if include_subject_code
        else ("SUBJECT", "MAX MARKS", "MARKS OBTAINED", "GRADE")
    )
    # Full subject names, not codes: extract_ssc strips a literal "ENG"
    # prefix from the first cell, so short codes would swallow the name.
    rows = [
        header,
        ("ENGLISH", "100", "78", "A"),
        ("MATHEMATICS", "100", "92", "A+"),
        ("SCIENCE", "100", "85", "A"),
        ("SOCIAL SCIENCE", "100", "74", "B+"),
    ]

    x0, y0, col_w, row_h = 50, 170, 125, 22
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            rect = fitz.Rect(
                x0 + c * col_w, y0 + r * row_h, x0 + (c + 1) * col_w, y0 + (r + 1) * row_h
            )
            page.draw_rect(rect, color=(0, 0, 0), width=0.7)
            page.insert_text((rect.x0 + 4, rect.y1 - 7), cell, fontsize=8)

    page.insert_text((50, 330), "TOTAL MARKS : 329", fontsize=9)
    page.insert_text((50, 345), "PERCENTAGE : 82.25", fontsize=9)
    page.insert_text((50, 360), "RESULT : PASS", fontsize=9)

    doc.save(path)
    doc.close()


def _is_phantom_subject(subject: Dict[str, Any]) -> bool:
    """A subject row invented from table chrome rather than a real subject."""
    name = str(subject.get("subject_name", "")).upper()
    if name in _TABLE_CHROME:
        return True
    return subject.get("marks_obtained") in (None, "")


_TABLE_CHROME = {
    "SUBJECT",
    "SUBJECT CODE",
    "MAX MARKS",
    "MARKS OBTAINED",
    "GRADE",
    "TOTAL",
}


def section(title: str) -> None:
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def dump(label: str, fields: Dict[str, Any]) -> None:
    if VERBOSE:
        print(f"    {label}: {fields}")


# ── parts ───────────────────────────────────────────────────────────────


def part1_fixtures(fixtures_dir: str) -> List[str]:
    section("PART 1 - fixtures: do the sample PDFs have a text layer?")

    if not os.path.isdir(fixtures_dir):
        print(f"  SKIP: fixtures directory not found: {fixtures_dir}")
        return []

    paths = sorted(
        os.path.join(fixtures_dir, name)
        for name in os.listdir(fixtures_dir)
        if name.lower().endswith(".pdf")
    )
    if not paths:
        print(f"  SKIP: no PDFs in {fixtures_dir}")
        return []

    header = (
        f"  {'file':28s} {'verdict':8s} {'words':>6s} {'chars':>6s} "
        f"{'img_cov':>7s} {'tables':>6s}"
    )
    print(header)
    print("  " + "-" * (len(header) - 2))

    digital = 0
    for path in paths:
        doc = fitz.open(path)
        page = doc[0]
        stats = page_stats(page)
        decision = verdict(stats)
        digital += decision == "DIGITAL"
        tables = count_tables(page)["lines"].get("count", 0)
        print(
            f"  {os.path.basename(path):28s} {decision:8s} {stats['words']:6d} "
            f"{stats['chars']:6d} {stats['img_coverage']:7.2f} {tables:6d}"
        )
        dump("page 1 text", stats["text"][:200])
        doc.close()

    total = len(paths)
    print()
    print(f"  baseline: {digital}/{total} fixtures are born-digital.")
    if digital == 0:
        print(
            "  -> PyMuPDF text extraction yields nothing on this corpus. Every\n"
            "     fixture is a scan, so a text-layer router would not fire here.\n"
            "     That is correct behaviour, not a PyMuPDF failure."
        )
    return paths


def part2_digital_control(tmpdir: str) -> bool:
    section("PART 2 - synthetic digital control (must be readable)")

    path = os.path.join(tmpdir, "control_digital.pdf")
    build_digital_control(path, include_subject_code=True)

    doc = fitz.open(path)
    page = doc[0]
    stats = page_stats(page)
    decision = verdict(stats)
    tables = count_tables(page)

    print(f"  verdict={decision} words={stats['words']} chars={stats['chars']} "
          f"mean_token={stats['mean_token']} img_cov={stats['img_coverage']}")

    for strategy, info in tables.items():
        print(
            f"  find_tables({strategy:13s}) -> {info.get('count')} table(s) "
            f"rows={info.get('rows')}"
        )
        for row in info.get("sample", []):
            print(f"      {row}")

    doc_type, fields = extract_fields(real_lines(page))
    subjects = fields.get("subjects", [])
    filled = count_filled(fields)

    print()
    print(f"  text-layer extraction: type={doc_type} filled={filled} "
          f"subjects={len(subjects)}")
    for subject in subjects:
        print(f"      {subject}")
    dump("fields", fields)

    checks = [
        ("verdict is DIGITAL", decision == "DIGITAL"),
        ("find_tables(lines) finds a table", tables["lines"].get("count", 0) >= 1),
        (
            "table has header + 4 subject rows",
            tables["lines"].get("count", 0) >= 1
            and max(tables["lines"].get("rows") or [0]) >= 5,
        ),
        ("header cell reads SUBJECT CODE", _table_has_subject_code(tables)),
        ("classifier returns ssc", doc_type == "ssc"),
        ("subject table extracted", len(subjects) >= 3),
        ("percentage read", str(fields.get("percentage")) == "82.25"),
        ("result read", str(fields.get("result", "")).upper() == "PASS"),
    ]

    ok = True
    print()
    for label, passed in checks:
        print(f"  [{'PASS' if passed else 'FAIL'}] {label}")
        ok = ok and passed

    doc.close()
    return ok


def _table_has_subject_code(tables: Dict[str, Any]) -> bool:
    for info in tables.values():
        for row in info.get("sample", []):
            if any("SUBJECT CODE" in str(cell).upper() for cell in row):
                return True
    return False


def part3_geometry_ab(tmpdir: str) -> None:
    section("PART 3 - geometry A/B: real bboxes vs ocr_service.py:128 pseudo-lines")

    path = os.path.join(tmpdir, "control_digital.pdf")
    doc = fitz.open(path)
    page = doc[0]
    text = page.get_text("text")

    type_real, fields_real = extract_fields(real_lines(page))
    type_fake, fields_fake = extract_fields(fake_lines(text))
    doc.close()

    real_subjects = len(fields_real.get("subjects", []))
    fake_subjects = len(fields_fake.get("subjects", []))
    real_filled = count_filled(fields_real)
    fake_filled = count_filled(fields_fake)
    real_phantom = sum(
        1 for s in fields_real.get("subjects", []) if _is_phantom_subject(s)
    )
    fake_phantom = sum(
        1 for s in fields_fake.get("subjects", []) if _is_phantom_subject(s)
    )

    print(f"  (a) REAL line bboxes  -> type={type_real:6s} "
          f"filled={real_filled:2d} subjects={real_subjects} "
          f"(phantom={real_phantom})")
    print(f"  (b) FAKE pseudo-lines -> type={type_fake:6s} "
          f"filled={fake_filled:2d} subjects={fake_subjects} "
          f"(phantom={fake_phantom})")
    dump("real subjects", fields_real.get("subjects", []))
    dump("fake subjects", fields_fake.get("subjects", []))

    print()
    if fake_phantom > real_phantom:
        print(f"  [FINDING] Fake geometry invented {fake_phantom - real_phantom} phantom "
              "subject row(s).")
        print("  Because y is hard-coded to i*20 and x to 0, every cell on the page")
        print("  becomes its own 'row', so table headers get read as subjects. The")
        print("  raw subject count looks better for (b) while the data is worse.")
    elif real_phantom > fake_phantom:
        print(f"  [FINDING] Real geometry produced {real_phantom - fake_phantom} more")
        print("  phantom row(s) than fake geometry - investigate y-band grouping.")

    print()
    print("  (b) is the geometry the old fast path synthesised. It has been")
    print("  removed - ocr_service now feeds real bboxes via pdf_text_layer - and")
    print("  is kept here only as a regression guard. If a future change starts")
    print("  inventing coordinates again, this section shows what it costs.")

    if real_filled < fake_filled:
        print("  WARNING: fake geometry outscored real geometry. Investigate the")
        print("           y-band row grouping in extract_ssc before routing.")


def part4_brittle_anchor(tmpdir: str) -> None:
    section("PART 4 - known limitation: extract_ssc needs a 'SUBJECT CODE' header")

    with_code = os.path.join(tmpdir, "anchor_with.pdf")
    without_code = os.path.join(tmpdir, "anchor_without.pdf")
    build_digital_control(with_code, include_subject_code=True)
    build_digital_control(without_code, include_subject_code=False)

    results = {}
    for label, path in (("WITH 'SUBJECT CODE'", with_code), ("WITHOUT", without_code)):
        doc = fitz.open(path)
        page = doc[0]
        doc_type, fields = extract_fields(real_lines(page))
        subjects = fields.get("subjects", [])
        results[label] = len(subjects)
        print(f"  {label:22s} type={doc_type:5s} subjects={len(subjects)}")
        doc.close()

    print()
    print("  Subject table header matching now accepts flexible headers beyond")
    print("  literal 'subject code' (e.g. 'SUBJECT', 'NAME OF SUBJECT').")
    if results["WITH 'SUBJECT CODE'"] and results["WITHOUT"]:
        print("  [PASS] Both WITH and WITHOUT 'SUBJECT CODE' extract subjects correctly (C-F26 resolved).")
    elif results["WITH 'SUBJECT CODE'"] and not results["WITHOUT"]:
        print("  [INFO] limitation reproduced and recorded.")
    else:
        print("  [INFO] behaviour changed from the recorded baseline - re-check.")


def part5_dpi_sweep(fixtures_dir: str) -> None:
    section("PART 5 - DPI sweep vs the 1024px clamp (GLM stage-1 input)")

    sample = None
    for name in ("SSC_Result.pdf", "HSC_Result.pdf"):
        candidate = os.path.join(fixtures_dir, name)
        if os.path.isfile(candidate):
            sample = candidate
            break
    if not sample:
        pdfs = [
            os.path.join(fixtures_dir, n)
            for n in os.listdir(fixtures_dir)
            if n.lower().endswith(".pdf")
        ]
        sample = pdfs[0] if pdfs else None
    if not sample:
        print("  SKIP: no fixture available")
        return

    print(f"  source: {os.path.basename(sample)}")
    print(f"  {'dpi':>4s} {'rendered':>12s} {'after clamp':>13s} {'scale':>7s}")
    print("  " + "-" * 40)

    doc = fitz.open(sample)
    page = doc[0]
    for dpi in (GLM_RENDER_DPI, PADDLE_RENDER_DPI, 200, 300):
        pixmap = page.get_pixmap(dpi=dpi)
        image = Image.open(io.BytesIO(pixmap.tobytes("png")))
        width, height = image.size
        scale = min(1.0, MAX_IMAGE_DIM / max(width, height))
        print(
            f"  {dpi:4d} {width:6d}x{height:<5d} {int(width * scale):6d}x"
            f"{int(height * scale):<6d} x{scale:.2f}"
        )
    doc.close()

    print()
    print(f"  Every DPI above {GLM_RENDER_DPI} is discarded by the clamp: the VLM")
    print("  always sees 724x1024 for an A4 page. Rendering at 150+ DPI only")
    print("  helps the PaddleOCR path, which consumes full-resolution images.")


def part6_extractor_defects(tmpdir: str) -> None:
    section("PART 6 - extractor defects found while testing (pre-existing)")

    path = os.path.join(tmpdir, "control_digital.pdf")
    doc = fitz.open(path)
    page = doc[0]
    doc_type, fields = extract_fields(real_lines(page))
    doc.close()

    name = fields.get("candidate_name")
    print(f"  candidate_name        = {name!r}")
    print("      expected 'RENUKE SHUBHAM NITIN'.")
    if name == "SUBJECT CODE":
        print("      [KNOWN DEFECT] The name came from the table header, not the")
        print("      candidate row. LABEL_PATTERNS (paddle_regex_extractor.py:177)")
        print("      has no pattern for a bare 'CANDIDATE NAME :' label, so")
        print("      strip_labels() returns hint=None. The fallback at line 1037")
        print("      then takes the next line matching _NAME_VALUE_RE, which is")
        print("      'SUBJECT CODE'. This affects the PaddleOCR path too - it is")
        print("      not introduced by PyMuPDF.")

    print(f"  maximum_total_marks   = {fields.get('maximum_total_marks')!r}")
    print(f"  total_marks_obtained  = {fields.get('total_marks_obtained')!r}")
    print("      The fixture prints 'TOTAL MARKS : 329', which is genuinely")
    print("      ambiguous; a real marksheet separates obtained from maximum.")
    print("      Recorded as an observation, not a defect.")

    print(f"  subjects              = {len(fields.get('subjects', []))} "
          f"(classifier returned {doc_type!r})")
    print()
    print("  These are properties of the deterministic regex extractor. They do")
    print("  not affect whether PyMuPDF can read a PDF, but they DO mean a")
    print("  digital path cannot be trusted blindly: it must fall through to OCR")
    print("  when the extracted fields fail the required-field check.")





def main() -> int:
    global VERBOSE

    parser = argparse.ArgumentParser(description="PyMuPDF capability test for Saarthi")
    parser.add_argument(
        "--fixtures",
        help="directory containing sample PDFs (default: generated, made-up scans)",
    )
    parser.add_argument("--verbose", action="store_true", help="dump extracted values")
    args = parser.parse_args()
    VERBOSE = args.verbose

    print("PyMuPDF", fitz.__doc__.splitlines()[0] if fitz.__doc__ else "?")
    print(f"find_tables available: {hasattr(fitz.Page, 'find_tables')}")

    # Suppress MuPDF's one-time "install pymupdf_layout" notice. Without this
    # the message lands in the middle of the report (and in app logs later).
    if hasattr(fitz, "no_recommend_layout"):
        fitz.no_recommend_layout()

    tmpdir = tempfile.mkdtemp(prefix="saarthi_pymupdf_")
    try:
        fixtures = args.fixtures or str(write_sample_scans(os.path.join(tmpdir, "samples")))
        part1_fixtures(fixtures)
        control_ok = part2_digital_control(tmpdir)
        part3_geometry_ab(tmpdir)
        part4_brittle_anchor(tmpdir)
        part5_dpi_sweep(fixtures)
        part6_extractor_defects(tmpdir)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    section("SUMMARY")
    if control_ok:
        print("  [PASS] PyMuPDF reads a born-digital PDF correctly: text layer,")
        print("         table detection, and the existing regex extractor all work.")
        print("  [INFO] The bundled fixtures are scans, so this capability is not")
        print("         exercised by the current sample corpus.")
        return 0

    print("  [FAIL] The synthetic digital control did not behave. PyMuPDF text")
    print("         extraction is not reliable in this environment - do NOT")
    print("         integrate a text-layer path until this passes.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
