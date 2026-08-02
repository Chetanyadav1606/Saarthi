"""
Extraction Schemas — per-document-type field definitions and identification rules
for all 5 supported document types.

Each schema centralizes:
  - Identification rules (positive/negative keywords)
  - Required fields (dot-path leaf fields)
  - Ignore lists (what not to extract)
  - prompt_json (nested JSON structure for extraction output)
  - leaf_fields (flattened dot-paths for merge/validation)
"""

import json
from typing import Dict, Any, List, Set, Optional


# ──────────────────────────────────────────────
# 1. SSC School Leaving Certificate
# ──────────────────────────────────────────────
SSC_LEAVING_SCHEMA = {
    "version": "1.0",
    "name": "SSC School Leaving Certificate",
    "positive_keywords": [
        "SCHOOL LEAVING CERTIFICATE",
        "SECONDARY SECTION",
        "S.S.C. INDEX NO.",
        "GR. No.",
        "Date of Leaving",
        "Academic Progress",
        "Conduct",
    ],
    "negative_keywords": [
        "HIGHER SECONDARY",
        "HSC",
        "JUNIOR COLLEGE",
        "DIPLOMA",
        "DEGREE",
    ],
    "required_fields": [
        "studentName.firstName",
        "studentName.surname",
        "motherName",
        "dateOfBirth",
        "lastSchoolAttended",
        "dateOfAdmission",
        "dateOfLeaving",
        "reasonForLeaving",
    ],
    "ignore": [
        "Signatures",
        "School Seal",
        "Decorative text",
        "Legal disclaimer",
    ],
    "prompt_json": {
        "documentType": "ssc_leaving_certificate",
        "grNumber": None,
        "serialNumber": None,
        "studentId": None,
        "aadhaarNumber": None,
        "studentName": {
            "surname": None,
            "firstName": None,
            "middleName": None,
        },
        "fatherName": None,
        "motherName": None,
        "nationality": None,
        "religion": None,
        "caste": None,
        "subCaste": None,
        "motherTongue": None,
        "placeOfBirth": {
            "villageOrCity": None,
            "taluka": None,
            "district": None,
            "state": None,
        },
        "dateOfBirth": None,
        "lastSchoolAttended": None,
        "dateOfAdmission": None,
        "academicProgress": None,
        "conduct": None,
        "dateOfLeaving": None,
        "studyingStandard": None,
        "reasonForLeaving": None,
        "remarks": None,
        "issueDate": None,
        "board": None,
    },
}


# ──────────────────────────────────────────────
# 2. HSC Junior College Leaving Certificate
# ──────────────────────────────────────────────
HSC_LEAVING_SCHEMA = {
    "version": "1.0",
    "name": "HSC Junior College Leaving Certificate",
    "positive_keywords": [
        "LEAVING CERTIFICATE",
        "Board : HSC",
        "Index No.",
        "FYJC",
        "SYJC",
        "JUNIOR COLLEGE",
    ],
    "negative_keywords": [
        "SECONDARY SECTION",
        "S.S.C.",
        "SCHOOL LEAVING",
        "DIPLOMA",
    ],
    "required_fields": [
        "studentName.firstName",
        "studentName.surname",
        "dateOfBirth",
        "lastSchoolAttended",
        "dateOfAdmission",
        "dateOfLeaving",
        "board",
        "reasonForLeaving",
    ],
    "ignore": [
        "Principal signature",
        "Clerk signature",
        "Society name",
        "Footer",
        "Stamp",
    ],
    "prompt_json": {
        "documentType": "hsc_leaving_certificate",
        "grNumber": None,
        "indexNumber": None,
        "uidNumber": None,
        "studentId": None,
        "aadhaarNumber": None,
        "studentName": {
            "surname": None,
            "firstName": None,
            "middleName": None,
        },
        "fatherName": None,
        "motherName": None,
        "nationality": None,
        "religion": None,
        "caste": None,
        "subCaste": None,
        "motherTongue": None,
        "placeOfBirth": {
            "city": None,
            "district": None,
            "state": None,
        },
        "dateOfBirth": None,
        "lastSchoolAttended": None,
        "dateOfAdmission": None,
        "progress": None,
        "conduct": None,
        "dateOfLeaving": None,
        "currentStandard": None,
        "reasonForLeaving": None,
        "remarks": None,
        "board": "HSC",
        "issueYear": None,
    },
}


