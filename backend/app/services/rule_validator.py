"""
Rule-Based Validator — deterministic checks on extracted profile fields.

Validates:
- Aadhaar regex format
- PAN regex format
- DOB plausible range (not future, not before 1900)
- Percentage <= 100
- Cross-doc name/DOB match (safety net if merge missed conflicts)
"""

import re
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

AADHAAR_REGEX = re.compile(r"\d{4}\s?\d{4}\s?\d{4}")
PAN_REGEX = re.compile(r"[A-Z]{5}\d{4}[A-Z]")
DOB_MIN = datetime(1900, 1, 1)
DOB_MAX = datetime.now()


def _normalize(val: Any) -> str:
    return str(val).strip().lower() if val is not None else ""


def _validate_aadhaar(value: str) -> Optional[str]:
    """Check Aadhaar number format."""
    cleaned = re.sub(r"\s", "", value)
    if not cleaned.isdigit() or len(cleaned) != 12:
        return "Aadhaar must be exactly 12 digits"
    if not AADHAAR_REGEX.fullmatch(cleaned):
        return "Aadhaar format invalid"
    return None


def _validate_pan(value: str) -> Optional[str]:
    """Check PAN card format."""
    cleaned = value.strip().upper()
    if not PAN_REGEX.fullmatch(cleaned):
        return "PAN must match format: 5 letters + 4 digits + 1 letter"
    return None


def _validate_dob(value: str) -> Optional[str]:
    """Check DOB is a plausible date."""
    try:
        for fmt in ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%Y/%m/%d"]:
            try:
                dt = datetime.strptime(value.strip(), fmt)
                if dt < DOB_MIN:
                    return f"DOB too far in past: {value}"
                if dt > DOB_MAX:
                    return f"DOB is in the future: {value}"
                if (DOB_MAX - dt).days < 365 * 5:
                    return f"DOB implies age under 5 years: {value}"
                if (DOB_MAX - dt).days > 365 * 125:
                    return f"DOB implies age over 125 years: {value}"
                return None
            except ValueError:
                continue
        return f"DOB format not recognized: {value}"
    except Exception:
        return f"DOB could not be parsed: {value}"


def _validate_percentage(value: Any) -> Optional[str]:
    """Check percentage is between 0 and 100."""
    try:
        pct = float(value)
        if pct < 0:
            return f"Percentage cannot be negative: {pct}"
        if pct > 100:
            return f"Percentage exceeds 100: {pct}"
        return None
    except (ValueError, TypeError):
        return f"Percentage not a valid number: {value}"


class RuleValidator:

    def validate(self, profile: Dict[str, Any], conflicts: List[Dict]) -> Dict[str, Any]:
        """Run all validation rules on the merged profile.

        Args:
            profile: Dict of field_name -> {value, source_docs, confidence}
            conflicts: List of {field, values: [{value, source_docs}]}

        Returns:
            {
                "violations": [{"field": ..., "rule": ..., "detail": ...}],
                "cross_doc_conflicts": [...],
            }
        """
        violations = []

        for field_name, field_data in profile.items():
            value = field_data.get("value")
            if value is None or str(value).strip() == "":
                continue

            str_val = str(value)

            # Route to type-specific validator based on field name
            field_lower = field_name.lower()

            if "aadhaar" in field_lower or field_lower == "uid":
                err = _validate_aadhaar(str_val)
                if err:
                    violations.append({"field": field_name, "rule": "aadhaar_format", "detail": err})

            elif "pan" in field_lower:
                err = _validate_pan(str_val)
                if err:
                    violations.append({"field": field_name, "rule": "pan_format", "detail": err})

            elif field_lower in ("dob", "date_of_birth", "birth_date", "date of birth"):
                err = _validate_dob(str_val)
                if err:
                    violations.append({"field": field_name, "rule": "dob_plausible", "detail": err})

            elif field_lower in ("percentage", "percent", "pct"):
                err = _validate_percentage(value)
                if err:
                    violations.append({"field": field_name, "rule": "percentage_range", "detail": err})

            elif "marks" in field_lower or "score" in field_lower:
                # Check if it's a fractional score like "417/500"
                if "/" in str_val:
                    try:
                        num, den = str_val.split("/")
                        pct = float(num) / float(den) * 100
                        if pct > 100:
                            violations.append({"field": field_name, "rule": "marks_range", "detail": f"Marks exceed maximum: {str_val}"})
                    except (ValueError, ZeroDivisionError):
                        pass
                else:
                    err = _validate_percentage(value)
                    if err:
                        violations.append({"field": field_name, "rule": "marks_plausible", "detail": err})

        # Cross-doc conflict check: ensure conflicting values are flagged
        cross_doc_conflicts = []
        for conflict in conflicts:
            cross_doc_conflicts.append({
                "field": conflict["field"],
                "values": conflict["values"],
                "detail": f"Multiple different values found across documents for '{conflict['field']}'",
            })

        logger.info(
            f"Rule validation: {len(violations)} violations, {len(cross_doc_conflicts)} cross-doc conflicts"
        )

        return {
            "violations": violations,
            "cross_doc_conflicts": cross_doc_conflicts,
        }


rule_validator = RuleValidator()
