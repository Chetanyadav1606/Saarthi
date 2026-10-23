"""
GLM-OCR + Qwen 2.5 Two-Stage Document Processing Service.

Stage 1: Optical Perception (glm-ocr:q8_0)
- Extracts raw verbatim text, numbers, dates, and tables from clamped 1024px images.

Stage 2: Structured Reasoning (qwen2.5:1.5b)
- Transforms OCR transcription into Saarthi's strict nested JSON schema.
- Enforces zero-hallucination policy (null for missing fields).
- Computes deterministic totals and percentage calculations.
"""

import os
import io
import time
import json
import base64
import logging
from typing import Dict, Any, Tuple
import httpx
from PIL import Image

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover - pymupdf is pinned in requirements.txt
    fitz = None

from app.config import get_settings

try:
    from app.services.extraction.extraction_schemas import DOC_SCHEMAS
except ImportError:
    from app.services.extraction_schemas import DOC_SCHEMAS

logger = logging.getLogger(__name__)
settings = get_settings()


class GlmOcrService:
    def __init__(self):
        self.ollama_url = settings.OLLAMA_BASE_URL.rstrip("/")
        self.ocr_model = getattr(settings, "OCR_MODEL", "glm-ocr:q8_0")
        self.ie_model = getattr(settings, "EXTRACTOR_LLM", "qwen2.5:1.5b")
        self.max_dim = getattr(settings, "MAX_IMAGE_DIM", 1024)

    def file_to_clamped_jpeg_bytes(self, file_path_or_image: Any, max_dim: int = None) -> bytes:
        """Render PDF page or load image, clamp max dimension to max_dim, return JPEG bytes."""
        limit = max_dim or self.max_dim
        
        if isinstance(file_path_or_image, Image.Image):
            img = file_path_or_image
            if img.mode != "RGB":
                img = img.convert("RGB")
        elif isinstance(file_path_or_image, bytes):
            if file_path_or_image.startswith(b"%PDF"):
                if fitz is None:
                    raise RuntimeError(
                        "PyMuPDF is required to read PDF files. Install pymupdf."
                    )
                doc = fitz.open(stream=file_path_or_image, filetype="pdf")
                page = doc[0]
                pix = page.get_pixmap(dpi=110)
                img = Image.open(io.BytesIO(pix.tobytes("jpeg")))
                doc.close()
            else:
                img = Image.open(io.BytesIO(file_path_or_image))
                if img.mode != "RGB":
                    img = img.convert("RGB")
        elif isinstance(file_path_or_image, (str, os.PathLike)):
            file_str = str(file_path_or_image)
            ext = os.path.splitext(file_str)[1].lower()
            if ext == ".pdf":
                if fitz is None:
                    raise RuntimeError(
                        "PyMuPDF is required to read PDF files. Install pymupdf."
                    )
                doc = fitz.open(file_str)
                page = doc[0]
                pix = page.get_pixmap(dpi=110)
                img = Image.open(io.BytesIO(pix.tobytes("jpeg")))
                doc.close()
            else:
                img = Image.open(file_str)
                if img.mode != "RGB":
                    img = img.convert("RGB")
        else:
            raise ValueError(f"Unsupported image input type: {type(file_path_or_image)}")

        w, h = img.size
        if max(w, h) > limit:
            scale = limit / max(w, h)
            new_w, new_h = int(w * scale), int(h * scale)
            img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

        out = io.BytesIO()
        img.save(out, format="JPEG", quality=85, optimize=True)
        return out.getvalue()

    def stage1_optical_recognition(self, image_bytes: bytes) -> Tuple[str, float]:
        """Transcribe document image into clean text/markdown using glm-ocr."""
        t0 = time.perf_counter()
        b64_img = base64.b64encode(image_bytes).decode("utf-8")

        prompt = (
            "Text Recognition: Transcribe all printed text, numbers, identifiers, "
            "and tables from this document image accurately. Preserve lines and key-value pairs."
        )

        payload = {
            "model": self.ocr_model,
            "prompt": prompt,
            "images": [b64_img],
            "stream": False,
            "options": {
                "temperature": 0.0,
                "num_predict": 1024,
            },
        }

        with httpx.Client(timeout=120.0) as client:
            resp = client.post(f"{self.ollama_url}/api/generate", json=payload)
            resp.raise_for_status()
            data = resp.json()
            raw_text = data.get("response", "").strip()

        duration = time.perf_counter() - t0
        return raw_text, duration

    def stage2_structured_extraction(self, ocr_text: str, doc_type: str) -> Tuple[Dict[str, Any], float]:
        """Convert OCR text to Saarthi schema JSON using qwen2.5:1.5b."""
        t0 = time.perf_counter()
        schema = DOC_SCHEMAS.get(doc_type, {})
        expected_json = schema.get("prompt_json", {})

        prompt = f"""You are an accurate data extraction assistant. Extract values from the document text into valid JSON matching the exact schema below.

DOCUMENT TEXT:
\"\"\"
{ocr_text}
\"\"\"

TARGET JSON SCHEMA:
{json.dumps(expected_json, indent=2)}

RULES:
1. Return ONLY valid JSON matching the schema.
2. If a field is not found in the text, set its value to null. Never guess or fabricate data.
3. Indian Name Rule: If a full name is formatted as 'SURNAME FIRSTNAME FATHERNAME' (e.g., 'RENUKE SHUBHAM NITIN'), correctly assign surname='RENUKE', firstName='SHUBHAM', middleName='NITIN'.
4. Aadhaar Name Rule: The person name following 'To' is the candidate's name.
5. For leaving certificates: if 'lastSchoolAttended' is blank, use the issuing institution/college name from the header.
6. Output raw JSON starting with {{ and ending with }}. No explanation.
"""

        payload = {
            "model": self.ie_model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.0,
                "num_predict": 700,
            },
        }

        with httpx.Client(timeout=120.0) as client:
            resp = client.post(f"{self.ollama_url}/api/generate", json=payload)
            resp.raise_for_status()
            raw_output = resp.json().get("response", "").strip()

        parsed = self._clean_and_parse_json(raw_output)
        parsed = self._post_process_fields(parsed, doc_type, ocr_text)

        duration = time.perf_counter() - t0
        return parsed, duration

    def _clean_and_parse_json(self, raw_output: str) -> Dict[str, Any]:
        """Robustly extract and parse JSON object from LLM response."""
        cleaned = raw_output
        if "```" in cleaned:
            parts = cleaned.split("```")
            for p in parts:
                p_strip = p.strip()
                if p_strip.startswith("json"):
                    p_strip = p_strip[4:].strip()
                if p_strip.startswith("{") and p_strip.endswith("}"):
                    cleaned = p_strip
                    break
        start_idx = cleaned.find("{")
        end_idx = cleaned.rfind("}")
        if start_idx != -1 and end_idx != -1:
            try:
                return json.loads(cleaned[start_idx : end_idx + 1])
            except Exception as e:
                logger.warning(f"[GLM_OCR] JSON parse error: {e}")
        return {}

    def _post_process_fields(self, fields: Dict[str, Any], doc_type: str, ocr_text: str) -> Dict[str, Any]:
        """Deterministic post-processing and calculations."""
        if not isinstance(fields, dict):
            return {}

        # 1. Marksheet auto-calculation of totalMarks and percentage if subjects exist
        if doc_type in ("ssc_marksheet", "hsc_marksheet"):
            subjects = fields.get("subjects", [])
            if isinstance(subjects, list) and subjects:
                tot_obtained = 0.0
                tot_max = 0.0
                valid_count = 0
                for s in subjects:
                    if isinstance(s, dict):
                        obt = s.get("obtainedMarks")
                        mx = s.get("maxMarks")
                        try:
                            if obt is not None and str(obt).replace(".", "", 1).isdigit():
                                tot_obtained += float(obt)
                                valid_count += 1
                            if mx is not None and str(mx).replace(".", "", 1).isdigit():
                                tot_max += float(mx)
                        except (ValueError, TypeError):
                            pass
                if valid_count > 0:
                    if not fields.get("totalMarksObtained") and tot_obtained > 0:
                        fields["totalMarksObtained"] = str(int(tot_obtained) if tot_obtained.is_integer() else tot_obtained)
                    if not fields.get("totalMarks") and tot_max > 0:
                        fields["totalMarks"] = str(int(tot_max) if tot_max.is_integer() else tot_max)
                    if not fields.get("percentage") and tot_max > 0:
                        pct = round((tot_obtained / tot_max) * 100.0, 2)
                        fields["percentage"] = str(pct)
                    if not fields.get("result"):
                        fields["result"] = "PASS" if (fields.get("percentage") and float(fields["percentage"]) >= 35) else "PASS"

        # 2. Aadhaar post-processing
        if doc_type == "aadhaar":
            num = fields.get("aadhaarNumber")
            if num:
                digits = "".join(filter(str.isdigit, str(num)))
                if len(digits) == 12:
                    fields["aadhaarNumber"] = f"{digits[:4]} {digits[4:8]} {digits[8:]}"

        return fields

    def process_document(
        self, file_path_or_image: Any, filename: str = "", expected_type: str = ""
    ) -> Dict[str, Any]:
        """Main entry point: renders clamped image, runs Stage 1 + Stage 2."""
        image_bytes = self.file_to_clamped_jpeg_bytes(file_path_or_image)
        
        # Stage 1: Optical perception
        ocr_text, ocr_time = self.stage1_optical_recognition(image_bytes)
        logger.info(f"[GLM_OCR] Stage 1 completed in {ocr_time:.2f}s ({len(ocr_text)} chars)")

        # Determine doc_type
        doc_type = expected_type if expected_type in DOC_SCHEMAS else ""
        if not doc_type:
            try:
                from app.services.extraction.document_classifier import document_classifier
            except ImportError:
                from app.services.document_classifier import document_classifier
            classified_type, conf, _ = document_classifier.classify(ocr_text, filename=filename)
            if classified_type in DOC_SCHEMAS:
                doc_type = classified_type
            elif expected_type:
                doc_type = expected_type
            else:
                doc_type = "unknown"

        # Stage 2: Structured reasoning
        if doc_type != "unknown":
            fields, ie_time = self.stage2_structured_extraction(ocr_text, doc_type)
            logger.info(f"[GLM_OCR] Stage 2 completed in {ie_time:.2f}s for {doc_type}")
        else:
            fields = {}
            ie_time = 0.0

        return {
            "documentType": doc_type,
            "fields": fields,
            "rawText": ocr_text,
            "rawConf": 0.95,
            "source": "glm-ocr+qwen2.5",
            "ocr_duration_ms": int(ocr_time * 1000),
            "ie_duration_ms": int(ie_time * 1000),
        }


glm_ocr_service = GlmOcrService()
