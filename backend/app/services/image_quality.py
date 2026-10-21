"""
Image quality service export shim for backwards-compatible imports.
"""

from app.services.ocr.image_quality import (
    check_image_quality,
    check_document_bytes_quality,
    BLUR_THRESHOLD,
    MIN_WIDTH,
    MIN_HEIGHT,
    MIN_BRIGHTNESS,
    MAX_BRIGHTNESS,
    MIN_CONTRAST,
)

__all__ = [
    "check_image_quality",
    "check_document_bytes_quality",
    "BLUR_THRESHOLD",
    "MIN_WIDTH",
    "MIN_HEIGHT",
    "MIN_BRIGHTNESS",
    "MAX_BRIGHTNESS",
    "MIN_CONTRAST",
]
