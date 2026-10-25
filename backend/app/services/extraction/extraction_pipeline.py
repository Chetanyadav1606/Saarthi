"""
Extraction Pipeline — orchestrates document extraction with regex-only logic.

Flow per document:
  1. OCRService.process_document — PaddleOCR + regex extraction (deterministic)
  2. Normalization — date formats, aadhaar spacing, trim, case
  3. Validation — 3 stages (Identity -> Schema -> Business)
  4. Confidence — computed deterministically (0-100)
  5. Return structured per-document result with extraction metadata

No VLM/LLM calls. All extraction is deterministic regex-based.
"""

import logging
import time
import re
import enum
from pathlib import Path
from typing import Dict, Any, Optional, List, Set, Tuple

from app.config import get_settings
from app.services.ocr.ocr_service import ocr_service
from app.services.extraction.document_merge_service import document_merge_service
from app.services.extraction.extraction_schemas import (
    check_required_fields,
    check_identity_keywords,
    compute_confidence,
    SCHEMA_VERSION,
    DOC_SCHEMAS,
)

logger = logging.getLogger(__name__)
settings = get_settings()

VALID_DOC_TYPES = list(DOC_SCHEMAS.keys())

# Tier-0 text-layer output must clear this many filled fields to be trusted.
# Below it we fall through to OCR rather than ship a thin result: the regex
# extractor can read a clean digital page and still miss required fields.
MIN_TEXT_LAYER_FIELDS = 3


class FallbackReason(str, enum.Enum):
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
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    field_lower = field_name.lower()

    if "name" in field_lower:
        # Clean leading prefixes like "M. ", "M ", "Mrs. ", "Mrs ", "Mata "
        s = re.sub(r"^\s*(?:M\.\s*|M\s+|Mrs\.\s*|Mrs\s+|Mata\s+)", "", s, flags=re.IGNORECASE).strip()
        # Clean CamelCase leading M prefix like "MPranita"
        m_camel = re.match(r"^M([A-Z][a-z]+.*)$", s)
        if m_camel:
            s = m_camel.group(1)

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
        if s_upper in ("PASS", "PASSED"):
            return "PASS"
        if s_upper in ("FAIL", "FAILED", "अनुत्तीर्ण"):
            return "FAIL"
        if s_upper in ("COMPARTMENT", "SUPPLEMENTARY", "SUPPL"):
            return "COMPARTMENT"

    return s


