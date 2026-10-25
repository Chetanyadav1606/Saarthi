"""
OCR Service - Document Text Extraction & Field Extraction

Handles document processing with:
- Fast Path: PDF text extraction (skips OCR if possible)
- PaddleOCR as the only OCR engine (no VLM/LLM)
- Regex-based field extraction per document type (aadhaar, ssc, hsc, lc)
- Multi-page document support via parallel processing
- Document classification (Indian engineering admission docs)
- Structured field extraction (deterministic, no AI)
"""

import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import logging
import threading
import time
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from PIL import Image
import cv2
import numpy as np
from app.config import get_settings
from app.services.ocr.ocr_types import OcrResult, OcrPage
from app.services.ocr import paddle_regex_extractor as pre
from app.services.ocr import pdf_text_layer

settings = get_settings()
logger = logging.getLogger(__name__)


def empty_ocr_result() -> OcrResult:
    return OcrResult(
        pages=[OcrPage(
            page_number=1, lines=[], text="", avg_confidence=0.0, num_lines=0, engine="paddleocr",
        )],
        text="",
        avg_confidence=0.0,
        num_pages=1,
        engine="paddleocr",
    )


def _count_filled(fields: Dict[str, Any]) -> int:
    count = 0
    for v in fields.values():
        if isinstance(v, dict):
            if any(_count_filled({k: x}) for k, x in v.items()):
                count += 1
        elif v not in (None, ""):
            count += 1
    return count


def _lc_fallback(text: str) -> Dict[str, Any]:
    """Fill LC fields from the layout-independent DocumentExtractor when the
    line-based extractor comes up empty (fast-path pseudo-lines have no
    geometry and LC text uses '1.' numbering instead of '1)'). Returns plain
    {key: value} fields (unwrapped from {value, confidence} dicts)."""
    from app.services.extraction.document_extractor import DocumentExtractor
    de = DocumentExtractor()
    best: Dict[str, Any] = {}
    for doc_type in ("ssc_leaving_certificate", "hsc_leaving_certificate"):
        try:
            res = de.extract(doc_type, text)
        except Exception:
            continue
        fields: Dict[str, Any] = {}
        for k, v in res.items():
            if isinstance(v, dict) and "value" in v:
                if v.get("value") not in (None, ""):
                    fields[k] = v["value"]
            elif v not in (None, ""):
                fields[k] = v
        if len(fields) > len(best):
            best = fields
    return best


