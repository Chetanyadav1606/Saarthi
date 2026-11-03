"""
Agentic co-filling of the structured admission application.
Hybrid Two-Tier Extraction:
- Tier 1: Local AI parsing via Ollama (qwen2.5:1.5b) with schema guardrails.
- Tier 2: Enhanced deterministic regex & domain taxonomy fallback.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.config import get_settings
from app.models.admission_application import AdmissionApplication
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.services.extraction.document_classifier import document_checklist, TYPE_DISPLAY_NAMES

logger = logging.getLogger("saarthi.admission_assistant")

APPLICATION_STRING_FIELDS: Tuple[str, ...] = (
    "full_name",
    "email",
    "phone",
    "address_line1",
    "city",
    "state",
    "postal_code",
    "country",
    "program_choice",
    "previous_institution",
    "board_10",
    "percentage_10",
    "board_12",
    "percentage_12",
    "gender",
    "aadhaar_masked",
    "nationality",
    "category",
    "stream",
    "seat_no_10",
    "seat_no_12",
    "passing_year_10",
    "passing_year_12",
    "guardian_name",
    "guardian_phone",
    "extracurriculars",
    "statement_of_purpose",
)


BRANCH_PATTERNS = [
    # "IT"/"EE" only as upper-case acronyms or "it branch": the English word "it" is not a branch.
    (r"\b(?:computer(?:\s+engineering|\s+science)?|cse|information\s+technology|it\s+(?:branch|engineering))\b|(?-i:\bIT\b)", "Computer Engineering"),
    (r"\b(?:artificial\s+intelligence(?:\s+and\s+machine\s+learning)?|ai\s*(?:&|and)\s*ml|aiml|machine\s+learning)\b", "Artificial Intelligence & Machine Learning"),
    (r"\b(?:mechanical(?:\s+engineering)?|mech)\b", "Mechanical Engineering"),
    (r"\b(?:civil(?:\s+engineering)?)\b", "Civil Engineering"),
    (r"\b(?:electrical(?:\s+engineering)?)\b|(?-i:\bEE\b)", "Electrical Engineering"),
    (r"\b(?:electronics(?:\s+and\s+telecommunication)?|entc|extc|ece)\b", "Electronics & Telecommunication"),
    (r"\b(?:data\s+science)\b", "Data Science"),
    (r"\b(?:robotics|automation)\b", "Robotics & Automation"),
]


# Demonym -> country for the nationality slot; anything else is stored as typed.
NATIONALITY_COUNTRIES = {
    "indian": ("Indian", "India"),
    "india": ("Indian", "India"),
    "bharat": ("Indian", "India"),
    "bharatiya": ("Indian", "India"),
    "nepali": ("Nepali", "Nepal"),
    "nepalese": ("Nepali", "Nepal"),
    "nepal": ("Nepali", "Nepal"),
    "bangladeshi": ("Bangladeshi", "Bangladesh"),
    "bangladesh": ("Bangladeshi", "Bangladesh"),
    "sri lankan": ("Sri Lankan", "Sri Lanka"),
    "sri lanka": ("Sri Lankan", "Sri Lanka"),
    "bhutanese": ("Bhutanese", "Bhutan"),
    "bhutan": ("Bhutanese", "Bhutan"),
}

# Leading phrases stripped from a bare slot answer ("Nationality Indian", "my father's name is ...").
SLOT_ANSWER_PREFIX = re.compile(
    r"^\s*(?:(?:my|his|her)\s+)?"
    r"(?:nationality|citizenship|country|i\s+am|i'm|i\s+am\s+an?|"
    r"(?:father|mother|parent|guardian)(?:'s)?(?:\s+(?:full\s+)?name)?|name)"
    r"\s*(?:is|:|-)?\s*",
    re.I,
)

NATIONALITY_SLOTS = ("country", "nationality")


def _resolve_active_slot(
    extracted: Dict[str, str], message: str, active_slot: Optional[str]
) -> Dict[str, str]:
    """
    Fill the slot the assistant just asked about from a bare answer, and keep that
    answer from leaking into the student's own fields (e.g. "I am Indian" -> full_name,
    a guardian's number -> phone).
    """
    if not active_slot:
        return extracted
    out = dict(extracted)
    answer = SLOT_ANSWER_PREFIX.sub("", message.strip()).strip(" .,!")

    if active_slot in NATIONALITY_SLOTS:
        for key in ("full_name", "city", "state", "guardian_name", "previous_institution"):
            out.pop(key, None)
        if not (out.get("country") or out.get("nationality")):
            words = answer.lower()
            match = next(
                (v for k, v in NATIONALITY_COUNTRIES.items() if re.search(rf"\b{k}\b", words)),
                None,
            )
            if match:
                out["nationality"], out["country"] = match
            elif re.fullmatch(r"[A-Za-z][A-Za-z\s\-]{1,40}", answer) and len(answer.split()) <= 3:
                out["nationality"] = out["country"] = answer.title()
        return _validate_and_sanitize_fields(out)

    if active_slot == "guardian_name":
        out.pop("full_name", None)
        if not out.get("guardian_name") and re.fullmatch(r"[A-Za-z][A-Za-z\s'.\-]{1,60}", answer):
            out["guardian_name"] = answer.title()
        return out

    if active_slot == "guardian_phone":
        if not out.get("guardian_phone") and out.get("phone"):
            out["guardian_phone"] = out.pop("phone")
        out.pop("phone", None)
        return out

    if out.get(active_slot):
        return out

    # Bare answers to the remaining free-text slots ("Rahul Ramesh Chavan", "Satara", "411005").
    if active_slot in ("full_name", "city", "state"):
        max_words = 5 if active_slot == "full_name" else 3
        if re.fullmatch(r"[A-Za-z][A-Za-z\s'.\-]{1,60}", answer) and len(answer.split()) <= max_words \
                and answer.split()[0].lower() not in _NOT_A_NAME:
            out[active_slot] = answer.title()
    elif active_slot == "address_line1":
        if len(answer) >= 5 and re.search(r"[A-Za-z]", answer):
            # The address is the answer; numbers inside it are not marks.
            for key in ("percentage_10", "percentage_12", "phone", "full_name"):
                out.pop(key, None)
            out["address_line1"] = answer
    elif active_slot == "postal_code":
        m = re.fullmatch(r"\s*(\d{6})\s*", answer)
        if m:
            out["postal_code"] = m.group(1)

    return out


def _validate_and_sanitize_fields(raw: Dict[str, Any]) -> Dict[str, str]:
    """Strict guardrail validator ensuring AI never saves invalid formats or hallucinated fields."""
    out: Dict[str, str] = {}

    # String fields with null/noise protection
    for key in ("full_name", "program_choice", "previous_institution", "state", "guardian_name", "board_10", "board_12", "country", "nationality"):
        val = raw.get(key)
        if val and isinstance(val, str) and val.strip().lower() not in ("null", "none", "", "n/a", "undefined"):
            out[key] = val.strip()

    # Synchronize Country & Nationality
    nat = out.get("nationality")
    cntry = out.get("country")
    if nat and not cntry:
        if nat.lower() in ("indian", "india", "bharat"):
            out["nationality"] = "Indian"
            out["country"] = "India"
    elif cntry and not nat:
        if cntry.lower() in ("india", "indian", "bharat"):
            out["country"] = "India"
            out["nationality"] = "Indian"
    elif nat and cntry:
        if nat.lower() in ("indian", "india") or cntry.lower() in ("indian", "india"):
            out["nationality"] = "Indian"
            out["country"] = "India"

    # City: strict blacklist check to kill hallucinated phrases (e.g. "e in branch")
    city = raw.get("city")
    if city and isinstance(city, str):
        c_clean = city.strip()
        noise_words = {"null", "none", "n/a", "undefined", "branch", "update", "college", "school", "home", "e in branch", "in branch"}
        if c_clean.lower() not in noise_words and len(c_clean) >= 2:
            out["city"] = c_clean.title()

    # Percentages: strict float range 35.0 - 100.0
    for key in ("percentage_10", "percentage_12"):
        val = raw.get(key)
        if val is not None:
            val_str = str(val).replace("%", "").strip()
            try:
                num = float(val_str)
                if 35.0 <= num <= 100.0:
                    out[key] = f"{num:.2f}".rstrip("0").rstrip(".") if num.is_integer() else f"{num:.2f}"
            except ValueError:
                pass

    # Phone numbers: must have 8-15 digits
    for key in ("phone", "guardian_phone"):
        val = raw.get(key)
        if val and isinstance(val, str):
            digits = re.sub(r"[^\d+]", "", val.strip())
            if len(re.sub(r"\D", "", digits)) >= 8:
                out[key] = digits

    # Email
    email = raw.get("email")
    if email and isinstance(email, str) and "@" in email and "." in email:
        out["email"] = email.strip().lower()

    # Postal code: 5-6 digits
    pin = raw.get("postal_code")
    if pin and isinstance(pin, str):
        p_digits = re.sub(r"\D", "", pin.strip())
        if 5 <= len(p_digits) <= 6:
            out["postal_code"] = p_digits

    # Address: free text, but at least a few characters
    addr = raw.get("address_line1")
    if addr and isinstance(addr, str) and len(addr.strip()) >= 5 and addr.strip().lower() not in ("null", "none", "n/a"):
        out["address_line1"] = addr.strip()

    # Date of birth: only keep values that parse to a real date
    dob = raw.get("date_of_birth")
    if dob and isinstance(dob, str) and _parse_dob(dob):
        out["date_of_birth"] = dob.strip()

    return out


async def _ai_extract_fields(
    user_message: str,
    last_question: Optional[str] = None,
    active_slot: Optional[str] = None,
) -> Dict[str, str]:
    """
    Tier 1: Extract candidate admission form fields using local Qwen 2.5 (qwen2.5:1.5b) via Ollama.
    Returns dictionary of validated fields, or empty dict if Ollama fails or times out.
    """
    settings = get_settings()
    model = getattr(settings, "EXTRACTOR_LLM", "qwen2.5:1.5b")
    ollama_url = getattr(settings, "OLLAMA_BASE_URL", "http://localhost:11434")

    prompt = f"""You are an accurate college admission form parser for engineering colleges in India.