# ──────────────────────────────────────────────
# 3. SSC Marksheet
# ──────────────────────────────────────────────
SSC_MARKSHEET_SCHEMA = {
    "version": "1.0",
    "name": "SSC Marksheet",
    "positive_keywords": [
        "SECONDARY SCHOOL CERTIFICATE EXAMINATION",
        "STATEMENT OF MARKS",
        "MARCH",
        "Seat No.",
        "Percentage",
        "Division",
    ],
    "negative_keywords": [
        "HIGHER SECONDARY",
        "HSC",
        "STREAM",
        "JUNIOR COLLEGE",
    ],
    "required_fields": [
        "candidateName",
        "motherName",
        "seatNumber",
        "percentage",
        "totalMarks",
        "result",
    ],
    "ignore": [
        "Disclaimer",
        "Signature",
        "QR verification text",
    ],
    "prompt_json": {
        "documentType": "ssc_marksheet",
        "seatNumber": None,
        "centreNumber": None,
        "districtSchoolNumber": None,
        "statementNumber": None,
        "candidateName": None,
        "motherName": None,
        "examMonth": None,
        "examYear": None,
        "division": None,
        "subjects": [
            {
                "code": None,
                "name": None,
                "maxMarks": None,
                "obtainedMarks": None,
                "grade": None,
            }
        ],
        "totalMarks": None,
        "percentage": None,
        "result": None,
    },
}


# ──────────────────────────────────────────────
# 4. HSC Marksheet
# ──────────────────────────────────────────────
HSC_MARKSHEET_SCHEMA = {
    "version": "1.0",
    "name": "HSC Marksheet",
    "positive_keywords": [
        "HIGHER SECONDARY CERTIFICATE EXAMINATION",
        "STATEMENT OF MARKS",
        "STREAM",
        "Percentage",
        "Seat No.",
    ],
    "negative_keywords": [
        "SECONDARY SCHOOL",
        "S.S.C.",
        "MATRIC",
    ],
    "required_fields": [
        "candidateName",
        "motherName",
        "seatNumber",
        "stream",
        "percentage",
        "totalMarks",
        "result",
    ],
    "ignore": [
        "Disclaimer",
        "Signature",
        "QR verification text",
    ],
    "prompt_json": {
        "documentType": "hsc_marksheet",
        "stream": None,
        "seatNumber": None,
        "centreNumber": None,
        "districtSchoolNumber": None,
        "statementNumber": None,
        "candidateName": None,
        "motherName": None,
        "examMonth": None,
        "examYear": None,
        "medium": None,
        "subjects": [
            {
                "code": None,
                "name": None,
                "maxMarks": None,
                "obtainedMarks": None,
                "grade": None,
            }
        ],
        "totalMarks": None,
        "percentage": None,
        "result": None,
    },
}


# ──────────────────────────────────────────────
# 5. Aadhaar Card
# ──────────────────────────────────────────────
AADHAAR_SCHEMA = {
    "version": "1.0",
    "name": "Aadhaar Card",
    "positive_keywords": [
        "Government of India",
        "भारत सरकार",
        "Unique Identification Authority of India",
        "UIDAI",
        "DOB",
        "Year of Birth",
    ],
    "negative_keywords": [
        "PAN",
        "Permanent Account Number",
        "Passport",
        "LEAVING CERTIFICATE",
    ],
    "required_fields": [
        "aadhaarNumber",
        "name",
        "gender",
        "address.pincode",
        "address.district",
        "address.state",
    ],
    "ignore": [
        "QR Code image text",
        "Emblem graphics",
    ],
    "prompt_json": {
        "documentType": "aadhaar",
        "aadhaarNumber": None,
        "virtualId": None,
        "name": None,
        "dateOfBirth": None,
        "yearOfBirth": None,
        "gender": None,
        "address": {
            "careOf": None,
            "houseNumber": None,
            "street": None,
            "locality": None,
            "villageOrCity": None,
            "district": None,
            "state": None,
            "pincode": None,
        },
        "photoPresent": None,
        "qrCodePresent": None,
        "language": None,
    },
}


