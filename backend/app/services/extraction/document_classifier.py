"""
Document Classifier Service — auto-classifies uploaded documents into Indian
engineering admission document types using OCR text, filename, and embeddings.

Supported document types for engineering admission:
  - ssc_marksheet, ssc_passing
  - hsc_marksheet, hsc_passing
  - diploma_marksheet
  - transfer_certificate, leaving_certificate, migration_certificate
  - jee_scorecard, mht_cet_scorecard, cet_rank_card
  - merit_list, cap_allotment, admission_letter
  - aadhaar, pan_card, passport, driving_license
  - caste_certificate, caste_validity, income_certificate
  - ews_certificate, domicile, nationality, minority, gap
  - photograph, signature, fee_receipt
  - anti_ragging, undertaking, medical_certificate
  - bonafide
"""

import re
import logging
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# All Indian engineering admission document types
DOCUMENT_TYPES = {
    # Academic
    "ssc_marksheet": ["ssc", "10th", "10th marksheet", "matric", "secondary school certificate", "class x", "matriculation"],
    "ssc_passing": ["ssc passing", "10th passing", "secondary school passing"],
    "hsc_marksheet": ["hsc", "12th", "12th marksheet", "intermediate", "higher secondary", "class xii", "hsc marksheet"],
    "hsc_passing": ["hsc passing", "12th passing", "higher secondary passing"],
    "diploma_marksheet": ["diploma", "polytechnic", "diploma marksheet", "diploma engineering"],
    "transfer_certificate": ["transfer certificate", "tc"],
    "leaving_certificate": ["leaving certificate", "lc"],
    "ssc_leaving_certificate": ["ssc leaving certificate", "ssc lc", "school leaving certificate", "leaving certificate school"],
    "hsc_leaving_certificate": ["hsc leaving certificate", "hsc lc", "college leaving certificate", "junior college leaving certificate", "leaving certificate college"],
    "migration_certificate": ["migration", "migration certificate"],
    "bonafide": ["bonafide", "bonafide certificate", "study certificate"],

    # Entrance exam
    "jee_scorecard": ["jee", "jee main", "jee advanced", "joint entrance examination"],
    "mht_cet_scorecard": ["cet", "mht cet", "mhtcet", "common entrance test", "cet scorecard"],
    "cet_rank_card": ["cet rank", "rank card", "cet merit"],
    "merit_list": ["merit list", "merit scorecard", "merit rank"],
    "cap_allotment": ["cap", "allotment letter", "cap allotment", "seat allotment"],
    "admission_letter": ["admission letter", "admission order", "admit card", "admission confirmation"],

    # Identity
    "aadhaar": ["aadhaar", "aadhar", "uid", "aaadhaar", "aadhaar card"],
    "pan_card": ["pan", "pan card", "permanent account number"],
    "passport": ["passport"],
    "driving_license": ["driving license", "driving licence", "dl"],

    # Category
    "caste_certificate": ["caste", "caste certificate", "jati"],
    "caste_validity": ["caste validity", "validity certificate"],
    "income_certificate": ["income certificate", "income", "annual income"],
    "ews_certificate": ["ews", "economically weaker", "ews certificate"],
    "domicile": ["domicile", "domicile certificate", "residence certificate"],
    "nationality": ["nationality", "nationality certificate", "citizenship"],
    "minority": ["minority", "minority certificate"],
    "gap_certificate": ["gap", "gap certificate", "break in study"],

    # Other
    "photograph": ["photograph", "photo", "passport photo", "passport size"],
    "signature": ["signature", "sign"],
    "fee_receipt": ["fee receipt", "payment receipt", "fee paid", "challan"],
    "anti_ragging": ["anti ragging", "anti-ragging", "ragging affidavit"],
    "undertaking": ["undertaking", "undertaking form", "self declaration"],
    "medical_certificate": ["medical", "medical certificate", "fitness certificate", "health certificate"],
}

