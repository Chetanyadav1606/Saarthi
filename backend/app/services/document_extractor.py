"""
Document Extractor Service — extracts structured fields from classified Indian
engineering admission documents using OCR text + regex patterns.

Supports extraction from:
  - SSC / 10th Marksheet: name, seat_no, board, percentage, year, subjects
  - HSC / 12th Marksheet: name, seat_no, board, percentage, year, subjects
  - JEE Scorecard: application_no, percentile, air, category_rank
  - MHT-CET Scorecard: application_no, percentile, score, rank
  - Aadhaar Card: name, dob, masked_aadhaar, gender
  - PAN Card: pan_number, name
  - Caste Certificate: caste, category, date, issuing_authority
  - Income Certificate: income, date, issuing_authority
  - Domicile: state, validity
  - Transfer/Migration Certificate: name, from_school, date
  - Medical Certificate: name, fitness_status, date
  - Gap Certificate: period, reason
"""

import re
import logging
from typing import Any, Dict, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

# Indian board name normalization
BOARD_NAMES = {
    "maharashtra": ["maharashtra", "msbte", "maha", "mumbai"],
    "cbse": ["cbse", "central board"],
    "icse": ["icse", "cisce", "indian certificate"],
    "up": ["uttar pradesh", "up board", "upmsp"],
    "rajasthan": ["rajasthan", "rbsb", "rbse"],
    "madhyamik": ["madhyamik", "west bengal", "wb"],
    "tamilnadu": ["tamil nadu", "tn", "tnscert"],
    "karnataka": ["karnataka", "kseeb", "pue"],
    "gujarat": ["gujarat", "gshseb"],
    "mp": ["madhya pradesh", "mp board", "mpsos"],
    "bihar": ["bihar", "bseb", "bihar board"],
    "punjab": ["punjab", "pseb"],
    "haryana": ["haryana", "hbse"],
    "andhra": ["andhra pradesh", "ap", "bieap"],
    "telangana": ["telangana", "tsbie"],
    "kerala": ["kerala", "kbpe", "dhse"],
    "odisha": ["odisha", "bseodisha", "chseodisha"],
    "assam": ["assam", "seba", "ahsec"],
}


