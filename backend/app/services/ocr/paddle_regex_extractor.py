"""
Regex-only document extractor — deterministic, no LLM/VLM.

Adapted from python_ocr/extraction_pipeline/paddle_regex.py + _denoise.py.

Takes PaddleOCR lines (list of dicts with x/y/w/h/text/conf) and returns
flat field dicts per document type. Pure functions, no state.
"""

import re
import logging
from difflib import SequenceMatcher

logger = logging.getLogger(__name__)

Y_THRESHOLD = 12

SKIP_WORDS = {"PHOTO", "QR CODE", "AADHAAR", "UIDAI", "GOVERNMENT OF INDIA",
              "UNIQUE IDENTIFICATION AUTHORITY OF INDIA", "HRD HRR",
              "NAME", "DOB", "GENDER", "VID", "ADDRESS", "INFORMATION"}

_WORD_TO_NUM = {
    "ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5,
    "SIX": 6, "SEVEN": 7, "EIGHT": 8, "NINE": 9, "TEN": 10,
    "ELEVEN": 11, "TWELVE": 12, "THIRTEEN": 13, "FOURTEEN": 14,
    "FIFTEEN": 15, "SIXTEEN": 16, "SEVENTEEN": 17, "EIGHTEEN": 18,
    "NINETEEN": 19, "TWENTY": 20, "THIRTY": 30, "FORTY": 40,
    "FIFTY": 50, "SIXTY": 60, "SEVENTY": 70, "EIGHTY": 80,
    "NINETY": 90, "HUNDRED": 100,
}

_HSC_WORD_NUM = {**_WORD_TO_NUM, "FORIY": 40}

# ─── Reading-order sort ──────────────────────────────────────────────────


def sort_lines_reading_order(lines):
    if not lines:
        return lines
    bands = []
    current_band = [lines[0]]
    for l in lines[1:]:
        if abs(l["y"] - current_band[-1]["y"]) <= Y_THRESHOLD:
            current_band.append(l)
        else:
            current_band.sort(key=lambda x: x["x"])
            bands.extend(current_band)
            current_band = [l]
    current_band.sort(key=lambda x: x["x"])
    bands.extend(current_band)
    return bands


def flat_text(lines):
    return " ".join(l["text"] for l in lines)


# ─── Denoise pipeline (from _denoise.py) ────────────────────────────────

def _bbox_iou(a, b):
    ax1, ay1 = a["x"], a["y"]
    ax2, ay2 = ax1 + a["w"], ay1 + a["h"]
    bx1, by1 = b["x"], b["y"]
    bx2, by2 = bx1 + b["w"], by1 + b["h"]
    inter_x = max(0, min(ax2, bx2) - max(ax1, bx1))
    inter_y = max(0, min(ay2, by2) - max(ay1, by1))
    inter = inter_x * inter_y
    union = (a["w"] * a["h"]) + (b["w"] * b["h"]) - inter
    return inter / union if union > 0 else 0


def _text_similarity(a, b):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def dedup_lines(lines, iou_threshold=0.3, text_sim=0.85):
    keep = []
    for l in lines:
        is_dup = False
        for i, k in enumerate(keep):
            iou = _bbox_iou(l, k)
            sim = _text_similarity(l["text"], k["text"])
            if iou > iou_threshold and sim > text_sim:
                if l["conf"] > k["conf"]:
                    keep[i] = l
                is_dup = True
                break
        if not is_dup:
            keep.append(l)
    return keep


CHROME_PATTERNS = {
    "aadhaar": {
        "PHOTO", "QR CODE", "QRcode", "AADHAAR", "UIDAI",
        "GOVERNMENT OF INDIA",
        "UNIQUE IDENTIFICATION AUTHORITY OF INDIA",
        "HELP@UIDAI.GOV.IN", "WWW.UIDAI.GOV.IN",
        "@", "TO",
    },
    "ssc": {
        "MAHARASHTRA STATE BOARD", "BOARD OF SECONDARY EDUCATION",
        "SECONDARY SCHOOL CERTIFICATE",
        "STATE BOARD OF SECONDARY AND HIGHER SECONDARY EDUCATION",
        "NOTE", "COUNTERSIGNED", "* * *", "***",
        "THIS IS TO CERTIFY",
    },
    "hsc": {
        "HIGHER SECONDARY CERTIFICATE", "BOARD OF H.S.C",
        "MAHARASHTRA", "STATE BOARD",
        "HIGHER SECONDARY EDUCATION",
        "* * *", "***",
    },
    "lc": {
        "LEAVING CERTIFICATE", "TRANSFER CERTIFICATE",
        "ORIGINAL", "DUPLICATE", "TRUE COPY",
        "* * *", "***",
    },
}
CHROME_PATTERNS["ssc_marksheet"] = CHROME_PATTERNS["ssc"]
CHROME_PATTERNS["hsc_marksheet"] = CHROME_PATTERNS["hsc"]
CHROME_PATTERNS["leaving_certificate"] = CHROME_PATTERNS["lc"]


def filter_chrome(lines, doc_type):
    stop = CHROME_PATTERNS.get(doc_type, set())
    out = []
    for l in lines:
        t = l["text"].strip()
        upper = t.upper()
        if upper in stop:
            continue
        cleaned = t
        for s in stop:
            if s and s.upper() in upper:
                cleaned = re.sub(re.escape(s), "", cleaned, flags=re.IGNORECASE).strip()
        if cleaned:
            l = dict(l)
            l["text"] = cleaned
            out.append(l)
    return out


_NAME_VALUE_RE = re.compile(
    r"^(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*|[A-Z]{2,}(?:\s+[A-Z]{2,})+|[A-Z]{2,})$"
)
_LABEL_RE = re.compile(
    r"\b(NAME|DOB|ADDRESS|SEAT|SERIAL|GENDER|VID|MOTHER|FATHER|MARKS|PERCENTAGE)\b",
    re.IGNORECASE,
)


def merge_continuations(lines, y_band=12, x_gap_ratio=0.5):
    if not lines:
        return lines
    lines = sorted(lines, key=lambda l: (l["y"], l["x"]))
    merged = [dict(lines[0])]
    for l in lines[1:]:
        prev = merged[-1]
        same_band = abs(l["y"] - prev["y"]) <= y_band
        looks_value = bool(_NAME_VALUE_RE.match(l["text"]))
        prev_is_label_only = bool(_LABEL_RE.search(prev["text"])) and not _NAME_VALUE_RE.match(prev["text"])
        prev_is_name = bool(_NAME_VALUE_RE.match(prev["text"]))
        prev_end_x = prev["x"] + prev["w"]
        x_close = l["x"] <= prev_end_x + (prev["w"] * x_gap_ratio) if prev["w"] else True

        if same_band and looks_value and (prev_is_label_only or prev_is_name) and x_close:
            prev["text"] = (prev["text"] + " " + l["text"]).strip()
            prev["w"] = max(prev["w"], l["x"] + l["w"] - prev["x"])
            prev["h"] = max(prev["h"], l["h"])
            prev["conf"] = min(prev["conf"], l["conf"])
        else:
            merged.append(dict(l))
    return merged


LABEL_PATTERNS = {
    "candidate_full_name": re.compile(
        r"^\s*candidate(?:'s)?\s+full\s+name[:\-]?\s*", re.IGNORECASE,
    ),
    "candidate_mother_name": re.compile(
        r"^\s*candidate(?:'s)?\s+mother(?:'s?)?\s+name[:\-]?\s*", re.IGNORECASE,
    ),
    "pupil_name": re.compile(
        r"^\s*name\s+of\s+the\s+pupil\s+in\s+full[:\-]?\s*", re.IGNORECASE,
    ),
    "candidate_name": re.compile(
        r"^\s*(?:name\s+of\s+the\s+candidate|candidate(?:'s)?\s+name)[:\-]?\s*",
        re.IGNORECASE,
    ),
    "student_name": re.compile(
        r"^\s*student(?:'s)?\s+name\s*(?:of\s+the\s+student\s*)?[:\-]?\s*", re.IGNORECASE,
    ),
    "mother_name": re.compile(
        r"^\s*mother(?:'s)?\s+name\s*(?:of\s+mother\s*)?[:\-]?\s*", re.IGNORECASE,
    ),
    "father_name": re.compile(
        r"^\s*father(?:'s)?\s+name\s*(?:of\s+father\s*)?[:\-]?\s*", re.IGNORECASE,
    ),
    "name": re.compile(
        r"^\s*name[:\-]?\s*(?:of\s+the\s+(?:student\s*)?)?[:\-]?\s*", re.IGNORECASE,
    ),
    "seat_no": re.compile(r"^\s*seat\s+(?:no\.?|number)\s*[:\-]?\s*", re.IGNORECASE),
    "serial_no": re.compile(r"^\s*serial\s+(?:no\.?|number)\s*[:\-]?\s*", re.IGNORECASE),
    "dob": re.compile(r"^\s*(?:date\s+of\s+birth|dob)\s*[:\-]?\s*", re.IGNORECASE),
    "gender": re.compile(r"^\s*gender\s*[:\-]?\s*", re.IGNORECASE),
    "total_marks": re.compile(
        r"^\s*(?:total|obtained)\s+marks?\s*(?:obtained\s*)?[:\-]?\s*", re.IGNORECASE,
    ),
    "percentage": re.compile(r"^\s*percentage\s*[:\-]?\s*", re.IGNORECASE),
    "vid": re.compile(r"^\s*(?:virtual\s+id|vid)\s*[:\-]?\s*", re.IGNORECASE),
    "care_of": re.compile(r"^\s*(?:c/o|care\s+of|s/o|d/o)\s*[:\-]?\s*", re.IGNORECASE),
    "address": re.compile(r"^\s*address\s*[:\-]?\s*", re.IGNORECASE),
}

FIELD_ALIASES = {
    "candidate_full_name": "student_name",
    "candidate_name": "student_name",
    "pupil_name": "student_name",
    "candidate_mother_name": "mother_name",
}

_SORTED_FIELDS = [
    "candidate_full_name", "candidate_mother_name", "pupil_name",
    "candidate_name", "student_name", "mother_name", "father_name",
    "name", "seat_no", "serial_no", "dob", "gender", "total_marks",
    "percentage", "vid", "care_of", "address",
]


def strip_labels(text):
    # Clean leading OCR noise like "3AGARIT 3TS/" or "3AGRTf 3TS /"
    cleaned = re.sub(r"^[0-9A-Za-z\s]{2,15}/\s*", "", text).strip()
    for field in _SORTED_FIELDS:
        m = LABEL_PATTERNS[field].match(cleaned)
        if m:
            value = cleaned[m.end():].strip()
            value = re.sub(r"^[\s:|\-\.]+", "", value).strip()
            normalized = FIELD_ALIASES.get(field, field)
            return value, normalized
    
    # Fallback to original text if cleaned didn't match
    for field in _SORTED_FIELDS:
        m = LABEL_PATTERNS[field].match(text)
        if m:
            value = text[m.end():].strip()
            value = re.sub(r"^[\s:|\-\.]+", "", value).strip()
            normalized = FIELD_ALIASES.get(field, field)
            return value, normalized
            
    return text, None