# Reverse mapping: normalized type name -> display name
TYPE_DISPLAY_NAMES = {
    "ssc_marksheet": "SSC Marksheet (10th)",
    "ssc_passing": "SSC Passing Certificate",
    "hsc_marksheet": "HSC Marksheet (12th)",
    "hsc_passing": "HSC Passing Certificate",
    "diploma_marksheet": "Diploma Marksheet",
    "transfer_certificate": "Transfer Certificate (TC)",
    "leaving_certificate": "Leaving Certificate (LC)",
    "ssc_leaving_certificate": "SSC School Leaving Certificate",
    "hsc_leaving_certificate": "HSC Junior College Leaving Certificate",
    "migration_certificate": "Migration Certificate",
    "bonafide": "Bonafide Certificate",
    "jee_scorecard": "JEE Main Scorecard",
    "mht_cet_scorecard": "MHT-CET Scorecard",
    "cet_rank_card": "CET Rank Card",
    "merit_list": "Merit List / Scorecard",
    "cap_allotment": "CAP Allotment Letter",
    "admission_letter": "Admission Allotment Letter",
    "aadhaar": "Aadhaar Card",
    "pan_card": "PAN Card",
    "passport": "Passport",
    "driving_license": "Driving License",
    "caste_certificate": "Caste Certificate",
    "caste_validity": "Caste Validity Certificate",
    "income_certificate": "Income Certificate",
    "ews_certificate": "EWS Certificate",
    "domicile": "Domicile Certificate",
    "nationality": "Nationality Certificate",
    "minority": "Minority Certificate",
    "gap_certificate": "Gap Certificate",
    "photograph": "Passport Size Photograph",
    "signature": "Signature",
    "fee_receipt": "Fee Receipt",
    "anti_ragging": "Anti-Ragging Affidavit",
    "undertaking": "Undertaking Form",
    "medical_certificate": "Medical Certificate",
}

# Required documents based on admission category
REQUIRED_DOCUMENTS = {
    "general": [
        "ssc_marksheet", "hsc_marksheet",
        "jee_scorecard", "mht_cet_scorecard",
        "aadhaar", "domicile",
        "photograph", "signature",
        "anti_ragging", "undertaking",
        "fee_receipt", "medical_certificate",
    ],
    "obc": [
        "ssc_marksheet", "hsc_marksheet",
        "jee_scorecard", "mht_cet_scorecard",
        "aadhaar", "domicile",
        "caste_certificate", "caste_validity",
        "income_certificate",
        "photograph", "signature",
        "anti_ragging", "undertaking",
        "fee_receipt", "medical_certificate",
    ],
    "sc_st": [
        "ssc_marksheet", "hsc_marksheet",
        "jee_scorecard", "mht_cet_scorecard",
        "aadhaar", "domicile",
        "caste_certificate",
        "photograph", "signature",
        "anti_ragging", "undertaking",
        "fee_receipt", "medical_certificate",
    ],
    "ews": [
        "ssc_marksheet", "hsc_marksheet",
        "jee_scorecard", "mht_cet_scorecard",
        "aadhaar", "domicile",
        "ews_certificate", "income_certificate",
        "photograph", "signature",
        "anti_ragging", "undertaking",
        "fee_receipt", "medical_certificate",
    ],
    "lateral": [
        "ssc_marksheet", "diploma_marksheet",
        "aadhaar", "domicile",
        "photograph", "signature",
        "anti_ragging", "undertaking",
        "fee_receipt", "medical_certificate",
    ],
    "nri": [
        "ssc_marksheet", "hsc_marksheet",
        "jee_scorecard",
        "passport", "aadhaar",
        "photograph", "signature",
        "fee_receipt", "medical_certificate",
    ],
}


