"""
Test script: Process sample PDFs through Tesseract OCR pipeline (v2 — improved).

Improvements over v1:
  - Multi-strategy OCR: runs both raw and enhanced preprocessing, picks best result
  - Better document classification: properly distinguishes LC vs Marksheet
  - Smarter field extraction with fallback patterns
  - Comprehensive OCR error correction for Indian documents
  - Higher DPI (300) for clearer text

Usage:
    python test_sample_docs.py
"""

import sys
import os
import json
import re
from pathlib import Path

# Reconfigure stdout/stderr to UTF-8
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except AttributeError:
    pass

# ─── Tesseract Configuration ───────────────────────────────────────────────────
import pytesseract

TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if os.path.exists(TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH
    print(f"✓ Tesseract found: {TESSERACT_PATH}")
else:
    print("⚠ Tesseract not found at default path, relying on system PATH")

try:
    ver = pytesseract.get_tesseract_version()
    print(f"✓ Tesseract version: {ver}")
except Exception as e:
    print(f"✗ Tesseract error: {e}")
    sys.exit(1)

# ─── Imports ────────────────────────────────────────────────────────────────────
import fitz  # PyMuPDF
import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance
import io

# Check available languages
try:
    langs = pytesseract.get_languages()
    print(f"✓ Available languages: {', '.join(langs)}")
    OCR_LANG = "eng+hin" if "hin" in langs else "eng"
    print(f"  Using: {OCR_LANG}")
except Exception:
    OCR_LANG = "eng"


# ═══════════════════════════════════════════════════════════════════════════════
# PDF → Image Conversion
# ═══════════════════════════════════════════════════════════════════════════════

def pdf_to_images(pdf_path: str, dpi: int = 300) -> list:
    """Convert PDF pages to PIL Images using PyMuPDF at specified DPI."""
    doc = fitz.open(pdf_path)
    images = []
    for page in doc:
        pix = page.get_pixmap(dpi=dpi)
        img_data = pix.tobytes("png")
        images.append(Image.open(io.BytesIO(img_data)))
    doc.close()
    return images


# ═══════════════════════════════════════════════════════════════════════════════
# Multi-Strategy Image Preprocessing
# ═══════════════════════════════════════════════════════════════════════════════

def preprocess_strategy_raw(image: Image.Image) -> Image.Image:
    """Strategy 1: Minimal preprocessing — just grayscale + sharpen."""
    gray = image.convert("L")
    # Mild sharpen
    enhanced = ImageEnhance.Sharpness(gray).enhance(1.5)
    enhanced = ImageEnhance.Contrast(enhanced).enhance(1.3)
    return enhanced


def preprocess_strategy_adaptive(image: Image.Image) -> Image.Image:
    """Strategy 2: Adaptive threshold for varied-quality scans."""
    cv_img = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
    # Lighter denoising to preserve detail
    denoised = cv2.fastNlMeansDenoising(gray, h=8)
    # CLAHE for better contrast
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)
    # Otsu's thresholding (works better than adaptive for many Indian docs)
    _, thresh = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return Image.fromarray(thresh)


def preprocess_strategy_enhanced(image: Image.Image) -> Image.Image:
    """Strategy 3: Heavy enhancement for low-contrast/watermarked docs."""
    cv_img = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
    # Strong CLAHE
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    denoised = cv2.fastNlMeansDenoising(enhanced, h=12)
    # Adaptive thresholding
    thresh = cv2.adaptiveThreshold(
        denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY, 21, 5
    )
    return Image.fromarray(thresh)


def run_ocr_on_image(pil_image: Image.Image, config: str = '--psm 6 --oem 3') -> tuple:
    """Run Tesseract on a PIL image. Returns (text, confidence)."""
    text = pytesseract.image_to_string(pil_image, lang=OCR_LANG, config=config)
    data = pytesseract.image_to_data(pil_image, output_type=pytesseract.Output.DICT, config=config)
    confidences = [int(c) for c in data['conf'] if int(c) > 0]
    avg_conf = (np.mean(confidences) / 100.0) if confidences else 0.0
    return text.strip(), float(avg_conf)


def multi_strategy_ocr(image: Image.Image) -> tuple:
    """
    Run OCR with multiple preprocessing strategies, return the best result.
    Best = highest confidence + most extracted text.
    """
    strategies = [
        ("raw", preprocess_strategy_raw),
        ("adaptive", preprocess_strategy_adaptive),
        ("enhanced", preprocess_strategy_enhanced),
    ]

    best_text = ""
    best_conf = 0.0
    best_strategy = ""

    for name, preprocessor in strategies:
        try:
            processed = preprocessor(image)
            text, conf = run_ocr_on_image(processed)
            # Score = confidence × text_length (normalized)
            score = conf * min(len(text) / 200.0, 1.0)
            if score > best_conf * min(len(best_text) / 200.0, 1.0):
                best_text = text
                best_conf = conf
                best_strategy = name
        except Exception as e:
            pass

    return best_text, best_conf, best_strategy


