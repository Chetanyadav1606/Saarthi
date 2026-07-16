"""
Extraction Pipeline — orchestrates document extraction with VLM primary + fallback.

Flow per document:
  1. VLM (primary) — classify + extract in one call, returns nested JSON
  2. Fallback (PaddleOCR + text-LLM) — only if VLM fails per defined conditions
  3. Normalization — date formats, aadhaar spacing, trim, case
  4. Validation — 3 stages (Identity -> Schema -> Business)
  5. Confidence — computed deterministically (0-100)
  6. Return structured per-document result with extraction metadata

Key invariant: successful VLM results are NEVER overwritten by fallback.
"""

import json
import logging
import time
import base64
import io
import re
import enum
import concurrent.futures
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from PIL import Image

from app.config import get_settings
from app.services.ocr_service import ocr_service
from app.services.document_classifier import document_classifier
from app.services.document_extractor import document_extractor
from app.services.document_merge_service import document_merge_service
from app.services.extraction_schemas import (
    format_vlm_prompt,
    format_llm_prompt,
    get_schema,
    check_required_fields,
    check_identity_keywords,
    compute_confidence,
    SCHEMA_VERSION,
    DOC_SCHEMAS,
)

logger = logging.getLogger(__name__)
settings = get_settings()

VALID_DOC_TYPES = list(DOC_SCHEMAS.keys())


class FallbackReason(str, enum.Enum):
    """Explicit reasons why VLM was skipped or fell back to PaddleOCR."""
    MODEL_UNAVAILABLE = "model_unavailable"
    REQUEST_TIMEOUT = "request_timeout"
    HTTP_ERROR = "http_error"
    INVALID_JSON = "invalid_json"
    DOCUMENT_MISMATCH = "document_mismatch"
    LOW_CONFIDENCE = "low_confidence"
    MISSING_REQUIRED_FIELDS = "missing_required_fields"
    EXTRACTION_ERROR = "extraction_error"
    UNKNOWN_ERROR = "unknown_error"


# ──────────────────────────────────────────────
# Normalization
# ──────────────────────────────────────────────

DATE_PATTERNS = [
    (re.compile(r"(\d{2})/(\d{2})/(\d{4})"), lambda m: f"{m.group(3)}-{m.group(2):0>2}-{m.group(1):0>2}"),
    (re.compile(r"(\d{2})-(\d{2})-(\d{4})"), lambda m: f"{m.group(3)}-{m.group(2):0>2}-{m.group(1):0>2}"),
    (re.compile(r"(\d{4})/(\d{2})/(\d{2})"), lambda m: f"{m.group(1)}-{m.group(2):0>2}-{m.group(3):0>2}"),
    (re.compile(r"(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{4})", re.I),
     lambda m: _month_to_iso(m)),
]

MONTH_MAP = {
    "jan": "01", "feb": "02", "mar": "03", "apr": "04",
    "may": "05", "jun": "06", "jul": "07", "aug": "08",
    "sep": "09", "oct": "10", "nov": "11", "dec": "12",
}


def _month_to_iso(m: re.Match) -> str:
    day = m.group(1).zfill(2)
    month = MONTH_MAP.get(m.group(2).lower()[:3], "01")
    year = m.group(3)
    return f"{year}-{month}-{day}"


def normalize_field(value: Any, field_name: str) -> Any:
    """Normalize a single field value based on field name hints."""
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None

    field_lower = field_name.lower()

    if any(kw in field_lower for kw in ["date", "dob", "birth"]):
        for pattern, repl in DATE_PATTERNS:
            match = pattern.fullmatch(s) if not pattern.search(s) else pattern.search(s)
            if match:
                try:
                    if callable(repl):
                        return repl(match)
                except Exception:
                    pass

    if "aadhaar" in field_lower or field_name == "aadhaarNumber":
        cleaned = re.sub(r"\s", "", s)
        if cleaned.isdigit() and len(cleaned) == 12:
            return cleaned

    if field_lower in ("pincode", "pin", "pin code"):
        cleaned = re.sub(r"\s", "", s)
        if cleaned.isdigit() and len(cleaned) == 6:
            return cleaned

    if field_lower == "gender":
        s_lower = s.lower()
        if s_lower in ("m", "male", "पुरुष"):
            return "Male"
        if s_lower in ("f", "female", "महिला"):
            return "Female"
        if s_lower in ("t", "transgender", "trans", "other"):
            return "Transgender"

    if field_lower in ("percentage", "percent"):
        try:
            cleaned = s.replace("%", "").strip()
            return float(cleaned)
        except (ValueError, TypeError):
            pass

    if "marks" in field_lower or field_name == "totalMarks":
        return s

    if field_lower == "result":
        s_upper = s.upper()
        if s_upper in ("PASS", "PASSED", "PASS", "पास"):
            return "PASS"
        if s_upper in ("FAIL", "FAILED", "अनुत्तीर्ण"):
            return "FAIL"
        if s_upper in ("COMPARTMENT", "SUPPLEMENTARY", "SUPPL"):
            return "COMPARTMENT"

    return s