class OCRService:

    def __init__(self):
        self.enable_ocr = getattr(settings, "ENABLE_OCR", True)
        self._ocr_engine = None
        self._ocr_initialized = False
        self._lock = threading.Lock()

    def _ensure_engine(self):
        """Lazy-initialize PaddleOCR engine on first real OCR use.

        Thread-safe; no-op if already initialized.
        Keeps PaddlePaddle and PaddleOCR neural network weights off module import
        and Tier-0/Tier-1 paths.
        """
        if self._ocr_initialized:
            return self._ocr_engine
        with self._lock:
            if self._ocr_initialized:
                return self._ocr_engine
            if not self.enable_ocr:
                logger.info("PaddleOCR is disabled via settings")
                self._ocr_initialized = True
                self._ocr_engine = None
                return None
            try:
                from paddleocr import PaddleOCR
                self._ocr_engine = PaddleOCR(
                    use_angle_cls=True,
                    lang='en',
                    use_gpu=False,
                    show_log=False,
                )
                logger.info("PaddleOCR initialized successfully (CPU)")
            except Exception as e:
                logger.warning(f"PaddleOCR initialization failed: {e}. OCR unavailable.")
                self._ocr_engine = None
            self._ocr_initialized = True
            return self._ocr_engine

    def _init_paddleocr(self):
        """Backward-compatible alias for _ensure_engine."""
        return self._ensure_engine()

    @property
    def _ocr(self):
        """Return the PaddleOCR engine, lazily initializing if needed."""
        return self._ensure_engine()

    @property
    def is_initialized(self) -> bool:
        """Check if the OCR engine has been initialized without triggering initialization."""
        return self._ocr_initialized and self._ocr_engine is not None

    # ── Public entry point ──────────────────────────────────────────────

    def process_document(self, file_path: str, filename: str = "", expected_type: str = "") -> Dict[str, Any]:
        """Process a document: OCR -> classify -> extract fields.

        Returns dict matching the original public interface for backward compat.
        """
        start_time = time.time()
        file_ext = Path(file_path).suffix.lower()

        # 1. Fast Path for PDF: born-digital text layer, no OCR required.
        #    Returns None when the PDF has no usable text layer (a scan), in
        #    which case we fall through to PaddleOCR below.
        if file_ext == ".pdf":
            digital = self.process_document_digital(file_path, filename, expected_type)
            if digital is not None:
                return digital

        try:
            # 2. Convert to image(s)
            if file_ext == ".pdf":
                images = self._convert_pdf_to_images(file_path)
            else:
                images = [Image.open(file_path)]

            page_count = len(images)

            # 3. Process first page only (documents are single-page)
            #    For multi-page, we process first page and return page count.
            image = images[0]

            # 4. Run PaddleOCR
            lines, elapsed, device = self._run_ocr(image)

            # 5. Sort lines in reading order
            sorted_l = pre.sort_lines_reading_order(lines)
            print("[DEBUG OCR] PaddleOCR extracted lines ({} total):".format(len(lines)))
            for i, line in enumerate(lines[:30]):
                print("  {}: [{},{}] {} (conf={:.2f})".format(i, line['x'], line['y'], line['text'], line.get('conf', 0)))

            # Validation step
            if expected_type:
                flat_text = " ".join(line_item["text"] for line_item in sorted_l)
                from app.services.extraction.document_classifier import validate_uploaded_document_type
                is_valid, detected_type, error_msg = validate_uploaded_document_type(flat_text, expected_type)
                if not is_valid:
                    raise ValueError(error_msg)

            # 6. Clean/dedup lines
            lines_clean = pre.clean_ocr_lines(sorted_l, "generic")

            # 7. Classify doc type from lines
            doc_type = pre.classify_from_lines(lines_clean)
            print("[DEBUG OCR] Classified: {} from {} cleaned lines".format(doc_type, len(lines_clean)))
            print("[DEBUG OCR] First 5 cleaned lines:")
            for line in lines_clean[:5]:
                print("  [{},{}] {} (conf={:.2f})".format(line['x'], line['y'], line['text'], line.get('conf', 0)))

            # 8. Run doc_type-specific denoise + extraction
            lines_typed = pre.clean_ocr_lines(lines_clean, doc_type)
            extractor = pre.EXTRACTORS.get(doc_type)
            extracted_fields = extractor(lines_typed) if extractor else {}
            if doc_type == "lc":
                fallback = _lc_fallback(" ".join(line_item["text"] for line_item in sorted_l))
                for k, v in fallback.items():
                    if not isinstance(v, str) or not v.strip():
                        continue
                    if k == "caste" and ("place of birth" in v.lower() or "sub-caste" in v.lower()):
                        continue
                    extracted_fields.setdefault(k, v)

            # 9. Build flat text for backward compat
            flat_text = " ".join(line_item["text"] for line_item in sorted_l)
            confs = [line_item.get("conf", 0.0) for line_item in sorted_l]
            avg_confidence = float(np.mean(confs)) if confs else 0.0

            # 10. Build pages for backward compat
            pages = [{
                "page_number": 1,
                "text": flat_text,
                "confidence": avg_confidence,
                "ocr_engine": "paddleocr",
            }]

            return self._finalize_processing(
                flat_text, avg_confidence, page_count, filename, start_time,
                path_used="ocr", pages=pages,
                doc_type=doc_type,
                extracted_fields=extracted_fields, device=device,
            )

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

    # ── OCR engine ──────────────────────────────────────────────────────

    def _run_ocr(self, image: Image.Image) -> Tuple[List[Dict], float, str]:
        """Run PaddleOCR on an image, return lines + elapsed + device.

        Returns lines in paddle_regex format: [{"x", "y", "w", "h", "text", "conf"}]
        """
        t0 = time.perf_counter()
        ocr = self._ensure_engine()
        if ocr is None:
            logger.warning("PaddleOCR not initialized, returning empty.")
            return [], 0.0, "cpu"

        img_array = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        result = ocr.ocr(img_array, cls=True)
        elapsed = time.perf_counter() - t0

        lines = []
        if result and result[0]:
            for line_data in result[0]:
                polygon, (text, conf) = line_data[0], line_data[1]
                text = text.strip()
                if not text or conf < 0.3:
                    continue
                xs = [p[0] for p in polygon]
                ys = [p[1] for p in polygon]
                lines.append({
                    "x": int(min(xs)), "y": int(min(ys)),
                    "w": int(max(xs) - min(xs)),
                    "h": int(max(ys) - min(ys)),
                    "text": text, "conf": conf,
                })
        lines.sort(key=lambda line: (line["y"], line["x"]))
        return lines, elapsed, "cpu"

    # ── Fast Path ───────────────────────────────────────────────────────

    def process_document_digital(self, file_path: str, filename: str = "",
                                 expected_type: str = "") -> Optional[Dict[str, Any]]:
        """Extract fields from a PDF's own text layer, skipping OCR.

        Returns None when the PDF has no usable text layer (i.e. it is a scan),
        so the caller can fall through to PaddleOCR.

        Lines carry their real bounding boxes. The previous implementation
        synthesised geometry (x=0, y=i*20), which broke the layout-aware rules
        in ``paddle_regex_extractor`` that group rows by y and tell max marks
        from obtained marks by x.
        """
        start_time = time.time()

        info = pdf_text_layer.document_info(file_path)
        if not info.get("has_text_layer"):
            logger.info(
                "[TEXT_LAYER] %s has no usable text layer (pages=%s, chars=%s)",
                Path(file_path).name,
                info.get("page_count", "?"),
                info.get("total_chars", 0),
            )
            return None

        lines = pdf_text_layer.extract_lines(file_path)
        if not lines:
            logger.warning("[TEXT_LAYER] %s passed detection but produced no lines",
                           Path(file_path).name)
            return None

        fast_text = pdf_text_layer.extract_text(file_path)

        if expected_type:
            from app.services.extraction.document_classifier import (
                validate_uploaded_document_type,
            )
            is_valid, detected_type, error_msg = validate_uploaded_document_type(
                fast_text, expected_type
            )
            if not is_valid:
                raise ValueError(error_msg)

        lines_clean = pre.clean_ocr_lines(pre.sort_lines_reading_order(lines), "generic")
        doc_type = pre.classify_from_lines(lines_clean)
        lines_typed = pre.clean_ocr_lines(lines_clean, doc_type)
        extractor = pre.EXTRACTORS.get(doc_type)
        extracted_fields = extractor(lines_typed) if extractor else {}

        if doc_type == "lc":
            fallback = _lc_fallback(fast_text)
            for k, v in fallback.items():
                if not isinstance(v, str) or not v.strip():
                    continue
                if k == "caste" and ("place of birth" in v.lower() or "sub-caste" in v.lower()):
                    continue
                extracted_fields.setdefault(k, v)

        if doc_type in ("ssc", "hsc", "ssc_marksheet", "hsc_marksheet"):
            if not extracted_fields.get("subjects") or len(extracted_fields.get("subjects", [])) == 0:
                try:
                    tables = pdf_text_layer.find_tables(file_path)
                    if tables:
                        table_subs = pdf_text_layer.table_to_subjects(tables)
                        if table_subs:
                            extracted_fields["subjects"] = table_subs
                            extracted_fields["total_subjects"] = len(table_subs)
                            passed = all(
                                s.get("marks_obtained", 0) >= (s.get("maximum_marks", 100) * 0.35)
                                for s in table_subs if "marks_obtained" in s
                            ) if table_subs else False
                            extracted_fields["passed_all_subjects"] = passed
                except Exception as table_err:
                    logger.warning("[TEXT_LAYER] find_tables mapping error: %s", table_err)

        logger.info(
            "[TEXT_LAYER] %s digital: type=%s fields=%d quality=%.2f pages=%d",
            Path(file_path).name, doc_type, _count_filled(extracted_fields),
            info.get("quality", 0.0), info.get("page_count", 1),
        )

        return self._finalize_processing(
            fast_text,
            info.get("quality", 0.95),
            info.get("page_count", 1),
            filename,
            start_time,
            path_used="text-layer",
            doc_type=doc_type,
            extracted_fields=extracted_fields,
            device="cpu",
        )

    def extract_text_fast(self, pdf_path: str) -> Tuple[bool, str]:
        """Backward-compatible wrapper: (has_text_layer, text)."""
        info = pdf_text_layer.document_info(pdf_path)
        if not info.get("has_text_layer"):
            return False, ""
        return True, pdf_text_layer.extract_text(pdf_path).strip()

    # ── Finalize ────────────────────────────────────────────────────────

    def _finalize_processing(self, text: str, confidence: float, page_count: int,
                             filename: str, start_time: float, path_used: str,
                             pages: List[Dict] = None, doc_type: str = "unknown",
                             display_name: str = "Unknown", extracted_fields: Dict = None,
                             device: str = "cpu") -> Dict[str, Any]:
        if pages is None:
            pages = [{"page_number": 1, "text": text, "confidence": confidence}]
        if extracted_fields is None:
            extracted_fields = {}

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
            "classification_confidence": confidence,
            "extracted_fields": extracted_fields,
            "recommendation": self._get_recommendation(confidence),
            "ocr_engine": ["paddleocr"],
        }

    # ── PDF to Images ───────────────────────────────────────────────────

    def _convert_pdf_to_images(self, pdf_path: str) -> List[Image.Image]:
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

    # ── Legacy interface kept for backward compat ───────────────────────

    def extract_text_ocr(self, image: Image.Image) -> Tuple[str, float, str]:
        """Run OCR — PaddleOCR only (no VLM fallback). Returns (text, conf, engine)."""
        lines, elapsed, device = self._run_ocr(image)
        sorted_l = pre.sort_lines_reading_order(lines)
        flat = " ".join(line_item["text"] for line_item in sorted_l)
        confs = [line_item.get("conf", 0.0) for line_item in sorted_l]
        avg_conf = float(np.mean(confs)) if confs else 0.0
        return flat, avg_conf, "paddleocr"

    def validate_document_format(self, file_path: str) -> Tuple[bool, str]:
        file_ext = Path(file_path).suffix.lower()
        if file_ext not in [f".{ext}" for ext in settings.ALLOWED_FILE_TYPES]:
            return False, f"File type {file_ext} not allowed. Allowed: {settings.ALLOWED_FILE_TYPES}"
        file_size_mb = Path(file_path).stat().st_size / (1024 * 1024)
        if file_size_mb > settings.MAX_UPLOAD_SIZE_MB:
            return False, f"File too large ({file_size_mb:.1f}MB). Max: {settings.MAX_UPLOAD_SIZE_MB}MB"
        return True, "Document format valid"

    def _get_recommendation(self, confidence: float) -> str:
        if confidence >= 0.85:
            return "APPROVED - High confidence"
        elif confidence >= 0.65:
            return "APPROVED_WITH_REVIEW - Medium confidence"
        elif confidence >= 0.40:
            return "REJECTED_UNCLEAR - Document unclear, resubmit"
        else:
            return "REJECTED_UNREADABLE - Cannot extract text"


ocr_service = OCRService()
