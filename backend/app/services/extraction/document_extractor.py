"""
Document Extractor Service — extracts structured fields from classified Indian
engineering admission documents using OCR text + regex patterns.

Strict field extraction for admission portal:
  - Aadhaar Card: name, gender, address, dob
  - School Leaving Certificate: mother_name, caste, last_school_attended
  - College Leaving Certificate: last_school_attended
  - SSC Result: percentage, total_marks, exam_year
  - HSC Result: percentage, total_marks, exam_year

Also supports extraction from legacy document types:
  - SSC / 10th Marksheet: name, seat_no, board, percentage, year, subjects
  - HSC / 12th Marksheet: name, seat_no, board, percentage, year, subjects
  - JEE Scorecard, MHT-CET Scorecard, etc.
"""

import re
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# --- PRECOMPILED REGEX PATTERNS ---
PAT_NAME_LABELED = [
    re.compile(r"\b(?:name of the pupil|name of pupil|name of the student|student'?s?\s*name|pupil'?s?\s*name|candidate'?s?\s*name|name of the candidate)\b\s*(?:in\s*full\s*)?[':.\s-]*([A-Za-z][A-Za-z \t'.]{2,50})", re.I),
    re.compile(r"\b(?:full name|name)\b\s*[':.\s-]*([A-Za-z][A-Za-z \t'.]{3,50})", re.I),
    re.compile(r"\b(?:shri|smt|mr|mrs|ms|kumari|kumar)\b\s*\.?\s*([A-Za-z][A-Za-z \t'.]{3,50})", re.I),
]
PAT_TITLE_CASE = re.compile(r"\b([A-Z][a-z]+(?:\s[A-Z][a-z]+){1,4})\b")

PAT_PERCENTAGE = [
    re.compile(r"(?:percentage|percent|टक्केवारी)\s*[':.\s-]*(\d{1,3}(?:\.\d{1,2})?)(?:\s*%|)", re.I),
    re.compile(r"(\d{1,3}(?:\.\d{1,2})?)\s*%\s*(?:marks|percentage)", re.I),
    re.compile(r"(?:secured)\s*[':.\s-]*(\d{1,3}(?:\.\d{1,2})?)(?:\s*%|)", re.I),
]

PAT_YEAR = [
    re.compile(r"(?:year|exam\s*year|passing\s*year|academic\s*year|session)\s*[':.\s-]*(\d{4})", re.I),
    re.compile(r"\b(?:JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER)\s*-\s*(\d{2})\b", re.I),
    re.compile(r"\b(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\s*-\s*(\d{2})\b", re.I),
    re.compile(r"\b(20\d{2})\b", re.I),
]

PAT_SEAT_NO = [
    re.compile(r"\b([A-Z]\d{6})\b"),
    re.compile(r"(?:seat|roll|enrollment)\s*(?:no|number)?\s*[':.\s-]*([A-Z0-9]{4,15})", re.I),
    re.compile(r"(?:prn|registration\s*no|reg\s*no)\s*[':.\s-]*([A-Z0-9]{4,20})", re.I),
]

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


