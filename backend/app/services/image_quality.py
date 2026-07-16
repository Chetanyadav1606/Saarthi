"""
Image Quality Gate — standalone check before any OCR/VLM processing.

Runs on uploaded image files only (not PDFs). If an image fails quality,
the upload is rejected with a clear reason. This avoids wasting VLM/OCR
time on obviously unreadable documents.

Thresholds are marked TODO_CALIBRATE — tune on real document samples.
"""

import logging
from typing import Dict, Any
from PIL import Image
import cv2
import numpy as np

logger = logging.getLogger(__name__)

# TODO_CALIBRATE: tune these thresholds on real document samples
BLUR_THRESHOLD = 100.0
MIN_WIDTH = 300
MIN_HEIGHT = 300
MIN_BRIGHTNESS = 30
MAX_BRIGHTNESS = 225
MIN_CONTRAST = 15.0


def check_image_quality(image: Image.Image) -> Dict[str, Any]:
    """
    Check image quality before OCR processing.

    Args:
        image: PIL Image in RGB mode.

    Returns:
        {"pass": True, "reason": "OK"} or {"pass": False, "reason": "<description>"}
    """
    cv_img = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape

    # Min resolution
    if w < MIN_WIDTH or h < MIN_HEIGHT:
        return {
            "pass": False,
            "reason": f"Image too small ({w}x{h}), minimum {MIN_WIDTH}x{MIN_HEIGHT} required"
        }

    # Blur (variance of Laplacian)
    laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    if laplacian_var < BLUR_THRESHOLD:
        return {
            "pass": False,
            "reason": f"Image too blurry (sharpness score={laplacian_var:.1f}, threshold={BLUR_THRESHOLD})"
        }

    # Brightness
    mean = gray.mean()
    if mean < MIN_BRIGHTNESS:
        return {
            "pass": False,
            "reason": f"Image too dark (brightness={mean:.1f}, min={MIN_BRIGHTNESS})"
        }
    if mean > MAX_BRIGHTNESS:
        return {
            "pass": False,
            "reason": f"Image too bright/overexposed (brightness={mean:.1f}, max={MAX_BRIGHTNESS})"
        }

    # Contrast
    std = gray.std()
    if std < MIN_CONTRAST:
        return {
            "pass": False,
            "reason": f"Image too low contrast (std={std:.1f}, threshold={MIN_CONTRAST})"
        }

    return {"pass": True, "reason": "OK"}
