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
    try:
        val_clean = val.strip()[:10].replace("/", "-")
        parts = val_clean.split("-")
        if len(parts) == 3:
            if len(parts[0]) == 4:
                y, mo, d = int(parts[0]), int(parts[1]), int(parts[2])
            else:
                d, mo, y = int(parts[0]), int(parts[1]), int(parts[2])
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
        ],
        "gender": [aad.get("gender")],
        "date_of_birth": [aad.get("dateOfBirth"), school.get("dateOfBirth"), college.get("dateOfBirth")],
        "address_line1": [aad.get("address")],
        "aadhaar_masked": [aad.get("aadhaarNumber")],
        "nationality": [school.get("nationality"), college.get("nationality")],
        "category": [school.get("caste"), college.get("caste")],
        "guardian_name": [school.get("motherName"), college.get("motherName")],
        "board_10": [ssc.get("board"), school.get("board")],
        "percentage_10": [ssc.get("percentage")],
        "passing_year_10": [ssc.get("examYear")],
        "seat_no_10": [ssc.get("seatNumber")],
        "board_12": [hsc.get("board"), college.get("board")],
        "percentage_12": [hsc.get("percentage")],
        "passing_year_12": [hsc.get("examYear")],
        "seat_no_12": [hsc.get("seatNumber")],
        "stream": [hsc.get("stream")],
        "previous_institution": [
            college.get("lastSchoolAttended"),
            school.get("lastSchoolAttended"),
        ],
    }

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
                f"\n\n💡 **Tip:** Mechanical Engineering offers great opportunities in "
                f"automotive, aerospace, and manufacturing sectors."
            )
        elif "civil" in prog:
            reply += (
                f"\n\n💡 **Tip:** Civil Engineering is foundational for infrastructure "
                f"development with growing government investment."
            )

    if "percentage_12" in changed and application.percentage_12:
        pct = float(application.percentage_12)
        if pct >= 90:
            reply += (
                f"\n\n🏆 **Excellent 12th score!** You're eligible for merit scholarships "
                f"and top engineering colleges. Consider applying for JEE Main as well."
            )
        elif pct >= 75:
            reply += (
                f"\n\n👍 **Good 12th score!** You have a strong foundation. "
                f"With a good CET/JEE score, you can get into quality engineering programs."
            )
        elif pct >= 60:
            reply += (
                f"\n\n📚 **Decent 12th score.** Focus on performing well in CET/JEE "
                f"to improve your chances at preferred colleges."
            )

    if "full_name" in changed:
        reply += f"\n\nNext, could you tell me which engineering program you're interested in?"

    elif "program_choice" in changed:
        reply += f"\n\nDo you have your 10th and 12th percentage marks handy? That helps me check your eligibility."

    elif "percentage_12" in changed or "percentage_10" in changed:
        if not application.city:
            reply += f"\n\nWhich city and state are you from?"

    if application.pipeline_percent >= 80:
        reply += (
            f"\n\n🎉 **You're almost done!** Just a few more details to complete your application. "
            f"After that, you can submit and we'll guide you through the next steps."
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
    
    def _get_val(extracted_dict, field):
        v = extracted_dict.get(field)
        if isinstance(v, dict):
            return v.get("value")
        return v
    
    for doc in documents:
        doc_type = doc.document_type
        ocr_text = doc.ocr_text
        
        if not doc_type or not ocr_text:
            continue
            
        if doc_type not in ("aadhaar", "ssc_leaving_certificate", "hsc_leaving_certificate", "leaving_certificate", "ssc_marksheet", "hsc_marksheet"):
            continue
            
        # Run extractor
        extracted = document_extractor.extract(doc_type, ocr_text)
        if not extracted:
            continue
            
        doc_used = False
        
        if doc_type == "aadhaar":
            # Map fields
            mappings = {
                "name": "full_name",
                "gender": "gender",
                "address": "address_line1",
                "city": "city",
                "state": "state",
                "pincode": "postal_code",
                "masked_aadhaar": "aadhaar_masked",
            }
            
            # Map DOB separately
            dob_val = _get_val(extracted, "dob")
            if dob_val:
                parsed_dob = _parse_dob(str(dob_val))
                if parsed_dob and app.date_of_birth is None:
                    app.date_of_birth = parsed_dob
                    auto_filled_fields.append("date_of_birth")
                    doc_used = True
                    
            for ext_f, app_f in mappings.items():
                val = _get_val(extracted, ext_f)
                if val:
                    val_str = str(val).strip()
                    cur_val = getattr(app, app_f, None)
                    if not cur_val or not str(cur_val).strip():
                        setattr(app, app_f, val_str)
                        auto_filled_fields.append(app_f)
                        doc_used = True
                        
        elif doc_type in ("ssc_leaving_certificate", "ssc_marksheet"):
            mappings = {
                "board": "board_10",
                "exam_year": "passing_year_10",
                "seat_no": "seat_no_10",
                "percentage": "percentage_10",
                "nationality": "nationality",
                "caste": "category",
            }
            for ext_f, app_f in mappings.items():
                val = _get_val(extracted, ext_f)
                if val:
                    val_str = str(val).strip()
                    cur_val = getattr(app, app_f, None)
                    if not cur_val or not str(cur_val).strip():
                        setattr(app, app_f, val_str)
                        auto_filled_fields.append(app_f)
                        doc_used = True
                        
        elif doc_type in ("hsc_leaving_certificate", "hsc_marksheet"):
            mappings = {
                "board": "board_12",
                "exam_year": "passing_year_12",
                "seat_no": "seat_no_12",
                "percentage": "percentage_12",
                "stream": "stream",
                "last_school_attended": "previous_institution",
            }
            for ext_f, app_f in mappings.items():
                val = _get_val(extracted, ext_f)
                if val:
                    val_str = str(val).strip()
                    cur_val = getattr(app, app_f, None)
                    if not cur_val or not str(cur_val).strip():
                        setattr(app, app_f, val_str)
                        auto_filled_fields.append(app_f)
                        doc_used = True
            
            # Map last_school_attended to previous_institution only if empty
            college_val = _get_val(extracted, "last_school_attended")
            if college_val:
                val = str(college_val).strip()
                cur_val = getattr(app, "previous_institution", None)
                if not cur_val or not str(cur_val).strip():
                    app.previous_institution = val
                    auto_filled_fields.append("previous_institution")
                    doc_used = True

        elif doc_type == "leaving_certificate":
            mappings = {
                "board": "board_10",
                "exam_year": "passing_year_10",
                "seat_no": "seat_no_10",
                "nationality": "nationality",
                "caste": "category",
            }
            for ext_f, app_f in mappings.items():
                val = _get_val(extracted, ext_f)
                if val:
                    val_str = str(val).strip()
                    cur_val = getattr(app, app_f, None)
                    if not cur_val or not str(cur_val).strip():
                        setattr(app, app_f, val_str)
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
