"""
OCR result type definitions.
Preserves ALL PaddleOCR outputs for downstream layout-aware extraction.
"""

from typing import TypedDict, List, Optional


class BBox(TypedDict, total=False):
    """Axis-aligned bounding box derived from polygon."""
    xmin: float
    ymin: float
    xmax: float
    ymax: float


class OcrLine(TypedDict):
    """
    A single line of recognized text with its spatial metadata.

    PaddleOCR returns each line as:
        [polygon, (text, confidence)]
    where polygon is List[Tuple[float,float]] of 4 corners in clockwise order.
    """
    text: str
    confidence: float
    polygon: List[List[float]]          # [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]
    bbox: BBox                          # axis-aligned bounding box
    line_index: int                     # reading-order position within the page
    block_index: Optional[int]          # PaddleOCR block grouping (if available)


class OcrPage(TypedDict):
    """All OCR results for a single page image."""
    page_number: int
    lines: List[OcrLine]
    text: str                           # backward-compatible flat text ("\n".join)
    avg_confidence: float
    num_lines: int
    engine: str                         # "paddleocr" | "vlm"


class OcrResult(TypedDict):
    """
    Full OCR result for a document (may be multi-page).

    This is the universal container consumed by all downstream stages:
      text-LLM, regex extractors, layout-aware parsers.
    """
    pages: List[OcrPage]
    text: str                           # backward-compatible flat text (all pages)
    avg_confidence: float
    num_pages: int
    engine: str