def normalize_fields(fields: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    """Recursively normalize all leaf values in nested fields dict."""
    result = {}
    for key, value in fields.items():
        full_name = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            result[key] = normalize_fields(value, full_name)
        elif isinstance(value, list):
            result[key] = [
                normalize_fields(item, f"{full_name}[]") if isinstance(item, dict) else normalize_field(item, full_name)
                for item in value
            ]
        else:
            normalized = normalize_field(value, full_name)
            result[key] = normalized
    return result


# ──────────────────────────────────────────────
# 3-Stage Validation
# ──────────────────────────────────────────────

def validate_identity(
    doc_type: str, raw_text: str, vlm_success: bool
) -> Dict[str, Any]:
    if vlm_success:
        return {"documentMatch": True, "reason": None, "keyword_result": {"pass": True}}

    if not raw_text:
        return {"documentMatch": False, "reason": "No OCR text available for identity check", "keyword_result": {"pass": False}}

    kw_result = check_identity_keywords(raw_text, doc_type)
    if not kw_result["pass"]:
        return {
            "documentMatch": False,
            "reason": f"Only {kw_result['matched']}/{kw_result['total']} positive keywords matched for {doc_type}",
            "keyword_result": kw_result,
        }

    return {"documentMatch": True, "reason": None, "keyword_result": kw_result}


def validate_schema(fields: Dict[str, Any], doc_type: str) -> Dict[str, Any]:
    req_result = check_required_fields(fields, doc_type)
    return {
        "valid": req_result["all_present"],
        "missing_fields": req_result["missing"],
        "required_result": req_result,
    }


def validate_business(fields: Dict[str, Any], doc_type: str) -> List[Dict[str, str]]:
    violations = []
    doc_type_lower = doc_type.lower()

    if doc_type_lower == "aadhaar":
        aadhaar = _get_nested(fields, "aadhaarNumber")
        if aadhaar and isinstance(aadhaar, str):
            cleaned = re.sub(r"\s", "", aadhaar)
            if not (cleaned.isdigit() and len(cleaned) == 12):
                violations.append({"field": "aadhaarNumber", "rule": "aadhaar_format", "detail": "Must be exactly 12 digits"})

    admission = _get_nested(fields, "dateOfAdmission")
    leaving = _get_nested(fields, "dateOfLeaving")
    if admission and leaving:
        try:
            if leaving < admission:
                violations.append({"field": "dateOfLeaving", "rule": "date_order", "detail": f"Leaving date ({leaving}) is before admission date ({admission})"})
        except TypeError:
            pass

    for pct_field in ["percentage", "pcm_percentage"]:
        val = _get_nested(fields, pct_field)
        if val is not None:
            try:
                pct = float(val) if not isinstance(val, (int, float)) else val
                if pct < 0:
                    violations.append({"field": pct_field, "rule": "percentage_range", "detail": f"Negative percentage: {pct}"})
                elif pct > 100:
                    violations.append({"field": pct_field, "rule": "percentage_range", "detail": f"Percentage exceeds 100: {pct}"})
            except (ValueError, TypeError):
                pass

    result = _get_nested(fields, "result")
    if result and isinstance(result, str):
        r_upper = result.upper()
        if r_upper not in ("PASS", "FAIL", "COMPARTMENT", "PASSED", "FAILED"):
            violations.append({"field": "result", "rule": "result_value", "detail": f"Unexpected result value: {result}"})

    return violations


def _get_nested(obj: Dict[str, Any], dot_path: str) -> Any:
    parts = dot_path.split(".")
    current = obj
    for part in parts:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


# ──────────────────────────────────────────────
# Pipeline
# ──────────────────────────────────────────────

class ExtractionPipeline:
    """Document extraction pipeline with VLM primary, PaddleOCR fallback, and full tracing."""

    def __init__(self):
        self._vlm_available = None
        self._vlm_last_check = 0.0
        self._vlm_check_interval = 60.0

    # ─── VLM Health Check ─────────────────────────────────────────────

    def _check_vlm_available(self) -> bool:
        now = time.time()
        if self._vlm_available is True and (now - self._vlm_last_check) < self._vlm_check_interval:
            logger.info("[VLM] health: cached OK (%.0fs old)", now - self._vlm_last_check)
            return True
        if self._vlm_available is False and (now - self._vlm_last_check) < self._vlm_check_interval:
            logger.info("[VLM] health: cached UNAVAILABLE (%.0fs old)", now - self._vlm_last_check)
            return False
        if not settings.OLLAMA_BASE_URL or not settings.OLLAMA_VISION_MODEL:
            self._vlm_available = False
            self._vlm_last_check = now
            logger.info("[VLM] health: SKIP (no model configured)")
            return False
        try:
            import httpx
            tiny = Image.new("RGB", (100, 100), color="white")
            buf = io.BytesIO()
            tiny.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode()
            logger.info("[VLM] health: probing %s with timeout=30s", settings.OLLAMA_VISION_MODEL)
            hc_start = time.time()
            r = httpx.post(
                f"{settings.OLLAMA_BASE_URL}/api/chat",
                json={
                    "model": settings.OLLAMA_VISION_MODEL,
                    "messages": [{"role": "user", "content": "Reply with the word OK only", "images": [b64]}],
                    "stream": False, "options": {"temperature": 0.0, "num_predict": 100},
                },
                timeout=30.0,
            )
            hc_elapsed = time.time() - hc_start
            r.raise_for_status()
            self._vlm_available = True
            logger.info("[VLM] health: OK (%.1fs)", hc_elapsed)
        except httpx.TimeoutException:
            self._vlm_available = False
            logger.warning("[VLM] health: TIMEOUT (30s)")
        except Exception as e:
            self._vlm_available = False
            logger.warning("[VLM] health: FAIL (%s)", e)
        self._vlm_last_check = now
        logger.info("[VLM] health: final=%s", self._vlm_available)
        return self._vlm_available

    # ─── Main Entry Point ─────────────────────────────────────────────

    def process_document(self, file_path: str, filename: str = "", expected_type: str = "") -> Dict[str, Any]:
        start = time.time()
        doc_tag = f"doc={Path(file_path).name}" if not filename else f"doc={filename}"
        logger.info("[PIPELINE] === START %s expected_type=%s ===", doc_tag, expected_type or "none")

        # ── Load image ────────────────────────────────────────────
        try:
            file_ext = Path(file_path).suffix.lower()
            if file_ext == ".pdf":
                images = self._convert_pdf_to_images(file_path)
                if not images:
                    raise ValueError("No images extracted from PDF")
                image = images[0]
                page_count = len(images)
                logger.info("[PIPELINE] loaded PDF: %d pages", page_count)
            else:
                image = Image.open(file_path)
                page_count = 1
                logger.info("[PIPELINE] loaded image: %s", file_path)
        except Exception as e:
            logger.error("[PIPELINE] load FAIL: %s", e)
            return self._make_result(
                "unknown", {},
                error=f"Failed to load document: {e}",
                metadata={"source": "none", "pageCount": 0, "extractor": "none", "fallbackUsed": True, "fallbackReason": FallbackReason.EXTRACTION_ERROR.value, "durationMs": int((time.time()-start)*1000)},
            )

        # ── Step 1: PaddleOCR primary chain ───────────────────────
        raw_text = ""
        raw_conf = 0.0
        fields = {}
        doc_type = "unknown"
        extractor = "none"
        used_fallback = False
        fallback_reason = None

        try:
            ocr_start = time.time()
            ocr_result = self._run_paddleocr_chain(image, file_path, filename)
            ocr_duration = int((time.time() - ocr_start) * 1000)
            doc_type = ocr_result.get("documentType", "unknown")
            fields = ocr_result.get("fields", {})
            raw_text = ocr_result.get("rawText", "")
            raw_conf = ocr_result.get("rawConf", 0.0)
            extractor = ocr_result.get("source", "paddleocr+llm")
            logger.info(
                "[PIPELINE] PaddleOCR chain: type=%s extractor=%s fields=%d duration=%dms",
                doc_type, extractor, len(fields), ocr_duration,
            )
        except Exception as e:
            logger.error("[PIPELINE] PaddleOCR chain exception: %s", e)

        # ── Check if primary succeeded ────────────────────────────
        primary_success = doc_type not in ("unknown", "") and bool(fields)

        if not primary_success:
            used_fallback = True
            logger.info(
                "[PIPELINE] PaddleOCR chain insufficient (type=%s fields=%d), trying VLM fallback",
                doc_type, len(fields),
            )
            try:
                vlm_start = time.time()
                vlm_result = self._run_vlm_fallback(image)
                vlm_duration = int((time.time() - vlm_start) * 1000)
                if vlm_result:
                    vlm_type = vlm_result.get("documentType", "unknown")
                    vlm_fields = vlm_result.get("fields", {})
                    if vlm_type not in ("unknown", "") and vlm_fields:
                        doc_type = vlm_type
                        fields = vlm_fields
                        extractor = "vlm"
                        fallback_reason = FallbackReason.MODEL_UNAVAILABLE.value
                        logger.info(
                            "[VLM] fallback OK: type=%s fields=%d duration=%dms",
                            doc_type, len(fields), vlm_duration,
                        )
                    else:
                        logger.warning("[VLM] fallback returned empty result type=%s fields=%d", vlm_type, len(vlm_fields))
                        fallback_reason = FallbackReason.EXTRACTION_ERROR.value
                else:
                    logger.warning("[VLM] fallback returned None duration=%dms", vlm_duration)
                    fallback_reason = FallbackReason.EXTRACTION_ERROR.value
            except Exception as e:
                logger.error("[VLM] fallback exception: %s", e)
                fallback_reason = FallbackReason.EXTRACTION_ERROR.value

        # ── Step 3: Normalization ─────────────────────────────────
        normalized_fields = normalize_fields(fields)
        logger.info("[PIPELINE] normalization done: %d leaf fields", len(normalized_fields))

        # ── Step 4: 3-Stage Validation ────────────────────────────
        vlm_used = (extractor == "vlm")
        identity = validate_identity(doc_type, raw_text, vlm_used)
        schema_val = validate_schema(normalized_fields, doc_type)
        business_val = validate_business(normalized_fields, doc_type)
        logger.info(
            "[VALIDATE] identity=%s schema=%s business_violations=%d",
            identity.get("documentMatch"),
            "valid" if schema_val["valid"] else "invalid",
            len(business_val),
        )
        if schema_val.get("missing_fields"):
            logger.info("[VALIDATE] missing fields: %s", schema_val["missing_fields"])

        kw_result = identity.get("keyword_result", {"pass": True, "matched": 0, "total": 0, "ratio": 1.0})
        req_result = schema_val.get("required_result", {"missing": [], "all_present": True})
        confidence = compute_confidence(
            keyword_result=kw_result,
            required_result=req_result,
            validation_violations=len(business_val),
            source=extractor,
            raw_conf=raw_conf,
        )

        doc_match_reason = identity.get("reason")
        if identity.get("documentMatch") and not schema_val.get("valid"):
            missing = ", ".join(schema_val.get("missing_fields", []))
            doc_match_reason = f"Document type matches but missing required fields: {missing}"
        elif identity.get("documentMatch") and business_val:
            doc_match_reason = f"Document verified but {len(business_val)} validation issues"

        total_ms = int((time.time() - start) * 1000)
        logger.info(
            "[PIPELINE] === DONE in %dms: type=%s extractor=%s fallback=%s reason=%s conf=%d match=%s fields=%d ===",
            total_ms, doc_type, extractor, used_fallback,
            fallback_reason, confidence, identity.get("documentMatch"),
            len(normalized_fields),
        )

        return self._make_result(
            doc_type,
            normalized_fields,
            schema_version=SCHEMA_VERSION,
            document_match=identity.get("documentMatch", False),
            document_match_reason=doc_match_reason,
            confidence=confidence,
            metadata={
                "source": extractor,
                "pageCount": page_count,
                "rawText": raw_text[:10000] if raw_text else "",
                "extractor": extractor,
                "fallbackUsed": used_fallback,
                "fallbackReason": fallback_reason,
                "durationMs": total_ms,
            },
            validation={
                "identity": identity,
                "schema": {"valid": schema_val["valid"], "missing_fields": schema_val["missing_fields"]},
                "business": business_val,
            },
            error=None,
        )

    # ─── VLM Call ─────────────────────────────────────────────────

    def _call_vlm(self, image: Image.Image) -> Optional[Dict[str, Any]]:
        if not settings.OLLAMA_BASE_URL or not settings.OLLAMA_VISION_MODEL:
            return {"success": False, "result": None, "reason": FallbackReason.MODEL_UNAVAILABLE.value, "http_status": None, "raw_response": None}

        try:
            import httpx
            buffered = io.BytesIO()
            image.save(buffered, format="PNG")
            img_b64 = base64.b64encode(buffered.getvalue()).decode()

            prompt = format_vlm_prompt()
            logger.info(
                "[VLM] sending request to %s (prompt=%d chars, image=%d bytes, timeout=90s)",
                settings.OLLAMA_VISION_MODEL, len(prompt), len(img_b64),
            )

            vlm_start = time.time()
            response = httpx.post(
                f"{settings.OLLAMA_BASE_URL}/api/chat",
                json={
                    "model": settings.OLLAMA_VISION_MODEL,
                    "messages": [{"role": "user", "content": prompt, "images": [img_b64]}],
                    "stream": False,
                    "options": {"temperature": 0.0, "num_predict": 8192},
                },
                timeout=90.0,
            )
            vlm_elapsed = time.time() - vlm_start
            http_status = response.status_code
            logger.info("[VLM] HTTP %d (%.1fs)", http_status, vlm_elapsed)

            if http_status != 200:
                logger.warning("[VLM] HTTP %d: %s", http_status, response.text[:200])
                return {"success": False, "result": None, "reason": FallbackReason.HTTP_ERROR.value, "http_status": http_status, "raw_response": response.text[:500]}

            data = response.json()
            content = data.get("message", {}).get("content", "").strip()
            logger.info("[VLM] raw response: %d chars, done_reason=%s", len(content), data.get("done_reason"))

            if not content:
                thinking = data.get("message", {}).get("thinking", "")
                logger.warning(
                    "[VLM] empty content — thinking consumed all tokens (thinking_len=%d chars)",
                    len(thinking),
                )
                return {"success": False, "result": None, "reason": FallbackReason.INVALID_JSON.value, "http_status": http_status, "raw_response": thinking[:500]}

            parsed = self._parse_json(content)
            if not parsed:
                logger.warning("[VLM] JSON parse FAIL — preview: %s", content[:300])
                return {"success": False, "result": None, "reason": FallbackReason.INVALID_JSON.value, "http_status": http_status, "raw_response": content[:500]}

            # Ensure fields key exists
            if "fields" not in parsed or not isinstance(parsed.get("fields"), dict):
                parsed["fields"] = {k: v for k, v in parsed.items() if k not in ("schemaVersion", "documentType", "fields")}
                logger.info("[VLM] wrapped top-level keys into fields: %s", list(parsed["fields"].keys()))

            if "documentType" not in parsed:
                logger.warning("[VLM] validation FAIL — missing documentType, keys=%s", list(parsed.keys()))
                return {"success": False, "result": None, "reason": FallbackReason.INVALID_JSON.value, "http_status": http_status, "raw_response": content[:500]}

            logger.info(
                "[VLM] success: type=%s fields_keys=%s",
                parsed.get("documentType"), list(parsed.get("fields", {}).keys()),
            )
            return {"success": True, "result": parsed, "reason": None, "http_status": http_status, "raw_response": None}

        except httpx.TimeoutException:
            logger.warning("[VLM] request TIMEOUT (90s)")
            self._vlm_last_check = 0.0
            return {"success": False, "result": None, "reason": FallbackReason.REQUEST_TIMEOUT.value, "http_status": None, "raw_response": None}
        except httpx.HTTPStatusError as e:
            logger.warning("[VLM] HTTP error: %s", e)
            return {"success": False, "result": None, "reason": FallbackReason.HTTP_ERROR.value, "http_status": e.response.status_code if e.response else None, "raw_response": str(e)[:500]}
        except Exception as e:
            logger.warning("[VLM] unexpected error: %s", e)
            self._vlm_last_check = 0.0
            return {"success": False, "result": None, "reason": FallbackReason.UNKNOWN_ERROR.value, "http_status": None, "raw_response": str(e)[:500]}

    # ─── VLM Fallback ────────────────────────────────────────────────

    def _run_vlm_fallback(self, image: Image.Image) -> Optional[Dict[str, Any]]:
        """VLM fallback: classify + extract in one call. Only invoked when PaddleOCR chain fails."""
        if not self._check_vlm_available():
            logger.info("[VLM] fallback: model unavailable")
            return None
        vlm_out = self._call_vlm(image)
        if vlm_out and vlm_out.get("success"):
            result = vlm_out.get("result")
            if result and result.get("documentType") not in ("unknown", "", None):
                return result
        logger.info("[VLM] fallback: call failed or returned unknown type (%s)", vlm_out.get("reason") if vlm_out else "N/A")
        return None

    # ─── Primary: PaddleOCR + text-LLM (+ regex as last resort) ──

    def _run_paddleocr_chain(self, image: Image.Image, file_path: str, filename: str) -> Dict[str, Any]:
        result_holder = {"rawText": "", "rawConf": 0.0}

        fb_start = time.time()
        try:
            raw_text, raw_conf = ocr_service._extract_text_paddleocr(image)
            if not raw_text.strip():
                raw_text, raw_conf = self._extract_text_paddleocr_fallback(image)
            result_holder["rawText"] = ocr_service._clean_ocr_text(raw_text)
            result_holder["rawConf"] = raw_conf
        except Exception as e:
            logger.warning("[PADDLEOCR] OCR failed: %s", e)
            result_holder["rawText"] = ""
            result_holder["rawConf"] = 0.0

        ocr_duration = int((time.time() - fb_start) * 1000)
        raw_text_clean = result_holder["rawText"]
        logger.info(
            "[PADDLEOCR] OCR: %d chars, conf=%.2f, duration=%dms",
            len(raw_text_clean), result_holder["rawConf"], ocr_duration,
        )

        llm_result = None
        regex_output = None

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            futures = {}
            if raw_text_clean.strip():
                futures["llm"] = executor.submit(self._call_text_llm, raw_text_clean)
            futures["regex"] = executor.submit(self._run_regex_fallback, raw_text_clean, filename)

            if "llm" in futures:
                try:
                    llm_start = time.time()
                    llm_result = futures["llm"].result(timeout=60.0)
                    llm_duration = int((time.time() - llm_start) * 1000)
                    if llm_result:
                        logger.info("[PADDLEOCR] text-LLM OK in %dms: type=%s", llm_duration, llm_result.get("documentType"))
                    else:
                        logger.warning("[PADDLEOCR] text-LLM returned None in %dms", llm_duration)
                except Exception as e:
                    logger.warning("[PADDLEOCR] text-LLM exception: %s", e)

            try:
                regex_start = time.time()
                regex_output = futures["regex"].result(timeout=10.0)
                regex_duration = int((time.time() - regex_start) * 1000)
                if regex_output:
                    logger.info("[PADDLEOCR] regex OK in %dms: type=%s", regex_duration, regex_output.get("document_type"))
            except Exception as e:
                logger.warning("[PADDLEOCR] regex exception: %s", e)

        if llm_result:
            logger.info("[PADDLEOCR] final: paddleocr+llm, type=%s", llm_result.get("documentType"))
            return {
                **llm_result,
                "rawText": raw_text_clean,
                "rawConf": result_holder["rawConf"],
                "source": "paddleocr+llm",
            }

        if regex_output:
            nested = self._flat_to_nested(regex_output.get("fields", {}), regex_output.get("document_type", "unknown"))
            logger.info("[PADDLEOCR] final: regex, type=%s", regex_output.get("document_type"))
            return {
                "documentType": regex_output.get("document_type", "unknown"),
                "fields": nested,
                "rawText": raw_text_clean,
                "rawConf": result_holder["rawConf"],
                "source": "regex",
            }

        logger.warning("[PADDLEOCR] final: ALL PATHS FAILED")
        return {
            "documentType": "unknown",
            "fields": {},
            "rawText": raw_text_clean,
            "rawConf": result_holder["rawConf"],
            "source": "none",
            "error": "All extraction paths failed",
        }

    # ─── Text-LLM (fallback sub-step) ──────────────────────────────

    def _call_text_llm(self, text: str) -> Optional[Dict[str, Any]]:
        if not settings.OLLAMA_BASE_URL or not settings.OLLAMA_MODEL:
            return None

        try:
            import httpx
            prompt = format_llm_prompt(text[:8000])
            logger.info("[TEXT-LLM] sending request (prompt=%d chars, timeout=45s)", len(prompt))
            response = httpx.post(
                f"{settings.OLLAMA_BASE_URL}/api/chat",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "messages": [{"role": "user", "content": prompt}],
                    "stream": False,
                    "options": {"temperature": 0.0, "num_predict": 4096},
                },
                timeout=45.0,
            )
            response.raise_for_status()
            data = response.json()
            content = data.get("message", {}).get("content", "").strip()

            if not content:
                return None

            parsed = self._parse_json(content)
            if parsed and "documentType" in parsed:
                if "fields" not in parsed or not isinstance(parsed.get("fields"), dict):
                    parsed["fields"] = {k: v for k, v in parsed.items() if k not in ("schemaVersion", "documentType", "fields")}
                return parsed

            logger.warning("[TEXT-LLM] invalid JSON response: %s", content[:200])
        except Exception as e:
            logger.warning("[TEXT-LLM] failed: %s", e)

        return None

    # ─── Regex Fallback (last resort) ──────────────────────────────

    def _run_regex_fallback(self, ocr_text: str, filename: str) -> Optional[Dict[str, Any]]:
        try:
            doc_type, class_conf, display_name = document_classifier.classify(ocr_text, filename)
            extracted = document_extractor.extract(doc_type, ocr_text) if doc_type != "unknown" else {}
            logger.info("[REGEX] classified=%s conf=%.2f extracted_keys=%s", doc_type, class_conf, list(extracted.keys()))
            return {
                "document_type": doc_type,
                "classification_confidence": class_conf,
                "document_type_display": display_name,
                "fields": extracted,
            }
        except Exception as e:
            logger.warning("[REGEX] failed: %s", e)
            return None

    # ─── Flat-to-Nested Conversion ─────────────────────────────────

    _REGEX_FIELD_MAP = {
        "name": "studentName.firstName",
        "candidate_name": "candidateName",
        "father_name": "fatherName",
        "mother_name": "motherName",
        "dob": "dateOfBirth",
        "seat_no": "seatNumber",
        "seat_number": "seatNumber",
        "total_marks": "totalMarks",
        "exam_year": "examYear",
        "last_school": "lastSchoolAttended",
        "school_name": "lastSchoolAttended",
        "college_name": "lastSchoolAttended",
        "admission_date": "dateOfAdmission",
        "leaving_date": "dateOfLeaving",
        "annual_income": "annualIncome",
        "pan_number": "panNumber",
        "application_no": "applicationNo",
        "air_rank": "airRank",
        "allotted_college": "allottedCollege",
        "allotted_branch": "allottedBranch",
        "fitness_status": "fitnessStatus",
        "gap_period": "gapPeriod",
        "issue_date": "issueDate",
        "issuing_authority": "issuingAuthority",
        "document_category": None,
    }

    def _flat_to_nested(self, flat_fields: Dict[str, Any], doc_type: str) -> Dict[str, Any]:
        from app.services.extraction_schemas import get_schema
        schema = get_schema(doc_type)
        if not schema:
            return flat_fields

        mapped = {}
        for flat_key, val in flat_fields.items():
            if flat_key in self._REGEX_FIELD_MAP:
                schema_path = self._REGEX_FIELD_MAP[flat_key]
                if schema_path is None:
                    continue
                mapped[schema_path] = val
            else:
                mapped[flat_key] = val

        prompt_json = schema.get("prompt_json", {})
        return self._build_nested(prompt_json, mapped)

    def _build_nested(self, template: Any, mapped: Dict[str, Any], prefix: str = "") -> Any:
        if isinstance(template, dict):
            result = {}
            for key, value in template.items():
                child_prefix = f"{prefix}.{key}" if prefix else key
                if isinstance(value, dict):
                    result[key] = self._build_nested(value, mapped, child_prefix)
                elif isinstance(value, list) and value:
                    result[key] = [self._build_nested(value[0], mapped, child_prefix)] if isinstance(value[0], dict) else []
                else:
                    val = mapped.get(child_prefix) or mapped.get(key)
                    result[key] = val
            return result
        return template

    # ─── JSON Parsing ──────────────────────────────────────────────

    def _parse_json(self, content: str) -> Optional[Dict[str, Any]]:
        content = content.strip()
        content = re.sub(r'^```(?:json)?\s*', '', content)
        content = re.sub(r'\s*```$', '', content)
        content = content.strip()
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            m = re.search(r'\{.*\}', content, re.DOTALL)
            if m:
                try:
                    return json.loads(m.group(0))
                except json.JSONDecodeError:
                    pass
            return None

    def _validate_output(self, parsed: Dict[str, Any]) -> bool:
        if not isinstance(parsed, dict):
            return False
        if "documentType" not in parsed:
            return False
        if "fields" not in parsed or not isinstance(parsed["fields"], dict):
            parsed["fields"] = {k: v for k, v in parsed.items() if k not in ("schemaVersion", "documentType")}
        return True

    # ─── Result Builder ────────────────────────────────────────────

    def _make_result(
        self,
        doc_type: str,
        fields: Dict[str, Any],
        schema_version: str = SCHEMA_VERSION,
        document_match: bool = False,
        document_match_reason: Optional[str] = None,
        confidence: int = 0,
        metadata: Optional[Dict] = None,
        validation: Optional[Dict] = None,
        error: Optional[str] = None,
    ) -> Dict[str, Any]:
        return {
            "schemaVersion": schema_version,
            "documentType": doc_type,
            "documentMatch": document_match,
            "documentMatchReason": document_match_reason,
            "confidence": confidence,
            "metadata": metadata or {
                "source": "none", "pageCount": 0, "rawText": "",
                "extractor": "none", "fallbackUsed": True,
                "fallbackReason": FallbackReason.UNKNOWN_ERROR.value, "durationMs": 0,
            },
            "fields": fields,
            "validation": validation or {},
            "error": error,
        }

    def _make_error_result(self, error: str) -> Dict[str, Any]:
        return self._make_result("unknown", {}, error=error)

    # ─── Utilities ─────────────────────────────────────────────────

    def _convert_pdf_to_images(self, pdf_path: str) -> List[Image.Image]:
        try:
            import fitz
            doc = fitz.open(pdf_path)
            images = []
            for page in doc:
                pix = page.get_pixmap(dpi=150)
                img_data = pix.tobytes("png")
                images.append(Image.open(io.BytesIO(img_data)))
            return images
        except Exception as e:
            logger.error("[PIPELINE] PDF conversion failed: %s", e)
            raise

    def _extract_text_paddleocr_fallback(self, image: Image.Image) -> Tuple[str, float]:
        try:
            processed = ocr_service.preprocess_conditionally(image)
            return ocr_service._extract_text_paddleocr(processed)
        except Exception as e:
            logger.warning("[PADDLEOCR] preprocessing failed: %s", e)
            return "", 0.0

    def merge_documents(self, documents: List[Dict[str, Any]]) -> Dict[str, Any]:
        return document_merge_service.merge(documents)

    def process_all_and_merge(
        self, documents_data: List[Tuple[str, str]]
    ) -> Dict[str, Any]:
        per_doc_results = []
        for file_path, filename in documents_data:
            result = self.process_document(file_path, filename)
            per_doc_results.append(result)
        merged = self.merge_documents(per_doc_results)
        return {
            "profile": merged.get("profile", {}),
            "conflicts": merged.get("conflicts", []),
            "per_doc_results": per_doc_results,
        }


extraction_pipeline = ExtractionPipeline()