class DocumentExtractor:
    """Extracts structured fields from classified Indian admission documents."""

    def extract(self, doc_type: str, ocr_text: str) -> Dict[str, Any]:
        """Route extraction to type-specific method."""
        extractors = {
            "ssc_marksheet": self._extract_ssc,
            "hsc_marksheet": self._extract_hsc,
            "ssc_passing": self._extract_ssc,
            "hsc_passing": self._extract_hsc,
            "diploma_marksheet": self._extract_hsc,
            "jee_scorecard": self._extract_jee,
            "mht_cet_scorecard": self._extract_cet,
            "cet_rank_card": self._extract_cet,
            "aadhaar": self._extract_aadhaar,
            "pan_card": self._extract_pan,
            "caste_certificate": self._extract_caste,
            "income_certificate": self._extract_income,
            "domicile": self._extract_domicile,
            "transfer_certificate": self._extract_transfer,
            "migration_certificate": self._extract_transfer,
            "medical_certificate": self._extract_medical,
            "gap_certificate": self._extract_gap,
            "cap_allotment": self._extract_allotment,
            "admission_letter": self._extract_admission_letter,
            "fee_receipt": self._extract_fee,
            "ews_certificate": self._extract_ews,
        }
        extractor = extractors.get(doc_type, self._extract_generic)
        return extractor(ocr_text)

    def _extract_name(self, text: str) -> Optional[str]:
        """Extract student name using patterns."""
        patterns = [
            r"(?:student|name|candidate|applicant|pupil)\s*[':]\s*([A-Za-z][A-Za-z\s'.]{2,50})",
            r"(?:name of the|full name|i am|my name is|this is)\s*(?:student|candidate|pupil)?\s*[':]\s*([A-Za-z][A-Za-z\s'.]{2,50})",
            r"([A-Z][a-z]+(?:\s[A-Z][a-z]+){1,4})",
        ]
        for pat in patterns:
            m = re.search(pat, text, re.I)
            if m:
                val = m.group(1).strip()
                if len(val) > 5:
                    return val
        return None

    def _extract_seat_no(self, text: str) -> Optional[str]:
        patterns = [
            r"(?:seat\s*no|roll\s*no|seat\s*number|roll\s*number|registration\s*no|index\s*no)\s*[':.\-\s]*([A-Za-z0-9]{4,})",
            r"(\d{4,}[A-Z]\d{4,})",
        ]
        for pat in patterns:
            m = re.search(pat, text, re.I)
            if m:
                return m.group(1).strip()
        return None

    def _extract_percentage(self, text: str) -> Optional[str]:
        patterns = [
            r"(?:percentage|percent|secured|obtained|marks\s*obtained)\s*[':.\-\s]*(\d{1,3}(?:\.\d{1,2})?)\s*%",
            r"(\d{1,3}(?:\.\d{1,2})?)\s*%\s*(?:marks|percentage)",
            r"(?:total|aggregate|sum)\s*[':.\-\s]*\d{1,4}\s*/\s*\d{1,4}",
        ]
        for pat in patterns:
            m = re.search(pat, text, re.I)
            if m:
                val = m.group(1)
                try:
                    pct = float(val)
                    if 0 <= pct <= 100:
                        return val
                except ValueError:
                    pass
        return None

    def _extract_year(self, text: str) -> Optional[str]:
        patterns = [
            r"(?:year|exam\s*year|passing\s*year|academic\s*year|session)\s*[':.\-\s]*(\d{4})",
            r"\b(20\d{2})\b",
        ]
        for pat in patterns:
            m = re.search(pat, text, re.I)
            if m:
                val = m.group(1)
                if 2000 <= int(val) <= 2030:
                    return val
        return None

    def _extract_board(self, text: str) -> Optional[str]:
        text_lower = text.lower()
        for board_name, keywords in BOARD_NAMES.items():
            for kw in keywords:
                if kw in text_lower:
                    return board_name.title()
        m = re.search(r"(?:board|university)\s*(?:of|:)?\s*([A-Za-z][A-Za-z\s]{2,60})", text, re.I)
        if m:
            return m.group(1).strip().title()[:40]
        return None

    def _extract_aadhaar(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text)}
        m = re.search(r"\b(\d{4}\s?\d{4}\s?\d{4})\b", text)
        if m:
            aadhaar = m.group(1).replace(" ", "")
            extracted["masked_aadhaar"] = f"XXXX XXXX {aadhaar[-4:]}"
        m_dob = re.search(r"(?:dob|date of birth|birth|born)\s*[':.\-\s]*(\d{2}[/-]\d{2}[/-]\d{4})", text, re.I)
        if m_dob:
            extracted["dob"] = m_dob.group(1)
        m_gender = re.search(r"(?:gender|sex)\s*[':.\-\s]*(Male|Female|Transgender)", text, re.I)
        if m_gender:
            extracted["gender"] = m_gender.group(1)
        return extracted

    def _extract_pan(self, text: str) -> Dict[str, Any]:
        extracted = {}
        m = re.search(r"[A-Z]{5}\d{4}[A-Z]", text)
        if m:
            extracted["pan_number"] = m.group(0)
        extracted["name"] = self._extract_name(text)
        return extracted

    def _extract_ssc(self, text: str) -> Dict[str, Any]:
        return {
            "name": self._extract_name(text),
            "seat_no": self._extract_seat_no(text),
            "board": self._extract_board(text),
            "percentage": self._extract_percentage(text),
            "year": self._extract_year(text),
            "document_category": "academic",
        }

    def _extract_hsc(self, text: str) -> Dict[str, Any]:
        result = self._extract_ssc(text)
        result["document_category"] = "academic"
        # Extract PCM percentage if available
        m_pcm = re.search(r"(?:pcm|physics chemistry maths|science)\s*[':.\-\s]*(\d{1,3}(?:\.\d{1,2})?)\s*%", text, re.I)
        if m_pcm:
            result["pcm_percentage"] = m_pcm.group(1)
        return result

    def _extract_jee(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text), "document_category": "entrance"}
        m_app = re.search(r"(?:application\s*no|reg\s*no|registration)\s*[':.\-\s]*([A-Za-z0-9]{5,})", text, re.I)
        if m_app:
            extracted["application_no"] = m_app.group(1)
        m_pctl = re.search(r"(?:percentile|%ile)\s*[':.\-\s]*(\d{1,3}(?:\.\d{1,4})?)", text, re.I)
        if m_pctl:
            extracted["percentile"] = m_pctl.group(1)
        m_air = re.search(r"(?:air|all india rank|rank)\s*[':.\-\s]*(\d{1,6})", text, re.I)
        if m_air:
            extracted["air_rank"] = m_air.group(1)
        return extracted

    def _extract_cet(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text), "document_category": "entrance"}
        m_app = re.search(r"(?:application\s*no|reg\s*no|seat\s*no)\s*[':.\-\s]*([A-Za-z0-9]{5,})", text, re.I)
        if m_app:
            extracted["application_no"] = m_app.group(1)
        m_score = re.search(r"(?:score|marks\s*obtained|total\s*marks)\s*[':.\-\s]*(\d{1,3}(?:\.\d{1,2})?)", text, re.I)
        if m_score:
            extracted["score"] = m_score.group(1)
        m_rank = re.search(r"(?:rank|merit)\s*[':.\-\s]*(\d{1,6})", text, re.I)
        if m_rank:
            extracted["rank"] = m_rank.group(1)
        return extracted

    def _extract_caste(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text)}
        m_caste = re.search(r"(?:caste|community|category)\s*[':.\-\s]*([A-Za-z][A-Za-z\s]{2,40})", text, re.I)
        if m_caste:
            extracted["caste"] = m_caste.group(1).strip()
        m_cat = re.search(r"(?:category|reservation)\s*[':.\-\s]*(SC|ST|OBC|VJ|NT|SBC|EWS|General|Open)", text, re.I)
        if m_cat:
            extracted["category"] = m_cat.group(1).upper()
        m_date = re.search(r"(?:date|issued|valid)\s*[':.\-\s]*(\d{2}[/-]\d{2}[/-]\d{4})", text, re.I)
        if m_date:
            extracted["issue_date"] = m_date.group(1)
        return extracted

    def _extract_income(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text)}
        m_inc = re.search(r"(?:income|annual\s*income|total\s*income)\s*[':.\-\s]*[rsRS]*\.?\s?(\d[\d,]{3,})", text, re.I)
        if m_inc:
            extracted["annual_income"] = m_inc.group(1)
        return extracted

    def _extract_domicile(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text)}
        m_state = re.search(r"(?:state|place of birth|resident)\s*[':.\-\s]*([A-Za-z][A-Za-z\s]{2,40})", text, re.I)
        if m_state:
            extracted["state"] = m_state.group(1).strip()
        return extracted

    def _extract_transfer(self, text: str) -> Dict[str, Any]:
        return {"name": self._extract_name(text), "document_category": "academic"}

    def _extract_medical(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text)}
        if re.search(r"(?:fit|healthy|normal|no abnormality)", text, re.I):
            extracted["fitness_status"] = "fit"
        else:
            extracted["fitness_status"] = "unknown"
        return extracted

    def _extract_gap(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text)}
        m_period = re.search(r"(?:period|duration|gap)\s*[':.\-\s]*(\d+\s*(?:year|month|yr))", text, re.I)
        if m_period:
            extracted["gap_period"] = m_period.group(1)
        m_reason = re.search(r"(?:reason|cause|purpose)\s*[':.\-\s]*([A-Za-z][A-Za-z\s]{5,100})", text, re.I)
        if m_reason:
            extracted["reason"] = m_reason.group(1).strip()
        return extracted

    def _extract_allotment(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text), "document_category": "admission"}
        m_college = re.search(r"(?:college|institute|institution)\s*[':.\-\s]*([A-Za-z][A-Za-z\s]{3,60})", text, re.I)
        if m_college:
            extracted["allotted_college"] = m_college.group(1).strip()
        m_branch = re.search(r"(?:branch|program|course)\s*[':.\-\s]*([A-Za-z][A-Za-z\s]{2,40})", text, re.I)
        if m_branch:
            extracted["allotted_branch"] = m_branch.group(1).strip()
        return extracted

    def _extract_admission_letter(self, text: str) -> Dict[str, Any]:
        return {"name": self._extract_name(text), "document_category": "admission"}

    def _extract_fee(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text)}
        m_amt = re.search(r"(?:amount|fee|paid|total)\s*[':.\-\s]*[rsRS]*\.?\s?(\d[\d,]{3,})", text, re.I)
        if m_amt:
            extracted["amount"] = m_amt.group(1)
        return extracted

    def _extract_ews(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text)}
        m_inc = re.search(r"(?:income|annual|family)\s*[':.\-\s]*[rsRS]*\.?\s?(\d[\d,]{3,})", text, re.I)
        if m_inc:
            extracted["annual_income"] = m_inc.group(1)
        return extracted

    def _extract_generic(self, text: str) -> Dict[str, Any]:
        return {
            "name": self._extract_name(text),
            "dates_found": re.findall(r"\b\d{2}[/-]\d{2}[/-]\d{4}\b", text)[:3],
        }


document_extractor = DocumentExtractor()