GLYPH_REPAIRS = [
    (re.compile(r"(?<=\d)O+(?=\d)"), lambda m: "0" * len(m.group())),
    (re.compile(r"(?<=\d)l+(?=\d)"), lambda m: "1" * len(m.group())),
    (re.compile(r"(?<=\d)I+(?=\d)"), lambda m: "1" * len(m.group())),
    (re.compile(r"(?<=\d)S+(?=\d)"), lambda m: "5" * len(m.group())),
    (re.compile(r"(?<=\d)B+(?=\d)"), lambda m: "8" * len(m.group())),
    (re.compile(r"(?<=\d)Z+(?=\d)"), lambda m: "2" * len(m.group())),
    (re.compile(r"(?<=\d)G+(?=\d)"), lambda m: "6" * len(m.group())),
    (re.compile(r"(?<=\d)g+(?=\d)"), lambda m: "9" * len(m.group())),
    (re.compile(r"(?<=\d)o+(?=\d)"), lambda m: "0" * len(m.group())),
    (re.compile(r"\b[lI]\b"), "1"),
    (re.compile(r"(?<=[A-Za-z])0(?=[A-Za-z])"), "O"),
    (re.compile(r"(?<=[A-Za-z])1(?=[A-Za-z])"), "l"),
    (re.compile(r"(?<=[A-Z])[a-z](?=\d)"), ""),
    (re.compile(r"(\d{2}/\d{2}/)([0-9Oo]{2,4})"),
     lambda m: m.group(1) + m.group(2).replace("O", "0").replace("o", "0")),
    (re.compile(r"\b(\d{2,3})[oO]\s*/\s*(\d{2,3})[oO]\b"), r"\g<1>0/\g<2>0"),
    (re.compile(r"\b(\d{2,3})\s*/\s*(\d{2,3})[oO]\b"), r"\g<1>/\g<2>0"),
    (re.compile(r"\b(\d{2,3})[oO]\s*/\s*(\d{2,3})\b"), r"\g<1>0/\g<2>"),
    (re.compile(r"\bt(\d{2})\b"), r"0\g<1>"),
    (re.compile(r"(\d{2,3})\s*[-\u2013]\s*(\d{2,3})\b(?!\s*[-/]\s*\d)"), r"\g<1>/\g<2>"),
]


def repair_glyphs(text):
    for pat, repl in GLYPH_REPAIRS:
        text = pat.sub(repl, text)
    return text


_LABEL_NOISE_TOKENS = {
    "S/O", "D/O", "W/O", "C/O",
    "SEAT", "ROLL", "NO.",
    "SON", "DAUGHTER", "WIFE",
    "GOVT", "BOARD", "MAHARASHTRA",
    "MALE", "FEMALE",
}


def _is_value_garbage(value, field=None):
    if not value:
        return True
    v_upper = value.upper()
    if len(value) <= 2 and value.isupper():
        return True
    for tok in _LABEL_NOISE_TOKENS:
        if tok in v_upper and len(value) <= len(tok) + 4:
            return True
    # Filter name instruction sub-labels
    if field in ("student_name", "mother_name", "father_name", "candidate_name", "name") or not field:
        if any(w in v_upper for w in ("SURNAME", "FIRST", "MIDDLE", "LAST", "NAME", "MOTHER", "FATHER")):
            if len(value) <= 20:
                return True
    if field in ("care_of", "address"):
        return False
    if len(re.sub(r"[\s\W]", "", value)) < 2:
        return True
    return False


def _value_length_score(value, field):
    v = value.strip()
    n = len(v)
    ranges = {
        "aadhaar_number": (12, 14),
        "name": (5, 40), "student_name": (5, 40),
        "mother_name": (5, 40), "father_name": (5, 40),
        "seat_no": (5, 10), "serial_no": (4, 12),
        "dob": (8, 10), "vid": (16, 19),
        "total_marks": (1, 5), "percentage": (2, 6),
        "gender": (4, 11),
    }
    lo, hi = ranges.get(field, (2, 80))
    if n < lo:
        return 0.3
    if lo <= n <= hi:
        mid = (lo + hi) / 2
        if n <= mid:
            return 0.5 + 0.5 * (n - lo) / (mid - lo) if mid > lo else 1.0
        return 1.0
    return max(0.2, 1.0 - (n - hi) / 50)


def _normalize_subject_name(name):
    if not name:
        return ""
    name_upper = name.upper().strip()
    name_upper = re.sub(r"^[^\w\s(]+|[^\w\s)]+$", "", name_upper)
    name_upper = re.sub(r"\s+", " ", name_upper)
    
    # 1. Graded / Composite / Multi-word subjects first
    if "HEALTH" in name_upper or "PHYSICAL" in name_upper:
        return "HEALTH & PHYSICAL EDUCATION"
    if "SOCIAL" in name_upper:
        return "SOCIAL SCIENCES"
    if "ENVIRONMENTAL" in name_upper or "WATER" in name_upper or "SECURITY" in name_upper or "ENV" in name_upper:
        return "ENV. EDU. & WATER SECURITY"
    if "SELF DEVELOPMENT" in name_upper or "ART APPRE" in name_upper:
        return "SELF DEVELOPMENT & ART APPRECIATION"
        
    # 2. Languages
    if "ENGLISH" in name_upper:
        if any(w in name_upper for w in ("1ST", "FIRST")):
            return "ENGLISH (1ST LANG)"
        return "ENGLISH"
    if "MARATHI" in name_upper:
        if any(w in name_upper for w in ("2/3", "SECOND", "THIRD")):
            return "MARATHI (2/3 LANG)"
        return "MARATHI"
    if "HINDI" in name_upper:
        if any(w in name_upper for w in ("2/3", "SECOND", "THIRD")):
            return "HINDI (2/3 LANG)"
        return "HINDI"
        
    # 3. Math & Science
    if "MATHEMATICS" in name_upper or "MATHS" in name_upper:
        if any(w in name_upper for w in ("STATISTICS", "STATS", "STAT")):
            return "MATHEMATICS & STATISTICS"
        return "MATHEMATICS"
    if "SCIENCE" in name_upper:
        if any(w in name_upper for w in ("TECHNOLOGY", "TECH")):
            return "SCIENCE & TECHNOLOGY"
        if "COMPUTER" in name_upper:
            return "COMPUTER SCIENCE"
        return "SCIENCE"
    if "PHYSICS" in name_upper or re.search(r"\bPHY\b", name_upper) or "PHYSIC" in name_upper:
        return "PHYSICS"
    if "CHEMISTRY" in name_upper or "CHEM" in name_upper:
        return "CHEMISTRY"
    if "BIOLOGY" in name_upper or "BIO" in name_upper:
        return "BIOLOGY"
    if "COMPUTER" in name_upper or "COMP" in name_upper:
        return "COMPUTER SCIENCE"
    if "INFORMATION" in name_upper or "INFO" in name_upper or "INF.TECH" in name_upper:
        return "INFORMATION TECHNOLOGY"
    if "DEFENCE" in name_upper:
        return "DEFENCE STUDIES"
        
    return name.upper()


def select_best_field(candidates, field):
    if not candidates:
        return None
    seen = []
    for v, conf, line in candidates:
        key = re.sub(r"\s+", " ", v.strip().lower())
        is_dup = False
        for s_key, s_v, s_conf, s_line in seen:
            if SequenceMatcher(None, key, s_key).ratio() > 0.85:
                is_dup = True
                break
        if not is_dup:
            seen.append((key, v, conf, line))
    best = max(seen, key=lambda e: e[2] * _value_length_score(e[1], field))
    return best[1]


def clean_ocr_lines(lines, doc_type):
    out = []
    for l in lines:
        l2 = dict(l)
        l2["text"] = repair_glyphs(l2["text"]).strip()
        if l2["text"]:
            out.append(l2)
    out = dedup_lines(out)
    out = filter_chrome(out, doc_type)
    out = merge_continuations(out)
    return out


def clean_value(text):
    text = repair_glyphs(text)
    return strip_labels(text)


# ─── Cross-field validation ──────────────────────────────────────────────

_INDIAN_STATES = frozenset({
    "ANDHRA PRADESH", "ARUNACHAL PRADESH", "ASSAM", "BIHAR", "CHHATTISGARH",
    "GOA", "GUJARAT", "HARYANA", "HIMACHAL PRADESH", "JHARKHAND",
    "KARNATAKA", "KERALA", "MADHYA PRADESH", "MAHARASHTRA", "MANIPUR",
    "MEGHALAYA", "MIZORAM", "NAGALAND", "ODISHA", "PUNJAB", "RAJASTHAN",
    "SIKKIM", "TAMIL NADU", "TELANGANA", "TRIPURA", "UTTAR PRADESH",
    "UTTARAKHAND", "WEST BENGAL",
    "ANDAMAN AND NICOBAR ISLANDS", "CHANDIGARH",
    "DADRA AND NAGAR HAVELI AND DAMAN AND DIU",
    "LAKSHADWEEP", "DELHI", "PUDUCHERRY", "LADAKH", "JAMMU AND KASHMIR",
})