class DocumentClassifier:
    """Classifies uploaded documents into Indian engineering admission document types."""

    def classify_by_filename(self, filename: str) -> Tuple[Optional[str], float]:
        """Classify document by its filename."""
        if not filename:
            return None, 0.0
        name_lower = filename.lower().replace("_", " ").replace("-", " ")

        # Sort all (keyword, doc_type) pairs by keyword length descending
        all_kw = []
        for doc_type, keywords in DOCUMENT_TYPES.items():
            for kw in keywords:
                all_kw.append((kw, doc_type))
        all_kw.sort(key=lambda x: len(x[0]), reverse=True)

        for kw, doc_type in all_kw:
            if kw in name_lower:
                return doc_type, 0.7
        return None, 0.0

    def classify_by_ocr_text(self, ocr_text: str) -> Tuple[Optional[str], float, Dict[str, float]]:
        """Classify document by OCR text content with multi-category scoring."""
        if not ocr_text:
            return None, 0.0, {}

        text_lower = ocr_text.lower()
        scores: Dict[str, float] = {}

        for doc_type, keywords in DOCUMENT_TYPES.items():
            score = 0.0
            match_count = 0
            for kw in keywords:
                count = text_lower.count(kw)
                if count > 0:
                    match_count += count
                    score += 0.15 * count

            # Specific patterns for each type
            doc_patterns = {
                "ssc_marksheet": [r"\b10th?\b", r"\bssc\b", r"\bmatric\b", r"\bsecondary school\b"],
                "hsc_marksheet": [r"\b12th?\b", r"\bhsc\b", r"\bintermediate\b", r"\bhigher secondary\b"],
                "jee_scorecard": [r"\bjee main\b", r"\bpercentile\b", r"\bair\b", r"\bapplication no\b"],
                "mht_cet_scorecard": [r"\bcet\b", r"\bcommon entrance\b", r"\bpercentile\b", r"\bscore\b"],
                "aadhaar": [r"\b\d{4}\s?\d{4}\s?\d{4}\b", r"\baadhaar\b", r"\buidai\b"],
                "pan_card": [r"[A-Z]{5}\d{4}[A-Z]", r"\bpan\b", r"\bincome tax\b"],
                "caste_certificate": [r"\bcaste\b", r"\bjati\b", r"\bcommunity\b", r"\bcategory\b"],
                "income_certificate": [r"\bincome\b", r"\bannual\b", r"\brs\.?\s?\d", r"\bsalary\b"],
                "domicile": [r"\bdomicile\b", r"\bresidence\b", r"\bnative\b", r"\bpermanent\b"],
                "transfer_certificate": [r"\btransfer\b", r"\btc\b", r"\bschool leaving\b"],
                "leaving_certificate": [r"\bleaving certificate\b", r"\blc\b"],
                "ssc_leaving_certificate": [r"\bssc\b", r"\b10th\b", r"\bschool leaving\b", r"\bleaving certificate\b", r"\blc\b"],
                "hsc_leaving_certificate": [r"\bhsc\b", r"\b12th\b", r"\bcollege leaving\b", r"\bleaving certificate\b", r"\blc\b"],
                "migration_certificate": [r"\bmigration\b", r"\bboard\b", r"\buniversity\b"],
                "cap_allotment": [r"\bcap\b", r"\ballot\w+\b", r"\bseat\b", r"\bcollege\b"],
                "admission_letter": [r"\badmission\b", r"\bcongratulations\b", r"\benrolled\b", r"\bprogram\b"],
                "fee_receipt": [r"\bfee\b", r"\bpaid\b", r"\breceipt\b", r"\bamount\b", r"\bchallan\b"],
                "medical_certificate": [r"\bmedical\b", r"\bfitness\b", r"\bhealth\b", r"\bdoctor\b"],
                "gap_certificate": [r"\bgap\b", r"\bbreak\b", r"\bstudy\b", r"\binterruption\b"],
                "anti_ragging": [r"\bragging\b", r"\baffidavit\b", r"\bundertaking\b", r"\bdiscipline\b"],
                "nationality": [r"\bnationality\b", r"\bcitizen\b", r"\bindian\b"],
                "minority": [r"\bminority\b", r"\bmuslim\b", r"\bchristian\b", r"\bsikh\b", r"\bbuddhist\b", r"\bjain\b"],
                "ews_certificate": [r"\bews\b", r"\beconomically\b", r"\bweaker\b"],
                "bonafide": [r"\bbonafide\b", r"\bbona fide\b", r"\bstudy\b"],
                "photograph": [r"\bphoto\b", r"\bphotograph\b"],
                "signature": [r"\bsignature\b", r"\bsign\b"],
            }

            if doc_type in doc_patterns:
                for pat in doc_patterns[doc_type]:
                    if re.search(pat, text_lower):
                        score += 0.2

            if match_count > 0:
                scores[doc_type] = min(score, 1.0)

        if not scores:
            return None, 0.0, {}

        best = max(scores, key=scores.get)
        return best, scores[best], scores

    def classify(self, ocr_text: str, filename: str = "") -> Tuple[str, float, str]:
        """Classify document using filename and robust rule-based OCR signals."""
        # 1. Classify by filename first (very high confidence if matched)
        type_by_name, name_conf = self.classify_by_filename(filename)
        if type_by_name and name_conf > 0.6:
            return type_by_name, name_conf, TYPE_DISPLAY_NAMES.get(type_by_name, type_by_name)

        if not ocr_text:
            return "unknown", 0.0, "Unknown Document"

        text_lower = ocr_text.lower()

        # 2. Rule-based classification (highest priority)
        
        # Aadhaar
        if re.search(r"\b\d{4}\s?\d{4}\s?\d{4}\b", text_lower) or any(w in text_lower for w in ["uidai", "unique identification", "enrolment no"]):
            return "aadhaar", 0.95, TYPE_DISPLAY_NAMES["aadhaar"]
            
        # PAN Card
        if re.search(r"\b[A-Z]{5}\d{4}[A-Z]\b", text_lower) or "permanent account number" in text_lower:
            return "pan_card", 0.95, TYPE_DISPLAY_NAMES["pan_card"]

        # Leaving Certificate Disambiguation
        is_lc = any(pat in text_lower for pat in ["leaving certificate", "school leaving", "college leaving", "transfer certificate", "leaving school", "leaving college"])
        
        # If it's a leaving certificate, determine if it is SSC or HSC
        if is_lc:
            # Check for HSC indicators
            is_hsc = any(w in text_lower for w in ["hsc", "12th", "junior college", "college leaving", "higher secondary", "college"])
            if is_hsc:
                return "hsc_leaving_certificate", 0.90, TYPE_DISPLAY_NAMES["hsc_leaving_certificate"]
            
            # Check for SSC indicators
            is_ssc = any(w in text_lower for w in ["ssc", "10th", "school leaving", "secondary school", "school"])
            if is_ssc:
                return "ssc_leaving_certificate", 0.90, TYPE_DISPLAY_NAMES["ssc_leaving_certificate"]
                
            return "leaving_certificate", 0.80, TYPE_DISPLAY_NAMES["leaving_certificate"]

        # Marksheets
        is_marksheet = any(w in text_lower for w in ["marksheet", "statement of marks", "marks obtained", "passing certificate", "passing cert"])
        if is_marksheet:
            # Check for HSC
            if any(w in text_lower for w in ["hsc", "12th", "higher secondary", "intermediate", "class xii"]):
                return "hsc_marksheet", 0.90, TYPE_DISPLAY_NAMES["hsc_marksheet"]
            # Check for Diploma
            if any(w in text_lower for w in ["diploma", "polytechnic"]):
                return "diploma_marksheet", 0.90, TYPE_DISPLAY_NAMES["diploma_marksheet"]
            # Default to SSC marksheet
            return "ssc_marksheet", 0.90, TYPE_DISPLAY_NAMES["ssc_marksheet"]

        # JEE / CET Scorecards
        if any(w in text_lower for w in ["jee main", "jee advanced", "joint entrance"]):
            return "jee_scorecard", 0.90, TYPE_DISPLAY_NAMES["jee_scorecard"]
        if any(w in text_lower for w in ["mht cet", "mhtcet", "common entrance test"]):
            return "mht_cet_scorecard", 0.90, TYPE_DISPLAY_NAMES["mht_cet_scorecard"]

        # Caste Validity
        if "validity certificate" in text_lower or "caste validity" in text_lower:
            return "caste_validity", 0.90, TYPE_DISPLAY_NAMES["caste_validity"]

        # Caste Certificate (if not validity, and has caste keywords)
        if any(w in text_lower for w in ["caste certificate", "jati praman", "belong to the"]):
            return "caste_certificate", 0.85, TYPE_DISPLAY_NAMES["caste_certificate"]

        # Income Certificate
        if any(w in text_lower for w in ["income certificate", "annual income", "tahsildar"]):
            return "income_certificate", 0.85, TYPE_DISPLAY_NAMES["income_certificate"]

        # Domicile
        if any(w in text_lower for w in ["domicile certificate", "resident of"]):
            return "domicile", 0.85, TYPE_DISPLAY_NAMES["domicile"]

        # EWS Certificate
        if "ews certificate" in text_lower or ("economically weaker" in text_lower and "certificate" in text_lower):
            return "ews_certificate", 0.90, TYPE_DISPLAY_NAMES["ews_certificate"]

        # 3. Fallback to scoring method if rules don't match
        type_by_ocr, ocr_conf, all_scores = self.classify_by_ocr_text(ocr_text)
        if type_by_ocr and ocr_conf > 0.3:
            return type_by_ocr, ocr_conf, TYPE_DISPLAY_NAMES.get(type_by_ocr, type_by_ocr)

        return "unknown", 0.0, "Unknown Document"


