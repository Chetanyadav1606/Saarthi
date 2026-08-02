"""
LangGraph node — agentic admission form co-pilot with personalized guidance.

Enhancements:
- Admission stage detection (applying, documents, waiting, enrolled)
- Personalized guidance based on admission_status
- Context-aware follow-up suggestions
"""

import uuid

from sqlmodel import select

from app.agents.state import AgentState
from app.database import async_session
from app.models.user import User
from app.services.admission.admission_assistant_service import process_admission_turn
from app.services.conversation.input_sanitizer import sanitize_message
from app.services.admission.admission_questions import (
    QUESTIONS,
    get_category_labels,
    get_question_by_id,
    CATEGORY_ORDER,
)

# Admission stage descriptions for personalized messaging
ADMISSION_STAGES = {
    "not_started": {
        "label": "Getting Started",
        "description": "You haven't started your application yet. Let's begin!",
        "tip": "Start by telling me your name, preferred program, and basic details.",
    },
    "in_progress": {
        "label": "Application in Progress",
        "description": "You're working on your admission application.",
        "tip": "Keep filling in your details. I'll help you complete each section.",
    },
    "documents_pending": {
        "label": "Documents Needed",
        "description": "Your application needs supporting documents.",
        "tip": "Upload your marksheets, certificates, and ID proof in the Documents section.",
    },
    "submitted": {
        "label": "Application Submitted",
        "description": "Your application has been submitted and is under review.",
        "tip": "Track your application status and check for any admin requests.",
    },
    "approved": {
        "label": "Application Approved",
        "description": "Congratulations! Your application has been approved.",
        "tip": "Complete fee payment and document verification to confirm your seat.",
    },
    "enrolled": {
        "label": "Enrolled",
        "description": "You're officially enrolled. Welcome aboard!",
        "tip": "Check your onboarding tasks, hostel application, and LMS access.",
    },
}


def _detect_admission_stage(admission_status: str | None, pipeline_percent: float) -> str:
    """Detect the admission stage based on status and pipeline progress."""
    if not admission_status or admission_status == "pending":
        if pipeline_percent == 0:
            return "not_started"
        elif pipeline_percent < 100:
            return "in_progress"
        else:
            return "submitted"
    return admission_status if admission_status in ADMISSION_STAGES else "in_progress"


def _build_personalized_context(
    user_name: str,
    admission_status: str,
    pipeline_percent: float,
    fields_updated: list,
) -> dict:
    """Build personalized context for the response."""
    stage = _detect_admission_stage(admission_status, pipeline_percent)
    stage_info = ADMISSION_STAGES.get(stage, ADMISSION_STAGES["in_progress"])

    return {
        "admission_stage": stage,
        "stage_label": stage_info["label"],
        "stage_description": stage_info["description"],
        "stage_tip": stage_info["tip"],
        "student_name": user_name,
        "pipeline_percent": pipeline_percent,
        "fields_completed": len(fields_updated),
    }


def _generate_stage_specific_followup(
    stage: str,
    fields_updated: list,
) -> str | None:
    """Generate a stage-specific follow-up prompt."""
    followups = {
        "not_started": "Would you like to start with your name and preferred program?",
        "in_progress": (
            "You can continue filling your application. "
            "What other details would you like to provide?"
        ),
        "documents_pending": (
            "Make sure to upload your documents in the Documents section. "
            "Would you like me to list what's needed?"
        ),
        "submitted": (
            "Your application is under review. "
            "Is there anything else I can help you with? "
            "You can also check your document verification status."
        ),
        "approved": (
            "Your application is approved! Would you like to know about "
            "the next steps — fee payment, hostel application, or orientation?"
        ),
        "enrolled": (
            "Welcome! Would you like help with your onboarding tasks, "
            "finding your way around, or checking your schedule?"
        ),
    }

    return followups.get(stage)


async def admission_node(state: AgentState) -> dict:
    uid = state.get("student_id") or ""
    sanitized_message = sanitize_message(state.get("user_message", ""))
    if not uid:
        return {
            "response": "Please sign in to use the AI admission assistant.",
            "messages": [{
                "role": "assistant",
                "content": "Admission agent: missing user id",
                "agent": "admission",
                "metadata": None,
            }],
        }

    try:
        user_uuid = uuid.UUID(uid)
    except ValueError:
        return {
            "response": "We couldn't verify your session. Please refresh and try again.",
            "messages": [],
        }

    async with async_session() as session:
        try:
            result = await session.execute(select(User).where(User.id == user_uuid))
            user = result.scalar_one_or_none()
            if not user:
                return {
                    "response": "Account not found. Please sign in again.",
                    "messages": [],
                }

            out = await process_admission_turn(
                session, user, sanitized_message
            )
            await session.commit()

            # Capture needed values before session closes (detached instance fix)
            admission_status = getattr(user, "admission_status", "pending")
            user_name = getattr(user, "full_name", "") or getattr(user, "name", "")
        except Exception as e:
            await session.rollback()
            return {
                "response": (
                    "Something went wrong while updating your application. "
                    "Please try again in a moment."
                ),
                "error": str(e)[:200],
                "messages": [{
                    "role": "system",
                    "content": f"Admission agent error: {str(e)[:120]}",
                    "agent": "admission",
                    "metadata": None,
                }],
            }

    pipeline_percent = out.get("pipeline_percent", 0)
    fields_updated = out.get("fields_updated", [])

    personal_context = _build_personalized_context(
        user_name, admission_status, pipeline_percent, fields_updated
    )

    # Add stage-specific follow-up to the response
    response_message = out["message"]
    stage_followup = _generate_stage_specific_followup(
        personal_context["admission_stage"],
        fields_updated,
    )
    if stage_followup and pipeline_percent < 100:
        response_message += f"\n\n💡 **Tip:** {personal_context['stage_tip']}\n\n{stage_followup}"

    return {
        "response": response_message,
        "context": {
            "admission_application": out.get("application"),
            "admission_pipeline_percent": pipeline_percent,
            "admission_fields_updated": fields_updated,
            "admission_stage": personal_context["admission_stage"],
            "stage_label": personal_context["stage_label"],
        },
        "messages": [{
            "role": "assistant",
            "content": (
                f"Admission agent: stage={personal_context['admission_stage']}, "
                f"pipeline={pipeline_percent}%, "
                f"fields={len(fields_updated)}"
            ),
            "agent": "admission",
            "metadata": {
                "fields_updated": fields_updated,
                "admission_stage": personal_context["admission_stage"],
                "pipeline_percent": pipeline_percent,
            },
        }],
    }