def parse_aadhaar_address(raw: str) -> dict:
    comp = {}
    if not raw or len(raw) < 5:
        return {"raw": raw}
    r = raw.strip()

    # 1. Pincode: match 6-digit Indian pincode anywhere in the string
    m_pin = re.search(r"\b([1-9]\d{5})\b", r)
    if m_pin:
        comp["pincode"] = m_pin.group(1)
        # Remove pincode and optional preceding PIN / PINCODE label
        r = re.sub(
            r"(?:\bpin(?:code)?\s*[:.\-]?)?\s*\b" + m_pin.group(1) + r"\b",
            "",
            r,
            flags=re.IGNORECASE,
        ).strip("-–— ,")

    # 2. Explicit District: extract if labeled with DIST / DISTT / DISTRICT prefix
    district = None
    m_dist = re.search(
        r"\bDIST(?:T|RICT)?\.?\s*[:\-]\s*([A-Za-z]+(?:\s+[A-Za-z]+)*)",
        r,
        re.IGNORECASE,
    )
    if m_dist:
        cand_d = m_dist.group(1).strip()
        if cand_d and cand_d.upper() not in _INDIAN_STATES:
            district = cand_d
            r = (
                r[:m_dist.start()].rstrip("-–— ,") + ", " + r[m_dist.end():].lstrip("-–— ,")
            ).strip("-–— ,")

    segs = [s.strip() for s in re.split(r"\s*[,–—-]\s*", r) if s.strip()]

    # 3. State: search segments for Indian state names
    state = None
    for idx in range(len(segs) - 1, -1, -1):
        cand_s = segs[idx].upper()
        if cand_s in _INDIAN_STATES:
            state = segs[idx]
            segs.pop(idx)
            break
        # Also check if candidate segment ends with a known state
        for st_name in _INDIAN_STATES:
            if cand_s == st_name or cand_s.endswith(" " + st_name):
                state = segs[idx].split()[-1].title() if cand_s.endswith(" " + st_name) else segs[idx]
                rem = segs[idx][:-len(state)].strip()
                if rem:
                    segs[idx] = rem
                else:
                    segs.pop(idx)
                break
        if state:
            break

    # 4. District fallback if not found by explicit prefix label
    if not district and segs:
        for idx in range(len(segs) - 1, -1, -1):
            cand = segs[idx]
            # Check suffix: "Pune District" or "Pune Dist."
            m_d = re.match(r"^(.+?)\s+(?:DISTT?\.?|DISTRICT)$", cand, re.IGNORECASE)
            if m_d:
                district = m_d.group(1).strip()
                segs.pop(idx)
                break
            # Check prefix: "Dist Pune" or "District: Pune"
            m_d2 = re.match(r"^(?:DISTT?\.?|DISTRICT)\s*[:.\-]?\s*(.+)$", cand, re.IGNORECASE)
            if m_d2:
                district = m_d2.group(1).strip()
                segs.pop(idx)
                break
        if not district and segs and state:
            cand = segs[-1]
            if not re.match(r"^(?:WARD|H\.?\s*(?:NO|NUM)|HOUSE|FLAT|PLOT|ROOM|POST|PO|VILLAGE|VTC|AT\s+POST)", cand.upper()):
                district = cand
                segs.pop()

    if state:
        comp["state"] = state
    if district:
        comp["district"] = district
    r = ", ".join(segs)
    rel_m = re.match(r"^\s*(S/O|D/O|W/O|C/O)\s*[:\-]?\s*(.+?)(?:[,]|$)", r, re.IGNORECASE)
    if rel_m:
        name = rel_m.group(2).strip()
        if len(name) >= 3:
            comp["relation"] = f"{rel_m.group(1).upper()}:{name}"
            r = r[rel_m.end():].strip(", ")
    lm_m = re.search(
        r"(?:,\s*)?(OPP(?:OSITE)?\.?\s*.+?|NEAR\s+.+?|LANDMARK[:\-]?\s*.+?|"
        r"BESIDE\s+.+?|BACKSIDE\s*.+?|BEHIND\s+.+?)(?:,\s*|$)",
        r, re.IGNORECASE
    )
    if lm_m:
        comp["landmark"] = lm_m.group(1).strip().rstrip(",")
        r = (r[:lm_m.start()].rstrip(", ") + ", " + r[lm_m.end():].lstrip(", ")).strip(", ")
    house_m = re.match(
        r"^\s*(H\.?\s*(?:NO|NUM)|HOUSE\s+(?:NO|NUM)\.?|FLAT\s+(?:NO|NUM)\.?|"
        r"BUILDING\s+(?:NO|NUM)\.?|PLOT\s+(?:NO|NUM)\.?|ROOM\s+(?:NO|NUM)\.?)"
        r"\s*[:\-]?\s*(.*?)(?:[,]|$)",
        r, re.IGNORECASE
    )
    if house_m:
        comp["house"] = house_m.group(0).strip().rstrip(",")
        r = r[house_m.end():].strip(", ")
    ward_m = re.match(
        r"^\s*(WARD\s+(?:NO\.?|NUMBER)?\s*\d+)\s*[:\-]?\s*(.*?)(?:[,]|$)",
        r, re.IGNORECASE
    )
    if ward_m:
        comp["ward"] = ward_m.group(1).strip()
        r = r[ward_m.end():].strip(", ")
    remaining = [s.strip() for s in re.split(r"\s*[,–—-]\s*", r) if s.strip()]
    if remaining:
        if "district" in comp:
            remaining = [s for s in remaining if s.upper() != comp["district"].upper()]
        if remaining:
            comp["village_town"] = remaining[-1]
            if len(remaining) > 1:
                comp["locality"] = ", ".join(remaining[:-1])
    return comp


def validate_profile(fields, doc_type):
    if not fields:
        return fields
    if "aadhaar_number" in fields:
        v = re.sub(r"\D", "", str(fields["aadhaar_number"]))
        if len(v) == 12:
            fields["aadhaar_number"] = v
        else:
            fields.pop("aadhaar_number", None)
    if "vid" in fields:
        v = re.sub(r"\D", "", str(fields["vid"]))
        if len(v) == 16:
            fields["vid"] = " ".join(v[i:i + 4] for i in range(0, 16, 4))
        else:
            fields.pop("vid", None)
    if "dob" in fields:
        try:
            m = re.match(r"^\s*(\d{1,2})\s*[/\-\.]\s*(\d{1,2})\s*[/\-\.]\s*(\d{4})\s*$", str(fields["dob"]))
            if not m:
                raise ValueError("no match")
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if not (1 <= mo <= 12 and 1 <= d <= 31):
                raise ValueError("bad range")
            import datetime
            today = datetime.date.today()
            age = (today - datetime.date(y, mo, min(d, 28))).days / 365.25
            if not (15 <= age <= 80):
                raise ValueError(f"age {age:.1f} out of range")
            fields["dob"] = f"{d:02d}/{mo:02d}/{y}"
        except Exception:
            fields.pop("dob", None)
    if "seat_no" in fields:
        v = str(fields["seat_no"]).strip()
        m = re.match(r"^([A-Z])\s*0*(\d{4,6})$", v, re.IGNORECASE)
        if m:
            digits = m.group(2)
            if len(digits) == 4:
                digits = "0" + digits
            fields["seat_no"] = f"{m.group(1).upper()}{digits}"
        else:
            m = re.match(r"^([A-Z])(\d{4,6})$", v, re.IGNORECASE)
            if m and len(m.group(2)) >= 4:
                fields["seat_no"] = f"{m.group(1).upper()}{m.group(2)}"
            else:
                if not re.match(r"^[A-Z]?\d{4,6}$", v, re.IGNORECASE):
                    fields.pop("seat_no", None)
    if "serial_no" in fields:
        v = re.sub(r"\s+", "", str(fields["serial_no"]))
        if len(v) < 4 or len(v) > 16:
            fields.pop("serial_no", None)
        else:
            fields["serial_no"] = v
    if "total_marks" in fields:
        try:
            fields["total_marks"] = str(int(re.sub(r"[^\d]", "", str(fields["total_marks"]))))
            if not fields["total_marks"]:
                fields.pop("total_marks", None)
        except (ValueError, TypeError):
            fields.pop("total_marks", None)
    if "percentage" in fields:
        try:
            p = float(re.sub(r"[^\d\.]", "", str(fields["percentage"])))
            if 0 <= p <= 100:
                fields["percentage"] = f"{p:.2f}"
            else:
                fields.pop("percentage", None)
        except (ValueError, TypeError):
            fields.pop("percentage", None)
    if "gender" in fields:
        g = str(fields["gender"]).strip().upper()
        if g and g[0] in ("M", "F"):
            mapping = {"M": "MALE", "F": "FEMALE"}
            fields["gender"] = mapping[g[0]]
        elif g in ("MALE", "FEMALE", "TRANSGENDER"):
            fields["gender"] = g
        else:
            fields.pop("gender", None)
    return fields


# ─── Marksheet value helpers (shared by SSC/HSC) ────────────────────────


def _marks_pair_from_percentage(flat, percentage):
    """Return (obtained, maximum) from the 3-4 digit tokens right after the
    percentage value (layout: '<pct> <obtained> <maximum>'). None if unusable."""
    if not percentage:
        return None
    idx = flat.find(percentage)
    if idx == -1:
        return None
    window = flat[idx + len(percentage): idx + len(percentage) + 80]
    seen = []
    for n in re.findall(r"(?<!\d)(\d{3,4})(?!\d)", window):
        if n not in seen:
            seen.append(n)
        if len(seen) >= 2:
            break
    if len(seen) >= 2:
        a, b = int(seen[0]), int(seen[1])
        return (min(a, b), max(a, b))
    return None


def _header_codes_from_flat(flat):
    """Parse Maharashtra marksheet header columns from single-line text.
    Order: SEAT, CENTRE, DIST.&SCHOOL, [YEAR | MONTH-YY], SR.NO.OF STATEMENT.
    Only applies when both SEAT NO and CENTRE NO labels are present."""
    upper = flat.upper()
    if "SEAT NO" not in upper or "CENTRE NO" not in upper:
        return {}
    m = re.search(
        r"\b([A-Z]\d{5,6})\s+(\d{3,4})\s+(\d{2}\.\d{2}\.\d{3})"
        r"(?:\s+\d{4})?(?:\s+[A-Z]+-\d{2})?\s+(\d{3,6})",
        flat,
    )
    if not m:
        return {}
    return {
        "seat_number": m.group(1),
        "center_number": m.group(2),
        "school_or_college_number": m.group(3),
        "sr_number_of_statement": m.group(4),
    }


_NUMBER_WORDS_RE = re.compile(
    r"^(FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|ELEVEN|TWELVE|THIRTEEN|FOURTEEN|FIFTEEN|"
    r"SIXTEEN|SEVENTEEN|EIGHTEEN|NINETEEN|TWENTY|THIRTY|FORTY|FIFTY|SIXTY|SEVENTY|"
    r"EIGHTY|NINETY|HUNDRED|AND|TOTAL|PERCENTAGE|RESULT|PASS|FAIL)\b",
    re.IGNORECASE,
)


# ─── Name candidate collector (shared) ──────────────────────────────────


def _collect_name_candidates(lines):
    cands = []
    for l in lines:
        t = l["text"].strip()
        upper = t.upper()
        if upper in SKIP_WORDS or any(s in upper for s in SKIP_WORDS):
            continue
        if _NAME_VALUE_RE.match(t):
            cands.append((t, l.get("conf", 0.9)))
    return cands


# ─── Aadhaar extractor ──────────────────────────────────────────────────