Extract information from the student's message into a valid JSON object matching this schema:
{{
  "full_name": string or null,
  "email": string or null,
  "phone": string or null,
  "date_of_birth": string or null,
  "program_choice": string or null,
  "city": string or null,
  "state": string or null,
  "postal_code": string or null,
  "previous_institution": string or null,
  "board_10": string or null,
  "percentage_10": string or null,
  "board_12": string or null,
  "percentage_12": string or null,
  "guardian_name": string or null,
  "guardian_phone": string or null,
  "nationality": string or null,
  "country": string or null
}}

Context:
Previous question asked by assistant: "{last_question or 'None'}"
Target field expected: "{active_slot or 'None'}"
Student answer: "{user_message}"

Rules:
1. Return ONLY valid JSON starting with {{ and ending with }}. No markdown backticks, no comments, no explanation.
2. If the student specifies an engineering branch (e.g. 'Computer Engineering', 'Mechanical', 'AI & ML'), set program_choice.
3. If the student specifies a school or junior college (e.g. 'Fergusson College', 'Divine providence junior college'), set previous_institution.
4. If a board name is mentioned: 10th/SSC boards go to board_10; 12th/HSC/Diploma boards go to board_12.
5. If a percentage number is provided: use the context question or active slot to assign to percentage_10 or percentage_12.
6. Do NOT extract words from the prompt like 'in branch' or 'update' as a city name.
7. If the student states a nationality or citizenship (e.g. 'Indian'), set nationality and the matching country.
8. Any field not mentioned MUST be null. Never invent or hallucinate data.
"""

    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.0,
            "num_predict": 180,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.post(f"{ollama_url}/api/generate", json=payload)
            if resp.status_code != 200:
                logger.warning(f"Ollama form extraction returned status {resp.status_code}")
                return {}

            raw_text = resp.json().get("response", "").strip()
            clean_json = raw_text
            if "```" in clean_json:
                clean_json = re.sub(r"^```(?:json)?\s*", "", clean_json, flags=re.MULTILINE)
                clean_json = re.sub(r"```\s*$", "", clean_json, flags=re.MULTILINE)
            clean_json = clean_json.strip()

            start_idx = clean_json.find("{")
            end_idx = clean_json.rfind("}")
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                clean_json = clean_json[start_idx : end_idx + 1]

            parsed = json.loads(clean_json)
            if isinstance(parsed, dict):
                return _validate_and_sanitize_fields(parsed)
    except Exception as e:
        logger.info(f"Ollama form extraction unavailable or timed out ({e}). Falling back to Tier 2 regex.")

    return {}


# Words that end a captured phrase ("Pune and my state is ..." -> "Pune").
_PHRASE_STOP = re.compile(
    r"\s*(?:[,.;!?]|\band\b|\bbut\b|\bfrom\b|\bwith\b|\bmy\b|\bi\b|\bi'm\b|\bwho\b|\bwhere\b|"
    r"\bstate\b|\bcity\b|\bpin(?:\s*code)?\b|\bpincode\b|\bphone\b|\bmobile\b|\bemail\b|\d).*$",
    re.I | re.S,
)
# First words that mean "I am ..." is not followed by a name.
_NOT_A_NAME = {
    "a", "an", "the", "from", "in", "at", "interested", "looking", "studying", "applying", "not",
    "currently", "also", "very", "here", "fine", "good", "ok", "okay", "student", "going", "planning",
    "trying", "doing", "done", "sure", "indian", "living", "staying", "residing", "born", "is",
    "phone", "mobile", "contact", "number", "no", "name", "years", "male", "female",
}
_DATE_RE = re.compile(r"\b(\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{4})\b")
_GUARDIAN_RE = re.compile(r"\b(?:guardian|father|mother|parent)s?(?:'s)?\b", re.I)
_LEVEL_10_RE = re.compile(r"\b(?:10th|10|x|ssc|matric|secondary)\b", re.I)
_LEVEL_12_RE = re.compile(r"\b(?:12th|12|xii|hsc|intermediate|diploma|higher\s+secondary)\b", re.I)


def _clip_phrase(value: str) -> str:
    """Cut a greedy capture at the first connector, punctuation or digit."""
    return _PHRASE_STOP.sub("", value).strip(" '-.")


def _clauses(message: str) -> List[str]:
    """Split a message into clauses so labels attach to the right value."""
    return [c for c in re.split(r"[,;\n]|\band\b|\balso\b", message, flags=re.I) if c.strip()]


def _heuristic_fields(
    message: str,
    last_question: Optional[str] = None,
    active_slot: Optional[str] = None,
    app: Optional[AdmissionApplication] = None,
) -> Dict[str, str]:
    """
    Tier 2 Fallback: Extract structured fields using enhanced regex and domain taxonomies.
    Guarantees reliable extraction when AI/Ollama is offline or times out.
    """
    out: Dict[str, str] = {}
    msg_clean = message.strip()
    guardian_m = _GUARDIAN_RE.search(message)
    guardian_at = guardian_m.start() if guardian_m else None

    # 1. Direct engineering branch matching (Domain Taxonomy)
    for pattern, canonical in BRANCH_PATTERNS:
        if re.search(pattern, message, re.I):
            out["program_choice"] = canonical
            break

    # Secondary branch regex: a degree name, or an explicit "branch/course is ..."
    if "program_choice" not in out:
        m = re.search(
            r"((?:B\.?\s?Tech|B\.E\.?|BSc|M\.?\s?Tech|BBA|MBA)\b\s*[A-Za-z\s&\-]{0,50})",
            message, re.I,
        )
        if not m:
            m = re.search(
                r"\b(?:program|course|branch|want\s+to\s+study|interested\s+in|prefer)\b\s*(?:is|:)?\s*([A-Za-z][A-Za-z\s&\-]{2,80})",
                message, re.I,
            )
        if m:
            val = _clip_phrase(m.group(1))
            if val and val.split()[0].lower() not in {"to", "my", "the", "a", "know", "check", "see", "ask", "status"}:
                out["program_choice"] = val

    # 2. Name extraction ("I am from Pune" / "father name is X" are not the student's name)
    m = re.search(
        r"\b(?:my\s+(?:full\s+)?name\s+is|name\s*(?:is|:)|i\s+am|i'm|this\s+is|call\s+me)\s+([A-Za-z][A-Za-z\s'.\-]{1,80})",
        message, re.I,
    )
    if m and not (guardian_at is not None and guardian_at < m.start()):
        val = _clip_phrase(m.group(1))
        words = val.split()
        if words and words[0].lower() not in _NOT_A_NAME and len(words) <= 5:
            out["full_name"] = val.title()

    # 3. Email extraction
    m = re.search(r"([\w.+-]+@[\w.-]+\.\w+)", message, re.I)
    if m:
        out["email"] = m.group(1).lower()

    # 4. Phone extraction (dates removed first so "2006-08-15" is not a phone)
    no_dates = _DATE_RE.sub(" ", message)
    m = re.search(r"(\+?\d[\d\s\-]{8,14}\d)", no_dates)
    if m:
        number = re.sub(r"[\s\-]", "", m.group(1))
        # A number that follows "father/mother/guardian" belongs to the guardian.
        if guardian_at is not None and guardian_at < m.start():
            out["guardian_phone"] = number
        else:
            out["phone"] = number

    # 5. Address extraction
    m = re.search(
        r"\b(?:address|residence|live at|residing at)\b\s*(?:is|:)?\s*([A-Za-z0-9][A-Za-z0-9\s,\-./#]{5,120})",
        message, re.I,
    )
    if m:
        addr = m.group(1).strip(" ,.")
        if len(addr) > 10:
            out["address_line1"] = addr

    # 6. City detection with strict word boundary to prevent "e in branch" bug
    m = re.search(
        r"\b(?:city|residing in|live in|located at|from)\b\s*(?:is|:)?\s*([A-Za-z][A-Za-z\s\-]{1,60})",
        message, re.I,
    )
    if m:
        candidate_city = _clip_phrase(m.group(1)).title()
        if candidate_city and candidate_city.lower() not in ("home", "college", "school", "work", "branch", "update") \
                and len(candidate_city.split()) <= 3:
            out["city"] = candidate_city

    # Check for direct city mentions (e.g., "Pune Division" or "Mumbai")
    m_city = re.search(r"\b(pune|mumbai|nagpur|nashik|aurangabad|thane|kolhapur|solapur|amravati|nanded|delhi|bangalore|hyderabad)\b(?:\s+division)?", message, re.I)
    if m_city:
        out.setdefault("city", m_city.group(1).title())

    # 7. State detection ("state board" is a board, not a state)
    m = re.search(r"\bstate\b(?!\s+board)\s*(?:is|:)?\s*([A-Za-z][A-Za-z\s\-]{1,60})", message, re.I)
    if m:
        state = _clip_phrase(m.group(1)).title()
        if state and len(state.split()) <= 3:
            out["state"] = state

    # 8. Postal code / pincode
    m = re.search(r"\b(?:pincode|pin code|pin|postal|zip)\b\s*(?:is|:)?\s*(\d{5,6})", message, re.I)
    if m:
        out["postal_code"] = m.group(1)

    # 9. Guardian name ("father name is X", "mother's name: X")
    m = re.search(
        r"\b(?:guardian|father|mother|parent)s?(?:'s)?\s*(?:full\s+)?(?:name)?\s*(?:is|:|-)?\s*([A-Za-z][A-Za-z\s'.\-]{2,60})",
        message, re.I,
    )
    if m:
        val = _clip_phrase(m.group(1))
        words = val.split()
        if words and words[0].lower() not in _NOT_A_NAME:
            out["guardian_name"] = val.title()

    # 9b. Nationality / citizenship
    m = re.search(r"\b(?:nationality|citizenship|citizen\s+of)\b\s*(?:is|:)?\s*([A-Za-z][A-Za-z\s]{1,40})", message, re.I)
    if m:
        out["nationality"] = _clip_phrase(m.group(1)).title()
    elif re.search(r"\b(?:indian\s+(?:national|citizen)|i\s+am\s+(?:an\s+)?indian)\b", message, re.I):
        out["nationality"] = "Indian"

    # 10. Previous Institution (Prefix + Suffix matching)
    # Suffix match: e.g. "Divine providence junior college", "Fergusson College", "St. Xavier's High School"
    m_inst = re.search(
        r"\b([A-Za-z0-9\s'.\-]{3,60}\s+(?:junior\s+college|college|high\s+school|school|polytechnic|vidyalaya|academy))\b",
        message, re.I,
    )
    if m_inst:
        inst = re.sub(
            r"^.*\b(?:at|from|in|is|was|attended|attend|studied)\s+", "", m_inst.group(1).strip(), flags=re.I
        )
        if not re.fullmatch(r"(?:junior\s+)?(?:college|school|high\s+school)", inst, re.I):
            out["previous_institution"] = inst.title()
    else:
        m = re.search(
            r"\b(?:school|college|institution|studied at)\b\s*(?:is|:)?\s*([A-Za-z][A-Za-z0-9\s'.\-]{3,80})",
            message, re.I,
        )
        if m:
            val = _clip_phrase(m.group(1))
            if val.lower() not in ("home", "school", "college", "city", "branch") and len(val) > 5:
                out["previous_institution"] = val.title()

    # 11. Boards, clause by clause so "12th CBSE, 10th SSC" maps both correctly
    for clause in _clauses(message):
        c_lower = clause.lower()
        board = None
        if re.search(r"\bcbse\b|central\s+board", c_lower):
            board = "CBSE"
        elif re.search(r"\bisc\b", c_lower):
            board = "ISC"
        elif re.search(r"\bicse\b|\bcisce\b", c_lower):
            board = "ICSE"
        elif re.search(r"\bmsbte\b", c_lower):
            board = "MSBTE"
        elif re.search(r"\bnios\b", c_lower):
            board = "NIOS"
        elif re.search(r"\bssc\b|\bmatric\b", c_lower):
            board = "Maharashtra State Board (SSC)"
        elif re.search(r"\bhsc\b", c_lower):
            board = "Maharashtra State Board (HSC)"
        elif re.search(r"\bstate\s+board\b", c_lower):
            board = "Maharashtra State Board"
        else:
            m = re.search(r"\bboard\b\s*(?:is|:)\s*([A-Za-z][A-Za-z\s]{1,60})", clause, re.I)
            if m and (_LEVEL_10_RE.search(clause) or _LEVEL_12_RE.search(clause)):
                board = _clip_phrase(m.group(1)).upper()
        if not board:
            continue

        if board.endswith("(SSC)"):
            level = "10"
        elif board.endswith("(HSC)") or board in ("MSBTE", "ISC"):
            level = "12"
        elif _LEVEL_12_RE.search(clause):
            level = "12"
        elif _LEVEL_10_RE.search(clause):
            level = "10"
        elif active_slot in ("board_10", "board_12"):
            level = active_slot[-2:]
        elif _LEVEL_10_RE.search(message) and not _LEVEL_12_RE.search(message):
            level = "10"
        else:
            level = "12"
        if board == "Maharashtra State Board":
            board = f"Maharashtra State Board ({'SSC' if level == '10' else 'HSC'})"
        out.setdefault(f"board_{level}", board)

    # 12. Percentages: a number counts when it has a %, a 10th/12th label, an active
    # percentage slot, or is the whole message ("78.50"). "Flat 45" does not.
    whole_number = re.fullmatch(r"\s*\d{2,3}(?:\.\d{1,2})?\s*%?\s*", msg_clean) is not None
    for clause in _clauses(_DATE_RE.sub(" ", message)):
        for pct_m in re.finditer(r"(?<![\d.])([3-9]\d(?:\.\d{1,2})?|100(?:\.0{1,2})?)(?![\d.])\s*(%)?", clause):
            raw_num, has_pct = pct_m.group(1), bool(pct_m.group(2))
            label_12 = _LEVEL_12_RE.search(clause)
            label_10 = _LEVEL_10_RE.search(clause)
            if label_12 and not label_10:
                key = "percentage_12"
            elif label_10 and not label_12:
                key = "percentage_10"
            elif active_slot in ("percentage_10", "percentage_12"):
                key = active_slot
            elif has_pct or whole_number:
                if _LEVEL_12_RE.search(message) and not _LEVEL_10_RE.search(message):
                    key = "percentage_12"
                elif _LEVEL_10_RE.search(message) and not _LEVEL_12_RE.search(message):
                    key = "percentage_10"
                elif app and getattr(app, "percentage_10", None) and not getattr(app, "percentage_12", None):
                    key = "percentage_12"
                else:
                    key = "percentage_10"
            else:
                continue
            out.setdefault(key, raw_num)

    # 13. Date of birth
    m = _DATE_RE.search(message)
    if m:
        out["date_of_birth"] = m.group(1).strip()

    return _validate_and_sanitize_fields(out)


def _parse_dob(val: str) -> Optional[date]:
    if not val or not str(val).strip():
        return None
    try:
        parts = [p for p in re.split(r"[\s./\\-]+", str(val).strip()) if p]
        if len(parts) >= 3:
            p0, p1, p2 = parts[0], parts[1], parts[2]
            months = {
                "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
                "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
            }
            if not p1.isdigit() and p1[:3].lower() in months:
                mo = months[p1[:3].lower()]
            else:
                mo = int(p1)

            if len(p0) == 4:
                y, d = int(p0), int(p2)
            else:
                d, y = int(p0), int(p2)
            return date(y, mo, d)
    except (ValueError, IndexError):
        return None
    return None


def _compute_pipeline_percent(app: AdmissionApplication) -> int:
    filled = 0
    total = len(APPLICATION_STRING_FIELDS) + 1
    for key in APPLICATION_STRING_FIELDS:
        v = getattr(app, key, None)
        if v is not None and str(v).strip():
            filled += 1
    if app.date_of_birth is not None:
        filled += 1
    if total == 0:
        return 0
    return int(round(100 * filled / total))


def application_to_dict(app: AdmissionApplication) -> Dict[str, Any]:
    return {
        "id": str(app.id),
        "full_name": app.full_name,
        "email": app.email,
        "phone": app.phone,
        "date_of_birth": app.date_of_birth.isoformat() if app.date_of_birth else None,
        "address_line1": app.address_line1,
        "city": app.city,
        "state": app.state,
        "postal_code": app.postal_code,
        "country": app.country,
        "program_choice": app.program_choice,
        "previous_institution": app.previous_institution,
        "board_10": app.board_10,
        "percentage_10": app.percentage_10,
        "board_12": app.board_12,
        "percentage_12": app.percentage_12,
        "gender": app.gender,
        "aadhaar_masked": app.aadhaar_masked,
        "nationality": app.nationality,
        "category": app.category,
        "stream": app.stream,
        "seat_no_10": app.seat_no_10,
        "seat_no_12": app.seat_no_12,
        "passing_year_10": app.passing_year_10,
        "passing_year_12": app.passing_year_12,
        "guardian_name": app.guardian_name,
        "guardian_phone": app.guardian_phone,
        "extracurriculars": app.extracurriculars,
        "statement_of_purpose": app.statement_of_purpose,
        "pipeline_percent": app.pipeline_percent,
        "updated_at": app.updated_at.isoformat() if app.updated_at else None,
    }


async def get_or_create_application(
    session: AsyncSession, user: User
) -> AdmissionApplication:
    result = await session.execute(
        select(AdmissionApplication).where(AdmissionApplication.user_id == user.id)
    )
    app = result.scalar_one_or_none()
    if app:
        return app
    app = AdmissionApplication(
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        pipeline_percent=0,
    )
    app.pipeline_percent = _compute_pipeline_percent(app)
    session.add(app)
    await session.flush()
    return app


def _apply_field_updates(
    app: AdmissionApplication, updates: Dict[str, Any]
) -> List[str]:
    changed: List[str] = []
    for key, val in updates.items():
        if val is None:
            continue
        if key == "date_of_birth":
            if isinstance(val, str):
                parsed = _parse_dob(val)
                if parsed and app.date_of_birth != parsed:
                    app.date_of_birth = parsed
                    changed.append(key)
            continue
        if key in APPLICATION_STRING_FIELDS and isinstance(val, str):
            nv = val.strip()
            if not nv:
                continue
            cur = getattr(app, key, None)
            if cur != nv:
                lim = 4000 if key == "statement_of_purpose" else 2000
                setattr(app, key, nv[:lim])
                changed.append(key)
    app.updated_at = datetime.utcnow()
    app.pipeline_percent = _compute_pipeline_percent(app)
    return changed


async def merge_manual_updates(
    session: AsyncSession, user: User, updates: Dict[str, Any]
) -> AdmissionApplication:
    """Apply explicit field edits from the UI."""
    app = await get_or_create_application(session, user)
    _apply_field_updates(app, {k: v for k, v in updates.items() if v is not None})
    session.add(app)
    await session.flush()
    return app


def _mask_aadhaar(value: Any) -> Optional[str]:
    """Mask a full Aadhaar number to XXXX-XXXX-<last4>."""
    digits = re.sub(r"\D", "", str(value))
    if len(digits) >= 4:
        return f"XXXX-XXXX-{digits[-4:]}"
    if digits:
        return digits
    return None


def _first_non_empty(candidates: List[Any]) -> Optional[str]:
    for c in candidates:
        if c is not None and str(c).strip():
            return str(c).strip()
    return None


async def apply_profile_to_application(
    session: AsyncSession,
    user: User,
    profile: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Persist the step-3 consolidated profile into the user's admission application.
    Only fills fields that are currently empty (never clobbers manual edits).
    """
    app = await get_or_create_application(session, user)
    p = profile or {}
    aad = p.get("aadhaar_card") or {}
    school = p.get("school_leaving_certificate") or {}
    college = p.get("college_leaving_certificate") or {}
    ssc = p.get("ssc_result") or {}
    hsc = p.get("hsc_result") or {}

    candidates: Dict[str, List[Any]] = {
        "full_name": [
            aad.get("name"),
            college.get("studentName"),
            school.get("studentName"),
            ssc.get("candidateName"),
            hsc.get("candidateName"),
            p.get("name"),
            p.get("full_name"),
            p.get("candidateName"),
        ],
        "gender": [aad.get("gender"), p.get("gender")],
        "date_of_birth": [
            aad.get("dateOfBirth"), school.get("dateOfBirth"), college.get("dateOfBirth"),
            p.get("dateOfBirth"), p.get("date_of_birth"), p.get("dob"),
        ],
        "address_line1": [aad.get("address"), aad.get("address_line1"), p.get("address"), p.get("address_line1")],
        "city": [aad.get("city"), school.get("city"), college.get("city"), p.get("city")],
        "state": [aad.get("state"), school.get("state"), college.get("state"), p.get("state")],
        "postal_code": [aad.get("postal_code"), aad.get("pincode"), p.get("postal_code"), p.get("pincode")],
        "aadhaar_masked": [aad.get("aadhaarNumber"), p.get("aadhaarNumber"), p.get("aadhaar_number"), p.get("masked_aadhaar")],
        "nationality": [school.get("nationality"), college.get("nationality"), p.get("nationality")],
        "category": [school.get("caste"), college.get("caste"), p.get("caste"), p.get("category")],
        "guardian_name": [school.get("motherName"), college.get("motherName"), p.get("motherName"), p.get("guardian_name")],
        "board_10": [ssc.get("board"), school.get("board"), p.get("board_10"), p.get("board")],
        "percentage_10": [ssc.get("percentage"), p.get("percentage_10"), p.get("percentage")],
        "passing_year_10": [ssc.get("examYear"), p.get("passing_year_10"), p.get("examYear"), p.get("exam_year")],
        "seat_no_10": [ssc.get("seatNumber"), p.get("seat_no_10"), p.get("seatNumber"), p.get("seat_no")],
        "board_12": [hsc.get("board"), college.get("board"), p.get("board_12")],
        "percentage_12": [hsc.get("percentage"), p.get("percentage_12")],
        "passing_year_12": [hsc.get("examYear"), p.get("passing_year_12")],
        "seat_no_12": [hsc.get("seatNumber"), p.get("seat_no_12")],
        "stream": [hsc.get("stream"), p.get("stream")],
        "previous_institution": [
            college.get("lastSchoolAttended"),
            school.get("lastSchoolAttended"),
            p.get("lastSchoolAttended"),
            p.get("previous_institution"),
        ],
    }

    # Extract 6-digit postal code from address string if postal_code candidate is empty
    addr_str = aad.get("address") or p.get("address") or p.get("address_line1")
    if not _first_non_empty(candidates["postal_code"]) and addr_str:
        m_pin = re.search(r"\b(\d{6})\b", str(addr_str))
        if m_pin:
            candidates["postal_code"] = [m_pin.group(1)]

    filled: List[str] = []
    for key, cands in candidates.items():
        val = _first_non_empty(cands)
        if not val:
            continue
        cur = getattr(app, key, None)
        if cur is not None and str(cur).strip():
            if key != "full_name" or str(cur) != (user.full_name or ""):
                continue
        if key == "date_of_birth":
            parsed = _parse_dob(val)
            if parsed and app.date_of_birth is None:
                app.date_of_birth = parsed
                filled.append(key)
            continue
        if key == "aadhaar_masked":
            val = _mask_aadhaar(val) or val
        if key in APPLICATION_STRING_FIELDS:
            setattr(app, key, val)
            filled.append(key)

    if not app.email or not str(app.email).strip():
        app.email = user.email
    if not app.country or not str(app.country).strip():
        app.country = "India"
        filled.append("country")

    app.pipeline_percent = _compute_pipeline_percent(app)
    app.updated_at = datetime.utcnow()
    session.add(app)
    await session.flush()

    still_missing = [
        k for k in APPLICATION_STRING_FIELDS
        if not getattr(app, k, None) or not str(getattr(app, k)).strip()
    ]
    if app.date_of_birth is None:
        still_missing.append("date_of_birth")

    return {
        "application": application_to_dict(app),
        "auto_filled_fields": filled,
        "fields_applied": filled,
        "still_missing_fields": still_missing,
        "documents_used": [],
    }


