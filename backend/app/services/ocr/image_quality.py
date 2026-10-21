"""
Image & Document Quality Gate Service.

Performs pre-flight checks before OCR/VLM processing:
- Resolution & dimension validation
- Blur detection via Laplacian variance
- Brightness / exposure validation
- Contrast checks
- Composite quality score calculation (0.0 to 1.0)
- Support for both image files and PDF documents (page 1 rasterization)
"""

import io
import logging
from typing import Dict, Any, List, Optional
from PIL import Image
import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Calibrated document quality thresholds
BLUR_THRESHOLD = 80.0       # Laplacian variance threshold
MIN_WIDTH = 400             # Minimum width in pixels
MIN_HEIGHT = 400            # Minimum height in pixels
MIN_BRIGHTNESS = 25.0       # Minimum mean grayscale brightness (0-255)
MAX_BRIGHTNESS = 252.0      # Maximum mean grayscale brightness (0-255)
MIN_CONTRAST = 14.0         # Minimum standard deviation of grayscale


def check_image_quality(image: Image.Image, is_rendered_scan: bool = False) -> Dict[str, Any]:
    """
    Check image quality and compute normalized quality score and issues.

    Args:
        image: PIL Image in RGB mode.
        is_rendered_scan: True if image is rasterized from a digital/scanned PDF.

    Returns:
        Dict with keys:
            - pass: bool
            - quality_score: float (0.0 - 1.0)
            - quality_issues: List[str]
            - metrics: Dict with sharpness, brightness, contrast, dimensions
            - reason: str
            - rejection_reason: Optional[str]
    """
    if image.mode != "RGB":
        image = image.convert("RGB")

    cv_img = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape

    issues: List[str] = []
    reasons: List[str] = []

    # 1. Resolution
    if w < MIN_WIDTH or h < MIN_HEIGHT:
        issues.append("LOW_RESOLUTION")
        reasons.append(f"Image too small ({w}x{h}px, minimum {MIN_WIDTH}x{MIN_HEIGHT}px required)")

    # 2. Sharpness / Blur
    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if laplacian_var < BLUR_THRESHOLD:
        issues.append("IMAGE_BLURRY")
        reasons.append(f"Image is blurry (sharpness {laplacian_var:.1f}, threshold {BLUR_THRESHOLD:.1f})")

    # 3. Contrast & Brightness
    contrast_std = float(gray.std())
    mean_brightness = float(gray.mean())
    min_contrast_thresh = 8.0 if is_rendered_scan else MIN_CONTRAST
    max_brightness_thresh = 254.5 if is_rendered_scan else MAX_BRIGHTNESS

    if contrast_std < min_contrast_thresh:
        issues.append("LOW_CONTRAST")
        reasons.append(f"Image has low contrast (std {contrast_std:.1f})")

    if mean_brightness < MIN_BRIGHTNESS:
        issues.append("UNDEREXPOSED")
        reasons.append(f"Image is too dark (brightness {mean_brightness:.1f})")
    elif mean_brightness > max_brightness_thresh or (mean_brightness > 248.0 and contrast_std < min_contrast_thresh):
        issues.append("OVEREXPOSED")
        reasons.append(f"Image is washed out / overexposed (brightness {mean_brightness:.1f})")

    # 4. Composite Normalized Quality Score (0.0 - 1.0)
    # Sharpness factor: 0 at 0, 1.0 at >= 150
    sharpness_score = min(1.0, max(0.0, laplacian_var / 150.0))
    # Contrast factor: 0 at 0, 1.0 at >= 45
    contrast_score = min(1.0, max(0.0, contrast_std / 45.0))
    # Resolution factor: 0 at min, 1.0 at >= 800px
    res_score = min(1.0, max(0.0, min(w, h) / 800.0))
    # Exposure penalty (only penalize high brightness if contrast is washed out)
    exposure_penalty = 0.0
    if mean_brightness < 40:
        exposure_penalty = (40 - mean_brightness) / 40.0 * 0.3
    elif mean_brightness > 245 and contrast_std < 20:
        exposure_penalty = (mean_brightness - 245) / 10.0 * 0.2

    raw_score = (sharpness_score * 0.40) + (contrast_score * 0.30) + (res_score * 0.30) - exposure_penalty
    quality_score = round(max(0.05, min(1.0, raw_score)), 2)

    passed = len(issues) == 0
    rejection_reason = "; ".join(reasons) if not passed else None

    return {
        "pass": passed,
        "quality_score": quality_score,
        "quality_issues": issues,
        "metrics": {
            "sharpness": round(laplacian_var, 1),
            "brightness": round(mean_brightness, 1),
            "contrast": round(contrast_std, 1),
            "width": w,
            "height": h,
        },
        "reason": "OK" if passed else (rejection_reason or "Quality check failed"),
        "rejection_reason": rejection_reason,
    }


def check_document_bytes_quality(content: bytes, file_type: str) -> Dict[str, Any]:
    """
    Run quality gate on raw file bytes (supports both image files and PDF documents).
    For PDFs, renders the first page at 150 DPI to inspect scan clarity.
    """
    try:
        if file_type == "application/pdf" or content.startswith(b"%PDF"):
            try:
                import fitz
                doc = fitz.open(stream=content, filetype="pdf")
                if len(doc) == 0:
                    return {
                        "pass": False,
                        "quality_score": 0.0,
                        "quality_issues": ["EMPTY_DOCUMENT"],
                        "metrics": {},
                        "reason": "PDF has 0 pages",
                        "rejection_reason": "Uploaded PDF document is empty",
                    }
                page = doc[0]
                text = page.get_text().strip()
                if len(text) >= 20:
                    return {
                        "pass": True,
                        "quality_score": 1.0,
                        "quality_issues": [],
                        "metrics": {"digital_pdf": True, "embedded_chars": len(text)},
                        "reason": "OK (Searchable Digital PDF)",
                        "rejection_reason": None,
                    }
                pix = page.get_pixmap(dpi=150)
                image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                return check_image_quality(image, is_rendered_scan=True)
            except ImportError:
                return {
                    "pass": True,
                    "quality_score": 0.90,
                    "quality_issues": [],
                    "metrics": {},
                    "reason": "OK (PDF bypass)",
                    "rejection_reason": None,
                }
        else:
            image = Image.open(io.BytesIO(content))
            return check_image_quality(image)
    except Exception as e:
        logger.warning(f"Error checking document quality: {e}")
        return {
            "pass": False,
            "quality_score": 0.1,
            "quality_issues": ["UNREADABLE_IMAGE"],
            "metrics": {},
            "reason": f"Unable to parse document as valid image/PDF: {e}",
            "rejection_reason": "File is corrupted or in an unsupported format",
        }