# ═══════════════════════════════════════════════════════════════════════════════
# OCR Text Cleaning & Error Correction
# ═══════════════════════════════════════════════════════════════════════════════

def clean_ocr_text(text: str) -> str:
    """Clean and correct common OCR errors in Indian documents."""
    if not text:
        return ""

    cleaned = text

    # Fix common character misreads
    ocr_fixes = [
        (r"\bNarne\b", "Name"),
        (r"\bSchoo!\b", "School"),
        (r"\bCertif[il!1]cate\b", "Certificate"),
        (r"\bCerti\s*ficate\b", "Certificate"),
        (r"\bLeav\s*ing\b", "Leaving"),
        (r"\bSecond\s*ary\b", "Secondary"),
        (r"\bExam\s*ination\b", "Examination"),
        (r"\bMaha\s*rashtra\b", "Maharashtra"),
        (r"\bGovernm\s*ent\b", "Government"),
        (r"\bNation\s*ality\b", "Nationality"),
        (r"\bRelig\s*ion\b", "Religion"),
        (r"\b[Il1]ndian\b", "Indian"),
        (r"\b[Il1]ndia\b", "India"),
        (r"\bH[il1]ndu\b", "Hindu"),
        (r"\bBuddh[il1]st\b", "Buddhist"),
        (r"\bUn[il1]que\b", "Unique"),
        (r"\bAadhaa?r\b", "Aadhaar"),
        (r"\bAadhar\b", "Aadhaar"),
        (r"\bNa[lt]iona[lt]ity\b", "Nationality"),
        (r"\bBirth\s*Date\b", "Birth Date"),
        (r"\bDate\s*of\s*Birth\b", "Date of Birth"),
        (r"\bLeaving\s*Certi\s*ficate\b", "Leaving Certificate"),
        (r"\bSchool\s*Leaving\b", "School Leaving"),
    ]

    for pattern, replacement in ocr_fixes:
        cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)

    # Fix multiple spaces
    cleaned = re.sub(r' {2,}', ' ', cleaned)
    # Fix spacing around colons
    cleaned = re.sub(r'\s*:\s*', ': ', cleaned)

    return cleaned.strip()


# ═══════════════════════════════════════════════════════════════════════════════
# Document Classification (Improved)
# ═══════════════════════════════════════════════════════════════════════════════

DOCUMENT_TYPES = {
    # Leaving Certificates (MUST be checked before marksheets)
    "ssc_leaving_certificate": {
        "keywords": ["ssc leaving", "school leaving certificate", "ssc lc",
                     "secondary school leaving"],
        "patterns": [r"leaving\s*certificate", r"\bssc\b.*\bleaving\b",
                     r"\bschool\s*leaving\b", r"\b10th\b.*\bleaving\b"],
        "filename_hints": ["ssc_lc", "ssc lc", "school leaving", "ssc leaving"],
        "weight": 1.2,  # Higher weight to prefer over marksheet
    },
    "hsc_leaving_certificate": {
        "keywords": ["hsc leaving", "college leaving certificate", "hsc lc",
                     "junior college leaving"],
        "patterns": [r"leaving\s*certificate", r"\bhsc\b.*\bleaving\b",
                     r"\bcollege\s*leaving\b", r"\bjunior\s*college\b.*\bleaving\b",
                     r"\b12th\b.*\bleaving\b"],
        "filename_hints": ["hsc_lc", "hsc lc", "college leaving", "hsc leaving"],
        "weight": 1.2,
    },
    "leaving_certificate": {
        "keywords": ["leaving certificate", "lc"],
        "patterns": [r"leaving\s*certificate", r"\blc\b"],
        "filename_hints": ["leaving", "lc"],
        "weight": 1.0,
    },
    # Marksheets
    "ssc_marksheet": {
        "keywords": ["ssc", "10th", "matric", "secondary school certificate",
                     "class x", "marksheet"],
        "patterns": [r"\b10th?\b", r"\bssc\b", r"\bmatric\b",
                     r"\bsecondary school\b", r"\bmarksheet\b"],
        "filename_hints": ["ssc_mark", "ssc mark", "10th mark"],
        "weight": 1.0,
    },
    "hsc_marksheet": {
        "keywords": ["hsc", "12th", "intermediate", "higher secondary",
                     "class xii", "marksheet"],
        "patterns": [r"\b12th?\b", r"\bhsc\b", r"\bintermediate\b",
                     r"\bhigher secondary\b", r"\bmarksheet\b"],
        "filename_hints": ["hsc_mark", "hsc mark", "12th mark"],
        "weight": 1.0,
    },
    # Identity Documents
    "aadhaar": {
        "keywords": ["aadhaar", "aadhar", "uid", "aadhaar card",
                     "unique identification", "uidai"],
        "patterns": [r"\b\d{4}\s?\d{4}\s?\d{4}\b", r"\baadhaar\b",
                     r"\buidai\b", r"\bunique identification\b",
                     r"\benrolment\b"],
        "filename_hints": ["aadhaar", "aadhar", "uid"],
        "weight": 1.0,
    },
    "pan_card": {
        "keywords": ["pan", "pan card", "permanent account number", "income tax"],
        "patterns": [r"[A-Z]{5}\d{4}[A-Z]", r"\bpan\b", r"\bincome tax\b"],
        "filename_hints": ["pan"],
        "weight": 1.0,
    },
    # Other
    "caste_certificate": {
        "keywords": ["caste", "caste certificate", "jati"],
        "patterns": [r"\bcaste\b", r"\bjati\b", r"\bcommunity\b"],
        "filename_hints": ["caste"],
        "weight": 1.0,
    },
    "income_certificate": {
        "keywords": ["income certificate", "income"],
        "patterns": [r"\bincome\b", r"\bannual\b"],
        "filename_hints": ["income"],
        "weight": 1.0,
    },
    "domicile": {
        "keywords": ["domicile", "domicile certificate"],
        "patterns": [r"\bdomicile\b", r"\bresidence\b"],
        "filename_hints": ["domicile"],
        "weight": 1.0,
    },
    "transfer_certificate": {
        "keywords": ["transfer certificate", "tc"],
        "patterns": [r"\btransfer\b", r"\btc\b"],
        "filename_hints": ["transfer", "tc"],
        "weight": 1.0,
    },
}