def _generate_assistant_reply(
    changed: List[str],
    application: AdmissionApplication,
    user_message: str,
    last_question: Optional[str] = None,
    active_slot: Optional[str] = None,
) -> str:
    """Generate a contextual reply with eligibility insights based on what fields were updated."""
    msg_lower = user_message.lower()

    if not changed:
        if active_slot:
            slot_prompts = {
                "program_choice": "I'm not sure which engineering branch you prefer. Could you please specify (e.g. Computer Engineering, AI & Machine Learning, Mechanical, or Civil)?",
                "percentage_10": "Could you please specify your 10th (SSC) aggregate percentage (e.g., 85.5% or 78)?",
                "percentage_12": "Could you please specify your 12th (HSC) or Diploma percentage marks (e.g., 82.4% or 77.80)?",
                "board_10": "Which board was your 10th standard from (e.g. Maharashtra State Board / SSC, CBSE, ICSE)?",
                "board_12": "Which board was your 12th standard or Diploma from (e.g. Maharashtra State Board / HSC, CBSE, MSBTE)?",
                "previous_institution": "Which school, junior college, or polytechnic did you attend previously?",
                "city": "Which city or district do you currently reside in (e.g. Pune, Mumbai, Nagpur)?",
                "country": "What is your nationality (e.g. Indian)?",
                "nationality": "What is your nationality (e.g. Indian)?",
                "guardian_name": "What is your parent or guardian's full name (e.g. Ramesh Chavan)?",
                "guardian_phone": "Please share your parent/guardian's 10-digit contact number (e.g. +91 9876543211).",
            }
            if active_slot in slot_prompts:
                return slot_prompts[active_slot]

        missing = []
        for key in APPLICATION_STRING_FIELDS:
            v = getattr(application, key, None)
            if not v or not str(v).strip():
                missing.append(key)

        if any(w in msg_lower for w in ["hello", "hi", "hey", "start", "begin"]):
            return (
                "Welcome to the AI Admission Assistant! I can help you fill out your "
                "admission application step by step.\n\n"
                "To get started, tell me about yourself. For example:\n"
                "- Your full name, email, and phone number\n"
                "- Your preferred program/branch (e.g., Computer Engineering)\n"
                "- Your 10th and 12th percentage marks\n"
                "- Your city and state\n\n"
                "Or you can fill in the form fields directly on the right panel."
            )

        if any(w in msg_lower for w in ["eligibility", "cet", "jee", "cutoff", "can i get"]):
            p10 = application.percentage_10
            p12 = application.percentage_12
            prog = application.program_choice or "Computer Engineering"
            parts = []
            if p10:
                parts.append(f"10th: {p10}%")
            if p12:
                parts.append(f"12th: {p12}%")
            if parts:
                return (
                    f"Based on your academic profile ({', '.join(parts)}):\n\n"
                    f"• You meet the minimum eligibility criteria for engineering admission.\n"
                    f"• For {prog}, you would need to appear for CET/JEE and score well.\n"
                    f"• General cutoff for good colleges is typically 85%+ in PCM.\n"
                    f"• Consider applying to multiple colleges as backup.\n\n"
                    f"Would you like to know more about CET/JEE preparation or specific college cutoffs?"
                )
            return (
                "To check your eligibility, please share your 10th and 12th percentage marks. "
                "For example: 'I scored 85% in 10th and 91% in 12th.'"
            )

        if missing:
            hints = []
            if "full_name" in missing:
                hints.append("your full name")
            if "email" in missing:
                hints.append("your email address")
            if "phone" in missing:
                hints.append("your mobile number")
            if "program_choice" in missing:
                hints.append("which branch you want to study")
            if "percentage_10" in missing or "percentage_12" in missing:
                hints.append("your 10th/12th percentage marks")
            if "city" in missing or "state" in missing:
                hints.append("your city and state")
            if "guardian_name" in missing:
                hints.append("your parent/guardian name")
            if "previous_institution" in missing:
                hints.append("your previous school/college")

            if hints:
                hint_text = ", ".join(hints[:3])
                if len(hints) > 3:
                    hint_text += f", and {len(hints) - 3} more details"
                return (
                    f"I still need some information to complete your application. "
                    f"You can share {hint_text}. "
                    "Every detail helps move your application forward!"
                )

        return (
            "I'm here to help fill your admission application. "
            "You can tell me your details in natural language, and I'll update the form. "
            "For example: 'My name is Rahul, I scored 85% in 12th, and I want Computer Engineering.'"
        )

    changed_labels = []
    for key in changed:
        label_map = {
            "full_name": "Full Name", "email": "Email", "phone": "Phone",
            "date_of_birth": "Date of Birth", "program_choice": "Program Choice",
            "previous_institution": "Previous School", "board_10": "10th Board",
            "percentage_10": "10th Percentage", "board_12": "12th Board",
            "percentage_12": "12th Percentage", "address_line1": "Address",
            "city": "City", "state": "State", "postal_code": "Postal Code",
            "country": "Country", "nationality": "Nationality", "guardian_name": "Guardian Name",
            "guardian_phone": "Guardian Phone",
        }
        changed_labels.append(label_map.get(key, key.replace("_", " ").title()))

    reply = (
        f"Great! I've updated: **{', '.join(changed_labels)}**. "
        f"Your application is now **{application.pipeline_percent}%** complete."
    )

    if "program_choice" in changed and application.program_choice:
        prog = application.program_choice.lower()
        if "computer" in prog or "cse" in prog or "it" in prog:
            reply += (
                f"\n\n💡 **Tip:** {application.program_choice.title()} is a great choice! "
                f"It offers excellent career prospects in software development and AI."
            )
        elif "mechanical" in prog:
            reply += (
                "\n\n💡 **Tip:** Mechanical Engineering offers great opportunities in "
                "automotive, aerospace, and manufacturing sectors."
            )
        elif "civil" in prog:
            reply += (
                "\n\n💡 **Tip:** Civil Engineering is foundational for infrastructure "
                "development with growing government investment."
            )

    if "percentage_12" in changed and application.percentage_12:
        pct = float(application.percentage_12)
        if pct >= 90:
            reply += (
                "\n\n🏆 **Excellent 12th score!** You're eligible for merit scholarships "
                "and top engineering colleges. Consider applying for JEE Main as well."
            )
        elif pct >= 75:
            reply += (
                "\n\n👍 **Good 12th score!** You have a strong foundation. "
                "With a good CET/JEE score, you can get into quality engineering programs."
            )
        elif pct >= 60:
            reply += (
                "\n\n📚 **Decent 12th score.** Focus on performing well in CET/JEE "
                "to improve your chances at preferred colleges."
            )

    if "full_name" in changed:
        reply += "\n\nNext, could you tell me which engineering program you're interested in?"

    elif "program_choice" in changed:
        reply += "\n\nDo you have your 10th and 12th percentage marks handy? That helps me check your eligibility."

    elif "percentage_12" in changed or "percentage_10" in changed:
        if not application.city:
            reply += "\n\nWhich city and state are you from?"

    if application.pipeline_percent >= 80:
        reply += (
            "\n\n🎉 **You're almost done!** Just a few more details to complete your application. "
            "After that, you can submit and we'll guide you through the next steps."
        )

    return reply


