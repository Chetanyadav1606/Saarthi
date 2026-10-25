"""
Document Verification Agent — Indian Engineering Admission Document Processor.

This agent:
1. Detects which required admission documents are uploaded vs missing
2. Classifies documents into Indian engineering admission types
3. Extracts structured fields (name, marks, percentile, rank, etc.)
4. Guides students on what to upload next
5. Escalates if manual review needed
"""

import uuid
import logging
from typing import Dict, List, Optional, Any

from sqlmodel import select

from app.agents.state import AgentState
from app.database import async_session
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.services.extraction.document_classifier import (
    document_checklist, document_classifier,
    TYPE_DISPLAY_NAMES, REQUIRED_DOCUMENTS,
)
from app.services.extraction.document_extractor import document_extractor
from app.services.conversation.input_sanitizer import sanitize_message

logger = logging.getLogger(__name__)

REQUIRED_DOC_NAMES = {v: k for k, v in TYPE_DISPLAY_NAMES.items()}

async def _fetch_user_docs(user_id: str) -> Dict[str, Any]:
    """Fetch user's uploaded documents from the database."""
    try:
        uid = uuid.UUID(user_id)
    except (ValueError, TypeError):
        return {"error": "Invalid user ID", "documents": [], "uploaded_types": [], "missing": []}

    async with async_session() as session:
        try:
            user_result = await session.execute(select(User).where(User.id == uid))
            user = user_result.scalar_one_or_none()
            if not user:
                return {"error": "User not found", "documents": [], "uploaded_types": [], "missing": []}

            doc_result = await session.execute(
                select(Document)
                .where(Document.user_id == uid)
                .order_by(Document.created_at.desc())
            )
            docs = doc_result.scalars().all()

            uploaded_types = []
            doc_details = []
            for d in docs:
                if d.document_type:
                    uploaded_types.append(d.document_type)
                doc_details.append({
                    "id": str(d.id),
                    "type": d.document_type or "unknown",
                    "type_display": d.document_type_display or "Unknown",
                    "status": d.status.value,
                    "original_filename": d.original_filename,
                    "ocr_confidence": d.ocr_confidence,
                    "classification_confidence": d.classification_confidence,
                    "extracted_fields": d.extracted_fields,
                    "rejection_reason": d.rejection_reason,
                })

            # Determine admission category from user profile
            category = "general"

            # Compute missing docs
            checklist = document_checklist.compute_checklist(uploaded_types, category)
            missing = [item["type"] for item in checklist if item["status"] == "missing"]
            uploaded_items = [item for item in checklist if item["status"] != "missing"]
            completion_pct = document_checklist.get_completion_percentage(uploaded_types, category)

            return {
                "user": user,
                "documents": doc_details,
                "uploaded_types": uploaded_types,
                "missing": missing,
                "checklist": checklist,
                "completion_percentage": completion_pct,
                "uploaded_count": len(uploaded_items),
                "total_required": len(checklist),
            }
        except Exception as e:
            logger.error(f"Document fetch error: {e}")
            return {"error": str(e), "documents": [], "uploaded_types": [], "missing": []}