# ──────────────────────────────────────────────
# Master registry
# ──────────────────────────────────────────────
DOC_SCHEMAS = {
    "ssc_leaving_certificate": SSC_LEAVING_SCHEMA,
    "hsc_leaving_certificate": HSC_LEAVING_SCHEMA,
    "ssc_marksheet": SSC_MARKSHEET_SCHEMA,
    "hsc_marksheet": HSC_MARKSHEET_SCHEMA,
    "aadhaar": AADHAAR_SCHEMA,
}

SCHEMA_VERSION = "1.0"
SCHEMA_VERSIONS = {dt: s["version"] for dt, s in DOC_SCHEMAS.items()}

# Type compatibility for mismatch checks
COMPATIBLE_TYPE_GROUPS = {
    "leaving_certificate": ["ssc_leaving_certificate", "hsc_leaving_certificate"],
    "ssc_leaving_certificate": ["leaving_certificate"],
    "hsc_leaving_certificate": ["leaving_certificate"],
    "transfer_certificate": ["leaving_certificate", "ssc_leaving_certificate", "hsc_leaving_certificate"],
    "marksheet": ["ssc_marksheet", "hsc_marksheet", "diploma_marksheet"],
}


def is_compatible_type(extracted_type: str, expected_type: str) -> bool:
    """Check if extracted type is compatible with expected type."""
    if extracted_type == expected_type:
        return True
    if extracted_type == "unknown":
        return False
    compat = COMPATIBLE_TYPE_GROUPS.get(extracted_type, [])
    if expected_type in compat:
        return True
    compat2 = COMPATIBLE_TYPE_GROUPS.get(expected_type, [])
    if extracted_type in compat2:
        return True
    return False


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────

# Short-name aliases for doc types that OCR classifies differently than schema keys
SCHEMA_ALIASES = {
    "ssc": "ssc_marksheet",
    "hsc": "hsc_marksheet",
    "lc": "ssc_leaving_certificate",
    "leaving_certificate": "ssc_leaving_certificate",
    "ssc_lc": "ssc_leaving_certificate",
    "hsc_lc": "hsc_leaving_certificate",
    "aadhaar_card": "aadhaar",
    "ssc_passing": "ssc_marksheet",
    "hsc_passing": "hsc_marksheet",
}


def get_schema(doc_type: str) -> Optional[Dict[str, Any]]:
    """Get full schema definition for a document type, with alias resolution."""
    schema = DOC_SCHEMAS.get(doc_type)
    if schema:
        return schema
    resolved = SCHEMA_ALIASES.get(doc_type)
    if resolved:
        return DOC_SCHEMAS.get(resolved)
    return None


def get_required_fields(doc_type: str) -> Set[str]:
    """Get set of required leaf-field dot-paths for a doc type."""
    schema = get_schema(doc_type)
    if not schema:
        return set()
    return set(schema.get("required_fields", []))


def get_keywords(doc_type: str) -> Dict[str, List[str]]:
    """Get positive and negative keywords for identification."""
    schema = get_schema(doc_type)
    if not schema:
        return {"positive": [], "negative": []}
    return {
        "positive": schema.get("positive_keywords", []),
        "negative": schema.get("negative_keywords", []),
    }


def get_ignore_list(doc_type: str) -> List[str]:
    """Get list of things to ignore for this doc type."""
    schema = get_schema(doc_type)
    return schema.get("ignore", []) if schema else []