TYPE_DISPLAY = {
    "ssc_leaving_certificate": "SSC School Leaving Certificate",
    "hsc_leaving_certificate": "HSC Junior College Leaving Certificate",
    "leaving_certificate": "Leaving Certificate",
    "ssc_marksheet": "SSC Marksheet (10th)",
    "hsc_marksheet": "HSC Marksheet (12th)",
    "aadhaar": "Aadhaar Card",
    "pan_card": "PAN Card",
    "caste_certificate": "Caste Certificate",
    "income_certificate": "Income Certificate",
    "domicile": "Domicile Certificate",
    "transfer_certificate": "Transfer Certificate",
    "unknown": "Unknown Document",
}


def classify_document(ocr_text: str, filename: str = "") -> tuple:
    """
    Classify document using filename hints + OCR text scoring.
    Returns: (doc_type, confidence, display_name)
    """
    # 1) Filename classification — check specific hints first
    if filename:
        name_lower = filename.lower().replace("_", " ").replace("-", " ")
        for doc_type, cfg in DOCUMENT_TYPES.items():
            for hint in cfg.get("filename_hints", []):
                if hint in name_lower:
                    return doc_type, 0.80, TYPE_DISPLAY.get(doc_type, doc_type)

    # 2) OCR text scoring
    if not ocr_text:
        return "unknown", 0.0, "Unknown Document"

    text_lower = ocr_text.lower()
    scores = {}

    for doc_type, cfg in DOCUMENT_TYPES.items():
        score = 0.0
        # Keyword matches
        for kw in cfg["keywords"]:
            count = text_lower.count(kw)
            if count > 0:
                score += 0.12 * count

        # Pattern matches
        for pat in cfg["patterns"]:
            if re.search(pat, text_lower):
                score += 0.18

        # Apply type weight
        score *= cfg.get("weight", 1.0)

        if score > 0:
            scores[doc_type] = min(score, 1.0)

    if not scores:
        return "unknown", 0.0, "Unknown Document"

    # Sort and pick best, but apply disambiguation rules:
    # If both "leaving_certificate" types and "marksheet" types scored,
    # check if "leaving certificate" text is actually present
    sorted_types = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    best = sorted_types[0][0]

    # Disambiguation: if "leaving certificate" is in the text, prefer LC types
    if re.search(r"leaving\s*certificate", text_lower):
        for doc_type, score in sorted_types:
            if "leaving_certificate" in doc_type:
                best = doc_type
                break

    return best, scores[best], TYPE_DISPLAY.get(best, best)


# ═══════════════════════════════════════════════════════════════════════════════
# Structured Field Extraction
# ═══════════════════════════════════════════════════════════════════════════════

BOARD_NAMES = {
    "Maharashtra": ["maharashtra", "msbte", "maha", "mumbai", "pune", "mah"],
    "CBSE": ["cbse", "central board"],
    "ICSE": ["icse", "cisce"],
}