def extract_aadhaar(lines):
    result = {}
    sorted_l = sort_lines_reading_order(lines)
    flat = flat_text(sorted_l)

    m = re.search(r"\b(\d{4}\s?\d{4}\s?\d{4})\b", flat)
    if m:
        raw = m.group(1)
        result["aadhaar_number"] = raw.replace(" ", "")
        aadhaar = result["aadhaar_number"]
    else:
        aadhaar = ""

    names = _collect_name_candidates(sorted_l)
    if names:
        aadhaar_line_y = None
        for l in sorted_l:
            if aadhaar and aadhaar.replace(" ", "") in l["text"].replace(" ", ""):
                aadhaar_line_y = l["y"]
                break
        cands = []
        for t, c in names:
            if aadhaar_line_y is not None:
                line_y = next((l["y"] for l in sorted_l if l["text"] == t), -1)
                if line_y == aadhaar_line_y:
                    continue
            cands.append((t, c, None))
        if cands:
            result["name"] = select_best_field(cands, "name")

    m = re.search(r"\b(\d{2}/\d{2}/\d{4})\b", flat)
    if m:
        result["dob"] = m.group(1)

    m = re.search(r"\b(MALE|FEMALE|TRANSGENDER)\b", flat, re.IGNORECASE)
    if m:
        result["gender"] = m.group(1).title()

    for i, l in enumerate(sorted_l):
        if re.search(r"\baddress\s*[:\-]?\s*$", l["text"].strip(), re.IGNORECASE):
            addr_x = l["x"]
            addr_y = l["y"]
            aadhaar_y = None
            for ll in sorted_l:
                if ll["y"] <= addr_y:
                    continue
                clean = ll["text"].replace(" ", "")
                if re.search(r"\b\d{12}\b", clean):
                    aadhaar_y = ll["y"]
                    break
            addr_parts = []
            for ll in sorted_l:
                if ll["y"] <= addr_y:
                    continue
                if aadhaar_y and ll["y"] >= aadhaar_y:
                    break
                if abs(ll["x"] - addr_x) <= 120:
                    addr_parts.append(ll["text"])
            full_addr = ", ".join(p.strip(", ") for p in addr_parts if p.strip(", "))
            if full_addr and len(full_addr) > 10:
                result["address"] = full_addr
                parsed = parse_aadhaar_address(full_addr)
                if parsed and parsed != {"raw": full_addr}:
                    result["address_components"] = parsed
            break

    for l in sorted_l:
        m = re.search(r"\b(\d{4})\s+(\d{4})\s+(\d{4})\s+(\d{4})\b", l["text"].strip())
        if m:
            groups = m.groups()
            full = "".join(groups)
            if not aadhaar or (aadhaar not in full and full not in aadhaar):
                result["vid"] = " ".join(groups)
                break

    # Flat-text fallbacks for compact layouts (e.g. fast-path single-line OCR)
    if not result.get("name"):
        m = re.search(
            r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\s+(?:flat\s*(?:no\.?)?\s*\d|"
            r"house\s*(?:no\.?)?\s*\d|village|vtc:|po:|h\.?\s*no)",
            flat, re.IGNORECASE,
        )
        if m:
            result["name"] = m.group(1).strip()

    if not result.get("address") and not result.get("address_components"):
        m = re.search(
            r"(?:flat\s*(?:no\.?)?\s*\d|house\s*(?:no\.?)?\s*\d|village|vtc:|po:|"
            r"plot\s*(?:no\.?)?\s*\d|h\.?\s*no)[\s\S]{5,300}?pin\s*code\s*:?\s*(\d{6})",
            flat, re.IGNORECASE,
        )
        if m:
            full_addr = flat[m.start():m.end()].strip()
            if len(full_addr) > 10:
                result["address"] = full_addr
                parsed = parse_aadhaar_address(full_addr)
                if parsed and parsed != {"raw": full_addr}:
                    result["address_components"] = parsed

    return validate_profile(result, "aadhaar")


# ─── SSC extractor ──────────────────────────────────────────────────────


def extract_ssc(lines):
    result = {"document_type": "SSC", "academic_level": "SSC"}
    sorted_l = sort_lines_reading_order(lines)
    flat = flat_text(sorted_l)

    for l in sorted_l:
        t = l["text"].strip()
        if re.search(r"maharashtra\s+state\s+board", t, re.IGNORECASE):
            result["board_name"] = t
        if re.search(r"division\s+\w+", t, re.IGNORECASE):
            m = re.search(r"division\s+(.+)", t, re.IGNORECASE)
            if m:
                result["division"] = m.group(1).strip()
        if re.search(r"examination.*statement.*marks", t, re.IGNORECASE):
            result["certificate_title"] = t

    for i, l in enumerate(sorted_l):
        t = l["text"].strip()
        if re.search(r"\bseat\s+no\.?", t, re.IGNORECASE):
            for j in range(i + 1, min(i + 4, len(sorted_l))):
                nt = sorted_l[j]["text"].strip()
                m = re.search(r"\b([A-Z]\d{5,6})\b", nt)
                if m:
                    result["seat_number"] = m.group(1)
                    break
        if re.search(r"\bcent(re|er)\s*no\.?", t, re.IGNORECASE):
            for j in range(i + 1, min(i + 3, len(sorted_l))):
                nt = sorted_l[j]["text"].strip()
                if re.match(r"^\d{3,4}$", nt):
                    result["center_number"] = nt
                    break
        if re.search(r"(?:dist\.?\s*)?school\s*no\.?", t, re.IGNORECASE):
            for j in range(i + 1, min(i + 3, len(sorted_l))):
                nt = sorted_l[j]["text"].strip()
                if re.match(r"^\d{2}\.\d{2}\.\d{3}$", nt):
                    result["school_or_college_number"] = nt
                    break
        if re.search(r"sr\.?\s*no\.?\s*of\s*statement", t, re.IGNORECASE):
            label_x = l["x"]
            for j in range(i + 1, min(i + 3, len(sorted_l))):
                nt = sorted_l[j]["text"].strip()
                if (abs(sorted_l[j]["x"] - label_x) <= 100
                    and nt
                    and not re.match(r"^[A-Z]\d{4,6}$", nt)):
                    result["sr_number_of_statement"] = nt
                    break

    if "seat_number" not in result:
        m = re.search(r"\b([A-Z]\d{5,6})\b", flat)
        if m:
            result["seat_number"] = m.group(1)

    month_map = {
        "JANUARY": "January", "FEBRUARY": "February", "MARCH": "March",
        "APRIL": "April", "MAY": "May", "JUNE": "June", "JULY": "July",
        "AUGUST": "August", "SEPTEMBER": "September", "OCTOBER": "October",
        "NOVEMBER": "November", "DECEMBER": "December"
    }
    for l in sorted_l:
        t = l["text"].strip()
        m = re.search(r"\b([A-Z]+)[\-\s]*(\d{4})\b", t)
        if m:
            mn = m.group(1).upper()
            if mn in month_map:
                result["exam_month"] = month_map[mn]
                result["exam_year"] = m.group(2)
                break
    if "exam_year" not in result:
        for l in sorted_l:
            t = l["text"].strip()
            m = re.search(r"\b([A-Z]+)[\-\s]*(\d{2})\b(?!\d)", t)
            if m:
                mn = m.group(1).upper()
                if mn in month_map:
                    result["exam_month"] = month_map[mn]
                    result["exam_year"] = "20" + m.group(2)
                    break

    # Subject area
    subject_start_y = None
    subject_end_y = None
    for l in sorted_l:
        t = l["text"].strip()
        if re.search(r"\b(?:subject\s*(?:code|name|s)?|name\s*of\s*subject|sub\s*code|course\s*(?:name|code)?|particulars)\b", t, re.IGNORECASE):
            subject_start_y = l["y"]
        if re.search(r"total?\s*marks", t, re.IGNORECASE):
            subject_end_y = l["y"]
            break

    subjects = []
    if subject_start_y and subject_end_y:
        subject_lines = [l for l in sorted_l if subject_start_y < l["y"] < subject_end_y]
        rows = []
        current_row = []
        for l in subject_lines:
            if not current_row:
                current_row = [l]
            elif abs(l["y"] - current_row[0]["y"]) <= 15:
                current_row.append(l)
            else:
                rows.append(current_row)
                current_row = [l]
        if current_row:
            rows.append(current_row)

        for row in rows:
            row.sort(key=lambda x: x["x"])
            if not row:
                continue
                
            first_entry = row[0]
            first_text = first_entry["text"].strip()
            
            # Skip headers or known meta lines
            if re.search(r"\b(subject\s*(?:code|name|s)?|name\s*of\s*subject|sub\s*code|medium|max\b|in\s+figures|figures|marks\s+in\s+words|in\s+words|obtained|total|percentage|result|pass|fail)\b", first_text, re.IGNORECASE):
                continue
                
            # Skip if the name is a number word or contains only number words (e.g. "SEVENTYONE")
            if len(first_text) <= 15 and any(w in first_text.upper() for w in ("ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE", "TEN", "ELEVEN", "TWELVE", "THIRTEEN", "FOURTEEN", "FIFTEEN", "SIXTEEN", "SEVENTEEN", "EIGHTEEN", "NINETEEN", "TWENTY", "THIRTY", "FORTY", "FIFTY", "SIXTY", "SEVENTY", "EIGHTY", "NINETY", "HUNDRED")):
                continue

            # Clean up subject code prefix
            subject_name = re.sub(r"^\s*(?:\d{1,3}|[A-Z]\d{1,2}|\d[A-Z]|\bENG\b)\s*", "", first_text, flags=re.IGNORECASE)
            subject_name = subject_name.strip().lstrip(".").strip()
            
            # Skip if the actual clean subject name is too short or is a number word or consists of noise symbols
            if not subject_name or len(re.sub(r"[^A-Za-z]", "", subject_name)) < 3 or _NUMBER_WORDS_RE.match(subject_name):
                continue
            if re.search(r"^[^A-Za-z0-9]", subject_name) or ("/" in subject_name and not re.search(r"\b\d/\d\b", subject_name)):
                continue

            max_marks = 0
            marks_obtained = 0
            marks_in_words = ""
            grade = ""
            medium = ""
            
            numbers_found = []
            for l in row[1:]:
                t = l["text"].strip()
                t_clean = re.sub(r"\s+", " ", t)
                t_upper = t_clean.upper()
                
                # Check if it is a number word
                if any(w in t_upper for w in ("FORTY", "FIFTY", "SIXTY", "SEVENTY", "EIGHTY", "NINETY",
                                              "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT",
                                              "NINE", "TEN", "HUNDRED")):
                    marks_in_words = t_clean
                # Check if it is numeric string
                elif re.match(r"^\d+$", re.sub(r"\s", "", t_clean)):
                    numbers_found.append(int(re.sub(r"[^\d]", "", t_clean)))
                # Check if it is medium
                elif t_upper in ("ENG", "MAR", "HIN", "GUJ", "URD"):
                    medium = t_clean
                # Check if it is a grade
                elif re.match(r"^[A-E]$", t_upper):
                    grade = t_upper

            # Assign numeric marks in order
            if len(numbers_found) >= 2:
                max_marks = numbers_found[0]
                marks_obtained = numbers_found[1]
            elif len(numbers_found) == 1:
                num_val = numbers_found[0]
                # Find the entry coordinates
                num_entry = next((e for e in row[1:] if re.match(r"^\d+$", re.sub(r"\s", "", e["text"]))), None)
                if num_entry:
                    if num_entry["x"] > 600:
                        marks_obtained = num_val
                    else:
                        max_marks = num_val
                else:
                    max_marks = num_val

            # Infer obtained marks from words if missing
            if marks_obtained == 0 and marks_in_words:
                total = 0
                for part in marks_in_words.upper().replace("-", " ").split():
                    if part in _WORD_TO_NUM:
                        total += _WORD_TO_NUM[part]
                if total > 0:
                    marks_obtained = total

            # Map to final format
            entry = {
                "subject_name": _normalize_subject_name(subject_name),
            }
            if max_marks > 0:
                entry["maximum_marks"] = max_marks
            else:
                entry["maximum_marks"] = 100 # Default fallback
                
            if marks_obtained > 0:
                entry["marks_obtained"] = marks_obtained
            if grade:
                entry["grade"] = grade
            if marks_in_words:
                entry["marks_in_words"] = marks_in_words
                
            subjects.append(entry)

    result["subjects"] = subjects

    # Infer garbled marks from words
    for s in subjects:
        if "marks_in_words" not in s:
            continue
        words = s["marks_in_words"].upper().replace("-", " ")
        total = 0
        for part in words.split():
            if part in _WORD_TO_NUM:
                total += _WORD_TO_NUM[part]
        if total == 0:
            continue
        cur = s.get("marks_obtained", 0) or 0
        if cur == 0 or (total > cur and cur < total * 0.5):
            s["marks_obtained"] = total

    marks_subjects = [s for s in subjects if "marks_obtained" in s]
    grade_subjects = [s for s in subjects if "grade" in s and "marks_obtained" not in s]
    result["total_subjects"] = len(subjects)
    result["has_grade_subjects"] = len(grade_subjects) > 0
    passed = all(
        s.get("marks_obtained", 0) >= (s.get("maximum_marks", 0) * 0.35)
        for s in marks_subjects
    ) if marks_subjects else False
    result["passed_all_subjects"] = passed

    # Name
    name_cands = []
    mother_cands = []
    for l in sorted_l:
        t = l["text"].strip()
        value, hint = strip_labels(t)
        if not value:
            # If label matched but value is empty (separated by gap), look to the right
            if hint == "mother_name":
                right_blocks = [
                    l2 for l2 in sorted_l 
                    if l2 != l and abs(l2["y"] - l["y"]) <= 15 and l2["x"] > l["x"]
                ]
                if right_blocks:
                    right_blocks.sort(key=lambda b: b["x"])
                    closest_val = right_blocks[0]["text"].strip()
                    if not _is_value_garbage(closest_val, "mother_name"):
                        value = closest_val
            elif hint in ("student_name", "name", "candidate_name"):
                right_blocks = [
                    l2 for l2 in sorted_l 
                    if l2 != l and abs(l2["y"] - l["y"]) <= 15 and l2["x"] > l["x"]
                ]
                if right_blocks:
                    right_blocks.sort(key=lambda b: b["x"])
                    closest_val = right_blocks[0]["text"].strip()
                    if not _is_value_garbage(closest_val, "student_name"):
                        value = closest_val

        if not value or _is_value_garbage(value, hint):
            continue
        if hint == "student_name" or hint == "name":
            name_cands.append((value, l.get("conf", 0.9), l))
        elif hint == "mother_name":
            mother_cands.append((value, l.get("conf", 0.9), l))

    if not name_cands:
        for i, l in enumerate(sorted_l):
            t = l["text"].strip()
            if "NAME" in t.upper() and "MOTHER" not in t.upper():
                for j in range(i + 1, min(i + 3, len(sorted_l))):
                    nt = sorted_l[j]["text"].strip()
                    if _NAME_VALUE_RE.match(nt) and "MOTHER" not in nt.upper():
                        name_cands.append((nt, sorted_l[j].get("conf", 0.85), sorted_l[j]))
                        break
                break

    if name_cands:
        result["candidate_name"] = select_best_field(name_cands, "candidate_name")
    if mother_cands:
        result["mother_name"] = select_best_field(mother_cands, "mother_name")

    # Percentage
    m = re.search(r"(\d{2,3}(?:\.\d{1,2})?)\s*%", flat)
    if m:
        result["percentage"] = m.group(1)
    else:
        for i, l in enumerate(sorted_l):
            t = l["text"].strip()
            if "PASS" in t.upper() or "RESULT" in t.upper() or "PERCENTAGE" in t.upper():
                for j in range(max(0, i - 2), min(len(sorted_l), i + 3)):
                    adj = sorted_l[j]["text"]
                    nums = re.findall(r"(?<!\d)(\d{1,3}\.\d{1,2})(?![.\d])", adj)
                    for n in nums:
                        if float(n) <= 100:
                            result["percentage"] = n
                            break
                break
        if "percentage" not in result:
            for l in sorted_l:
                t = l["text"].strip()
                if t.count(".") > 1:
                    continue
                nums = re.findall(r"(?<!\d)(\d{1,3}\.\d{2})(?![.\d])", t)
                for n in nums:
                    val = float(n)
                    if 2 <= val <= 100 and n != "22.10":
                        result["percentage"] = n
                        break

    # Total marks (anchor to percentage pair first — avoids picking header
    # codes like CENTRE NO / DIST.&SCHOOL NO as mark values)
    pair = _marks_pair_from_percentage(flat, result.get("percentage"))
    if pair:
        result["total_marks_obtained"] = str(pair[0])
        result["maximum_total_marks"] = str(pair[1])
    for i, l in enumerate(sorted_l):
        t = l["text"].strip()
        if re.search(r"total?\s+marks", t, re.IGNORECASE):
            nums = [n for n in re.findall(r"\b(\d{3,4})\b", t) if 100 <= int(n) <= 2000]
            if nums:
                if "maximum_total_marks" not in result:
                    result["maximum_total_marks"] = nums[0]
                if "PASS" in t.upper():
                    result["result"] = "PASS"
                elif "FAIL" in t.upper():
                    result["result"] = "FAIL"
                for j in range(i + 1, min(i + 6, len(sorted_l))):
                    adj = sorted_l[j]["text"].strip()
                    other = [n for n in re.findall(r"\b(\d{3,4})\b", adj) if 100 <= int(n) <= 2000]
                    for n in other:
                        if n != nums[0]:
                            result["total_marks_obtained"] = n
                            break
                    if "total_marks_obtained" in result:
                        break
                if "result" not in result:
                    for j in range(max(0, i - 2), min(len(sorted_l), i + 6)):
                        if "PASS" in sorted_l[j]["text"].upper():
                            result["result"] = "PASS"
                            break
                        elif "FAIL" in sorted_l[j]["text"].upper():
                            result["result"] = "FAIL"
                            break
                break

    # Whole-flat fallbacks for compact/single-line layouts
    if "result" not in result:
        m = re.search(r"\b(RESULT\s*[:.&\s-]*)?(PASS|FAIL)\b", flat)
        if m:
            result["result"] = m.group(2)

    for key, val in _header_codes_from_flat(flat).items():
        result.setdefault(key, val)

    if "exam_year" not in result:
        # Year column follows the DIST.&SCHOOL NO column in the header
        m = re.search(r"\d{2}\.\d{2}\.\d{3}\s+(\d{4})(?:\s+[A-Z]+-\d{2})?\s+(\d{3,6})", flat)
        if m:
            result["exam_year"] = m.group(1)
        else:
            m = re.search(r"\byear\s*of\s*exam[\s\S]{0,120}?\b(20\d{2})\b", flat, re.IGNORECASE)
            if m:
                result["exam_year"] = m.group(1)

    # ── Fallback for compact/unlabeled format ──
    if "candidate_name" not in result or "mother_name" not in result:
        name_candidates = []
        for l in sorted_l:
            t = l["text"].strip()
            if not t or re.search(r"\d", t) or ":" in t or "-" in t:
                continue
            upper = t.upper()
            if upper in ("PASS", "FAIL", "RESULT", "TOTAL", "PERCENTAGE", "DIVISION"):
                continue
            if any(w in upper for w in ("BOARD", "BNARD", "STATE", "EDUCATION", "EXAMINATION",
                                        "SECONDARY", "HIGHER", "DIVISION", "SCHOOL", "COLLEGE",
                                        "CENTRE", "DIST", "MONTH", "YEAR", "STREAM", "SCIENCE",
                                        "ARTS", "COMMERCE", "OF", "THE")):
                continue
            if re.match(r"^[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*$", t) and len(t) >= 3:
                name_candidates.append(t)
        seen = []
        for n in name_candidates:
            if n not in seen:
                seen.append(n)
        known_cand = result.get("candidate_name")
        if known_cand:
            seen = [n for n in seen if _text_similarity(n, known_cand) < 0.8]
            if "mother_name" not in result and len(seen) >= 1:
                result["mother_name"] = seen[0]
        else:
            if "candidate_name" not in result and len(seen) >= 1:
                result["candidate_name"] = seen[0]
            if "mother_name" not in result and len(seen) >= 2:
                result["mother_name"] = seen[1]

    if "total_marks_obtained" not in result or "maximum_total_marks" not in result:
        for i, l in enumerate(sorted_l):
            t = l["text"].strip().upper()
            if t in ("PASS", "FAIL") or t.startswith("PASS") or t.startswith("FAIL"):
                nums = []
                for l2 in sorted_l[i:]:
                    for n in re.findall(r"\b(\d{3,4})\b", l2["text"]):
                        if n not in nums:
                            nums.append(n)
                large = sorted([int(n) for n in nums if int(n) >= 100], reverse=True)
                if len(large) >= 2:
                    if "maximum_total_marks" not in result:
                        result["maximum_total_marks"] = str(large[0])
                    if "total_marks_obtained" not in result:
                        result["total_marks_obtained"] = str(large[1])
                break

    if "total_marks_obtained" in result and "maximum_total_marks" in result:
        try:
            ob = float(result["total_marks_obtained"])
            mx = float(result["maximum_total_marks"])
            if mx > 0:
                result["percentage_calculated"] = round(ob / mx * 100, 2)
        except (ValueError, TypeError):
            pass

    result["document_type"] = result.get("document_type", "SSC")
    return validate_profile(result, "ssc")


# ─── HSC extractor ──────────────────────────────────────────────────────


def extract_hsc(lines):
    print("[DEBUG POINT 3a] extract_hsc() input type: {}".format(type(lines).__name__))
    print("[DEBUG POINT 3a] extract_hsc() input is list: {}".format(isinstance(lines, list)))
    if isinstance(lines, list):
        print("[DEBUG POINT 3a] extract_hsc() input list length: {}".format(len(lines)))
        for i, line in enumerate(lines[:8]):
            if isinstance(line, dict):
                print("  {}: text={!r} x={} y={}".format(i, line.get('text',''), line.get('x',''), line.get('y','')))
            else:
                print("  {}: {!r}".format(i, line))
    else:
        print("[DEBUG POINT 3a] extract_hsc() input string preview: {!r}".format(str(lines)[:500]))
    result = {}
    sorted_l = sort_lines_reading_order(lines)
    flat = flat_text(sorted_l)

    m = re.search(r"Division\s*:\s*(\w+)", flat)
    if m:
        result["division"] = m.group(1)

    m = re.search(r"\b(STREAM)\b", flat)
    if m:
        for l in sorted_l:
            if "STREAM" in l["text"]:
                idx = sorted_l.index(l)
                for j in range(idx + 1, min(idx + 3, len(sorted_l))):
                    nt = sorted_l[j]["text"].strip()
                    if nt.upper() in ("ARTS", "SCIENCE", "COMMERCE", "VOCATIONAL", "SCI", "COM"):
                        result["stream"] = nt.upper()
                        break
                    if abs(sorted_l[j]["y"] - l["y"]) <= 40 and re.match(r"^[A-Z]{4,}$", nt):
                        result["stream"] = nt
                        break
                break

    m = re.search(r"\b([A-Z]\d{5,6})\b", flat)
    if m:
        result["seat_number"] = m.group(1)

    m = re.search(r"\b([A-Z]+)\s*[-–]\s*(\d{4})\b", flat)
    if m:
        month = m.group(1).title()
        if month in ("January","February","March","April","May","June",
                     "July","August","September","October","November","December",
                     "Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"):
            result["exam_month"] = month
            result["exam_year"] = m.group(2)
    if "exam_year" not in result:
        m = re.search(r"\b([A-Z]+)\s*[-–]\s*(\d{2})\b(?!\d)", flat)
        if m:
            month = m.group(1).title()
            if month in ("January","February","March","April","May","June",
                         "July","August","September","October","November","December",
                         "Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"):
                result["exam_month"] = month
                result["exam_year"] = "20" + m.group(2)

    m = re.search(r"(HIGHER SECONDARY CERTIFICATE EXAMINATION[^,]+)", flat)
    if m:
        result["certificate_title"] = m.group(1).strip()

    name_cands = []
    mother_cands = []
    for l in sorted_l:
        t = l["text"].strip()
        value, hint = strip_labels(t)
        if not value:
            # If label matched but value is empty (separated by gap), look to the right
            if hint == "mother_name":
                right_blocks = [
                    l2 for l2 in sorted_l 
                    if l2 != l and abs(l2["y"] - l["y"]) <= 15 and l2["x"] > l["x"]
                ]
                if right_blocks:
                    right_blocks.sort(key=lambda b: b["x"])
                    closest_val = right_blocks[0]["text"].strip()
                    if not _is_value_garbage(closest_val, "mother_name"):
                        value = closest_val
            elif hint in ("student_name", "name", "candidate_name"):
                right_blocks = [
                    l2 for l2 in sorted_l 
                    if l2 != l and abs(l2["y"] - l["y"]) <= 15 and l2["x"] > l["x"]
                ]
                if right_blocks:
                    right_blocks.sort(key=lambda b: b["x"])
                    closest_val = right_blocks[0]["text"].strip()
                    if not _is_value_garbage(closest_val, "student_name"):
                        value = closest_val

        if not value or _is_value_garbage(value, hint):
            continue
        if hint in ("student_name", "name"):
            name_cands.append((value, l.get("conf", 0.9), l))
        elif hint == "mother_name":
            mother_cands.append((value, l.get("conf", 0.9), l))

    if not name_cands:
        for i, l in enumerate(sorted_l):
            t = l["text"].upper()
            if "FULL NAME" in t or "CANDIDATES NAME" in t:
                if "MOTHER" not in t:
                    for j in range(i + 1, min(i + 3, len(sorted_l))):
                        nt = sorted_l[j]["text"].strip()
                        if _NAME_VALUE_RE.match(nt) and "MOTHER" not in nt.upper():
                            name_cands.append((nt, sorted_l[j].get("conf", 0.85), sorted_l[j]))
                            break
                break

    if name_cands:
        result["candidate_name"] = select_best_field(name_cands, "student_name")
    if mother_cands:
        result["mother_name"] = select_best_field(mother_cands, "mother_name")

    # Subject table
    table_start_y = None
    table_end_y = None
    for l in sorted_l:
        t = l["text"].strip()
        if re.search(r"\b(?:subject\s*(?:code|name|s)?|name\s*of\s*subject|sub\s*code|course\s*(?:name|code)?|particulars)\b", t, re.IGNORECASE):
            table_start_y = l["y"]
        if table_start_y and re.search(r"(total?\s*marks|percentage|result|passed|failed)", t, re.IGNORECASE):
            table_end_y = l["y"]
            break

    if table_start_y is not None:
        sorted_yx = sorted([l for l in sorted_l if table_start_y + 10 <= l["y"] < (table_end_y or 9999)],
                           key=lambda l: (l["y"], l["x"]))
    else:
        sorted_yx = []
    rows = {}
    for l in sorted_yx:
        t = l["text"].strip()
        if any(kw in t.upper() for kw in ("RESULT", "PASS", "FAIL", "TOTAL", "PERCENTAGE",
                                          "NOTE", "OVERLEAF", "SECRETARY", "PURPOSE", "VALID ONLY")):
            continue
        if re.match(r"^(Subject|Medium|Max|Figures|In Words|Mark|WRTM|NAME\s+OF\s+SUBJECT)", t, re.IGNORECASE):
            continue
        if len(t) < 2:
            continue
        y = l["y"]
        found = False
        for band_y in list(rows.keys()):
            if any(abs(y - item["y"]) <= 15 for item in rows[band_y]):
                rows[band_y].append(l)
                found = True
                break
        if not found:
            rows[y] = [l]

    subjects = []
    for y, entries in sorted(rows.items()):
        # Sort row elements left-to-right
        entries = sorted(entries, key=lambda e: e["x"])
        if not entries:
            continue
            
        first_entry = entries[0]
        first_text = first_entry["text"].strip()
        
        # Skip headers or known meta lines
        if re.search(r"\b(subject\s*(?:code|name|s)?|name\s*of\s*subject|sub\s*code|medium|max\b|in\s+figures|figures|marks\s+in\s+words|in\s+words|obtained|total|percentage|result|pass|fail)\b", first_text, re.IGNORECASE):
            continue
            
        # Skip if the name is a number word or contains only number words (e.g. "SEVENTYONE")
        if len(first_text) <= 15 and any(w in first_text.upper() for w in ("ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE", "TEN", "ELEVEN", "TWELVE", "THIRTEEN", "FOURTEEN", "FIFTEEN", "SIXTEEN", "SEVENTEEN", "EIGHTEEN", "NINETEEN", "TWENTY", "THIRTY", "FORTY", "FIFTY", "SIXTY", "SEVENTY", "EIGHTY", "NINETY", "HUNDRED")):
            continue

        # Clean up subject code prefix
        subject_name = re.sub(r"^\s*(?:\d{1,3}|[A-Z]\d{1,2}|\d[A-Z]|\bENG\b)\s*", "", first_text, flags=re.IGNORECASE)
        subject_name = subject_name.strip().lstrip(".").strip()
        
        # Skip if the actual clean subject name is too short or is a number word or consists of noise symbols
        if not subject_name or len(re.sub(r"[^A-Za-z]", "", subject_name)) < 3 or _NUMBER_WORDS_RE.match(subject_name):
            continue
        if re.search(r"^[^A-Za-z0-9]", subject_name) or ("/" in subject_name and not re.search(r"\b\d/\d\b", subject_name)):
            continue
            
        max_marks = 0
        marks_obtained = 0
        marks_in_words = ""
        grade = ""
        medium = ""
        
        numbers_found = []
        for l in entries[1:]:
            t = l["text"].strip()
            t_clean = re.sub(r"\s+", " ", t)
            t_upper = t_clean.upper()
            
            # Check if it is a number word
            if any(w in t_upper for w in ("FORTY", "FIFTY", "SIXTY", "SEVENTY", "EIGHTY", "NINETY",
                                          "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT",
                                          "NINE", "TEN", "HUNDRED")):
                marks_in_words = t_clean
            # Check if it is numeric string
            elif re.match(r"^\d+$", re.sub(r"\s", "", t_clean)):
                numbers_found.append(int(re.sub(r"[^\d]", "", t_clean)))
            # Check if it is medium
            elif t_upper in ("ENG", "MAR", "HIN", "GUJ", "URD"):
                medium = t_clean
            # Check if it is a grade
            elif re.match(r"^[A-E]$", t_upper):
                grade = t_upper

        # Assign numeric marks in order
        if len(numbers_found) >= 2:
            max_marks = numbers_found[0]
            marks_obtained = numbers_found[1]
        elif len(numbers_found) == 1:
            num_val = numbers_found[0]
            # Find the entry coordinates
            num_entry = next((e for e in entries[1:] if re.match(r"^\d+$", re.sub(r"\s", "", e["text"]))), None)
            if num_entry:
                if num_entry["x"] > 900:
                    marks_obtained = num_val
                else:
                    max_marks = num_val
            else:
                max_marks = num_val

        # Infer obtained marks from words if missing
        if marks_obtained == 0 and marks_in_words:
            total = 0
            for part in marks_in_words.upper().replace("-", " ").split():
                if part in _HSC_WORD_NUM:
                    total += _HSC_WORD_NUM[part]
            if total > 0:
                marks_obtained = total

        # Map to final format
        entry = {
            "subject_name": _normalize_subject_name(subject_name),
        }
        if max_marks > 0:
            entry["maximum_marks"] = max_marks
        else:
            entry["maximum_marks"] = 100 # Default fallback
            
        if marks_obtained > 0:
            entry["marks_obtained"] = marks_obtained
        if grade:
            entry["grade"] = grade
        if marks_in_words:
            entry["marks_in_words"] = marks_in_words
            
        subjects.append(entry)

    result["subjects"] = subjects

    # Result
    for l in sorted_l:
        t = l["text"].strip().upper()
        if t == "PASS" or t.startswith("PASS"):
            result["result"] = "PASS"
            break
        if t == "FAIL" or t.startswith("FAIL"):
            result["result"] = "FAIL"
            break
    if "result" not in result:
        m = re.search(r"\b(RESULT\s*[:.&\s-]*)?(PASS|FAIL)\b", flat)
        if m:
            result["result"] = m.group(2)

    # Percentage
    m = re.search(r"(\d{2,3}(?:\.\d{1,2})?)\s*%", flat)
    if m:
        result["percentage"] = m.group(1)
    else:
        for i, l in enumerate(sorted_l):
            t = l["text"].strip()
            if "PASS" in t.upper() or "RESULT" in t.upper() or "PERCENTAGE" in t.upper():
                for j in range(max(0, i - 2), min(len(sorted_l), i + 3)):
                    nums = re.findall(r"(?<!\d)(\d{1,3}\.\d{2})(?![.\d])", sorted_l[j]["text"])
                    for n in nums:
                        if 2 <= float(n) <= 100:
                            result["percentage"] = n
                            break
                break
        if "percentage" not in result:
            for l in sorted_l:
                t = l["text"].strip()
                nums = re.findall(r"(?<!\d)(\d{1,3}\.\d{2})(?![.\d])", t)
                for n in nums:
                    if 2 <= float(n) <= 100:
                        result["percentage"] = n
                        break

    # Total marks (anchor to percentage pair first — avoids picking header
    # codes like CENTRE NO / DIST.&HR.SEC.SCHOOL NO as mark values)
    pair = _marks_pair_from_percentage(flat, result.get("percentage"))
    if pair:
        result["total_marks_obtained"] = str(pair[0])
        result["maximum_total_marks"] = str(pair[1])
    m = re.search(r"(\d{2,4})\s*/\s*(\d{2,4})", flat)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        result.setdefault("total_marks_obtained", str(min(a, b)))
        result.setdefault("maximum_total_marks", str(max(a, b)))
    else:
        for i, l in enumerate(sorted_l):
            t = l["text"].strip()
            if "TOTAL" in t.upper():
                nums = [n for n in re.findall(r"\b(\d{3,4})\b", t) if 100 <= int(n) <= 2000]
                if nums:
                    result.setdefault("maximum_total_marks", nums[0])
                for j in range(i + 1, min(i + 4, len(sorted_l))):
                    nt = sorted_l[j]["text"].strip()
                    m_obt = re.match(r"^(\d{3})$", nt)
                    if m_obt:
                        result.setdefault("total_marks_obtained", m_obt.group(1))
                        break
                break

    # ── Fallback for compact/unlabeled format (non-Maharashtra board) ──
    if "seat_number" not in result:
        m = re.search(r"\b([A-Z]\d{5,6})\b", flat)
        if m:
            result["seat_number"] = m.group(1)

    for key, val in _header_codes_from_flat(flat).items():
        result.setdefault(key, val)

    if "stream" not in result:
        for l in sorted_l[:10]:
            t = l["text"].strip().upper()
            if t in ("ARTS", "SCIENCE", "COMMERCE", "VOCATIONAL", "SCI", "COM"):
                result["stream"] = t
                break

    if "exam_year" not in result:
        m = re.search(r"\b((?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)[A-Z]*)\s*[-–]\s*(\d{2})\b", flat, re.IGNORECASE)
        if m:
            mn = m.group(1).title()
            if mn in ("January","February","March","April","May","June",
                      "July","August","September","October","November","December"):
                result["exam_month"] = mn
                result["exam_year"] = "20" + m.group(2)

    if "candidate_name" not in result or "mother_name" not in result:
        name_candidates = []
        for l in sorted_l:
            t = l["text"].strip()
            if not t or re.search(r"\d", t) or ":" in t or "-" in t:
                continue
            upper = t.upper()
            if upper in ("PASS", "FAIL", "RESULT", "TOTAL", "PERCENTAGE", "DIVISION"):
                continue
            if any(w in upper for w in ("BOARD", "BNARD", "STATE", "EDUCATION", "EXAMINATION",
                                        "SECONDARY", "HIGHER", "DIVISION", "SCHOOL", "COLLEGE",
                                        "CENTRE", "DIST", "MONTH", "YEAR", "STREAM", "SCIENCE",
                                        "ARTS", "COMMERCE", "OF", "THE")):
                continue
            if re.match(r"^[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*$", t) and len(t) >= 3:
                name_candidates.append(t)
        seen = []
        for n in name_candidates:
            if n not in seen:
                seen.append(n)
        known_cand = result.get("candidate_name")
        if known_cand:
            seen = [n for n in seen if _text_similarity(n, known_cand) < 0.8]
            if "mother_name" not in result and len(seen) >= 1:
                result["mother_name"] = seen[0]
        else:
            if "candidate_name" not in result and len(seen) >= 1:
                result["candidate_name"] = seen[0]
            if "mother_name" not in result and len(seen) >= 2:
                result["mother_name"] = seen[1]

    if "total_marks_obtained" not in result or "maximum_total_marks" not in result:
        for i, l in enumerate(sorted_l):
            t = l["text"].strip().upper()
            if t in ("PASS", "FAIL") or t.startswith("PASS") or t.startswith("FAIL"):
                nums = []
                for l2 in sorted_l[i:]:
                    for n in re.findall(r"\b(\d{3,4})\b", l2["text"]):
                        if n not in nums:
                            nums.append(n)
                large = sorted([int(n) for n in nums if int(n) >= 100], reverse=True)
                if len(large) >= 2:
                    if "maximum_total_marks" not in result:
                        result["maximum_total_marks"] = str(large[0])
                    if "total_marks_obtained" not in result:
                        result["total_marks_obtained"] = str(large[1])
                break

    # Computed fields
    if subjects:
        result["total_subjects"] = len(subjects)
        has_grade = any(s.get("grade") for s in subjects)
        result["has_grade_subjects"] = has_grade
        numeric_subs = [s for s in subjects if s.get("marks_obtained", 0) > 0]
        if numeric_subs and "maximum_total_marks" not in result:
            result["maximum_total_marks"] = str(sum(s["maximum_marks"] for s in subjects
                                                     if s.get("maximum_marks", 0) > 0))
        if numeric_subs and "total_marks_obtained" not in result:
            result["total_marks_obtained"] = str(sum(s["marks_obtained"] for s in numeric_subs))
        if "total_marks_obtained" in result and "maximum_total_marks" in result:
            try:
                obtained = int(result["total_marks_obtained"])
                max_marks_total = int(result["maximum_total_marks"])
                result["percentage_calculated"] = round(obtained / max_marks_total * 100, 1)
            except (ValueError, ZeroDivisionError):
                pass
        if "result" not in result:
            passed_count = sum(1 for s in numeric_subs
                              if s.get("marks_obtained", 0) >= s.get("maximum_marks", 100) * 0.35)
            result["passed_all_subjects"] = passed_count == len(numeric_subs)
        else:
            result["passed_all_subjects"] = result["result"] == "PASS"

    print("[DEBUG POINT 3b] extract_hsc() raw result dict BEFORE validate_profile:")
    for k, v in sorted(result.items()):
        if isinstance(v, list) and len(v) > 0:
            print("  {!r}: list of {} items".format(k, len(v)))
            for i, item in enumerate(v[:3]):
                print("    [{}] {!r}".format(i, item))
        else:
            print("  {!r}: {!r}".format(k, v))
    print("[DEBUG POINT 3b] validate_profile returns: {!r}".format(validate_profile(result, "hsc")))
    return validate_profile(result, "hsc")


# ─── LC extractor ──────────────────────────────────────────────────────


def extract_lc(lines):
    result = {"document_type": "LC"}
    sorted_l = sort_lines_reading_order(lines)

    def _val(t):
        return re.sub(r"^[:\-]+\s*", "", t.strip()).strip()

    # Serial No.
    for l in sorted_l:
        m = re.search(r"\bserial\s+no\.?\s*[:.]?\s*(\d{3,})", l["text"], re.I)
        if not m:
            m = re.search(r"\bsr\.?\s*no\.?\s*[:.]?\s*(\d{3,})", l["text"], re.I)
        if m:
            result["serial_no"] = m.group(1)
            break

    # UID No.
    for i, l in enumerate(sorted_l):
        if re.search(r"\b(?:uid|unique\s+id)\s*no\.?", l["text"], re.IGNORECASE):
            for j in range(i, min(i + 2, len(sorted_l))):
                clean = sorted_l[j]["text"].replace(" ", "")
                m = re.search(r"(\d{12})", clean)
                if m:
                    result["uid_number"] = m.group(1)
                    break
            break

    # Institution name
    inst_lines = []
    for l in sorted_l:
        if re.match(r"^\d+\)", l["text"].strip()):
            break
        if l["x"] < 800 and l["y"] < 700 and len(l["text"].strip()) > 5:
            inst_lines.append(l["text"])
    if inst_lines:
        for t in inst_lines:
            if re.match(r"^[A-Z][A-Z.\s]+$", t, re.IGNORECASE) and len(t) < 60:
                result.setdefault("institution", {})["name"] = t
                break

    for l in sorted_l:
        if re.search(r"\bdr\.?\s*\w", l["text"], re.IGNORECASE) and l["x"] > 1000:
            result.setdefault("institution", {})["principal"] = l["text"].strip()
            break

    # Group by item number
    items = []
    current_group = []
    current_no = None
    for l in sorted_l:
        m = re.match(r"^\s*(\d{1,2})\)", l["text"])
        if m:
            if current_no is not None:
                items.append((current_no, current_group))
            current_no = int(m.group(1))
            current_group = [l]
        elif current_no is not None:
            current_group.append(l)
    if current_no is not None:
        items.append((current_no, current_group))

    def _get_value(group, label_pattern=None):
        parts = []
        for l in group:
            t = l["text"].strip()
            if not t or len(t) < 2:
                continue
            if label_pattern and re.search(label_pattern, t, re.IGNORECASE):
                continue
            if l["x"] > 800 or re.match(r"^[:\-]", t):
                v = _val(t)
                if v and len(v) >= 2:
                    parts.append(v)
        return " ".join(parts) if parts else ""

    for item_no, group in items:
        if item_no == 1:
            v = _get_value(group)
            if v:
                result["student_name"] = v
        elif item_no == 2:
            v = _get_value(group)
            if v:
                result["mother_name"] = v
        elif item_no == 3:
            v = _get_value(group)
            if v:
                result["nationality"] = v
        elif item_no == 4:
            v = _get_value(group)
            if v:
                result["mother_tongue"] = v
        elif item_no == 5:
            v = _get_value(group)
            if v:
                result["religion"] = v
        elif item_no == 6:
            v = _get_value(group)
            if v:
                result["caste"] = v
        elif item_no == 7:
            v = _get_value(group)
            if v and v not in (":-", "-", ":", ""):
                result["sub_caste"] = v
        elif item_no == 8:
            v = _get_value(group)
            if v:
                result["place_of_birth"] = {"city": v}
        elif item_no == 9:
            for l in group:
                t = l["text"].strip()
                m = re.search(r"\b(\d{2}/\d{2}/\d{4})\b", t)
                if m and l["x"] > 500:
                    result["date_of_birth"] = m.group(1)
                elif re.match(r"^TWENTY|^TWO|^THREE|^FOUR|^FIVE|^SIX|^SEVEN|^EIGHT|^NINE|^TEN|^ELEVEN|^TWELVE",
                              t, re.IGNORECASE):
                    result["date_of_birth_in_words"] = t
        elif item_no == 10:
            v = _get_value(group)
            if v:
                m = re.match(r"(.+?)\s+(STD\S+)", v, re.IGNORECASE)
                if m:
                    result["last_school"] = {
                        "name": m.group(1).strip(),
                        "standard": m.group(2).strip()
                    }
                else:
                    result["last_school"] = {"name": v}
        elif item_no == 11:
            parts = []
            for l in group:
                t = l["text"].strip()
                if l["x"] > 800 or re.match(r"^[:\-]", t):
                    parts.append(_val(t))
            joined = " ".join(parts)
            m1 = re.search(r"\b(\d{2}/\d{2}/\d{4})\b", joined)
            m2 = re.search(r"\b(STD\s*\w+)", joined, re.IGNORECASE)
            if m1 or m2:
                result["admission"] = {}
                if m1:
                    result["admission"]["date"] = m1.group(1)
                if m2:
                    result["admission"]["standard"] = m2.group(1).strip()
        elif item_no == 12:
            v = _get_value(group)
            if v:
                result["progress"] = v
        elif item_no == 13:
            v = _get_value(group)
            if v:
                result["conduct"] = v
        elif item_no == 14:
            v = _get_value(group)
            if v:
                result.setdefault("leaving", {})["date"] = v
        elif item_no == 15:
            parts = []
            for l in group:
                t = l["text"].strip()
                if l["x"] > 800 or re.match(r"^[:\-]", t):
                    parts.append(_val(t))
            joined = " ".join(parts)
            m_std = re.search(r"\b(STD\s*\w+)", joined, re.IGNORECASE)
            m_date = re.search(r"\b(\d{2}/\d{2}/\d{4})\b", joined)
            if m_std or m_date:
                result.setdefault("leaving", {})
                if m_std:
                    result["leaving"]["studying_standard"] = m_std.group(1).strip()
                if m_date:
                    result["leaving"]["studying_since_date"] = m_date.group(1)
        elif item_no == 16:
            v = _get_value(group)
            if not v:
                for l in group:
                    t = l["text"].strip()
                    if not re.search(r"reason\s*(?:for|of)\s*leaving", t, re.I):
                        cand_v = _val(t)
                        if cand_v and len(cand_v) >= 2:
                            v = cand_v
                            break
            if v:
                result.setdefault("leaving", {})["reason"] = v
        elif item_no == 17:
            v = _get_value(group)
            if v:
                result.setdefault("leaving", {})["remarks"] = v

    # ── Fallback: merged/single-line OCR (numbered items never match) ──
    flat = flat_text(sorted_l)

    # Board — always scanned from flat text (the numbered parser has no board item)
    if "board" not in result:
        m = re.search(r"\b(maharashtra state board)\b", flat, re.I)
        if not m:
            m = re.search(r"\bboard\s*[:.]?\s*([A-Za-z]{2,20})(?=\s+[A-Z]|$)", flat, re.I)
        if m:
            result["board"] = m.group(1).strip().upper()

    if "student_name" not in result or "date_of_birth" not in result:

        if "student_name" not in result:
            m = re.search(
                r"1\.?\s*name of the pupil in full\s*[:.]?\s*([A-Z][A-Za-z\s.]+?)\s*\(",
                flat, re.I,
            )
            if not m:
                m = re.search(
                    r"name of the pupil in full\s*[:.]?\s*([A-Z][A-Za-z\s.]+?)(?=\s+\d+\.|\s*$)",
                    flat, re.I,
                )
            if m:
                name = re.sub(r"\s+", " ", m.group(1)).strip().rstrip(".")
                if name:
                    result["student_name"] = name

        if "date_of_birth" not in result:
            m = re.search(
                r"date of birth(?:[^0-9]{0,60}?)(\d{1,2}[./-]\s?\d{1,2}[./-]\s?\d{2,4})",
                flat, re.I,
            )
            if m:
                dob = re.sub(r"\s+", "", m.group(1))
                result["date_of_birth"] = dob

        if not result.get("leaving", {}).get("date"):
            m = re.search(
                r"date of leaving\s*(?:school|college)?\s*[:.]?\s*(\d{1,2}[./-]\s?\d{1,2}[./-]\s?\d{2,4})",
                flat, re.I,
            )
            if not m:
                m = re.search(
                    r"date of leaving\s*(?:school|college)?\s*[:.]?\s*([0Oo]?\d)[.\-/ ]+([0Oo]?\d)[.\-/ ]+(\d{2,4})\b",
                    flat, re.I,
                )
            if m:
                if m.lastindex and m.lastindex == 3:
                    parts = [re.sub(r"[Oo]", "0", g) for g in m.groups()]
                    result.setdefault("leaving", {})["date"] = "/".join(parts)
                else:
                    result.setdefault("leaving", {})["date"] = re.sub(r"\s+", "", m.group(1))

        if not result.get("admission", {}).get("date"):
            m = re.search(
                r"date of admission\s*(?:in this school)?\s*[:.]?\s*(\d{1,2}[./-]\s?\d{1,2}[./-]\s?\d{2,4})",
                flat, re.I,
            )
            if m:
                result.setdefault("admission", {})["date"] = re.sub(r"\s+", "", m.group(1))

        if "caste" not in result:
            m = re.search(
                r"caste\s*(?:\(with sub caste\))?\s*[:.]?\s*([A-Za-z][A-Za-z\s]{1,30}?)(?=\s+(?:nationality|date|mother|place|tal)|$)",
                flat, re.I,
            )
            if m:
                caste = m.group(1).strip()
                if caste.lower() not in ("place of birth", "sub-caste", "subcaste"):
                    result["caste"] = caste

        if "place_of_birth" not in result:
            m = re.search(
                r"place of birth\s*[:.]?\s*([A-Z][A-Za-z\s]+?)\s*(?:tal\b|dist\b)",
                flat, re.I,
            )
            if m:
                result["place_of_birth"] = {"city": m.group(1).strip()}

    if not result.get("leaving", {}).get("reason"):
        m = re.search(
            r"(?:16\.?\s*)?(?:reason\s*(?:for|of)\s*leaving(?:\s*(?:the\s*)?(?:school|college|institution|classes))?|reason\s*for\s*(?:tc|leaving))\s*[:.\-]?\s*([A-Za-z0-9\s.,\-/]+?)(?=\s+\d{1,2}\.|\s*17\.|\s*remarks|\s*conduct|\s*$)",
            flat,
            re.I,
        )
        if m:
            r_val = re.sub(r"\s+", " ", m.group(1)).strip().strip(":-").strip()
            if r_val and len(r_val) >= 2 and not re.match(r"^\d+\)", r_val):
                result.setdefault("leaving", {})["reason"] = r_val

    return validate_profile(result, "lc")


# ─── Router ─────────────────────────────────────────────────────────────


EXTRACTORS = {
    "aadhaar": extract_aadhaar,
    "ssc": extract_ssc,
    "hsc": extract_hsc,
    "lc": extract_lc,
    "leaving_certificate": extract_lc,
    "ssc_marksheet": extract_ssc,
    "hsc_marksheet": extract_hsc,
}


# ─── Line-based document classifier ────────────────────────────────────


def classify_from_lines(lines) -> str:
    """Classify document type from OCR lines (no LLM, no flat text).

    Order matters: check for strong document-type markers first (LC,
    then scored SSC/HSC keywords), then fall back to aadhaar (which
    matches on 12-digit numbers that may appear in non-aadhaar documents).
    """
    sorted_l = sort_lines_reading_order(lines)
    flat = flat_text(sorted_l)
    upper = flat.upper()

    # LC: strong flat-text signal (works even when OCR misses numbered items)
    if "LEAVING CERTIFICATE" in upper:
        if any(kw in upper for kw in
               ["LAST SCHOOL", "DATE OF LEAVING", "PROGRESS", "CONDUCT",
                "SERIAL NO", "CASTE", "RELIGION", "PLACE OF BIRTH",
                "MOTHER TONGUE", "REASON OF LEAVING"]):
            return "lc"
        # If "LEAVING CERTIFICATE" but no secondary LC keywords, still check numbered items
        item_count = sum(1 for l in sorted_l if re.match(r"^\s*\d{1,2}\)", l["text"]))
        if item_count >= 5:
            return "lc"

    # Scored SSC vs HSC keywords. Exact-word matches only — no substring
    # traps ("DIVISIONAL" must not match "DIVISION"). The board-name line
    # ("...SECONDARY AND HIGHER SECONDARY...") appears on BOTH marksheet
    # types, so "HIGHER SECONDARY" is not discriminating and is not counted.
    ssc_kw = 0
    if "SECONDARY SCHOOL CERTIFICATE" in upper:
        ssc_kw += 3
    if re.search(r"\bSSC\b", upper):
        ssc_kw += 3
    if "YEAR OF EXAM (MAIN)" in upper:
        ssc_kw += 1
    if "DIST.&SCHOOL NO" in upper and "HR.SEC" not in upper:
        ssc_kw += 1

    hsc_kw = 0
    if re.search(r"\bHSC\b", upper):
        hsc_kw += 3
    if "STREAM" in upper:
        hsc_kw += 2
    if "MONTH&YEAR" in upper:
        hsc_kw += 1
    if "DIST.&HR.SEC" in upper:
        hsc_kw += 1

    # Stream bonus bounded to header lines BEFORE the subject table
    # (avoids matching subject names like "SCIENCE & TECHNOLOGY").
    marker_idx = len(sorted_l)
    for i, l in enumerate(sorted_l):
        if re.search(r"subject\s+code|marks\s+obtained", l["text"], re.IGNORECASE):
            marker_idx = i
            break
    header_text = " ".join(l["text"] for l in sorted_l[:min(8, marker_idx)]).upper()
    if hsc_kw >= 1 and re.search(r"\b(SCIENCE|ARTS|COMMERCE)\b", header_text):
        hsc_kw += 1

    if ssc_kw or hsc_kw:
        if hsc_kw >= ssc_kw:
            return "hsc"
        return "ssc"

    # Fallback: check for seat number pattern
    if re.search(r"\b[A-Z]\d{5,6}\b", flat):
        if "TOTAL" in upper and re.search(r"\b\d{3}\b", flat):
            return "hsc"
        return "ssc"

    # Aadhaar: 12-digit number (check last since other docs often contain aadhaar)
    if re.search(r"\b\d{4}\s?\d{4}\s?\d{4}\b", flat):
        return "aadhaar"

    return "unknown"