def _compute_confidence(value: Optional[str], pattern_type: str = "regex") -> float:
    """Compute a mock confidence score based on extraction quality."""
    if value is None or value == "":
        return 0.0
    if pattern_type == "labeled":
        return 0.95  # High confidence — found via labeled pattern
    if pattern_type == "regex":
        return 0.85  # Medium-high confidence — regex match
    if pattern_type == "heuristic":
        return 0.70  # Lower confidence — heuristic/fallback
    return 0.50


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
            "aadhaar": self._extract_aadhaar_strict,
            "pan_card": self._extract_pan,
            "caste_certificate": self._extract_caste,
            "income_certificate": self._extract_income,
            "domicile": self._extract_domicile,
            "transfer_certificate": self._extract_transfer,
            "leaving_certificate": self._extract_transfer,
            "ssc_leaving_certificate": self._extract_school_lc_strict,
            "hsc_leaving_certificate": self._extract_college_lc_strict,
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

    # ────────────────────────────────────────────────
    # STRICT EXTRACTORS for the 5 required document types
    # ────────────────────────────────────────────────

    def _extract_aadhaar_strict(self, text: str) -> Dict[str, Any]:
        """
        Strict Aadhaar Card extraction.
        Returns ONLY: name, gender, address, dob
        Never hallucinate — return null if not found.
        """
        result = {
            "name": {"value": None, "confidence": 0.0},
            "gender": {"value": None, "confidence": 0.0},
            "address": {"value": None, "confidence": 0.0},
            "dob": {"value": None, "confidence": 0.0},
            "masked_aadhaar": {"value": None, "confidence": 0.0},
        }

        # ---- Name ----
        name = self._extract_name(text, doc_type="aadhaar")
        if name:
            result["name"] = {"value": name, "confidence": _compute_confidence(name, "regex")}
        else:
            # Aadhaar fallback: look for name after "To" field or before DOB
            lines = [line.strip() for line in text.split("\n") if line.strip()]
            
            to_idx = -1
            for idx, line in enumerate(lines):
                if re.match(r"^To\b", line, re.I):
                    to_idx = idx
                    break
            
            to_name = None
            if to_idx != -1 and to_idx + 1 < len(lines):
                for offset in range(1, 4):
                    if to_idx + offset < len(lines):
                        line = lines[to_idx + offset]
                        skip_words = ["flat", "colony", "nagar", "opposite", "gym", "mumbai",
                                      "kandivali", "road", "building", "plot", "house", "street"]
                        if len(line) > 3 and not any(w in line.lower() for w in skip_words):
                            cleaned_line = re.sub(r'^[^A-Za-z]+', '', line)
                            cleaned_line = re.sub(r'[^A-Za-z\s]+$', '', cleaned_line).strip()
                            m_title = re.match(r"^([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)+)", cleaned_line)
                            if m_title:
                                to_name = m_title.group(1).strip()
                                break
                            elif len(cleaned_line) > 4:
                                to_name = cleaned_line.title()
                                break

            if to_name:
                result["name"] = {"value": to_name, "confidence": _compute_confidence(to_name, "heuristic")}
            else:
                # Try DOB line above heuristic
                dob_idx = -1
                for idx, line in enumerate(lines):
                    if re.search(r"(?:dob|date of birth|yob|year of birth|birth|born)\b", line, re.I) or re.search(r"\b\d{2}[/-]\d{2}[/-]\d{4}\b", line):
                        dob_idx = idx
                        break
                if dob_idx > 0:
                    candidate = lines[dob_idx - 1]
                    skip_words = ["government", "india", "aadhaar", "uidai", "information",
                                  "help", "download", "unique", "address", "to"]
                    if len(candidate) > 3 and not any(w in candidate.lower() for w in skip_words):
                        candidate_clean = re.sub(r'^[^A-Za-z]+', '', candidate)
                        candidate_clean = re.sub(r'[^A-Za-z\s]+$', '', candidate_clean).strip()
                        m_title = re.match(r"^([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)+)", candidate_clean)
                        if m_title:
                            result["name"] = {"value": m_title.group(1).strip(), "confidence": _compute_confidence(m_title.group(1), "heuristic")}
                        elif len(candidate_clean) > 3:
                            result["name"] = {"value": candidate_clean.title(), "confidence": _compute_confidence(candidate_clean, "heuristic")}

        # ---- Gender ----
        m_gender = re.search(r"\b(Male|Female|Transgender)\b|(पुरुष|महिला)", text, re.I) \
            or re.search(r"\b(?:gender|sex)\b\s*[:/\-]?\s*(M|F)\b", text, re.I)
        if m_gender:
            g = next(grp for grp in m_gender.groups() if grp).strip().lower()
            g = {"पुरुष": "male", "महिला": "female"}.get(g, g)
            if g.startswith("m"):
                result["gender"] = {"value": "Male", "confidence": 0.98}
            elif g.startswith("f"):
                result["gender"] = {"value": "Female", "confidence": 0.98}
            else:
                result["gender"] = {"value": "Transgender", "confidence": 0.95}

        # ---- DOB ----
        m_dob = re.search(r"(?:dob|date of birth|birth|born|year of birth|yob)\s*[':.\-\s]*(\d{1,2}[/.\-]\d{1,2}[/.\-]\d{4}|\d{4})", text, re.I)
        if m_dob:
            result["dob"] = {"value": m_dob.group(1), "confidence": 0.95}
        else:
            m_date = re.search(r"\b(\d{1,2}[/.\-]\d{1,2}[/.\-]\d{4})\b", text)
            if m_date:
                result["dob"] = {"value": m_date.group(1), "confidence": 0.80}

        # ---- Masked Aadhaar ----
        m_aadhaar = re.search(r"(?<!\d)(?<!\d )(\d{4}) ?(\d{4}) ?(\d{4})(?! ?\d)", text)
        if m_aadhaar:
            masked = f"XXXX XXXX {m_aadhaar.group(3)}"
            result["masked_aadhaar"] = {"value": masked, "confidence": 0.95}

        # ---- Address Splitting ----
        result["city"] = {"value": None, "confidence": 0.0}
        result["state"] = {"value": None, "confidence": 0.0}
        result["pincode"] = {"value": None, "confidence": 0.0}
        
        m_addr = re.search(r"\b(?:address|addres|adr)\b\s*[:\-\n]\s*(.*?\b\d{6}\b)", text, re.S | re.I)
        if not m_addr:
            m_addr = re.search(r"\b(?:c/o|s/o|d/o|w/o|care of)\b\s*[:\-\n]?\s*(.*?\b\d{6}\b)", text, re.S | re.I)
        if not m_addr:
            m_addr = re.search(r"\b(?:flat|house|room|plot|building|no)\.?\s*\d+.*?\b\d{6}\b", text, re.S | re.I)
        
        if m_addr:
            addr_text = m_addr.group(0) if m_addr.lastindex is None else m_addr.group(1)
            # Remove any leading junk before flat/house/etc.
            junk_match = re.search(r'\b(flat|house|room|plot|building|no|c/o|s/o|d/o|w/o|care of)\b', addr_text, re.I)
            if junk_match:
                addr_text = addr_text[junk_match.start():]
            
            addr_clean = re.sub(r'\s+', ' ', addr_text).strip()
            
            # Extract Pincode
            m_pin = re.search(r'\b(\d{6})\b', addr_clean)
            if m_pin:
                result["pincode"] = {"value": m_pin.group(1), "confidence": 0.95}
            
            # Extract State
            states = ["maharashtra", "karnataka", "gujarat", "delhi", "punjab", "haryana", "rajasthan", "uttar pradesh", "madhya pradesh", "tamil nadu", "kerala", "telangana", "andhra pradesh", "west bengal", "bihar", "odisha"]
            for st in states:
                if re.search(r'\b' + re.escape(st) + r'\b', addr_clean, re.I):
                    result["state"] = {"value": st.title(), "confidence": 0.90}
                    break
                    
            # Extract City
            # Commonly city is before state or pincode
            city_match = re.search(r'(?:dist|district|po|p\.o)[\s:.\-]+([A-Za-z\s]+?)(?:,|\s+maharashtra|\s+\d{6})', addr_clean, re.I)
            if city_match:
                result["city"] = {"value": city_match.group(1).strip().title(), "confidence": 0.85}
            else:
                # heuristic: look for word before state/pin
                m_city = re.search(r'([A-Za-z]+)\s*(?:,|\s+-\s*)?(?:' + '|'.join([st for st in states]) + r'|\d{6})', addr_clean, re.I)
                if m_city:
                    result["city"] = {"value": m_city.group(1).strip().title(), "confidence": 0.7}
                    
            result["address"] = {"value": addr_clean[:255], "confidence": 0.85}

        return result

    def _extract_school_lc_strict(self, text: str) -> Dict[str, Any]:
        """
        Strict School Leaving Certificate extraction.
        Returns: mother_name, caste, nationality, last_school_attended, exam_year, board
        """
        result = {
            "mother_name": {"value": None, "confidence": 0.0},
            "caste": {"value": None, "confidence": 0.0},
            "nationality": {"value": None, "confidence": 0.0},
            "last_school_attended": {"value": None, "confidence": 0.0},
            "exam_year": {"value": None, "confidence": 0.0},
            "board": {"value": None, "confidence": 0.0},
        }

        # ---- Mother's Name ----
        mother_name = self._extract_mother_name(text)
        if mother_name:
            result["mother_name"] = {"value": mother_name, "confidence": _compute_confidence(mother_name, "labeled")}

        # ---- Nationality ----
        m_nat = re.search(r"\b(?:nationality|nation)\b\s*[':.\s-]*([A-Za-z]+)", text, re.I)
        if m_nat:
            nat_val = m_nat.group(1).strip().title()
            result["nationality"] = {"value": nat_val, "confidence": _compute_confidence(nat_val, "regex")}

        # ---- Caste ----
        m_caste = re.search(
            r"(?:caste|caste & subcaste|subcaste|category)\s*[':.\s-]*([A-Za-z0-9][A-Za-z0-9 \t/,\-]{2,40})",
            text, re.I
        )
        if m_caste:
            caste_val = m_caste.group(1).strip().title()
            # Clean trailing noise
            caste_val = re.sub(r'\s+(Date|Name|Father|Mother|School|Class|Leaving).*$', '', caste_val, flags=re.I)
            result["caste"] = {"value": caste_val, "confidence": _compute_confidence(caste_val, "labeled")}

        # ---- Last School Attended ----
        school_name = self._extract_institution_name(text, is_hsc=False)
        if school_name:
            result["last_school_attended"] = {"value": school_name, "confidence": _compute_confidence(school_name, "regex")}

        # ---- Board ----
        board = self._extract_board(text)
        if board:
            result["board"] = {"value": board, "confidence": _compute_confidence(board, "regex")}

        # ---- Exam Year ----
        # Extract exam year specifically for SSC
        m_held = re.search(r"passed\s+s\.?s\.?c\.?\s+exam\s+held\s+in\s+(\d{4})", text, re.I)
        if m_held:
            result["exam_year"] = {"value": m_held.group(1), "confidence": 0.95}
        else:
            # Fallback to general year extractor
            year = self._extract_year(text)
            if year:
                result["exam_year"] = {"value": year, "confidence": 0.70}

        # ---- Reason for Leaving ----
        m_reason = re.search(
            r"(?:reason\s*(?:for|of)\s*leaving(?:\s*(?:the\s*)?(?:school|college|institution))?|reason\s*for\s*(?:tc|leaving))\s*[:.\-]?\s*([A-Za-z0-9 \t.,\-/]{2,60})",
            text, re.I
        )
        if m_reason:
            r_val = re.sub(r"\s+", " ", m_reason.group(1)).strip().strip(":-").strip()
            if r_val and not re.match(r"^\d+\)", r_val):
                result["reason_for_leaving"] = {"value": r_val, "confidence": 0.90}

        return result

    def _extract_college_lc_strict(self, text: str) -> Dict[str, Any]:
        """
        Strict College Leaving Certificate extraction.
        Returns: last_school_attended, board, reason_for_leaving
        """
        result = {
            "last_school_attended": {"value": None, "confidence": 0.0},
            "board": {"value": None, "confidence": 0.0},
            "reason_for_leaving": {"value": None, "confidence": 0.0},
        }

        college_name = self._extract_institution_name(text, is_hsc=True)
        if college_name:
            result["last_school_attended"] = {"value": college_name, "confidence": _compute_confidence(college_name, "regex")}

        m_board = re.search(r"\bBoard\s*[:\-]\s*([A-Za-z]+)", text, re.I)
        b_val = m_board.group(1).strip().upper() if m_board else self._extract_board(text)
        if b_val:
            result["board"] = {"value": b_val, "confidence": _compute_confidence(b_val, "regex")}

        m_reason = re.search(
            r"(?:reason\s*(?:for|of)\s*leaving(?:\s*(?:the\s*)?(?:school|college|institution))?|reason\s*for\s*(?:tc|leaving))\s*[:.\-]?\s*([A-Za-z0-9 \t.,\-/]{2,60})",
            text, re.I
        )
        if m_reason:
            r_val = re.sub(r"\s+", " ", m_reason.group(1)).strip().strip(":-").strip()
            if r_val and not re.match(r"^\d+\)", r_val):
                result["reason_for_leaving"] = {"value": r_val, "confidence": 0.90}

        return result

    def _extract_ssc(self, text: str, is_hsc: bool = False) -> Dict[str, Any]:
        """
        Result extraction for SSC and HSC.
        """
        result = {
            "percentage": {"value": None, "confidence": 0.0},
            "total_marks": {"value": None, "confidence": 0.0},
            "exam_year": {"value": None, "confidence": 0.0},
        }

        pct = self._extract_percentage(text)
        total_marks = self._extract_total_marks(text)
        
        # Check for grace/additional marks pattern (e.g. 414+3, $415+3)
        default_max = 600 if is_hsc else 500
        m_max = re.match(r"^\d+/(\d{3,4})$", total_marks or "")
        max_marks = int(m_max.group(1)) if m_max else default_max
        m_grace = re.search(r"(?:\b|\$)(\d{3})\s*\+\s*(\d{1,2})\b", text)
        if m_grace:
            obtained = int(m_grace.group(1)) + int(m_grace.group(2))
            total_marks = f"{obtained}/{max_marks}"
            if not is_hsc and not pct and obtained <= max_marks:
                pct = str(round((obtained / max_marks) * 100, 2))
        elif total_marks and not is_hsc and not pct:
            # Extract obtained number from total_marks (could be "417/500" or "417")
            m_obt = re.match(r"^(\d{3})", total_marks)
            if m_obt and int(m_obt.group(1)) <= max_marks:
                obtained = int(m_obt.group(1))
                pct = str(round((obtained / max_marks) * 100, 2))
        
        # Fallback calculation
        if not pct:
            # Helper to convert words to numbers
            def word_to_number(word: str) -> Optional[int]:
                word = word.upper().replace("-", "").replace(" ", "")
                units = {
                    "ZERO": 0, "ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5, "SIX": 6, "SEVEN": 7, "EIGHT": 8, "NINE": 9,
                    "TEN": 10, "ELEVEN": 11, "TWELVE": 12, "THIRTEEN": 13, "FOURTEEN": 14, "FIFTEEN": 15, "SIXTEEN": 16,
                    "SEVENTEEN": 17, "EIGHTEEN": 18, "NINETEEN": 19
                }
                tens = {
                    "TWENTY": 20, "THIRTY": 30, "FORTY": 40, "FIFTY": 50, "SIXTY": 60, "SEVENTY": 70, "EIGHTY": 80, "NINETY": 90
                }
                if word in units:
                    return units[word]
                if word in tens:
                    return tens[word]
                for t_word, t_val in tens.items():
                    if word.startswith(t_word):
                        rem = word[len(t_word):]
                        if rem in units:
                            return t_val + units[rem]
                return None

            # Capture both the digits and the spelled out words
            matches = re.findall(r"\b(?:100|200)\s+0?(\d{2,3})\s+([A-Z]+(?:\s+[A-Z]+)*)\b", text, re.I)
            if matches:
                try:
                    valid_marks = []
                    for digits_str, word_str in matches:
                        digit_val = int(digits_str)
                        word_val = word_to_number(word_str)
                        if word_val is not None and digit_val != word_val:
                            digit_val = word_val
                        if 30 <= digit_val <= 100:
                            valid_marks.append(digit_val)

                    if is_hsc:
                        # HSC is usually out of 600 (all subjects)
                        if len(valid_marks) >= 5:
                            calc_total = sum(valid_marks)
                            max_marks = len(valid_marks) * 100
                            # If 200 is in text, maybe it's 600 total but 5 subjects
                            if "200" in text and len(valid_marks) == 5:
                                max_marks = 600
                            calc_pct = round((calc_total / max_marks) * 100, 2)
                            pct = str(calc_pct)
                            if not total_marks:
                                total_marks = f"{calc_total}/{max_marks}"
                    else:
                        # SSC Best of 5 logic
                        if len(valid_marks) >= 5:
                            valid_marks.sort(reverse=True)
                            best_5 = valid_marks[:5]
                            calc_total = sum(best_5)
                            calc_pct = round((calc_total / 500) * 100, 2)
                            pct = str(calc_pct)
                            if not total_marks:
                                total_marks = f"{calc_total}/500"
                except Exception:
                    pass

        if pct:
            result["percentage"] = {"value": pct, "confidence": _compute_confidence(pct, "regex")}

        if total_marks:
            result["total_marks"] = {"value": total_marks, "confidence": _compute_confidence(total_marks, "regex")}

        year = self._extract_year(text)
        if year:
            result["exam_year"] = {"value": year, "confidence": _compute_confidence(year, "regex")}

        # Also keep legacy fields for backward compat
        name = self._extract_name(text)
        if name:
            result["name"] = {"value": name, "confidence": _compute_confidence(name, "regex")}
        seat_no = self._extract_seat_no(text)
        if seat_no:
            result["seat_no"] = {"value": seat_no, "confidence": _compute_confidence(seat_no, "regex")}
        board = self._extract_board(text)
        if board:
            result["board"] = {"value": board, "confidence": _compute_confidence(board, "regex")}

        return result

    def _extract_hsc(self, text: str) -> Dict[str, Any]:
        """
        HSC Result extraction.
        Returns: percentage, total_marks, exam_year, stream (with confidence)
        """
        result = self._extract_ssc(text, is_hsc=True)

        # Extract Stream
        m_stream = re.search(r"\b(Science|Commerce|Arts|Vocational)\b", text, re.I)
        if m_stream:
            stream_val = m_stream.group(1).title()
            result["stream"] = {"value": stream_val, "confidence": 0.90}

        # Extract PCM percentage if available
        m_pcm = re.search(r"(?:pcm|physics chemistry maths|science)\s*[':.\s-]*(\d{1,3}(?:\.\d{1,2})?)\s*%", text, re.I)
        if m_pcm:
            result["pcm_percentage"] = {"value": m_pcm.group(1), "confidence": 0.85}

        return result

    # ────────────────────────────────────────────────
    # HELPER METHODS
    # ────────────────────────────────────────────────

    def _extract_mother_name(self, text: str) -> Optional[str]:
        """Extract mother's name from document text."""
        patterns = [
            r"\b(?:mother'?s?\s*name|mata|mother)\b\s*[':.\s-]*([A-Za-z][A-Za-z \t'.]{3,50})",
            r"\b(?:w/o|wife of)\b\s*[':.\s-]*([A-Za-z][A-Za-z \t'.]{3,50})",
        ]
        for pat in patterns:
            m = re.search(pat, text, re.I)
            if m:
                val = m.group(1).strip().rstrip('.')
                skip = ["school", "college", "board", "certificate", "leaving",
                        "examination", "name", "india", "government", "secondary", "class",
                        "father", "date", "caste"]
                if len(val) > 3 and not any(w in val.lower() for w in skip):
                    return val.title()
        return None

    def _extract_total_marks(self, text: str) -> Optional[str]:
        """Extract total marks obtained."""
        patterns = [
            r"(?:total\s*marks?\s*(?:obtained)?|marks?\s*obtained|aggregate)\s*[':.\s-]*(\d{2,4})\s*(?:/\s*(\d{2,4}))?",
            r"(?:grand\s*total|total)\s*[':.\s-]*(\d{2,4})\s*/\s*(\d{2,4})",
            r"(\d{2,4})\s*/\s*(\d{2,4})\s*(?:marks|total)",
        ]
        for pat in patterns:
            m = re.search(pat, text, re.I)
            if m:
                obtained = m.group(1)
                out_of = m.group(2) if m.lastindex >= 2 and m.group(2) else None
                if out_of:
                    return f"{obtained}/{out_of}"
                try:
                    val = int(obtained)
                    if 50 <= val <= 2000:
                        return obtained
                except ValueError:
                    pass
        return None

    def _extract_name(self, text: str, doc_type: Optional[str] = None) -> Optional[str]:
        """Extract student name using patterns."""
        search_text = text[:1500]  # Limit scan to first 1500 characters
        
        for pat in PAT_NAME_LABELED:
            matches = pat.finditer(search_text)
            for m in matches:
                val = m.group(1).strip().rstrip('.')
                val = re.sub(r'\s+[A-Z]{1,2}$', '', val)  # Remove trailing initials
                
                # Check skip words to avoid father/mother/school names
                skip = ["government", "india", "board", "school", "college", "university",
                        "certificate", "leaving", "examination", "secondary", "state",
                        "maharashtra", "born", "birth", "date", "full", "mother", "father",
                        "parent", "guardian", "principal", "headmaster", "headmistress", "head"]
                
                val_lower = val.lower()
                if len(val) > 4 and not any(w in val_lower for w in skip):
                    return val.title()

        if doc_type == "aadhaar":
            return None

        # 2. Look for Title Case words (case-sensitive ONLY!)
        matches = PAT_TITLE_CASE.findall(search_text)
        for val in matches:
            val = val.strip()
            val_lower = val.lower()
            skip_title = ["school", "college", "board", "university", "institute", "leaving", 
                          "certificate", "government", "india", "state", "passed", "secondary", 
                          "examination", "march", "mother", "father", "guardian", "parent", 
                          "principal", "headmaster", "headmistress", "head"]
            if any(w in val_lower for w in skip_title):
                continue
            if len(val) > 4:
                return val
        return None

    def _extract_seat_no(self, text: str) -> Optional[str]:
        search_text = text[:1500]
        for pat in PAT_SEAT_NO:
            m = pat.search(search_text)
            if m:
                val = m.group(1).upper()
                if "CENTRE" not in val and "CENTER" not in val:
                    return val
        return None

    def _extract_percentage(self, text: str) -> Optional[str]:
        for pat in PAT_PERCENTAGE:
            m = pat.search(text)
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
        for pat in PAT_YEAR:
            m = pat.search(text)
            if m:
                val = m.group(1)
                if len(val) == 2:
                    # Convert '22' to '2022'
                    val = "20" + val
                if 2000 <= int(val) <= 2030:
                    return val
        return None

    def _extract_board(self, text: str) -> Optional[str]:
        # Try to find the exact board name from the header (first 1000 characters)
        # Keep line breaks: a board name never continues into the next field.
        header = text[:1000]

        # Look for explicit "Board" or "Council" phrases
        m = re.search(r"([A-Za-z][A-Za-z \t]{2,50}Board(?:[ \t]+of[ \t]+[A-Za-z \t]{2,50})?)", header, re.I)
        if m:
            b = m.group(1).strip()
            # Clean up leading junk
            junk = ['the ', 'name of ', 'from ', 'in ']
            for j in junk:
                if b.lower().startswith(j):
                    b = b[len(j):].strip()
            # Clean up any single-letter prefix (like 'J ', 'C ', etc.)
            b = re.sub(r'^[A-Za-z]\s+', '', b)
            return b.title()
            
        m = re.search(r"([A-Za-z][A-Za-z \t]{2,50}Council(?:[ \t]+for[ \t]+[A-Za-z \t]{2,50})?)", header, re.I)
        if m:
            b = m.group(1).strip()
            # Clean up leading junk
            junk = ['the ', 'name of ', 'from ', 'in ']
            for j in junk:
                if b.lower().startswith(j):
                    b = b[len(j):].strip()
            # Clean up any single-letter prefix (like 'J ', 'C ', etc.)
            b = re.sub(r'^[A-Za-z]\s+', '', b)
            return b.title()

        # Fallback to predefined keywords
        text_lower = text.lower()
        for board_name, keywords in BOARD_NAMES.items():
            for kw in keywords:
                # Whole words only: "ap" must not match "application".
                if re.search(r"\b" + re.escape(kw) + r"\b", text_lower):
                    if board_name == "maharashtra":
                        return "Maharashtra State Board"
                    return board_name.title()
                    
        return None

    def _extract_institution_name(self, text: str, is_hsc: bool = False) -> Optional[str]:
        """Robust extraction of school/college name with priority rules."""
        # Try labeled patterns first
        labeled_patterns = [
            r"(?:last school attended|school attended|name of school|school name|name of the school|studied at|name of institution|institution attended|name of college|college name|last college attended|college attended)\s*[:\-\s]+([A-Za-z0-9][A-Za-z0-9 \t'.\-]{4,80})",
        ]
        for pat in labeled_patterns:
            m = re.search(pat, text, re.I)
            if m:
                val = m.group(1).strip()
                if not any(w in val.lower() for w in ["leaving", "certificate", "examination", "board"]):
                    return val.title()

        # Fallback to search list
        candidates = re.findall(
            r"\b([A-Za-z0-9][A-Za-z0-9 \t.\-']{3,60}[ \t]+(?:School|High[ \t]*School|Academy|Vidyalaya|Jr\.?[ \t]*College|Junior[ \t]*College|College|Vidyalay|Institute))\b",
            text, re.I
        )
        
        valid_candidates = []
        for c in candidates:
            c_clean = c.strip()
            c_lower = c_clean.lower()
            if any(w in c_lower for w in ["board", "leaving", "certificate", "examination", "secondary school certificate", "state board", "education society"]):
                continue
            valid_candidates.append(c_clean)
            
        if not valid_candidates:
            return None
            
        # Prioritize based on is_hsc
        if is_hsc:
            for c in valid_candidates:
                if any(w in c.lower() for w in ["college", "jr", "junior", "institute"]):
                    return c.title()
        else:
            for c in valid_candidates:
                if any(w in c.lower() for w in ["school", "high", "vidyalaya", "academy"]):
                    return c.title()
                    
        return valid_candidates[0].title()

    def _extract_father_name(self, text: str) -> Optional[str]:
        """Extract father's name from document text."""
        patterns = [
            r"\b(?:father'?s?\s*name|pita|father)\b\s*[':.\s-]*([A-Za-z][A-Za-z \t'.]{3,50})",
            r"\b(?:s/o|son of|d/o|daughter of)\b\s*[':.\s-]*([A-Za-z][A-Za-z \t'.]{3,50})",
        ]
        for pat in patterns:
            m = re.search(pat, text, re.I)
            if m:
                val = m.group(1).strip().rstrip('.')
                skip = ["school", "college", "board", "certificate", "leaving",
                        "examination", "name", "india", "government", "secondary", "class"]
                if len(val) > 3 and not any(w in val.lower() for w in skip):
                    return val.title()
        return None

    # ────────────────────────────────────────────────
    # LEGACY EXTRACTORS (kept for backward compat)
    # ────────────────────────────────────────────────

    def _extract_ssc_lc(self, text: str) -> Dict[str, Any]:
        """Legacy SSC LC extractor — redirects to strict."""
        return self._extract_school_lc_strict(text)

    def _extract_hsc_lc(self, text: str) -> Dict[str, Any]:
        """Legacy HSC LC extractor — redirects to strict."""
        return self._extract_college_lc_strict(text)

    def _extract_pan(self, text: str) -> Dict[str, Any]:
        extracted = {}
        m = re.search(r"[A-Z]{5}\d{4}[A-Z]", text)
        if m:
            extracted["pan_number"] = m.group(0)
        extracted["name"] = self._extract_name(text)
        return extracted

    def _extract_jee(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text), "document_category": "entrance"}
        m_app = re.search(r"(?:application\s*no|reg\s*no|registration)\s*[':.\s-]*([A-Za-z0-9]{5,})", text, re.I)
        if m_app:
            extracted["application_no"] = m_app.group(1)
        m_pctl = re.search(r"(?:percentile|%ile)\s*[':.\s-]*(\d{1,3}(?:\.\d{1,4})?)", text, re.I)
        if m_pctl:
            extracted["percentile"] = m_pctl.group(1)
        m_air = re.search(r"(?:air|all india rank|rank)\s*[':.\s-]*(\d{1,6})", text, re.I)
        if m_air:
            extracted["air_rank"] = m_air.group(1)
        return extracted

    def _extract_cet(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text), "document_category": "entrance"}
        m_app = re.search(r"(?:application\s*no|reg\s*no|seat\s*no)\s*[':.\s-]*([A-Za-z0-9]{5,})", text, re.I)
        if m_app:
            extracted["application_no"] = m_app.group(1)
        m_score = re.search(r"(?:score|marks\s*obtained|total\s*marks)\s*[':.\s-]*(\d{1,3}(?:\.\d{1,2})?)", text, re.I)
        if m_score:
            extracted["score"] = m_score.group(1)
        m_rank = re.search(r"(?:rank|merit)\s*[':.\s-]*(\d{1,6})", text, re.I)
        if m_rank:
            extracted["rank"] = m_rank.group(1)
        return extracted

    def _extract_caste(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text)}
        m_caste = re.search(r"(?:caste|community|category)\s*[':.\s-]*([A-Za-z][A-Za-z\s]{2,40})", text, re.I)
        if m_caste:
            extracted["caste"] = m_caste.group(1).strip()
        m_cat = re.search(r"(?:category|reservation)\s*[':.\s-]*(SC|ST|OBC|VJ|NT|SBC|EWS|General|Open)", text, re.I)
        if m_cat:
            extracted["category"] = m_cat.group(1).upper()
        m_date = re.search(r"(?:date|issued|valid)\s*[':.\s-]*(\d{2}[/-]\d{2}[/-]\d{4})", text, re.I)
        if m_date:
            extracted["issue_date"] = m_date.group(1)
        return extracted

    def _extract_income(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text)}
        m_inc = re.search(r"(?:income|annual\s*income|total\s*income)\s*[':.\s-]*[rsRS]*\.?\s?(\d[\d,]{3,})", text, re.I)
        if m_inc:
            extracted["annual_income"] = m_inc.group(1)
        return extracted

    def _extract_domicile(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text)}
        m_state = re.search(r"(?:state|place of birth|resident)\s*[':.\s-]*([A-Za-z][A-Za-z\s]{2,40})", text, re.I)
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
        m_period = re.search(r"(?:period|duration|gap)\s*[':.\s-]*(\d+\s*(?:year|month|yr))", text, re.I)
        if m_period:
            extracted["gap_period"] = m_period.group(1)
        m_reason = re.search(r"(?:reason|cause|purpose)\s*[':.\s-]*([A-Za-z][A-Za-z\s]{5,100})", text, re.I)
        if m_reason:
            extracted["reason"] = m_reason.group(1).strip()
        return extracted

    def _extract_allotment(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text), "document_category": "admission"}
        m_college = re.search(r"(?:college|institute|institution)\s*[':.\s-]*([A-Za-z][A-Za-z\s]{3,60})", text, re.I)
        if m_college:
            extracted["allotted_college"] = m_college.group(1).strip()
        m_branch = re.search(r"(?:branch|program|course)\s*[':.\s-]*([A-Za-z][A-Za-z\s]{2,40})", text, re.I)
        if m_branch:
            extracted["allotted_branch"] = m_branch.group(1).strip()
        return extracted

    def _extract_admission_letter(self, text: str) -> Dict[str, Any]:
        return {"name": self._extract_name(text), "document_category": "admission"}

    def _extract_fee(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text)}
        m_amt = re.search(r"(?:amount|fee|paid|total)\s*[':.\s-]*[rsRS]*\.?\s?(\d[\d,]{3,})", text, re.I)
        if m_amt:
            extracted["amount"] = m_amt.group(1)
        return extracted

    def _extract_ews(self, text: str) -> Dict[str, Any]:
        extracted = {"name": self._extract_name(text)}
        m_inc = re.search(r"(?:income|annual|family)\s*[':.\s-]*[rsRS]*\.?\s?(\d[\d,]{3,})", text, re.I)
        if m_inc:
            extracted["annual_income"] = m_inc.group(1)
        return extracted

    def _extract_generic(self, text: str) -> Dict[str, Any]:
        return {
            "name": self._extract_name(text),
            "dates_found": re.findall(r"\b\d{2}[/-]\d{2}[/-]\d{4}\b", text)[:3],
        }


document_extractor = DocumentExtractor()
