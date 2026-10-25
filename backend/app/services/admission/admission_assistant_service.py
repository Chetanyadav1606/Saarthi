"""
Agentic co-filling of the structured admission application.
Uses heuristic/regex extraction only — no LLM/Ollama dependency.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.models.admission_application import AdmissionApplication
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.services.extraction.document_classifier import document_checklist, TYPE_DISPLAY_NAMES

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


def _heuristic_fields(message: str) -> Dict[str, str]:
    """Extract structured fields from natural language using enhanced regex patterns."""
    out: Dict[str, str] = {}

    # Name extraction - multiple patterns
    m = re.search(
        r"(?:my name is|i am|i'm|this is|call me|name)\s+([A-Za-z][A-Za-z\s'.\-]{1,80})",
        message, re.I,
    )
    if m:
        out["full_name"] = m.group(1).strip().title()

    # Email extraction
    m = re.search(
        r"([\w.+-]+@[\w.-]+\.\w+)",
        message, re.I,
    )
    if m:
        out["email"] = m.group(1).lower()

    # Phone extraction - supports Indian and international formats
    m = re.search(
        r"(?:(?:phone|mobile|whatsapp|call me at|contact|phone no|number|e\.g\.)\s*(?:is|:)?\s*)?(\+?\d[\d\s\-]{8,14}\d)",
        message, re.I,
    )
    if m:
        out["phone"] = re.sub(r"[\s\-]", "", m.group(1))

    # Program/course/branch preference
    m = re.search(
        r"(?:(?:program|course|branch|want to study|interested in|prefer|want|e\.g\.)\s*(?:is|:)?\s*)?((?:B\.Tech|B\.E\.|BTech|BSc|MTech|B\.A\.|BBA|MBA)\s*[A-Za-z0-9\s,&\-]{0,50})",
        message, re.I,
    )
    if not m:
        m = re.search(
            r"(?:program|course|branch|want to study|interested in|prefer|want)\s*(?:is|:)?\s*([A-Za-z][A-Za-z0-9\s,&\-]{2,120})",
            message, re.I,
        )
    if m:
        out["program_choice"] = m.group(1).strip()

    # Address extraction
    m = re.search(
        r"(?:address|residence|live at)\s*(?:is|:)?\s*([A-Za-z0-9][A-Za-z0-9\s,\-./#]{5,120})",
        message, re.I,
    )
    if m:
        addr = m.group(1).strip()
        if len(addr) > 10:
            out["address_line1"] = addr

    # City detection
    m = re.search(
        r"(?:city|live in|from|at)\s*(?:is|:)?\s*([A-Za-z][A-Za-z\s\-]{1,60})",
        message, re.I,
    )
    if m and m.group(1).strip().lower() not in ("home", "college", "school", "work"):
        out["city"] = m.group(1).strip().title()

    # State detection
    m = re.search(
        r"(?:state)\s*(?:is|:)?\s*([A-Za-z][A-Za-z\s\-]{1,60})",
        message, re.I,
    )
    if m:
        out["state"] = m.group(1).strip().title()

    # Postal code / pincode
    m = re.search(
        r"(?:pincode|pin code|postal|zip)\s*(?:is|:)?\s*(\d{5,6})",
        message, re.I,
    )
    if m:
        out["postal_code"] = m.group(1)

    # Guardian/parent name
    m = re.search(
        r"(?:guardian|father|mother|parent)\s*(?:name|is|:)?\s*([A-Za-z][A-Za-z\s'.\-]{2,60})",
        message, re.I,
    )
    if m:
        out["guardian_name"] = m.group(1).strip().title()

    # Guardian phone
    m = re.search(
        r"(?:father|mother|parent|guardian)\s*(?:phone|mobile|contact)\s*(?:is|:)?\s*(\+?\d[\d\s\-]{8,18}\d)",
        message, re.I,
    )
    if m:
        out["guardian_phone"] = re.sub(r"[\s\-]", "", m.group(1))

    # 10th board
    m = re.search(
        r"(?:10th|10|ssc|matric)\s*(?:board)\s*(?:is|:)?\s*([A-Za-z][A-Za-z\s]{1,60})",
        message, re.I,
    )
    if m:
        out["board_10"] = m.group(1).strip().upper()

    # 12th board
    m = re.search(
        r"(?:12th|12|hsc|intermediate)\s*(?:board)\s*(?:is|:)?\s*([A-Za-z][A-Za-z\s]{1,60})",
        message, re.I,
    )
    if m:
        out["board_12"] = m.group(1).strip().upper()

    # CET/JEE score/percentile
    m = re.search(
        r"(?:cet|jee|percentile)\s*(?:score|rank|percentile)?\s*(?:is|:)?\s*(\d{2}(?:\.\d+)?)",
        message, re.I,
    )
    if m:
        out.setdefault("extracurriculars", "")
        score_info = f"CET/JEE Score: {m.group(1)}"
        if out["extracurriculars"]:
            out["extracurriculars"] += f"; {score_info}"
        else:
            out["extracurriculars"] = score_info

    # 10th percentage - supports "I scored 85% in 10th" pattern
    m = re.search(
        r"(?:10th|10|ssc|matric|class x)\s*(?:percentage|marks|score|%)\s*(?:is|:)?\s*(\d{2}(?:\.\d+)?)",
        message, re.I,
    )
    if not m:
        m = re.search(
            r"(?:scored|got|secured)\s*(\d{2}(?:\.\d+)?)\s*(?:%|per cent|percent)\s*(?:in\s+)?(?:10th|10|ssc|matric)",
            message, re.I,
        )
    if not m:
        m = re.search(r"(?:e\.g\.\s*)?(\d{2}(?:\.\d+)?)\s*(?:%|percent)", message, re.I)
        if m and "12" not in message and "12th" not in message: # only if it doesn't clearly say 12th
            # Will be overwritten by 12th if 10th was already extracted or if it's explicitly 12th below
            out["percentage_10"] = m.group(1)

    if m and "percentage_10" not in out:
        out["percentage_10"] = m.group(1)

    # 12th percentage
    m = re.search(
        r"(?:12th|12|hsc|intermediate|class xii)\s*(?:percentage|marks|score|%)\s*(?:is|:)?\s*(\d{2}(?:\.\d+)?)",
        message, re.I,
    )
    if not m:
        m = re.search(
            r"(?:scored|got|secured)\s*(\d{2}(?:\.\d+)?)\s*(?:%|per cent|percent)\s*(?:in\s+)?(?:12th|12|hsc|intermediate)",
            message, re.I,
        )
    if m:
        out["percentage_12"] = m.group(1)
        if "percentage_10" in out and out["percentage_10"] == out["percentage_12"]:
            # If standalone percentage was caught by 10th but it's actually explicitly 12th, remove it from 10th
            if "10" not in message and "10th" not in message:
                del out["percentage_10"]

    # Previous institution / school name
    m = re.search(
        r"(?:school|college|institution|studied at|from)\s*(?:is|:)?\s*([A-Za-z][A-Za-z0-9\s'.\-]{3,80})",
        message, re.I,
    )
    if m:
        val = m.group(1).strip()
        if val.lower() not in ("home", "school", "college", "city") and len(val) > 5:
            out["previous_institution"] = val

    # Date of birth
    m = re.search(
        r"(?:(?:dob|date of birth|birth date|born|e\.g\.)\s*(?:is|:)?\s*)?(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{4})",
        message, re.I,
    )
    if m:
        out["date_of_birth"] = m.group(1).strip()

    return out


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
) -> str:
    """Generate a contextual reply with eligibility insights based on what fields were updated."""
    msg_lower = user_message.lower()

    if not changed:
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
            "country": "Country", "guardian_name": "Guardian Name",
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
) -> Dict[str, Any]:
    """
    Run one agentic turn: merge heuristics into DB, return payload for API/UI.
    No LLM/Ollama used — pure regex extraction and template responses.
    """
    app = await get_or_create_application(session, user)
    heuristic = _heuristic_fields(user_message)
    changed = _apply_field_updates(app, heuristic)
    session.add(app)

    assistant_reply = _generate_assistant_reply(changed, app, user_message)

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