async def _fetch_uploaded_types(session: AsyncSession, user_id) -> List[str]:
    """Fetch document types the user has already uploaded."""
    try:
        result = await session.execute(
            select(Document)
            .where(Document.user_id == user_id)
            .where(Document.document_type.isnot(None))
        )
        return list(set(d.document_type for d in result.scalars().all() if d.document_type))
    except Exception:
        return []


async def _build_document_context_text(session: AsyncSession, user: User) -> str:
    """Build a short text snippet about the user's document status."""
    try:
        uploaded = await _fetch_uploaded_types(session, user.id)
        if not uploaded:
            return ""
        missing = document_checklist.get_missing_docs(uploaded, "general")
        pct = document_checklist.get_completion_percentage(uploaded, "general")
        lines = []
        if uploaded:
            labels = [TYPE_DISPLAY_NAMES.get(t, t.replace("_", " ").title()) for t in uploaded]
            lines.append(f"Uploaded documents: {', '.join(labels)}")
        if pct is not None:
            lines.append(f"Document completion: {pct}%")
        if missing:
            missing_labels = [TYPE_DISPLAY_NAMES.get(t, t.replace("_", " ").title()) for t in missing[:3]]
            lines.append(f"Still need: {', '.join(missing_labels)}")
        return "\n".join(lines)
    except Exception:
        return ""


