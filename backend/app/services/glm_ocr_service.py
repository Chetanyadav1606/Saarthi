"""
GLM-OCR service export shim for backwards-compatible imports.
"""

from app.services.ocr.glm_ocr_service import GlmOcrService, glm_ocr_service

__all__ = ["GlmOcrService", "glm_ocr_service"]