class DocumentChecklist:
    """Tracks which required documents are uploaded, missing, pending."""

    def __init__(self):
        self.classifier = DocumentClassifier()

    def get_required_docs(self, category: str = "general") -> List[str]:
        return REQUIRED_DOCUMENTS.get(category, REQUIRED_DOCUMENTS["general"])

    def compute_checklist(self, uploaded_types: List[str], category: str = "general") -> List[Dict]:
        """Compute checklist status for required documents."""
        required = self.get_required_docs(category)
        uploaded_set = set(uploaded_types)
        checklist = []

        for doc_type in required:
            display = TYPE_DISPLAY_NAMES.get(doc_type, doc_type)
            if doc_type in uploaded_set:
                checklist.append({
                    "type": doc_type,
                    "display_name": display,
                    "status": "uploaded",
                    "icon": "check",
                })
            else:
                checklist.append({
                    "type": doc_type,
                    "display_name": display,
                    "status": "missing",
                    "icon": "x",
                })

        return checklist

    def get_missing_docs(self, uploaded_types: List[str], category: str = "general") -> List[str]:
        required = self.get_required_docs(category)
        uploaded_set = set(uploaded_types)
        return [t for t in required if t not in uploaded_set]

    def get_completion_percentage(self, uploaded_types: List[str], category: str = "general") -> int:
        required = self.get_required_docs(category)
        if not required:
            return 0
        uploaded_set = set(uploaded_types)
        count = sum(1 for t in required if t in uploaded_set)
        return int(round(100 * count / len(required)))


