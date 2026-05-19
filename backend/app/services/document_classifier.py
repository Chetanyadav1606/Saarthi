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
    "transfer_certificate": ["transfer certificate", "tc", "school leaving"],
    "leaving_certificate": ["leaving certificate", "lc"],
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

        for doc_type, keywords in DOCUMENT_TYPES.items():
            for kw in keywords:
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
        """Classify document using all available signals."""
        type_by_name, name_conf = self.classify_by_filename(filename)
        type_by_ocr, ocr_conf, all_scores = self.classify_by_ocr_text(ocr_text)

        if type_by_name and name_conf > 0.6:
            return type_by_name, name_conf, TYPE_DISPLAY_NAMES.get(type_by_name, type_by_name)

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
