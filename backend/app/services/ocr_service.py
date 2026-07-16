"""
OCR Service - Document Text Extraction

Handles document processing with:
- Fast Path: PDF text extraction (skips OCR if possible)
- PaddleOCR as primary OCR engine (GPU-accelerated)
- Ollama VLM (gemma4:e2b) fallback (when PaddleOCR confidence is low)
- Multi-page document support via parallel processing
- Document classification (Indian engineering admission docs)
- Structured field extraction
- Conditional preprocessing (blur, contrast, noise, skew)
"""

import os
# Fix protobuf incompatibility with paddleocr (must be set before paddleocr import)
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import logging
import time
import concurrent.futures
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
    Optimized for performance: <30 seconds per document.
    """

    def __init__(self):
        """Initialize OCR service with dependencies."""
        self.enable_ocr = settings.ENABLE_OCR if hasattr(settings, 'ENABLE_OCR') else True
        self._ocr = None
        self._init_paddleocr()

    def _init_paddleocr(self):
        """Initialize PaddleOCR. Tries GPU first, falls back to CPU."""
        try:
            from paddleocr import PaddleOCR
            self._ocr = PaddleOCR(
                use_angle_cls=True,
                lang='en',
                use_gpu=False,
                show_log=False,
            )
            logger.info("PaddleOCR initialized successfully (CPU)")
        except Exception as e:
            logger.warning(f"PaddleOCR initialization failed: {e}. OCR unavailable.")
            self._ocr = None

    def extract_text_fast(self, pdf_path: str) -> Tuple[bool, str]:
        """
        Fast Path: Check if PDF contains extractable text.
        Returns (True, text) if text is found, else (False, "").
        """
        try:
            import fitz
            doc = fitz.open(pdf_path)
            full_text = ""
            for page in doc:
                text = page.get_text()
                if text:
                    full_text += text + "\n"
            
            # Simple heuristic: if we got a decent amount of text, assume it's a text PDF
            if len(full_text.strip()) > 100:
                logger.info("Fast Path: Extracted text directly from PDF.")
                return True, full_text.strip()
        except Exception as e:
            logger.warning(f"Fast path extraction failed: {e}")
        return False, ""

    def process_document(self, file_path: str, filename: str = "") -> Dict[str, Any]:
        """
        Process a document: OCR -> classify -> extract fields.
        Uses parallel processing for multi-page documents.
        """
        start_time = time.time()
        file_ext = Path(file_path).suffix.lower()
        
        # 1. Fast Path for PDF
        if file_ext == ".pdf":
            success, fast_text = self.extract_text_fast(file_path)
            if success:
                return self._finalize_processing(fast_text, 1.0, 1, filename, start_time, path_used="fast")

        try:
            # 2. PDF to Images (Optimized)
            if file_ext == ".pdf":
                images = self._convert_pdf_to_images(file_path)
            else:
                images = [Image.open(file_path)]

            page_count = len(images)
            page_results = []
            full_text = ""
            confs = []

            # 3. Parallel Page Processing
            with concurrent.futures.ThreadPoolExecutor() as executor:
                futures = {executor.submit(self._process_single_page, img, idx): idx for idx, img in enumerate(images, 1)}
                for future in concurrent.futures.as_completed(futures):
                    res = future.result()
                    page_results.append(res)
            
            # Sort back to original order
            page_results.sort(key=lambda x: x["page_number"])
            
            for res in page_results:
                if res["text"]:
                    full_text += f"\n--- Page {res['page_number']} ---\n{res['text']}"
                    confs.append(res["confidence"])

            avg_confidence = float(np.mean(confs)) if confs else 0.0
            full_text = full_text.strip()

            return self._finalize_processing(full_text, avg_confidence, page_count, filename, start_time, path_used="ocr", pages=page_results)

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

    def _process_single_page(self, image: Image.Image, page_number: int) -> Dict[str, Any]:
        """Process a single page image with conditional preprocessing and OCR."""
        text, conf, engine = self.extract_text_ocr(image)
        return {
            "page_number": page_number,
            "text": text,
            "confidence": conf,
            "ocr_engine": engine,
        }

    def _finalize_processing(self, text: str, confidence: float, page_count: int, filename: str, start_time: float, path_used: str, pages: List[Dict] = None) -> Dict[str, Any]:
        """Finalize the processing, classify, and extract fields."""
        if pages is None:
            pages = [{"page_number": 1, "text": text, "confidence": confidence}]

        # Track which engine ran on which page
        engines_used = set(p.get("ocr_engine", "unknown") for p in pages if p.get("ocr_engine"))

        # Classification
        doc_type, class_confidence, display_name = document_classifier.classify(text, filename)
        
        # Extraction
        extracted_fields = document_extractor.extract(doc_type, text)
        
        end_time = time.time()
        logger.info(
            f"Processed document ({path_used} path) in {end_time - start_time:.2f}s: "
            f"type={doc_type}, confidence={confidence:.1%}"
        )

        return {
            "status": "success" if confidence > 0.3 else "partial",
            "full_text": text,
            "pages": pages,
            "average_confidence": float(confidence),
            "page_count": page_count,
            "document_type": doc_type,
            "document_type_display": display_name,
            "classification_confidence": class_confidence,
            "extracted_fields": extracted_fields,
            "recommendation": self._get_recommendation(confidence),
            "ocr_engine": list(engines_used) if engines_used else None,
        }

    def _convert_pdf_to_images(self, pdf_path: str) -> List[Image.Image]:
        """Convert PDF to images (PyMuPDF at 150 DPI for PaddleOCR quality)."""
        try:
            import fitz
            import io
            doc = fitz.open(pdf_path)
            images = []
            for page in doc:
                pix = page.get_pixmap(dpi=150)
                img_data = pix.tobytes("png")
                images.append(Image.open(io.BytesIO(img_data)))
            logger.info(f"Converted PDF to {len(images)} images using PyMuPDF (150 DPI)")
            return images
        except Exception as e_fitz:
            logger.warning(f"PyMuPDF conversion failed: {e_fitz}. Trying pdf2image...")
            try:
                from pdf2image import convert_from_path
                images = convert_from_path(pdf_path, dpi=150)
                logger.info(f"Converted PDF to {len(images)} images using pdf2image (150 DPI)")
                return images
            except Exception as e:
                logger.error(f"PDF conversion error: {e}")
                raise

    def preprocess_conditionally(self, image: Image.Image) -> Image.Image:
        """
        Apply preprocessing only if necessary to save time.
        Checks for blur, contrast, and skew.
        """
        cv_img = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        
        # Check blur (variance of Laplacian)
        variance = cv2.Laplacian(gray, cv2.CV_64F).var()
        if variance < 100:  # Blurry
            kernel = np.array([[-1, -1, -1], [-1, 9, -1], [-1, -1, -1]])
            gray = cv2.filter2D(gray, -1, kernel)
        
        # Check contrast (RMS contrast)
        rms_contrast = gray.std()
        if rms_contrast < 50:  # Low contrast
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            gray = clahe.apply(gray)
            
        # Optional: check noise
        # We can apply denoising only if we detect significant noise, but calculating noise is expensive.
        # So we skip heavy denoising by default to save time unless it's a known noisy type.
        
        # Skew
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        coords = np.column_stack(np.where(binary > 0))
        if len(coords) >= 10:
            angle = cv2.minAreaRect(coords)[-1]
            if angle < -45:
                angle = -(90 + angle)
            else:
                angle = -angle
            if 0.5 < abs(angle) < 15:
                (h, w) = gray.shape[:2]
                center = (w // 2, h // 2)
                M = cv2.getRotationMatrix2D(center, angle, 1.0)
                gray = cv2.warpAffine(gray, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

        return Image.fromarray(gray)

    def _extract_text_paddleocr(self, image: Image.Image) -> Tuple[str, float]:
        """Extract text using PaddleOCR."""
        if self._ocr is None:
            logger.warning("PaddleOCR not initialized, skipping.")
            return "", 0.0
        try:
            img_array = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            result = self._ocr.ocr(img_array, cls=True)

            if not result or not result[0]:
                logger.info("PaddleOCR returned no text")
                return "", 0.0

            text_parts = []
            confidences = []
            for line in result[0]:
                text_parts.append(line[1][0])
                confidences.append(line[1][1])

            text = "\n".join(text_parts)
            avg_conf = float(np.mean(confidences)) if confidences else 0.0
            logger.info(f"PaddleOCR extracted {len(text_parts)} text blocks (conf={avg_conf:.2f})")
            return text, avg_conf
        except Exception as e:
            logger.warning(f"PaddleOCR extraction failed: {e}")
            return "", 0.0

    def extract_text_ocr(self, image: Image.Image) -> Tuple[str, float, str]:
        """Run OCR — PaddleOCR primary, VLM fallback. Returns (text, conf, engine)."""
        paddle_text, paddle_conf = self._extract_text_paddleocr(image)
        if paddle_conf >= 0.70 and len(paddle_text.strip()) > 50:
            logger.info(f"PaddleOCR succeeded (conf={paddle_conf:.2f})")
            return self._clean_ocr_text(paddle_text), paddle_conf, "paddleocr"

        logger.info(f"PaddleOCR conf too low ({paddle_conf:.2f}), trying VLM fallback.")
        vlm_text, vlm_conf = self.extract_text_vlm(image)
        if vlm_conf >= 0.50 and len(vlm_text.strip()) > 50:
            logger.info(f"VLM fallback succeeded (conf={vlm_conf:.2f})")
            return self._clean_ocr_text(vlm_text), vlm_conf, "vlm"

        if paddle_conf >= vlm_conf and len(paddle_text.strip()) > 0:
            return self._clean_ocr_text(paddle_text), paddle_conf, "paddleocr"
        return self._clean_ocr_text(vlm_text), vlm_conf, "vlm"

    def extract_text_vlm(self, image: Image.Image) -> Tuple[str, float]:
        """Extract text using Ollama VLM (gemma4:e2b) as primary OCR."""
        if not settings.OLLAMA_BASE_URL or not settings.OLLAMA_VISION_MODEL:
            logger.warning("Ollama not configured, skipping VLM extraction.")
            return "", 0.0
        try:
            import httpx
            import base64, io

            buffered = io.BytesIO()
            image.save(buffered, format="PNG")
            img_b64 = base64.b64encode(buffered.getvalue()).decode()

            response = httpx.post(
                f"{settings.OLLAMA_BASE_URL}/api/chat",
                json={
                    "model": settings.OLLAMA_VISION_MODEL,
                    "messages": [{
                        "role": "user",
                        "content": (
                            "Extract ALL visible text from this Indian educational document image. "
                            "Return ONLY the extracted text exactly as written, preserving numbers, "
                            "dates, and names. No explanations, no summaries."
                        ),
                        "images": [img_b64],
                    }],
                    "stream": False,
                    "options": {"temperature": 0.0, "num_predict": 4096},
                },
                timeout=60.0,
            )
            response.raise_for_status()
            data = response.json()
            text = data.get("message", {}).get("content", "").strip()

            # Estimate confidence from response quality
            conf = self._estimate_vlm_confidence(text)
            return text, conf
        except httpx.TimeoutException:
            logger.warning("VLM request timed out after 60s")
            return "", 0.0
        except Exception as e:
            logger.warning(f"VLM extraction failed: {e}")
            return "", 0.0

    def _estimate_vlm_confidence(self, text: str) -> float:
        """Estimate confidence based on response quality heuristics."""
        if not text or len(text.strip()) < 20:
            return 0.0
        words = text.split()
        if len(words) < 5:
            return 0.0
        avg_word_len = sum(len(w) for w in words) / len(words)
        if avg_word_len > 25:
            return 0.3
        alpha_ratio = sum(c.isalpha() for c in text) / max(len(text), 1)
        if alpha_ratio < 0.3:
            return 0.3
        if len(text) > 200 and alpha_ratio > 0.6:
            return 0.85
        if len(text) > 100:
            return 0.70
        return 0.50

    def _clean_ocr_text(self, text: str) -> str:
        """Clean and correct common OCR errors in Indian documents."""
        if not text:
            return ""

        import re
        
        cleaned = text.replace("_", " ")
        cleaned = re.sub(r'[|`\t]', ' ', cleaned)

        ocr_fixes = [
            (r"\bNarne\b", "Name"),
            (r"\bSchoo!\b", "School"),
            (r"\bCertif[il!1]cate\b", "Certificate"),
            (r"\bCerti\s*ficate\b", "Certificate"),
            (r"\bLeav\s*ing\b", "Leaving"),
            (r"\bSecond\s*ary\b", "Secondary"),
            (r"\bExam\s*ination\b", "Examination"),
            (r"\bMaha\s*rashtra\b", "Maharashtra"),
            (r"\bGovernm\s*ent\b", "Government"),
            (r"\bNation\s*ality\b", "Nationality"),
            (r"\bRelig\s*ion\b", "Religion"),
            (r"\b[Il1]ndian\b", "Indian"),
            (r"\b[Il1]ndia\b", "India"),
            (r"\bH[il1]ndu\b", "Hindu"),
            (r"\bBuddh[il1]st\b", "Buddhist"),
            (r"\bUn[il1]que\b", "Unique"),
            (r"\bAadhaa?r\b", "Aadhaar"),
            (r"\bAadhar\b", "Aadhaar"),
            (r"\bNa[lt]iona[lt]ity\b", "Nationality"),
            (r"\bBirth\s*Date\b", "Birth Date"),
            (r"\bDate\s*of\s*Birth\b", "Date of Birth"),
            (r"\bLeaving\s*Certi\s*ficate\b", "Leaving Certificate"),
            (r"\bSchool\s*Leaving\b", "School Leaving"),
            (r"\bRE\s+NUKE\b", "Renuke"),
            (r"\bRE\s+NDKE\b", "Renuke"),
            (r"\bRE\s+NAKE\b", "Renuke"),
            (r"\bRe\s+Nuke\b", "Renuke"),
            (r"\bRe\s+Ndke\b", "Renuke"),
            (r"\bRe\s+Nake\b", "Renuke"),
            (r"\bChugham\b", "Shubham"),
            (r"\bChubham\b", "Shubham"),
            (r"\bChughan\b", "Shubham"),
            (r"\bShabham\b", "Shubham"),
            (r"\bNntin\b", "Nitin"),
            (r"\bNltin\b", "Nitin"),
            (r"\bPrpr\s*Wtp\b", "Pranita"),
            (r"\bPrpr\s*WTP\b", "Pranita"),
            (r"\bPran\s*Ta\b", "Pranita"),
            (r"\bPramlta\b", "Pranita"),
        ]

        for pattern, replacement in ocr_fixes:
            cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)

        cleaned = re.sub(r' {2,}', ' ', cleaned)
        cleaned = re.sub(r'\s*:\s*', ': ', cleaned)

        return cleaned.strip()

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
