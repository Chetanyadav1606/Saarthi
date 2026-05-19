"""
OCR Service - Document Text Extraction

Handles document processing with:
- Tesseract OCR (fast, free)
- Ollama Vision Model fallback (accurate for handwritten/unclear docs)
- PDF to image conversion
- Multi-page document support
- Document classification (Indian engineering admission docs)
- Structured field extraction (name, marks, percentage, rank, etc.)
"""

import logging
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from PIL import Image
import cv2
import numpy as np
from app.config import get_settings
from app.services.document_classifier import document_classifier
from app.services.document_extractor import document_extractor

settings = get_settings()

logger = logging.getLogger(__name__)


class OCRService:
    """
    Service for optical character recognition and document processing.
    Automatically classifies documents and extracts structured fields.
    """

    def __init__(self):
        """Initialize OCR service with dependencies."""
        self.enable_ocr = settings.ENABLE_OCR if hasattr(settings, 'ENABLE_OCR') else True
        self._init_tesseract()

    def _init_tesseract(self):
        """Initialize Tesseract OCR."""
        try:
            import pytesseract
            if settings.TESSERACT_PATH:
                pytesseract.pytesseract.pytesseract_cmd = settings.TESSERACT_PATH
            self.pytesseract = pytesseract
            logger.info("Tesseract OCR initialized successfully")
        except ImportError:
            logger.warning("Tesseract not available, vision fallback will be used")
            self.pytesseract = None

    def process_document(self, file_path: str, filename: str = "") -> Dict[str, Any]:
        """
        Process a document: OCR -> classify -> extract fields.

        Args:
            file_path: Path to document file (PDF, PNG, JPG)
            filename: Original filename for classification hint

        Returns:
            Dict with extracted text, classification, extracted fields, confidence
        """
        try:
            file_ext = Path(file_path).suffix.lower()

            if file_ext == ".pdf":
                images = self._convert_pdf_to_images(file_path)
            else:
                images = [Image.open(file_path)]

            all_text = ""
            confidence_scores = []
            page_results = []

            for page_num, image in enumerate(images, 1):
                processed_image = self._preprocess_image(image)
                page_text, confidence = self._extract_text_with_ocr(processed_image)
                all_text += f"\n--- Page {page_num} ---\n{page_text}"
                confidence_scores.append(confidence)
                page_results.append({
                    "page_number": page_num,
                    "text": page_text,
                    "confidence": confidence,
                })

            avg_confidence = np.mean(confidence_scores) if confidence_scores else 0

            # Classify document type
            doc_type, class_confidence, display_name = document_classifier.classify(all_text, filename)

            # Extract structured fields based on classification
            extracted_fields = document_extractor.extract(doc_type, all_text)

            return {
                "status": "success" if avg_confidence > 0.3 else "partial",
                "full_text": all_text,
                "pages": page_results,
                "average_confidence": float(avg_confidence),
                "page_count": len(images),
                "document_type": doc_type,
                "document_type_display": display_name,
                "classification_confidence": class_confidence,
                "extracted_fields": extracted_fields,
                "recommendation": self._get_recommendation(avg_confidence),
            }

        except Exception as e:
            logger.error(f"OCR processing error: {e}")
            return {
                "status": "error",
                "error": str(e),
                "full_text": "",
                "pages": [],
                "average_confidence": 0.0,
                "document_type": "unknown",
                "document_type_display": "Unknown",
                "classification_confidence": 0.0,
                "extracted_fields": {},
            }

    def _convert_pdf_to_images(self, pdf_path: str) -> List[Image.Image]:
        """Convert PDF to list of PIL Images."""
        try:
            from pdf2image import convert_from_path
            images = convert_from_path(pdf_path)
            logger.info(f"Converted PDF to {len(images)} images")
            return images
        except Exception as e:
            logger.error(f"PDF conversion error: {e}")
            raise

    def _preprocess_image(self, image: Image.Image) -> np.ndarray:
        """
        Preprocess image for better OCR accuracy on Indian document scans.
        """
        cv_image = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_image, cv2.COLOR_BGR2GRAY)

        # Adaptive thresholding works better for varied-quality scans
        denoised = cv2.fastNlMeansDenoising(gray, h=10)
        thresh = cv2.adaptiveThreshold(
            denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 31, 2
        )
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
        processed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)

        return processed

    def _extract_text_with_ocr(self, image: np.ndarray) -> Tuple[str, float]:
        """Extract text using Tesseract, fallback to vision model."""
        if self.pytesseract:
            try:
                pil_image = Image.fromarray(image)
                text = self.pytesseract.image_to_string(
                    pil_image,
                    lang=settings.OCR_LANGUAGE,
                    config='--psm 6 --oem 3'
                )
                data = self.pytesseract.image_to_data(pil_image, output_type='dict')
                confidences = [int(conf) for conf in data['conf'] if int(conf) > 0]
                avg_confidence = (np.mean(confidences) / 100) if confidences else 0.5
                return text.strip(), float(avg_confidence)
            except Exception as e:
                logger.warning(f"Tesseract error, trying vision model: {e}")

        return self._extract_text_with_vision(image)

    def _extract_text_with_vision(self, image: np.ndarray) -> Tuple[str, float]:
        """Extract text using Ollama vision model as fallback."""
        if not settings.OLLAMA_BASE_URL or not settings.OLLAMA_VISION_MODEL:
            return "", 0.0
        try:
            import httpx
            health = httpx.get(f"{settings.OLLAMA_BASE_URL}/api/tags", timeout=5.0)
            if health.status_code != 200:
                return "", 0.0
            models = health.json().get("models", [])
            vision_available = any(
                settings.OLLAMA_VISION_MODEL in m["name"] for m in models
            )
            if not vision_available:
                return "", 0.0

            pil_image = Image.fromarray(image)
            import base64, io
            buffered = io.BytesIO()
            pil_image.save(buffered, format="PNG")
            img_b64 = base64.b64encode(buffered.getvalue()).decode()

            response = httpx.post(
                f"{settings.OLLAMA_BASE_URL}/api/chat",
                json={
                    "model": settings.OLLAMA_VISION_MODEL,
                    "messages": [{
                        "role": "user",
                        "content": (
                            "Extract ALL text from this Indian educational document "
                            "image. Return only the extracted text, nothing else."
                        ),
                        "images": [img_b64],
                    }],
                    "stream": False,
                    "options": {"temperature": 0.0},
                },
                timeout=120.0,
            )
            response.raise_for_status()
            data = response.json()
            text = data.get("message", {}).get("content", "").strip()
            return text, 0.7
        except Exception:
            return "", 0.0

    def _get_recommendation(self, confidence: float) -> str:
        if confidence >= 0.85:
            return "APPROVED - High confidence"
        elif confidence >= 0.65:
            return "APPROVED_WITH_REVIEW - Medium confidence"
        elif confidence >= 0.40:
            return "REJECTED_UNCLEAR - Document unclear, resubmit"
        else:
            return "REJECTED_UNREADABLE - Cannot extract text"

    def validate_document_format(self, file_path: str) -> Tuple[bool, str]:
        file_ext = Path(file_path).suffix.lower()
        if file_ext not in [f".{ext}" for ext in settings.ALLOWED_FILE_TYPES]:
            return False, f"File type {file_ext} not allowed. Allowed: {settings.ALLOWED_FILE_TYPES}"
        file_size_mb = Path(file_path).stat().st_size / (1024 * 1024)
        if file_size_mb > settings.MAX_UPLOAD_SIZE_MB:
            return False, f"File too large ({file_size_mb:.1f}MB). Max: {settings.MAX_UPLOAD_SIZE_MB}MB"
        return True, "Document format valid"


ocr_service = OCRService()