def _build_document_status_response(doc_data: Dict[str, Any], user_message: str) -> str:
    """Build a natural language response about document status."""
    msg_lower = user_message.lower()
    lines = []

    uploaded_types = doc_data.get("uploaded_types", [])
    missing = doc_data.get("missing", [])
    checklist = doc_data.get("checklist", [])
    doc_details = doc_data.get("documents", [])
    completion_pct = doc_data.get("completion_percentage", 0)

    # Check if user is asking about missing documents
    if any(w in msg_lower for w in ["missing", "need", "required", "what", "remaining", "pending"]):
        if not missing:
            lines.append("You have uploaded all required documents! Great job! 🎉")
        else:
            lines.append(f"You still need to upload **{len(missing)}** document(s):\n")
            for m in missing:
                display_name = TYPE_DISPLAY_NAMES.get(m, m.replace("_", " ").title())
                lines.append(f"  ❌ **{display_name}**")
            lines.append(f"\n📊 Document completion: **{completion_pct}%**")
            lines.append(f"\nTip: Upload these documents through the **Documents** section in your dashboard.")
            if "ssc_marksheet" in missing:
                lines.append("• Start with your SSC (10th) marksheet - it's the most basic requirement.")
            if "hsc_marksheet" in missing:
                lines.append("• Your HSC (12th) marksheet is crucial for admission eligibility.")
            if "jee_scorecard" in missing:
                lines.append("• If you appeared for JEE Main, upload your scorecard for merit consideration.")
            if "mht_cet_scorecard" in missing:
                lines.append("• Upload your MHT-CET scorecard for state quota admission.")
            if "aadhaar" in missing:
                lines.append("• Aadhaar card is mandatory for identity verification.")
            if "domicile" in missing:
                lines.append("• Domicile certificate is required for state quota benefits.")
        return "\n".join(lines)

    # Check if user is asking about uploaded documents
    if any(w in msg_lower for w in ["uploaded", "submitted", "already", "my documents"]):
        if not uploaded_types:
            lines.append("You haven't uploaded any documents yet.")
            lines.append("\nPlease upload your documents in the **Documents** section.")
            lines.append("Required documents include:\n")
            for item in checklist[:8]:
                lines.append(f"  • {item['display_name']}")
        else:
            lines.append(f"You have uploaded **{len(uploaded_types)}** document(s):\n")
            for item in checklist:
                if item["status"] == "uploaded":
                    lines.append(f"  ✅ **{item['display_name']}** — Uploaded")
            for doc in doc_details:
                if doc["extracted_fields"]:
                    fields = doc["extracted_fields"]
                    name = fields.get("name")
                    pct = fields.get("percentage")
                    board = fields.get("board")
                    if name or pct:
                        details = []
                        if name:
                            details.append(f"Name: {name}")
                        if board:
                            details.append(f"Board: {board}")
                        if pct:
                            details.append(f"Percentage: {pct}%")
                        if details:
                            lines.append(f"    📋 Extracted: {' | '.join(details)}")

            if completion_pct < 100:
                lines.append(f"\n📊 **{completion_pct}%** complete — keep going!")
            else:
                lines.append(f"\n🎉 **All documents uploaded!**")
        return "\n".join(lines)

    # Check if user is asking about document status (verified, rejected, etc.)
    if any(w in msg_lower for w in ["status", "verification", "verified", "approved", "check"]):
        lines.append("Here's your document verification status:\n")
        pending_count = 0
        for item in checklist:
            if item["status"] == "verified":
                lines.append(f"  ✅ **{item['display_name']}** — Verified")
            elif item["status"] == "uploaded":
                lines.append(f"  ⏳ **{item['display_name']}** — Pending Verification")
                pending_count += 1
            elif item["status"] == "rejected":
                doc_type = item["type"]
                rejection_reason = None
                for d in doc_details:
                    if d["type"] == doc_type:
                        rejection_reason = d.get("rejection_reason")
                        break
                if rejection_reason:
                    lines.append(f"  ❌ **{item['display_name']}** — Rejected: {rejection_reason}")
                else:
                    lines.append(f"  ❌ **{item['display_name']}** — Rejected (upload again)")
            elif item["status"] == "missing":
                lines.append(f"  ⬜ **{item['display_name']}** — Not Uploaded")

        if pending_count > 0:
            lines.append(f"\n⏳ **{pending_count}** document(s) pending verification.")
            lines.append("Documents are typically verified within 24-48 hours.")
        return "\n".join(lines)

    # Generic overview response
    lines.append(f"📋 **Document Checklist Summary**")
    lines.append(f"📊 Completion: **{completion_pct}%** ({doc_data.get('uploaded_count', 0)}/{doc_data.get('total_required', 0)})\n")

    for item in checklist:
        status_icon = {
            "uploaded": "✅",
            "verified": "✅",
            "pending_verification": "⏳",
            "rejected": "❌",
            "missing": "⬜",
        }.get(item["status"], "⬜")
        status_text = ""
        if item["status"] == "rejected":
            doc_type = item["type"]
            for d in doc_details:
                if d["type"] == doc_type and d.get("rejection_reason"):
                    status_text = f" — {d['rejection_reason']}"
                    break
        lines.append(f"  {status_icon} **{item['display_name']}**{status_text}")

    if missing:
        lines.append(f"\n💡 You still need to upload **{len(missing)}** document(s).")
        lines.append("Type 'What documents are missing?' for details or visit the Documents section.")

    return "\n".join(lines)


async def document_verification_node(state: AgentState) -> dict:
    """Document verification agent - checks document status and guides students."""
    user_id = state.get("student_id", "")
    user_message = sanitize_message(state.get("user_message", ""))

    if not user_id:
        return {
            "response": "Please sign in to check your document status.",
            "messages": [{
                "role": "assistant", "content": "Document agent: missing user id",
                "agent": "document_verification",
            }],
        }

    doc_data = await _fetch_user_docs(user_id)

    if doc_data.get("error"):
        return {
            "response": "I wasn't able to fetch your document information. Please try again or contact support.",
            "messages": [{
                "role": "system", "content": f"Document agent error: {doc_data['error']}",
                "agent": "document_verification",
            }],
        }

    response_text = _build_document_status_response(doc_data, user_message)

    return {
        "response": response_text,
        "context": {
            "uploaded_documents": doc_data.get("uploaded_types", []),
            "missing_documents": doc_data.get("missing", []),
            "document_completion_percentage": doc_data.get("completion_percentage", 0),
        },
        "messages": [{
            "role": "assistant",
            "content": f"Document agent: {doc_data.get('completion_percentage', 0)}% complete, {len(doc_data.get('missing', []))} missing",
            "agent": "document_verification",
            "metadata": {
                "uploaded": doc_data.get("uploaded_types", []),
                "missing": doc_data.get("missing", []),
            },
        }],
    }