async def process_admission_turn(
    session: AsyncSession,
    user: User,
    user_message: str,
    last_question: Optional[str] = None,
    active_slot: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Run one agentic turn:
    - Tier 1: Try AI extraction via local qwen2.5:1.5b with schema guardrails.
    - Tier 2 Fallback: If AI fails or returns empty, use enhanced deterministic taxonomy & regex.
    """
    app = await get_or_create_application(session, user)

    # Tier 1: Local AI via qwen2.5:1.5b
    extracted_fields = await _ai_extract_fields(
        user_message,
        last_question=last_question,
        active_slot=active_slot,
    )

    # Tier 2: Enhanced deterministic regex & taxonomy fallback
    if not extracted_fields:
        extracted_fields = _heuristic_fields(
            user_message,
            last_question=last_question,
            active_slot=active_slot,
            app=app,
        )

    extracted_fields = _resolve_active_slot(extracted_fields, user_message, active_slot)
    changed = _apply_field_updates(app, extracted_fields)
    session.add(app)

    assistant_reply = _generate_assistant_reply(
        changed,
        app,
        user_message,
        last_question=last_question,
        active_slot=active_slot,
    )

    # Append document context if user is asking eligibility/admission questions
    msg_lower = user_message.lower()
    if any(w in msg_lower for w in ["eligibility", "eligible", "can i get", "my documents", "what do i need"]):
        doc_text = await _build_document_context_text(session, user)
        if doc_text:
            assistant_reply += f"\n\n📋 **Your Document Status**\n{doc_text}"

    return {
        "message": assistant_reply,
        "application": application_to_dict(app),
        "fields_updated": changed,
        "pipeline_percent": app.pipeline_percent,
    }


async def auto_fill_from_documents(
    session: AsyncSession,
    user: User,
) -> Dict[str, Any]:
    """
    Find all processed documents uploaded by the user, extract text using OCR,
    and automatically fill in empty fields in the user's admission application.
    """
    from app.services.extraction.document_extractor import document_extractor
    
    app = await get_or_create_application(session, user)
    
    # Query all documents for this user
    result = await session.execute(
        select(Document)
        .where(Document.user_id == user.id)
        .where(Document.status != DocumentStatus.REJECTED)
    )
    documents = result.scalars().all()
    
    auto_filled_fields = []
    documents_used = []
    
    # Sort documents to prioritize HSC over SSC for conflicting fields like previous_institution
    priority = {
        "hsc_leaving_certificate": 10,
        "hsc_marksheet": 9,
        "ssc_leaving_certificate": 8,
        "ssc_marksheet": 7,
        "leaving_certificate": 6,
        "aadhaar": 5,
    }
    
    documents = sorted(documents, key=lambda d: priority.get(d.document_type, 0), reverse=True)
    
    def _get_val(extracted_dict, *field_candidates):
        if not extracted_dict or not isinstance(extracted_dict, dict):
            return None
        # Check both root level and nested "fields" dict
        containers = [extracted_dict]
        if isinstance(extracted_dict.get("fields"), dict):
            containers.insert(0, extracted_dict["fields"])

        for container in containers:
            for field in field_candidates:
                v = container.get(field)
                if v is None:
                    continue
                if isinstance(v, dict):
                    if "value" in v and v["value"] is not None:
                        return str(v["value"]).strip()
                    if field in ("name", "candidateName", "studentName", "candidate_name", "student_name", "full_name"):
                        parts = [v.get("firstName"), v.get("middleName"), v.get("surname")]
                        parts = [str(p).strip() for p in parts if p]
                        if parts:
                            return " ".join(parts)
                    if field in ("address", "address_line1"):
                        if v.get("raw"):
                            return str(v["raw"]).strip()
                        parts = [str(x).strip() for x in [
                            v.get("houseNumber"), v.get("street"), v.get("locality"),
                            v.get("villageOrCity"), v.get("district"),
                            v.get("state"), v.get("pincode"),
                        ] if x]
                        if parts:
                            return ", ".join(parts)
                    continue
                if not isinstance(v, (dict, list)):
                    s = str(v).strip()
                    if s:
                        return s
        return None

    for doc in documents:
        doc_type = doc.document_type
        if not doc_type:
            continue

        if doc_type not in ("aadhaar", "ssc_leaving_certificate", "hsc_leaving_certificate", "leaving_certificate", "ssc_marksheet", "hsc_marksheet"):
            continue

        # Extract structured fields: prioritize doc.extracted_fields (e.g. from Tier 1 GLM-OCR or user edits in Step 2)
        extracted = {}
        if doc.extracted_fields and isinstance(doc.extracted_fields, dict):
            if isinstance(doc.extracted_fields.get("fields"), dict):
                extracted.update(doc.extracted_fields["fields"])
            extracted.update({k: v for k, v in doc.extracted_fields.items() if k != "fields"})

        # Augment with regex extractor if OCR text is available
        if doc.ocr_text:
            try:
                regex_extracted = document_extractor.extract(doc_type, doc.ocr_text) or {}
                for k, v in regex_extracted.items():
                    if k not in extracted or not extracted[k]:
                        extracted[k] = v
            except Exception:
                pass

        if not extracted:
            continue

        doc_used = False

        if doc_type == "aadhaar":
            # Map DOB
            dob_val = _get_val(extracted, "dob", "dateOfBirth", "date_of_birth", "birth_date")
            if dob_val and app.date_of_birth is None:
                parsed_dob = _parse_dob(str(dob_val))
                if parsed_dob:
                    app.date_of_birth = parsed_dob
                    auto_filled_fields.append("date_of_birth")
                    doc_used = True

            aadhaar_mappings = [
                ("full_name", ("name", "candidateName", "studentName", "candidate_name", "student_name", "full_name")),
                ("gender", ("gender", "sex")),
                ("address_line1", ("address", "address_line1")),
                ("city", ("city", "villageOrCity", "district", "place_of_birth")),
                ("state", ("state",)),
                ("postal_code", ("pincode", "postal_code", "postalCode", "pin")),
                ("aadhaar_masked", ("masked_aadhaar", "aadhaar_masked", "aadhaarNumber", "aadhaar_number", "aadhaar")),
            ]
            for app_f, candidates in aadhaar_mappings:
                cur_val = getattr(app, app_f, None)
                if not cur_val or not str(cur_val).strip():
                    val = _get_val(extracted, *candidates)
                    if val:
                        setattr(app, app_f, str(val).strip())
                        auto_filled_fields.append(app_f)
                        doc_used = True

            # If address_line1 exists but postal_code/city/state are missing, extract from address_line1
            if app.address_line1:
                if not app.postal_code or not str(app.postal_code).strip():
                    pin_m = re.search(r"\b(\d{6})\b", app.address_line1)
                    if pin_m:
                        app.postal_code = pin_m.group(1)
                        auto_filled_fields.append("postal_code")
                        doc_used = True

        elif doc_type in ("ssc_leaving_certificate", "ssc_marksheet"):
            ssc_mappings = [
                ("board_10", ("board", "boardName", "board_name", "board_10")),
                ("passing_year_10", ("exam_year", "examYear", "passing_year", "year", "passing_year_10")),
                ("seat_no_10", ("seat_no", "seatNumber", "seat_number", "roll_number", "roll_no", "seat_no_10")),
                ("percentage_10", ("percentage", "percent", "pct", "totalMarks", "total_marks", "percentage_10")),
                ("nationality", ("nationality",)),
                ("category", ("caste", "category")),
            ]
            for app_f, candidates in ssc_mappings:
                cur_val = getattr(app, app_f, None)
                if not cur_val or not str(cur_val).strip():
                    val = _get_val(extracted, *candidates)
                    if val:
                        setattr(app, app_f, str(val).strip())
                        auto_filled_fields.append(app_f)
                        doc_used = True

        elif doc_type in ("hsc_leaving_certificate", "hsc_marksheet"):
            hsc_mappings = [
                ("board_12", ("board", "boardName", "board_name", "board_12")),
                ("passing_year_12", ("exam_year", "examYear", "passing_year", "year", "passing_year_12")),
                ("seat_no_12", ("seat_no", "seatNumber", "seat_number", "roll_number", "roll_no", "seat_no_12")),
                ("percentage_12", ("percentage", "percent", "pct", "totalMarks", "total_marks", "percentage_12")),
                ("stream", ("stream",)),
                ("previous_institution", ("last_school_attended", "lastSchoolAttended", "school_name", "college_name", "institution_name")),
            ]
            for app_f, candidates in hsc_mappings:
                cur_val = getattr(app, app_f, None)
                if not cur_val or not str(cur_val).strip():
                    val = _get_val(extracted, *candidates)
                    if val:
                        setattr(app, app_f, str(val).strip())
                        auto_filled_fields.append(app_f)
                        doc_used = True

        elif doc_type == "leaving_certificate":
            lc_mappings = [
                ("board_10", ("board", "boardName", "board_name", "board_10")),
                ("passing_year_10", ("exam_year", "examYear", "passing_year", "year", "passing_year_10")),
                ("seat_no_10", ("seat_no", "seatNumber", "seat_number", "roll_number", "roll_no", "seat_no_10")),
                ("nationality", ("nationality",)),
                ("category", ("caste", "category")),
                ("previous_institution", ("last_school_attended", "lastSchoolAttended", "school_name", "college_name", "institution_name")),
            ]
            for app_f, candidates in lc_mappings:
                cur_val = getattr(app, app_f, None)
                if not cur_val or not str(cur_val).strip():
                    val = _get_val(extracted, *candidates)
                    if val:
                        setattr(app, app_f, str(val).strip())
                        auto_filled_fields.append(app_f)
                        doc_used = True
                        
        if doc_used:
            documents_used.append({
                "id": str(doc.id),
                "document_type": doc.document_type,
                "filename": doc.filename,
            })
            
    # Country defaults to "India" if not set
    if not app.country or not str(app.country).strip():
        app.country = "India"
        auto_filled_fields.append("country")

    # Calculate pipeline percent & update database
    app.pipeline_percent = _compute_pipeline_percent(app)
    app.updated_at = datetime.utcnow()
    session.add(app)
    await session.flush()
    
    # Calculate still missing fields
    still_missing_fields = []
    for key in APPLICATION_STRING_FIELDS:
        v = getattr(app, key, None)
        if not v or not str(v).strip():
            still_missing_fields.append(key)
    if app.date_of_birth is None:
        still_missing_fields.append("date_of_birth")
        
    return {
        "application": application_to_dict(app),
        "auto_filled_fields": auto_filled_fields,
        "still_missing_fields": still_missing_fields,
        "documents_used": documents_used,
    }