async def admission_verification_node(state: AgentState) -> dict:
    """
    Structured interview node — walks through 33 predefined admission questions.
    No LLM/Ollama dependency. Tracks progress via AgentState interview fields.

    Flow:
      1. Start: Set interview_active=True, return first question
      2. Active: Save answer, advance to next question
      3. Complete: Mark interview_done, return summary
    """
    user_message = sanitize_message(state.get("user_message", ""))
    answers = dict(state.get("interview_answers", {}))
    category_order = state.get("interview_category_order") or list(CATEGORY_ORDER)
    completed_cats = list(state.get("interview_completed_categories", []))
    cat_idx = state.get("interview_category_index", 0)
    q_idx = state.get("interview_question_index", 0)

    # Build flat question list in category order
    ordered_questions = []
    for cat in category_order:
        ordered_questions.extend([q for q in QUESTIONS if q.category == cat])
    total = len(ordered_questions)

    # Compute global index
    global_idx = 0
    for i in range(cat_idx):
        global_idx += len([q for q in QUESTIONS if q.category == category_order[i]])
    global_idx += q_idx

    # If not yet started, return first question
    if not state.get("interview_active"):
        if not ordered_questions:
            return {
                "response": "No admission questions are configured. Please contact the admin.",
                "interview_active": False,
            }

        first = ordered_questions[0]
        response_text = (
            f"**Admission Form Interview**\n\n"
            f"I'll ask you {total} questions to help fill your admission form. "
            f"Answer each one and I'll save your responses.\n\n"
            f"---\n"
            f"**Question 1/{total}** ({first.category_label})\n\n"
            f"{first.question}"
        )
        if first.options:
            response_text += f"\n\nOptions: {', '.join(first.options)}"

        return {
            "response": response_text,
            "interview_active": True,
            "interview_category_index": 0,
            "interview_question_index": 0,
            "interview_category_order": category_order,
            "interview_answers": {},
            "interview_completed_categories": [],
            "messages": [{
                "role": "assistant",
                "content": f"Interview started: question 1/{total} — {first.id}",
                "agent": "admission_verification",
            }],
        }

    # Save current answer
    if global_idx < total:
        current_q = ordered_questions[global_idx]
        answers[current_q.field_key] = user_message
        global_idx += 1
        q_idx += 1

    # Check if we finished the current category
    current_cat = category_order[cat_idx] if cat_idx < len(category_order) else None
    cat_questions = [q for q in QUESTIONS if q.category == current_cat]
    if q_idx >= len(cat_questions) and current_cat:
        if current_cat not in completed_cats:
            completed_cats.append(current_cat)
        cat_idx += 1
        q_idx = 0

    # Check if all questions are done
    if global_idx >= total or cat_idx >= len(category_order):
        response_text = (
            f"**Interview Complete!** \u2705\n\n"
            f"You've answered all {total} questions. Here's a summary of your responses:\n\n"
        )
        # Show summary by category
        for cat in category_order:
            cat_qs = [q for q in QUESTIONS if q.category == cat]
            cat_answers = {q.field_key: answers.get(q.field_key, "—") for q in cat_qs}
            if any(v != "—" for v in cat_answers.values()):
                labels = get_category_labels()
                response_text += f"**{labels.get(cat, cat)}:**\n"
                for q in cat_qs:
                    val = answers.get(q.field_key, "—")
                    if val != "—":
                        response_text += f"- {q.question} → {val}\n"
                response_text += "\n"

        response_text += (
            "Your responses have been saved. You can edit any answer later "
            "by telling me which field to update."
        )

        return {
            "response": response_text,
            "interview_active": False,
            "interview_answers": answers,
            "interview_completed_categories": completed_cats,
            "interview_category_index": cat_idx,
            "interview_question_index": q_idx,
            "messages": [{
                "role": "assistant",
                "content": f"Interview complete: {total} questions answered",
                "agent": "admission_verification",
            }],
        }

    # Show next question
    next_q = ordered_questions[global_idx]
    category_labels = get_category_labels()
    progress_pct = int((global_idx / total) * 100)

    response_text = (
        f"**Question {global_idx + 1}/{total}** "
        f"({category_labels.get(next_q.category, next_q.category)}) "
        f"— {progress_pct}% complete\n\n"
        f"{next_q.question}"
    )
    if next_q.options:
        response_text += f"\n\nOptions: {', '.join(next_q.options)}"
    if next_q.validation_hint:
        response_text += f"\n\n*Hint: {next_q.validation_hint}*"

    return {
        "response": response_text,
        "interview_active": True,
        "interview_answers": answers,
        "interview_completed_categories": completed_cats,
        "interview_category_index": cat_idx,
        "interview_question_index": q_idx,
        "messages": [{
            "role": "assistant",
            "content": (
                f"Interview progress: Q{global_idx + 1}/{total} "
                f"({progress_pct}%) — {next_q.id}"
            ),
            "agent": "admission_verification",
        }],
    }