def _extract(text, patterns, group=1, flags=re.I):
    """Helper: try multiple patterns, return first match."""
    for pat in patterns:
        m = re.search(pat, text, flags)
        if m:
            try:
                return m.group(group).strip()
            except IndexError:
                return m.group(0).strip()
    return None


def extract_name(text: str, doc_type: str = None) -> str:
    """Extract person/student name."""
    patterns = [
        r"\b(?:name of the pupil|name of pupil|name of the student|student'?s?\s*name|pupil'?s?\s*name|candidate'?s?\s*name|name of the candidate)\b\s*(?:in\s*full\s*)?[':.\-\s]*([A-Za-z][A-Za-z\s'.]{2,50})",
        r"\b(?:full name|name)\b\s*[':.\-\s]*([A-Za-z][A-Za-z\s'.]{3,50})",
        r"\b(?:shri|smt|mr|mrs|ms|kumari|kumar)\b\s*\.?\s*([A-Za-z][A-Za-z\s'.]{3,50})",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            val = m.group(1).strip().rstrip('.')
            # Clean up any trailing OCR garbage
            val = re.sub(r'\s+[A-Z]{1,2}$', '', val)  # Remove trailing initials
            skip = ["government", "india", "board", "school", "college", "university",
                    "certificate", "leaving", "examination", "secondary", "state",
                    "maharashtra", "born", "birth", "date", "full"]
            if len(val) > 3 and not any(w in val.lower() for w in skip):
                return val.title()

    if doc_type == "aadhaar":
        return None

    # 2. Look for Title Case words (case-sensitive ONLY!)
    title_case_pat = r"\b([A-Z][a-z]+(?:\s[A-Z][a-z]+){1,4})\b"
    matches = re.findall(title_case_pat, text)
    for match in matches:
        val = match.strip()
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


def extract_father_name(text: str, student_name: str = None, doc_type: str = None) -> str:
    patterns = [
        r"\b(?:father'?s?\s*name|pita|father)\b\s*[':.\-\s]*([A-Za-z][A-Za-z\s'.]{3,50})",
        r"\b(?:s/o|son of|d/o|daughter of)\b\s*[':.\-\s]*([A-Za-z][A-Za-z\s'.]{3,50})",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            val = m.group(1).strip().rstrip('.')
            skip = ["school", "college", "board", "certificate", "leaving", "examination", "name", "india", "government", "secondary", "class"]
            if len(val) > 3 and not any(w in val.lower() for w in skip):
                return val.title()

    # Fallback to student name components
    if student_name:
        parts = [p.strip() for p in student_name.split() if p.strip()]
        if len(parts) >= 3:
            if doc_type == "aadhaar":
                return parts[1].title()
            else:
                return parts[-1].title()
    return None


def extract_mother_name(text: str) -> str:
    patterns = [
        r"(?:mother'?s?\s*name|mata|mother)\s*[':.\-\s]*([A-Za-z][A-Za-z\s'.]{3,50})",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            val = m.group(1).strip().rstrip('.')
            skip = ["school", "college", "board", "certificate", "leaving", "examination", "name", "tongue"]
            if len(val) > 3 and not any(w == val.lower() for w in skip):
                return val.title()
    return None


def extract_surname(text: str) -> str:
    m = re.search(r"(?:surname)\s*[':.\-\s]*([A-Za-z][A-Za-z\s'.]{2,30})", text, re.I)
    if m:
        return m.group(1).strip().title()
    return None


def extract_seat_no(text: str) -> str:
    patterns = [
        r"(?:seat\s*no|roll\s*no|index\s*no|registration\s*no|gen\.?\s*reg\.?\s*no|g\.?r\.?\s*no)\s*[':.\-\s]*([A-Za-z0-9]{3,})",
        r"(\d{4,}[A-Z]\d{4,})",
    ]
    return _extract(text, patterns)


def extract_percentage(text: str) -> str:
    patterns = [
        r"(?:percentage|percent|secured|obtained|marks\s*obtained)\s*[':.\-\s]*(\d{1,3}(?:\.\d{1,2})?)\s*%",
        r"(\d{1,3}(?:\.\d{1,2})?)\s*%\s*(?:marks|percentage)",
    ]
    val = _extract(text, patterns)
    if val:
        try:
            pct = float(val)
            if 0 <= pct <= 100:
                return val
        except ValueError:
            pass
    return None


def extract_year(text: str) -> str:
    patterns = [
        r"(?:year|exam\s*year|passing\s*year|academic\s*year|session|month\s*&?\s*year\s*of\s*leaving)\s*[':.\-\s]*((?:march|april|may|june|july|aug|oct|nov|dec)?\s*\d{4})",
        r"\b(20[012]\d)\b",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            year_str = m.group(1).strip()
            yr_m = re.search(r"(20[012]\d)", year_str)
            if yr_m:
                return yr_m.group(1)
    return None


def extract_board(text: str) -> str:
    text_lower = text.lower()
    for board_name, keywords in BOARD_NAMES.items():
        for kw in keywords:
            if kw in text_lower:
                return board_name
    m = re.search(r"(?:board|university)\s*(?:of|:)?\s*([A-Za-z][A-Za-z\s]{2,40})", text, re.I)
    if m:
        return m.group(1).strip().title()[:40]
    return None


def extract_dob(text: str) -> str:
    patterns = [
        r"(?:dob|date of birth|birth\s*date|d\.o\.b|born on|date\s*of\s*birth)\s*[':.\-\s]*(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{4})",
        r"(?:dob|date of birth|birth)\s*[':.\-\s]*(\d{4})",
        # Also try standalone date near "birth" context
        r"birth.*?(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{4})",
    ]
    return _extract(text, patterns)


def extract_gender(text: str) -> str:
    m = re.search(r"\b(Male|Female|Transgender)\b", text, re.I)
    if m:
        return m.group(1).strip().title()
    return None


def extract_nationality(text: str) -> str:
    m = re.search(r"(?:nationality)\s*[':.\-\s]*([A-Za-z]{3,20})", text, re.I)
    if m:
        val = m.group(1).strip().title()
        # Fix common OCR misreads
        if val.lower().startswith("ind") or val.lower().startswith("inp"):
            return "Indian"
        return val
    if re.search(r"\bindian\b", text, re.I):
        return "Indian"
    return None


def extract_religion(text: str) -> str:
    m = re.search(r"(?:religion)\s*[':.\-\s]*([A-Za-z]{3,20})", text, re.I)
    if m:
        val = m.group(1).strip().title()
        # Fix common OCR misreads
        known_religions = {"Hindu": ["hin", "hind"], "Muslim": ["mus", "musl", "islam"],
                           "Christian": ["chr", "christ"], "Buddhist": ["bud", "buddh"],
                           "Sikh": ["sik", "sikh"], "Jain": ["jai", "jain"]}
        val_lower = val.lower()
        for religion, prefixes in known_religions.items():
            if any(val_lower.startswith(p) for p in prefixes):
                return religion
        # Skip garbage values
        if val_lower not in ["race", "tribe", "the", "and", "place"]:
            return val
    return None


def extract_caste(text: str) -> str:
    m = re.search(r"(?:caste|caste\s*&?\s*sub\s*-?\s*caste|category)\s*[':.\-\s]*([A-Za-z0-9][A-Za-z0-9\s/,\-]{2,40})", text, re.I)
    if m:
        return m.group(1).strip().title()
    return None


def extract_school_name(text: str) -> str:
    # Look for school/college name patterns
    schools = re.findall(
        r"\b([A-Za-z0-9][A-Za-z0-9\s.\-']{3,60}\s+(?:School|High\s*School|Academy|Vidyalaya|"
        r"Jr\.?\s*College|Junior\s*College|College|Vidyalay))\b",
        text, re.I
    )
    for s in schools:
        s_lower = s.lower()
        if any(w in s_lower for w in ["board", "leaving", "certificate", "examination", "secondary school certificate"]):
            continue
        return s.strip().title()

    # Try labeled pattern
    m = re.search(r"(?:name of school|school name|studied at|school)\s*[':.\-\s]*([A-Za-z0-9][A-Za-z0-9\s'.\-]{4,80})", text, re.I)
    if m:
        val = m.group(1).strip()
        if not any(w in val.lower() for w in ["leaving", "certificate", "examination"]):
            return val.title()
    return None


def extract_place(text: str) -> str:
    patterns = [
        r"(?:place of birth|birth\s*place|place)\s*[':.\-\s]*([A-Za-z][A-Za-z\s]{2,30})",
        r"(?:taluka|tehsil|district|city|town)\s*[':.\-\s]*([A-Za-z][A-Za-z\s]{2,30})",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            val = m.group(1).strip()
            # Skip garbage
            if val.lower() not in ["of birth", "birth", "the", "name", "in full"]:
                return val.title()
    return None


def extract_mother_tongue(text: str) -> str:
    m = re.search(r"(?:mother\s*tongue|mother\s*language|vernacular)\s*[':.\-\s]*([A-Za-z]{3,20})", text, re.I)
    if m:
        val = m.group(1).strip().title()
        known = {"Marathi": ["mar"], "Hindi": ["hin"], "Gujarati": ["guj"],
                 "Tamil": ["tam"], "Telugu": ["tel"], "Kannada": ["kan"],
                 "Malayalam": ["mal"], "Bengali": ["ben"], "Urdu": ["urd"],
                 "Punjabi": ["pun"], "English": ["eng"]}
        val_lower = val.lower()
        for lang, prefixes in known.items():
            if any(val_lower.startswith(p) for p in prefixes):
                return lang
        return val
    return None


def extract_aadhaar_number(text: str) -> str:
    m = re.search(r"\b(\d{4}\s?\d{4}\s?\d{4})\b", text)
    if m:
        aadhaar = m.group(1).replace(" ", "")
        if len(aadhaar) == 12:
            return f"XXXX XXXX {aadhaar[-4:]}"
    return None


def extract_address(text: str) -> str:
    # Try finding address near Aadhaar number / pincode
    # Look for structured address patterns
    m = re.search(r"\b(?:address|addres|adr)\b\s*[:\-\n]\s*(.*?\b\d{6}\b)", text, re.S | re.I)
    if not m:
        m = re.search(r"\b(?:c/o|s/o|d/o|w/o|care of)\b\s*[:\-\n]?\s*(.*?\b\d{6}\b)", text, re.S | re.I)
    if not m:
        # Match by Flat/House/Room/Plot/No followed by digit
        m = re.search(r"\b(?:flat|house|room|plot|building|no)\.?\s*\d+.*?\b\d{6}\b", text, re.S | re.I)
    if m:
        addr_text = m.group(0) if m.lastindex is None else m.group(1)
        addr_clean = re.sub(r'\s+', ' ', addr_text)
        if len(addr_clean) < 500:  # Sanity check (up to 500 for merged columns)
            return addr_clean
    return None


def extract_pincode(text: str) -> str:
    # Indian pincodes: 1-9 followed by 5 digits
    m = re.search(r"\b([1-9]\d{5})\b", text)
    if m:
        return m.group(1)
    return None


def extract_enrolment_no(text: str) -> str:
    """Extract Aadhaar enrolment number."""
    m = re.search(r"(?:enrolment\s*(?:no|number|vo))\s*[':.\-\s]*([0-9/]{10,})", text, re.I)
    if m:
        return m.group(1).strip()
    return None


# ─── Document-type-specific extraction ──────────────────────────────────────────

def extract_ssc_lc(text: str) -> dict:
    """Extract from SSC Leaving Certificate."""
    fields = {}
    student_name = extract_name(text)
    fields["name"] = student_name
    fields["surname"] = extract_surname(text)
    fields["father_name"] = extract_father_name(text, student_name=student_name, doc_type="ssc_leaving_certificate")
    fields["mother_name"] = extract_mother_name(text)
    fields["seat_no"] = extract_seat_no(text)
    fields["board"] = extract_board(text)
    fields["year_of_leaving"] = extract_year(text)
    fields["date_of_birth"] = extract_dob(text)
    fields["nationality"] = extract_nationality(text)
    fields["religion"] = extract_religion(text)
    fields["caste_category"] = extract_caste(text)
    fields["mother_tongue"] = extract_mother_tongue(text)
    fields["school_name"] = extract_school_name(text)
    fields["place_of_birth"] = extract_place(text)
    fields["gender"] = extract_gender(text)
    fields["document_category"] = "academic"
    return {k: v for k, v in fields.items() if v is not None}


def extract_hsc_lc(text: str) -> dict:
    """Extract from HSC Leaving Certificate."""
    fields = extract_ssc_lc(text)  # Same base fields
    # Add stream
    m_stream = re.search(r"\b(Science|Commerce|Arts|Vocational)\b", text, re.I)
    if m_stream:
        fields["stream"] = m_stream.group(1).strip().title()
    fields["percentage"] = extract_percentage(text)
    # Rename school to college
    if "school_name" in fields:
        val = fields.pop("school_name")
        if "college" in val.lower() or "jr" in val.lower():
            fields["college_name"] = val
        else:
            fields["school_college_name"] = val
    return {k: v for k, v in fields.items() if v is not None}


def extract_aadhaar_fields(text: str) -> dict:
    """Extract from Aadhaar Card."""
    fields = {}
    
    # Name
    name_val = extract_name(text, doc_type="aadhaar")
    if not name_val or len(name_val) < 3 or any(w in name_val.lower() for w in ["government", "india", "aadhaar", "uidai", "unique", "authority"]):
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
                    skip_words = ["flat", "colony", "nagar", "opposite", "gym", "mumbai", "kandivali", "road", "building", "plot", "house", "street"]
                    if len(line) > 3 and not any(w in line.lower() for w in skip_words):
                        cleaned_line = re.sub(r'^[^A-Za-z]+', '', line)
                        cleaned_line = re.sub(r'[^A-Za-z\s]+$', '', cleaned_line).strip()
                        m_title = re.match(r"^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)", cleaned_line)
                        if m_title:
                            to_name = m_title.group(1).strip()
                            break
        if to_name:
            name_val = to_name
        else:
            dob_idx = -1
            for idx, line in enumerate(lines):
                if re.search(r"(?:dob|date of birth|yob|year of birth|birth|born)\b", line, re.I) or re.search(r"\b\d{2}[/-]\d{2}[/-]\d{4}\b", line):
                    dob_idx = idx
                    break
            if dob_idx > 0:
                candidate = lines[dob_idx - 1]
                skip_words = ["government", "india", "aadhaar", "uidai", "information", "help", "download", "unique", "address", "to"]
                if len(candidate) > 3 and not any(w in candidate.lower() for w in skip_words):
                    candidate_clean = re.sub(r'^[^A-Za-z]+', '', candidate)
                    candidate_clean = re.sub(r'[^A-Za-z\s]+$', '', candidate_clean).strip()
                    m_title = re.match(r"^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)", candidate_clean)
                    if m_title:
                        name_val = m_title.group(1).strip()
                    elif len(candidate_clean) > 3:
                        name_val = candidate_clean.title()
                        
    fields["name"] = name_val
    fields["date_of_birth"] = extract_dob(text)
    fields["gender"] = extract_gender(text)
    fields["masked_aadhaar"] = extract_aadhaar_number(text)
    fields["enrolment_no"] = extract_enrolment_no(text)
    
    # Address & Pincode
    addr_val = extract_address(text)
    fields["address"] = addr_val[:255] if addr_val else None
    fields["pincode"] = extract_pincode(text)
    
    if addr_val:
        m_state_pin = re.search(r"([A-Za-z][A-Za-z\s]{1,30})\s*(?:-|,)?\s*\b\d{6}\b", addr_val)
        if m_state_pin:
            fields["state"] = m_state_pin.group(1).strip().title()
            
        m_dist = re.search(r"\b(?:dist|district|vtc|city)\b\s*[:\-\s]*([A-Za-z][A-Za-z\s]{2,30})", addr_val, re.I)
        if not m_dist:
            m_dist = re.search(r"\b(?:po)\b\s*[:\-\s]*([A-Za-z][A-Za-z\s]{2,30})", addr_val, re.I)
        if m_dist:
            fields["city"] = m_dist.group(1).strip().title()
        else:
            if m_state_pin:
                state_pos = addr_val.find(m_state_pin.group(0))
                if state_pos > 0:
                    before_state = addr_val[:state_pos].strip().rstrip(',').strip()
                    parts = before_state.split(',')
                    if parts:
                        fields["city"] = parts[-1].strip().title()
                        
    fields["document_category"] = "identity"
    return {k: v for k, v in fields.items() if v is not None}


def extract_generic(text: str) -> dict:
    """Fallback generic extraction."""
    fields = {}
    fields["name"] = extract_name(text)
    fields["dates_found"] = re.findall(r"\b\d{2}[/-]\d{2}[/-]\d{4}\b", text)[:5]
    return {k: v for k, v in fields.items() if v is not None}


def extract_fields(doc_type: str, text: str) -> dict:
    """Route to the right extractor."""
    extractors = {
        "ssc_leaving_certificate": extract_ssc_lc,
        "hsc_leaving_certificate": extract_hsc_lc,
        "leaving_certificate": extract_ssc_lc,
        "aadhaar": extract_aadhaar_fields,
        "ssc_marksheet": extract_ssc_lc,
        "hsc_marksheet": extract_hsc_lc,
    }
    return extractors.get(doc_type, extract_generic)(text)


# ═══════════════════════════════════════════════════════════════════════════════
# Main Pipeline
# ═══════════════════════════════════════════════════════════════════════════════

def process_document(pdf_path: str, filename: str = "") -> dict:
    """Full pipeline: PDF → Images → Multi-Strategy OCR → Classify → Extract."""
    print(f"\n  📄 Converting PDF to images (300 DPI)...")
    images = pdf_to_images(pdf_path, dpi=300)
    print(f"  ✓ {len(images)} page(s)")

    all_text = ""
    confidence_scores = []
    page_results = []

    for page_num, image in enumerate(images, 1):
        print(f"  🔍 Running multi-strategy OCR on page {page_num}...")
        page_text, confidence, strategy = multi_strategy_ocr(image)
        all_text += f"\n--- Page {page_num} ---\n{page_text}"
        confidence_scores.append(confidence)
        page_results.append({
            "page": page_num,
            "text_length": len(page_text),
            "confidence": round(confidence, 3),
            "best_strategy": strategy,
        })
        print(f"     Best strategy: {strategy} ({confidence:.1%} confidence, {len(page_text)} chars)")

    avg_confidence = np.mean(confidence_scores) if confidence_scores else 0.0

    # Clean OCR text
    cleaned_text = clean_ocr_text(all_text)

    # Classify
    print(f"  🏷️  Classifying document...")
    doc_type, class_conf, display_name = classify_document(cleaned_text, filename)
    print(f"     Type: {display_name} ({class_conf:.0%})")

    # Extract fields
    print(f"  📋 Extracting structured fields...")
    extracted_fields = extract_fields(doc_type, cleaned_text)

    return {
        "filename": filename,
        "document_type": doc_type,
        "document_type_display": display_name,
        "classification_confidence": round(class_conf, 3),
        "ocr_confidence": round(float(avg_confidence), 3),
        "page_count": len(images),
        "pages": page_results,
        "extracted_fields": extracted_fields,
        "raw_text": cleaned_text,
    }


def print_result(result: dict):
    """Pretty-print extraction results."""
    sep = "═" * 80
    thin = "─" * 80

    print(f"\n{sep}")
    print(f"  📁 FILE: {result['filename']}")
    print(f"{sep}")
    print(f"  Document Type      : {result['document_type_display']}")
    print(f"  Type Code          : {result['document_type']}")
    print(f"  Classification     : {result['classification_confidence']:.1%} confidence")
    print(f"  OCR Confidence     : {result['ocr_confidence']:.1%}")
    print(f"  Pages              : {result['page_count']}")
    for p in result['pages']:
        print(f"    Page {p['page']}: strategy={p['best_strategy']}, conf={p['confidence']:.1%}, chars={p['text_length']}")

    print(f"\n{thin}")
    print(f"  📋 EXTRACTED FIELDS")
    print(f"{thin}")

    fields = result["extracted_fields"]
    if fields:
        max_key_len = max(len(k) for k in fields.keys())
        for key, value in fields.items():
            label = key.replace("_", " ").title()
            # Truncate very long values (like address)
            val_str = str(value)
            if len(val_str) > 80:
                val_str = val_str[:77] + "..."
            print(f"  {label:<{max_key_len + 5}} : {val_str}")
    else:
        print("  (no fields extracted)")

    print(f"\n{thin}")
    print(f"  📝 RAW OCR TEXT (first 600 chars)")
    print(f"{thin}")
    raw = result["raw_text"][:600]
    for line in raw.split("\n"):
        stripped = line.rstrip()
        if stripped:
            print(f"  {stripped}")
    if len(result["raw_text"]) > 600:
        print(f"  ... ({len(result['raw_text'])} total characters)")
    print(f"{sep}\n")


# ═══════════════════════════════════════════════════════════════════════════════
# Entry Point
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    test_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test pdf")

    if not os.path.isdir(test_dir):
        print(f"✗ Test directory not found: {test_dir}")
        sys.exit(1)

    pdf_files = sorted([f for f in os.listdir(test_dir) if f.lower().endswith(".pdf")])
    if not pdf_files:
        print("✗ No PDF files found")
        sys.exit(1)

    print(f"\n{'═' * 80}")
    print(f"  🚀 SAARTHI OCR EXTRACTION TEST (v2 — Multi-Strategy)")
    print(f"  Found {len(pdf_files)} test document(s): {', '.join(pdf_files)}")
    print(f"{'═' * 80}")

    all_results = []

    for pdf_file in pdf_files:
        pdf_path = os.path.join(test_dir, pdf_file)
        print(f"\n▶ Processing: {pdf_file}")
        try:
            result = process_document(pdf_path, filename=pdf_file)
            all_results.append(result)
            print_result(result)
        except Exception as e:
            print(f"  ✗ ERROR: {e}")
            import traceback
            traceback.print_exc()

    # Final Summary
    print(f"\n{'═' * 80}")
    print(f"  📊 EXTRACTION SUMMARY")
    print(f"{'═' * 80}")
    for r in all_results:
        fields = r["extracted_fields"]
        field_count = len([v for v in fields.values() if v])
        print(f"  {r['filename']:<35} → {r['document_type_display']:<42} "
              f"({field_count} fields, {r['ocr_confidence']:.0%} OCR conf)")
        # List key fields
        for key in ["name", "father_name", "mother_name", "date_of_birth", "board",
                     "school_name", "college_name", "nationality", "religion",
                     "masked_aadhaar", "gender", "year_of_leaving", "stream"]:
            if key in fields:
                label = key.replace("_", " ").title()
                print(f"    └─ {label}: {fields[key]}")
        print()
    print(f"{'═' * 80}")