def _walk_leaf_paths(obj: Any, prefix: str = "") -> List[str]:
    """Walk nested dict, yield dot-path strings for leaf values and arrays.

    Examples:
      {"a": None, "b": {"c": None}} -> ["a", "b.c"]
      {"subjects": [{"code": None}]} -> ["subjects[].code"]
    """
    paths: List[str] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            child_prefix = f"{prefix}.{key}" if prefix else key
            if isinstance(value, dict):
                paths.extend(_walk_leaf_paths(value, child_prefix))
            elif isinstance(value, list) and value and isinstance(value[0], dict):
                # Array of objects — walk with []. prefix
                paths.extend(_walk_leaf_paths(value[0], f"{child_prefix}[]"))
            else:
                paths.append(child_prefix)
    return paths


def get_leaf_fields(doc_type: str) -> List[str]:
    """Get all dot-path leaf fields for a document type."""
    schema = get_schema(doc_type)
    if not schema:
        return []
    return _walk_leaf_paths(schema.get("prompt_json", {}))


def _strip_nulls(obj: Any) -> Any:
    """Replace None values with empty string in prompt JSON."""
    if isinstance(obj, dict):
        return {k: _strip_nulls(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        if obj and isinstance(obj[0], dict):
            return [_strip_nulls(obj[0])]
        return []
    elif obj is None:
        return ""
    return obj


def format_prompt_schema(doc_type: str, indent: int = 2) -> str:
    """Format the prompt JSON for a doc type as a pretty string for VLM."""
    schema = get_schema(doc_type)
    if not schema:
        return "{}"
    cleaned = _strip_nulls(schema["prompt_json"])
    return json.dumps(cleaned, indent=indent)


def build_vlm_prompt_block() -> str:
    """Build the full VLM prompt block for all 5 document types.

    Returns a string the VLM prompt can include verbatim.
    """
    lines = []
    for doc_type, schema in DOC_SCHEMAS.items():
        lines.append(f"--- {schema['name']} ---")
        lines.append(f"Document type: {doc_type}")

        pos = schema.get("positive_keywords", [])
        if pos:
            lines.append(f"Positive keywords: {', '.join(pos)}")

        neg = schema.get("negative_keywords", [])
        if neg:
            lines.append(f"Negative keywords: {', '.join(neg)}")

        req = schema.get("required_fields", [])
        if req:
            lines.append(f"Required fields: {', '.join(req)}")

        ign = schema.get("ignore", [])
        if ign:
            lines.append(f"Ignore: {', '.join(ign)}")

        # Full JSON schema
        prompt_schema = format_prompt_schema(doc_type)
        lines.append("Expected JSON structure:")
        lines.append(prompt_schema)
        lines.append("")

    return "\n".join(lines)


def validate_nested_fields(fields: Dict, doc_type: str) -> Dict[str, bool]:
    """Walk nested fields dict and return {dot_path: is_present} for all leaf fields."""
    expected_paths = get_leaf_fields(doc_type)
    result: Dict[str, bool] = {}

    def _get_by_path(obj: Any, path: str) -> Any:
        parts = path.replace("[]", "").split(".")
        current = obj
        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return None
        return current

    for path in expected_paths:
        value = _get_by_path(fields, path)
        # Array paths like subjects[].code — check if any item has it
        if "[]" in path:
            base_path, _, field = path.partition("[].")
            arr = _get_by_path(fields, base_path)
            if isinstance(arr, list) and arr:
                result[path] = any(
                    isinstance(item, dict) and item.get(field) is not None
                    for item in arr
                )
            else:
                result[path] = False
        else:
            result[path] = value is not None and str(value).strip() != ""

    return result


def check_required_fields(fields: Dict, doc_type: str) -> Dict[str, Any]:
    """Check required fields are present. Returns {missing: [...], all_present: bool}."""
    required = get_required_fields(doc_type)
    present = validate_nested_fields(fields, doc_type)
    missing = [f for f in required if not present.get(f, False)]
    # Also handle non-dot-path required fields
    for req in required:
        if req not in present:
            missing.append(req)

    return {
        "missing": sorted(set(missing)),
        "all_present": len(missing) == 0,
    }


def check_identity_keywords(raw_text: str, doc_type: str) -> Dict[str, Any]:
    """Check if raw text contains positive keywords for a doc type.

    Returns:
        {"matched": int, "total": int, "ratio": float, "pass": bool}
    """
    schema = get_schema(doc_type)
    if not schema:
        return {"matched": 0, "total": 0, "ratio": 0.0, "pass": False}

    text_upper = raw_text.upper()
    keywords = schema.get("positive_keywords", [])
    if not keywords:
        return {"matched": 0, "total": 0, "ratio": 1.0, "pass": True}

    matched = sum(1 for kw in keywords if kw.upper() in text_upper)
    ratio = matched / len(keywords)

    return {
        "matched": matched,
        "total": len(keywords),
        "ratio": ratio,
        "pass": ratio >= 0.4,  # At least 40% of keywords match
    }


def compute_confidence(
    keyword_result: Dict[str, Any],
    required_result: Dict[str, Any],
    validation_violations: int,
    source: str,
    raw_conf: float = 1.0,
) -> int:
    """Compute deterministic confidence score 0-100.

    Start at 100, subtract for:
      - missing positive keyword ratio
      - missing required fields
      - validation violations
      - OCR source penalty
    """
    score = 100

    # Keyword match penalty (0-20 points)
    kw_ratio = keyword_result.get("ratio", 1.0)
    kw_penalty = int((1.0 - kw_ratio) * 20)
    score -= kw_penalty

    # Required fields penalty (0-30 points)
    missing = required_result.get("missing", [])
    req_penalty = min(len(missing) * 10, 30)
    score -= req_penalty

    # Validation violations (0-20 points)
    val_penalty = min(validation_violations * 10, 20)
    score -= val_penalty

    # Source penalty: regex only = -20
    if source == "regex":
        score -= 20

    # OCR confidence penalty (0-10)
    conf_penalty = int((1.0 - raw_conf) * 10)
    score -= conf_penalty

    return max(score, 0)


def format_vlm_prompt() -> str:
    """Generate the full VLM system prompt including all 5 schemas."""
    block = build_vlm_prompt_block()
    return f"""You are an OCR assistant for Indian engineering college admissions. Extract structured data from document images.

Return ONLY valid JSON. No prose, no markdown, no code fences.

OUTPUT SCHEMA:
{{
  "schemaVersion": "{SCHEMA_VERSION}",
  "documentType": "<one of the valid types or 'unknown'>",
  "fields": {{...}}
}}

The `fields` value MUST match the Expected JSON structure shown below for the detected document type.
Use null for any field you cannot read. Do NOT include signatures, stamps, seals, or decorative text.

Valid document types: ssc_leaving_certificate, hsc_leaving_certificate, ssc_marksheet, hsc_marksheet, aadhaar

Below are the identification rules and expected JSON structures for each type:

{block}

Analyze the document image, determine its type, and return the matching JSON structure with extracted values."""


def format_llm_prompt(ocr_text: str) -> str:
    """Generate text-LLM prompt with OCR text."""
    block = build_vlm_prompt_block()
    return f"""You are an OCR post-processor for Indian engineering college admissions.
Given the OCR-extracted text below, classify the document and extract structured fields.

Return ONLY valid JSON. No prose, no markdown, no code fences.

OUTPUT SCHEMA:
{{
  "schemaVersion": "{SCHEMA_VERSION}",
  "documentType": "<one of the valid types or 'unknown'>",
  "fields": {{...}}
}}

The `fields` value MUST match the Expected JSON structure shown below for the detected document type.
Use null for any field that is not present in the OCR text.

Valid document types: ssc_leaving_certificate, hsc_leaving_certificate, ssc_marksheet, hsc_marksheet, aadhaar

{block}

OCR text:
{ocr_text}"""
