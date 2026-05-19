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
from app.services.admission_assistant_service import process_admission_turn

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
    uid = state.get("user_id") or ""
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
                session, user, state.get("user_message", "")
            )
            await session.commit()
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

    # Build personalized context
    admission_status = getattr(user, "admission_status", "pending")
    pipeline_percent = out.get("pipeline_percent", 0)
    fields_updated = out.get("fields_updated", [])
    user_name = getattr(user, "full_name", "") or getattr(user, "name", "")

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