document_classifier = DocumentClassifier()
document_checklist = DocumentChecklist()


# ──────────────────────────────────────────────
# Document-Type Validation for Upload Pipeline
# ──────────────────────────────────────────────

EXPECTED_TO_CANONICAL = {
    "aadhaar": "aadhaar",
    "ssc_leaving_certificate": "lc",
    "hsc_leaving_certificate": "lc",
    "leaving_certificate": "lc",
    "school_leaving_certificate": "lc",
    "college_leaving_certificate": "lc",
    "lc": "lc",
    "ssc_marksheet": "ssc_result",
    "ssc_result": "ssc_result",
    "hsc_marksheet": "hsc_result",
    "hsc_result": "hsc_result",
}

CANONICAL_DISPLAY_NAMES = {
    "aadhaar": "Aadhaar Card",
    "lc": "Leaving Certificate",
    "ssc_result": "SSC Result (10th)",
    "hsc_result": "HSC Result (12th)",
}

MIN_THRESHOLDS = {
    "aadhaar": 2,
    "lc": 2,
    "ssc_result": 3,
    "hsc_result": 3,
}


def score_ocr_text(ocr_text: str) -> Dict[str, int]:
    """Compute type match scores based on signature keywords and patterns."""
    text_lower = (ocr_text or "").lower()
    scores = {
        "aadhaar": 0,
        "lc": 0,
        "ssc_result": 0,
        "hsc_result": 0,
    }

    # --- Aadhaar scoring ---
    if re.search(r"\b\d{4}\s?\d{4}\s?\d{4}\b", text_lower):
        scores["aadhaar"] += 2
    aadhaar_keywords = [
        "unique identification authority of india",
        "government of india",
        "aadhaar",
        "aadhar",
        "uidai",
        "enrolment no",
        "enrollment no"
    ]
    for kw in aadhaar_keywords:
        if kw in text_lower:
            scores["aadhaar"] += 1

    # --- LC scoring ---
    lc_keywords = [
        "leaving certificate",
        "school leaving",
        "college leaving",
        "transfer certificate",
        "general register",
        "g.r. no",
        "g.r.no",
        "bonafide",
        "conduct",
        "progress",
        "reason of leaving",
        "reason for leaving",
        "date of admission",
        "pupil in full",
        "name of the pupil"
    ]
    for kw in lc_keywords:
        if kw in text_lower:
            scores["lc"] += 1

    # --- SSC/HSC Result sharing keywords ---
    board_keywords = [
        "statement of marks",
        "marksheet",
        "passing certificate",
        "seat no",
        "seat number",
        "centre no",
        "centre number",
        "marks obtained",
        "obtained marks"
    ]
    for kw in board_keywords:
        if kw in text_lower:
            scores["ssc_result"] += 1
            scores["hsc_result"] += 1

    # --- SSC Result specific discriminators ---
    if re.search(r"(?<!higher\s)secondary school certificate", text_lower):
        scores["ssc_result"] += 3
    if re.search(r"\bssc\b", text_lower) or re.search(r"s\.?\s*s\.?\s*c\.?", text_lower):
        scores["ssc_result"] += 3
    if re.search(r"\b(std\s*:\s*x|class\s+x|10th)\b", text_lower):
        scores["ssc_result"] += 2
    if re.search(r"\bmatric\b", text_lower):
        scores["ssc_result"] += 2
    if "year of exam (main)" in text_lower:
        scores["ssc_result"] += 2
    if "dist.&school no" in text_lower or "dist. & school no" in text_lower:
        scores["ssc_result"] += 2

    # --- HSC Result specific discriminators ---
    if "higher secondary certificate" in text_lower:
        scores["hsc_result"] += 3
    if re.search(r"\bhsc\b", text_lower) or re.search(r"h\.?\s*s\.?\s*c\.?", text_lower):
        scores["hsc_result"] += 3
    if re.search(r"\b(std\s*:\s*xii|class\s+xii|12th)\b", text_lower):
        scores["hsc_result"] += 2
    if re.search(r"\bstream\b", text_lower):
        scores["hsc_result"] += 2
    if "month&year" in text_lower or "month & year" in text_lower:
        scores["hsc_result"] += 2
    if "dist.&hr.sec" in text_lower or "dist. & hr. sec" in text_lower:
        scores["hsc_result"] += 2

    return scores