def normalize_fields(fields: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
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
            result[key] = normalize_field(value, full_name)
    return result


# ──────────────────────────────────────────────
# 3-Stage Validation
# ──────────────────────────────────────────────


def validate_identity(
    doc_type: str, raw_text: str
) -> Dict[str, Any]:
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


def _count_filled(fields: Dict[str, Any]) -> int:
    """Count non-empty leaf values. Twin of ocr_service._count_filled."""
    total = 0
    for value in fields.values():
        if isinstance(value, dict):
            if _count_filled(value):
                total += 1
        elif isinstance(value, list):
            if value:
                total += 1
        elif value not in (None, "", 0):
            total += 1
    return total


def _schema_key_names(doc_type: str) -> Set[str]:
    """Every key name appearing anywhere in a doc type's schema template."""
    from app.services.extraction.extraction_schemas import get_schema

    schema = get_schema(doc_type)
    if not schema:
        return set()

    names: Set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                names.add(key)
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(schema.get("prompt_json") or {})
    return names


def _looks_structured(fields: Dict[str, Any], doc_type: str) -> bool:
    """True when ``fields`` already use the schema's own key names.

    The regex extractor emits snake_case keys (``candidate_name``,
    ``total_marks_obtained``); Qwen's schema-constrained output emits the
    schema's camelCase keys (``candidateName``, ``totalMarks``). Only a
    camelCase key proves nesting:

    * ``subjects`` is emitted by *both* shapes, so its presence means nothing;
    * the regex output also holds dict values (``admission``, ``leaving``,
      ``place_of_birth``, ``address_components``), so testing for dict or list
      values cannot separate the two either.

    Misreading a flat result as nested is not cosmetic: it skips
    ``_flat_to_nested`` entirely, so ``candidate_name`` never becomes
    ``candidateName`` and the document fails its own required-field check.
    """
    camel_keys = [key for key in fields if any(ch.isupper() for ch in key)]
    if not camel_keys:
        return False
    schema_keys = _schema_key_names(doc_type)
    if not schema_keys:
        # No schema to compare against — camelCase is still Qwen's signature.
        return True
    return any(
        key in schema_keys or key.split(".")[0] in schema_keys for key in camel_keys
    )


# ──────────────────────────────────────────────
# Pipeline
# ──────────────────────────────────────────────


class ExtractionPipeline:
    """Document extraction pipeline — regex-only, deterministic, no VLM/LLM."""

    # Maps flat paddle_regex field names → nested schema paths
    _FIELD_MAP = {
        "aadhaar_number": "aadhaarNumber",
        "name": "name",
        "candidate_name": "candidateName",
        "mother_name": "motherName",
        "father_name": "fatherName",
        "dob": "dateOfBirth",
        "date_of_birth": "dateOfBirth",
        "seat_number": "seatNumber",
        "total_marks_obtained": "totalMarks",
        "maximum_total_marks": "maximumTotalMarks",
        "percentage": "percentage",
        "percentage_calculated": "percentageCalculated",
        "exam_year": "examYear",
        "exam_month": "examMonth",
        "division": "division",
        "stream": "stream",
        "board_name": "boardName",
        "certificate_title": "certificateTitle",
        "result": "result",
        "passed_all_subjects": "passedAllSubjects",
        "total_subjects": "totalSubjects",
        "gender": "gender",
        "address": "address",
        "aadhaar_last_digits": "aadhaarLastDigits",
        "serial_no": "serialNumber",
        "last_school.name": "lastSchoolAttended",
        "last_school_attended": "lastSchoolAttended",
        "nationality": "nationality",
        "religion": "religion",
        "caste": "caste",
        "sub_caste": "subCaste",
        "uid_number": "uidNumber",
        "place_of_birth": "placeOfBirth",
        "conduct": "conduct",
        "progress": "progress",
        "vid": "virtualId",
        "document_type": "documentType",
        "center_number": "centreNumber",
        "school_or_college_number": "districtSchoolNumber",
        "sr_number_of_statement": "statementNumber",
        "mother_tongue": "motherTongue",
        "institution.name": "lastSchoolAttended",
        "last_school.standard": "studyingStandard",
        "leaving.date": "dateOfLeaving",
        "leaving.reason": "reasonForLeaving",
        "reason_for_leaving": "reasonForLeaving",
        "leaving_reason": "reasonForLeaving",
        "leaving.remarks": "remarks",
        "leaving.studying_standard": "studyingStandard",
        "leaving.studying_since_date": "dateOfLeaving",
        "admission.date": "dateOfAdmission",
        "place_of_birth.city": "placeOfBirth.villageOrCity",
        "place_of_birth.tal": "placeOfBirth.taluka",
        "place_of_birth.dist": "placeOfBirth.district",
        "place_of_birth.state": "placeOfBirth.state",
        "address_components.house": "address.houseNumber",
        "address_components.locality": "address.locality",
        "address_components.village_town": "address.villageOrCity",
        "address_components.district": "address.district",
        "address_components.state": "address.state",
        "address_components.pincode": "address.pincode",
    }

    def __init__(self):
        pass

    @staticmethod
    def _split_full_name(full_name: str, doc_type: str) -> dict:
        """Split full name into {surname, firstName, middleName} per Maharashtra convention.

        For aadhaar: "Shubham Nitin Renuke" → fn=Shubham, mn=Nitin, sn=Renuke  (given-name-first)
        For ssc/hsc/lc: "Renuke Shubham Nitin" → sn=Renuke, fn=Shubham, mn=Nitin  (surname-first)
        """
        tokens = full_name.strip().split()
        result = {"firstName": "", "surname": "", "middleName": ""}
        if not tokens:
            return result

        if doc_type == "aadhaar":
            if len(tokens) >= 3:
                result["firstName"] = tokens[0]
                result["middleName"] = " ".join(tokens[1:-1])
                result["surname"] = tokens[-1]
            elif len(tokens) == 2:
                result["firstName"] = tokens[0]
                result["surname"] = tokens[1]
            else:
                result["firstName"] = tokens[0]
        else:
            if len(tokens) >= 3:
                result["surname"] = tokens[0]
                result["firstName"] = tokens[1]
                result["middleName"] = " ".join(tokens[2:])
            elif len(tokens) == 2:
                result["surname"] = tokens[0]
                result["firstName"] = tokens[1]
            else:
                result["firstName"] = tokens[0]
        return result

    # ─── Main Entry Point ─────────────────────────────────────────────

    def process_document(self, file_path: str, filename: str = "", expected_type: str = "") -> Dict[str, Any]:
        _T0 = time.monotonic()
        start = time.time()
        doc_tag = f"doc={Path(file_path).name}" if not filename else f"doc={filename}"
        logger.info("[PIPELINE] === START %s === expected_type=%s", doc_tag, expected_type or "none")

        fallback_used = False
        fallback_reason = None
        source = "glm-ocr+qwen2.5"
        extractor_model = getattr(settings, "EXTRACTOR_LLM", "qwen2.5:1.5b")
        raw_text = ""
        raw_conf = 0.95
        doc_type = "unknown"
        fields = {}
        ocr_duration_ms = 0
        ie_duration_ms = 0
        page_count = 1

        # 0. Tier 0: born-digital PDF text layer. No OCR, no models — the
        #    characters are already in the file, with exact bounding boxes.
        #    Falls through to OCR when the PDF is a scan (the common case for
        #    phone photos) or when the text layer yields too few fields.
        tier0_used = False
        conf_source = "glm-ocr"
        if (
            Path(file_path).suffix.lower() == ".pdf"
            and getattr(settings, "PDF_TEXT_LAYER_ENABLED", True)
        ):
            digital = None
            try:
                digital = ocr_service.process_document_digital(
                    file_path, filename, expected_type
                )
            except ValueError:
                # Document-type mismatch — same hard failure as the OCR paths.
                raise
            except Exception as e:
                logger.warning(
                    "[PIPELINE] text-layer path failed (%s); using OCR", e
                )

            if digital is not None:
                digital_fields = digital.get("extracted_fields", {})
                filled = _count_filled(digital_fields)
                if filled >= MIN_TEXT_LAYER_FIELDS:
                    tier0_used = True
                    conf_source = "pymupdf"
                    source = "pymupdf+regex"
                    doc_type = digital.get("document_type", "unknown")
                    raw_text = digital.get("full_text", "")
                    raw_conf = digital.get("average_confidence", 0.95)
                    page_count = digital.get("page_count", 1)
                    fields = self._to_schema(digital_fields, doc_type, expected_type)
                    logger.info(
                        "[PIPELINE] text layer accepted: type=%s fields=%d [+%.3fs]",
                        doc_type, filled, time.monotonic() - _T0,
                    )
                else:
                    logger.info(
                        "[PIPELINE] text layer yielded only %d field(s), below the "
                        "floor of %d; falling back to OCR",
                        filled, MIN_TEXT_LAYER_FIELDS,
                    )

        # 1. Primary Engine: GLM-OCR perception + Qwen 2.5 structured reasoning
        engine = getattr(settings, "OCR_ENGINE", "glm-ocr")
        if not tier0_used and engine == "glm-ocr":
            try:
                from app.services.ocr.glm_ocr_service import glm_ocr_service
                glm_res = glm_ocr_service.process_document(file_path, filename=filename, expected_type=expected_type)
                raw_text = glm_res.get("rawText", "")
                fields = glm_res.get("fields", {})
                doc_type = glm_res.get("documentType", "unknown")
                raw_conf = glm_res.get("rawConf", 0.95)
                ocr_duration_ms = glm_res.get("ocr_duration_ms", 0)
                ie_duration_ms = glm_res.get("ie_duration_ms", 0)

                if not raw_text or not fields or doc_type == "unknown":
                    logger.warning("[PIPELINE] GLM-OCR produced insufficient output (type=%s, fields=%d), falling back to PaddleOCR", doc_type, len(fields))
                    fallback_used = True
                    fallback_reason = FallbackReason.LOW_CONFIDENCE.value
                else:
                    logger.info("[PIPELINE] GLM-OCR+Qwen succeeded: type=%s fields=%d [+%.3fs]", doc_type, len(fields), time.monotonic() - _T0)
            except Exception as e:
                logger.warning("[PIPELINE] GLM-OCR service error: %s, falling back to PaddleOCR", e)
                fallback_used = True
                fallback_reason = FallbackReason.MODEL_UNAVAILABLE.value
        elif not tier0_used:
            fallback_used = True
            fallback_reason = "configured_fallback"

        # 2. Tier 2 Fallback: PaddleOCR + Qwen structured extraction
        #    Skipped entirely when Tier 0 already produced fields.
        if not tier0_used and (fallback_used or not fields):
            source = "paddleocr+qwen2.5"
            extractor_model = getattr(settings, "EXTRACTOR_LLM", "qwen2.5:1.5b")
            try:
                ocr_result = ocr_service.process_document(file_path, filename, expected_type)
                if ocr_result.get("status") == "error":
                    err_msg = ocr_result.get("error", "OCR processing failed")
                    if "detected as" not in err_msg and "verify this document" not in err_msg:
                        err_msg = "Couldn't verify this document, please upload a clearer copy."
                    raise ValueError(err_msg)
                doc_type = ocr_result.get("document_type", "unknown")
                extracted_fields = ocr_result.get("extracted_fields", {})
                raw_text = ocr_result.get("full_text", "")
                raw_conf = ocr_result.get("average_confidence", 0.0)
                page_count = ocr_result.get("page_count", 1)

                logger.info(
                    "[PIPELINE] Fallback OCR+Qwen done: type=%s fields=%d conf=%.2f [+%.3fs]",
                    doc_type, len(extracted_fields), raw_conf, time.monotonic() - _T0,
                )

                # Check if fields are already structured (from Qwen) or flat
                fields = self._to_schema(extracted_fields, doc_type, expected_type)
            except Exception as e:
                if isinstance(e, ValueError) and ("detected as" in str(e) or "verify this document" in str(e)):
                    raise
                logger.error("[PIPELINE] Extraction error: %s", e, exc_info=True)
                return self._make_result(
                    "unknown", {},
                    error=f"Pipeline error: {e}",
                    metadata={"source": "none", "pageCount": 0, "extractor": "none",
                              "fallbackUsed": True, "fallbackReason": FallbackReason.EXTRACTION_ERROR.value,
                              "durationMs": int((time.time() - start) * 1000)},
                )

        # 3. Normalize
        normalized_fields = normalize_fields(fields)
        logger.info("[PIPELINE] normalization done: %d leaf fields [+%.3fs]", len(normalized_fields), time.monotonic() - _T0)

        # 4. 3-Stage Validation
        identity = validate_identity(doc_type, raw_text)
        schema_val = validate_schema(normalized_fields, doc_type) if doc_type != "unknown" else {"valid": False, "missing_fields": []}
        business_val = validate_business(normalized_fields, doc_type)

        kw_result = identity.get("keyword_result", {"pass": True, "matched": 0, "total": 0, "ratio": 1.0})
        req_result = schema_val.get("required_result", {"missing": [], "all_present": True})

        confidence = compute_confidence(
            keyword_result=kw_result,
            required_result=req_result,
            validation_violations=len(business_val),
            source=(
                conf_source
                if tier0_used
                else ("glm-ocr" if not fallback_used else "paddleocr-qwen")
            ),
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
            "[PIPELINE] === DONE in %dms: type=%s source=%s conf=%d match=%s ===",
            total_ms, doc_type, source, confidence, identity.get("documentMatch"),
        )

        return self._make_result(
            doc_type,
            normalized_fields,
            schema_version=SCHEMA_VERSION,
            document_match=identity.get("documentMatch", False) if doc_type != "unknown" else False,
            document_match_reason=doc_match_reason,
            confidence=confidence,
            metadata={
                "source": source,
                "extractorModel": extractor_model,
                "pageCount": page_count,
                "rawText": raw_text[:10000] if raw_text else "",
                "extractor": (
                    "pymupdf-text-layer" if tier0_used
                    else "glm-ocr+qwen" if not fallback_used
                    else "paddleocr+qwen"
                ),
                "fallbackUsed": fallback_used,
                "fallbackReason": fallback_reason,
                "durationMs": total_ms,
                "ocrDurationMs": ocr_duration_ms,
                "ieDurationMs": ie_duration_ms,
            },
            validation={
                "identity": identity,
                "schema": {"valid": schema_val["valid"], "missing_fields": schema_val["missing_fields"]},
                "business": business_val,
            },
            error=None,
        )

    # ─── Flat-to-Nested Conversion ────────────────────────────────────

    def _to_schema(
        self,
        extracted_fields: Dict[str, Any],
        doc_type: str,
        expected_type: str = "",
    ) -> Dict[str, Any]:
        """Return schema-shaped fields from either Qwen (nested) or regex (flat) output.

        Both sources must leave here in schema shape: the required-field check
        and the profile/merge step read nested names (``candidateName``,
        ``studentName.firstName``), never the regex extractor's snake_case keys.
        """
        schema_type = self._resolve_schema_type(doc_type, expected_type)
        if _looks_structured(extracted_fields, schema_type):
            return extracted_fields
        return self._flat_to_nested(extracted_fields, schema_type)

    @staticmethod
    def _resolve_schema_type(doc_type: str, expected_type: str = "") -> str:
        """Map a classifier doc type onto the schema key that describes it."""
        schema_type = doc_type if doc_type != "unknown" else (expected_type or doc_type)
        if doc_type == "lc" and expected_type in (
            "ssc_leaving_certificate",
            "hsc_leaving_certificate",
        ):
            schema_type = expected_type
        return schema_type

    def _flat_to_nested(self, flat_fields: Dict[str, Any], doc_type: str) -> Dict[str, Any]:
        from app.services.extraction.extraction_schemas import get_schema

        # Always run name splitting first — enriches flat_fields with
        # split-name keys for profile/merge even when no schema exists
        mapped = {}
        for name_key in ("student_name", "candidate_name", "name"):
            raw = flat_fields.get(name_key)
            if isinstance(raw, str) and raw.strip():
                parts = self._split_full_name(raw.strip(), doc_type)
                if parts["firstName"]:
                    mapped["studentName.firstName"] = parts["firstName"]
                if parts["surname"]:
                    mapped["studentName.surname"] = parts["surname"]
                if parts["middleName"]:
                    mapped["studentName.middleName"] = parts["middleName"]
                break

        schema = get_schema(doc_type)
        if not schema:
            # Merge split names back into flat_fields for downstream use
            for k, v in mapped.items():
                flat_fields[k] = v
            return flat_fields

        for flat_key, val in flat_fields.items():
            if flat_key in self._FIELD_MAP:
                if isinstance(val, dict):
                    self._map_dict_children(flat_key, val, mapped)
                else:
                    mapped[self._FIELD_MAP[flat_key]] = val
            elif "." in flat_key:
                parts = flat_key.split(".")
                self._set_nested(mapped, parts, val)
            elif isinstance(val, dict):
                self._map_dict_children(flat_key, val, mapped)
            elif isinstance(val, (str, int, float, bool)):
                mapped[flat_key] = val

        # Handle subjects separately (list of dicts)
        if "subjects" in flat_fields and isinstance(flat_fields["subjects"], list):
            mapped["subjects"] = self._map_subjects(flat_fields["subjects"])

        prompt_json = schema.get("prompt_json", {})
        result = self._build_nested(prompt_json, mapped)
        # _build_nested can't populate pre-built list data (subjects);
        # merge mapped list fields back into the result
        for list_key in ("subjects",):
            if list_key in mapped and isinstance(mapped[list_key], list):
                result[list_key] = mapped[list_key]

        # Aadhaar flat address scalar → keep the full string visible inside
        # the nested address dict (raw fallback; components may be noisy).
        addr = result.get("address")
        if isinstance(addr, dict):
            raw_addr = mapped.get("address")
            if isinstance(raw_addr, str) and raw_addr.strip():
                addr["raw"] = raw_addr
        return result

    def _map_dict_children(self, flat_key: str, val: Dict[str, Any], mapped: Dict[str, Any]):
        """Flatten a dict-valued flat field into schema paths (children map
        through _FIELD_MAP dotted entries; unmapped scalars keep their path)."""
        for child_key, child_val in val.items():
            if not isinstance(child_val, (str, int, float, bool)):
                continue
            child_path = f"{flat_key}.{child_key}"
            if child_path in self._FIELD_MAP:
                mapped[self._FIELD_MAP[child_path]] = child_val
            else:
                self._set_nested(mapped, child_path.split("."), child_val)

    def _set_nested(self, obj, keys, value):
        current = obj
        for i, key in enumerate(keys):
            if i == len(keys) - 1:
                current[key] = value
            else:
                current = current.setdefault(key, {})

    def _map_subjects(self, subjects: List[Dict]) -> List[Dict]:
        result = []
        for s in subjects:
            entry = {}
            if "subject_name" in s:
                entry["name"] = s["subject_name"]
            if "maximum_marks" in s:
                entry["maxMarks"] = s["maximum_marks"]
            if "marks_obtained" in s:
                entry["obtainedMarks"] = s["marks_obtained"]
            if "grade" in s:
                entry["grade"] = s["grade"]
            if "marks_in_words" in s:
                entry["marksInWords"] = s["marks_in_words"]
            result.append(entry)
        return result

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

    # ─── Result Builder ──────────────────────────────────────────────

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

    # ─── Merge ─────────────────────────────────────────────────────────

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
