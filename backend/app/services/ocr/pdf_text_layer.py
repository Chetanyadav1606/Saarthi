"""Tier-0 PDF text-layer extraction.

A born-digital PDF carries its own text layer. Re-rasterising it and running a
vision model is slower, lossier, and pointless - the characters are already
there, with exact bounding boxes.

This module does not replace GLM-OCR or PaddleOCR. It answers one question:
*does this page have a real text layer?* When the answer is yes, the caller can
skip OCR entirely; when it is no (the normal case for phone photos and scans
wrapped in a PDF), the existing OCR chain runs unchanged.

Detection deliberately counts words, not characters. A scanned PDF often
contains a little extractable text - a "Scanned by CamScanner" footer, a page
number, or a low-quality OCR layer embedded by the scanner - which a naive
character count would accept as a text document.

The bounding boxes produced here are real, unlike the synthesised geometry in
``ocr_service.extract_text_fast``. ``paddle_regex_extractor`` is layout aware:
it groups rows by y-band and decides "max marks" vs "marks obtained" by x
position. Feeding it fabricated coordinates makes those rules read noise.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

try:
    import fitz  # PyMuPDF

    PYMUPDF_AVAILABLE = True
    # Suppress MuPDF's one-time "install pymupdf_layout" notice so it does not
    # land in application logs on the first PDF of every process.
    if hasattr(fitz, "no_recommend_layout"):
        fitz.no_recommend_layout()
except ImportError:  # pragma: no cover - depends on deployment
    fitz = None
    PYMUPDF_AVAILABLE = False
    logger.warning(
        "PyMuPDF is not installed. PDF text-layer extraction disabled; "
        "all PDFs will go through OCR. Add pymupdf to requirements.txt."
    )


# A page must clear all three gates to count as born-digital. Thresholds were
# calibrated on Saarthi's own fixtures: every bundled sample sits at words=0.
MIN_WORDS = 25
MIN_MEAN_TOKEN_LEN = 3.0
MIN_ALNUM_RATIO = 0.6

# Above this share of the page covered by a single embedded image, treat the
# page as a scanned sheet even if it carries a thin text layer.
SCAN_IMAGE_COVERAGE = 0.80


def _open(path: str) -> "fitz.Document":
    return fitz.open(path)


def page_stats(page: "fitz.Page") -> Dict[str, Any]:
    """Text-layer and image-coverage statistics for one page."""
    words = page.get_text("words")
    text = page.get_text("text")
    alnum = sum(ch.isalnum() for ch in text)
    non_space = sum(not ch.isspace() for ch in text)

    page_area = abs(page.rect) or 1.0
    image_coverage = 0.0
    for info in page.get_images(full=True):
        try:
            for rect in page.get_image_rects(info[0]):
                coverage = abs(rect & page.rect) / page_area
                if coverage > image_coverage:
                    image_coverage = coverage
        except Exception:
            continue

    return {
        "words": len(words),
        "chars": len(text),
        "alnum_ratio": round(alnum / non_space, 4) if non_space else 0.0,
        "mean_token_len": (
            round(sum(len(w[4]) for w in words) / len(words), 2) if words else 0.0
        ),
        "image_coverage": round(image_coverage, 4),
    }


def is_digital_page(stats: Dict[str, Any]) -> bool:
    """Decide from ``page_stats`` output whether a page is born-digital."""
    if stats["words"] < MIN_WORDS:
        return False
    if stats["mean_token_len"] < MIN_MEAN_TOKEN_LEN:
        return False
    if stats["alnum_ratio"] <= MIN_ALNUM_RATIO:
        return False
    if stats["image_coverage"] >= SCAN_IMAGE_COVERAGE and stats["words"] < 100:
        # A full-page image plus a handful of words is a scan with a stamp.
        return False
    return True


def document_info(path: str, max_pages: Optional[int] = None) -> Dict[str, Any]:
    """Inspect every page and report whether the document has a usable text layer."""
    if not PYMUPDF_AVAILABLE:
        return {"available": False, "has_text_layer": False, "pages": []}

    doc = None
    try:
        doc = _open(path)
        limit = doc.page_count if max_pages is None else min(doc.page_count, max_pages)
        pages: List[Dict[str, Any]] = []
        for index in range(limit):
            stats = page_stats(doc[index])
            stats["page"] = index
            stats["digital"] = is_digital_page(stats)
            pages.append(stats)

        digital_pages = sum(1 for p in pages if p["digital"])
        total_chars = sum(p["chars"] for p in pages)
        return {
            "available": True,
            "page_count": doc.page_count,
            "pages": pages,
            "digital_pages": digital_pages,
            "scan_pages": len(pages) - digital_pages,
            "has_text_layer": digital_pages > 0,
            "fully_digital": bool(pages) and digital_pages == len(pages),
            "total_chars": total_chars,
            # Derived from alnum_ratio of digital pages so it reflects reality
            # instead of the hard-coded 1.0 the old fast path reported.
            "quality": _quality(pages),
        }
    except Exception as exc:
        logger.warning("PyMuPDF could not inspect %s: %s", path, exc)
        return {"available": PYMUPDF_AVAILABLE, "has_text_layer": False, "pages": []}
    finally:
        if doc is not None:
            doc.close()


def _quality(pages: List[Dict[str, Any]]) -> float:
    digital = [p for p in pages if p["digital"]]
    if not digital:
        return 0.0
    ratio = sum(p["alnum_ratio"] for p in digital) / len(digital)
    return round(min(1.0, 0.85 + 0.15 * ratio), 3)


def extract_lines(path: str, max_pages: Optional[int] = None) -> List[Dict[str, Any]]:
    """Extract text-layer lines with real bounding boxes, in OCR line format.

    Line granularity (not word granularity) because ``paddle_regex_extractor``
    is line oriented: ``strip_labels`` and ``merge_continuations`` operate on
    whole lines.
    """
    if not PYMUPDF_AVAILABLE:
        return []

    doc = None
    lines: List[Dict[str, Any]] = []
    try:
        doc = _open(path)
        limit = doc.page_count if max_pages is None else min(doc.page_count, max_pages)
        for index in range(limit):
            page = doc[index]
            offset = index * 100000  # keep page N below page N+1 in reading order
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
                            "y": int(y0) + offset,
                            "w": int(x1 - x0),
                            "h": int(y1 - y0),
                            "text": text,
                            "conf": 1.0,
                        }
                    )
    except Exception as exc:
        logger.warning("PyMuPDF line extraction failed for %s: %s", path, exc)
        return []
    finally:
        if doc is not None:
            doc.close()
    return lines


def extract_text(path: str, max_pages: Optional[int] = None) -> str:
    """Plain text-layer extraction across pages, for validation and classification."""
    if not PYMUPDF_AVAILABLE:
        return ""

    doc = None
    try:
        doc = _open(path)
        limit = doc.page_count if max_pages is None else min(doc.page_count, max_pages)
        chunks = [doc[index].get_text() for index in range(limit)]
        return "\n".join(chunk.strip() for chunk in chunks if chunk.strip())
    except Exception as exc:
        logger.warning("PyMuPDF text extraction failed for %s: %s", path, exc)
        return ""
    finally:
        if doc is not None:
            doc.close()


def find_tables(path: str, max_pages: int = 1) -> List[List[List[str]]]:
    """Extract ruled tables from a born-digital PDF.

    Only useful on PDFs with a text layer and vector ruling lines; returns an
    empty list for scans. Kept as a helper for callers that want structured
    subject rows instead of line-level regex parsing.
    """
    if not PYMUPDF_AVAILABLE:
        return []

    doc = None
    tables: List[List[List[str]]] = []
    try:
        doc = _open(path)
        for index in range(min(doc.page_count, max_pages)):
            page = doc[index]
            for table in page.find_tables(strategy="lines").tables:
                rows = [
                    [("" if cell is None else str(cell).strip()) for cell in row]
                    for row in table.extract()
                ]
                if rows:
                    tables.append(rows)
    except Exception as exc:
        logger.warning("PyMuPDF table extraction failed for %s: %s", path, exc)
    finally:
        if doc is not None:
            doc.close()
    return tables