def validate_uploaded_document_type(ocr_text: str, expected_type: str) -> Tuple[bool, str, str]:
    """Validate if the OCR text matches the expected section type.

    Returns:
        (is_valid, detected_type, error_message)
    """
    if not expected_type:
        return True, "unknown", ""

    canonical_expected = EXPECTED_TO_CANONICAL.get(expected_type)
    if not canonical_expected:
        # Not a document type we actively validate in the pipeline
        return True, expected_type, ""

    scores = score_ocr_text(ocr_text)
    max_score = max(scores.values())

    if max_score == 0:
        return False, "unknown", "Couldn't verify this document, please upload a clearer copy."

    best_types = [t for t, s in scores.items() if s == max_score]

    # Handle ties: prefer expected type if it is among the highest scorers
    if canonical_expected in best_types:
        detected_type = canonical_expected
    else:
        detected_type = best_types[0]

    # Validate against minimum threshold
    if scores[detected_type] < MIN_THRESHOLDS[detected_type]:
        return False, "unknown", "Couldn't verify this document, please upload a clearer copy."

    # Validate correct document section mapping
    if detected_type != canonical_expected:
        detected_display = CANONICAL_DISPLAY_NAMES.get(detected_type, detected_type)
        expected_display = CANONICAL_DISPLAY_NAMES.get(canonical_expected, expected_type)
        return False, detected_type, f"Uploaded document detected as {detected_display} but expected {expected_display}. Please upload the correct document."

    return True, detected_type, ""

