"""
FAQ Agent — answers student questions using RAG (Retrieval-Augmented Generation).

This agent wraps the existing RAG service as a LangGraph node.
It retrieves relevant knowledge from ChromaDB and generates a
context-grounded answer without LLM dependency.

Enhancements:
- Category-aware retrieval using supervisor's query_category
- Confidence-based fallback chain (high→medium→low)
- Better empty-response handling with topic detection
"""

from app.agents.state import AgentState
from app.services.conversation.input_sanitizer import sanitize_message
from app.services.knowledge.rag_service import rag_service

# Topics that are well-covered in the knowledge base
COVERED_TOPICS = {
    "admission", "fee", "hostel", "academic", "lms",
    "exam", "placement", "documents", "general",
    "cet", "jee", "cap", "eligibility", "scholarship",
    "branch",
}


async def faq_node(state: AgentState) -> dict:
    """
    RAG-powered FAQ agent node.
    Retrieves relevant knowledge and generates a grounded answer.
    Uses query_category from supervisor for targeted retrieval.
    """
    user_message = sanitize_message(state.get("user_message", ""))
    query_category = state.get("query_category")
    student_id = state.get("student_id")

    try:
        # Use the existing RAG service with category hint from supervisor
        result = await rag_service.query(
            question=user_message,
            category=query_category,
            n_context=5,
            user_id=student_id,
        )

        answer = result.get("answer", "")
        sources = result.get("sources", [])
        fallback_used = result.get("fallback", False)

        # Check if answer quality is acceptable
        if not answer or len(answer.strip()) < 20:
            # Try without category filter as fallback
            result = await rag_service.query(
                question=user_message,
                category=None,
                n_context=8,
            )
            answer = result.get("answer", "")
            sources = result.get("sources", [])
            fallback_used = result.get("fallback", True)

        # If still no good answer, build contextual response
        if not answer or len(answer.strip()) < 20:
            return {
                "response": _build_contextual_fallback(user_message, query_category),
                "sources": sources,
                "should_escalate": False,
                "messages": [{
                    "role": "assistant",
                    "content": "FAQ agent: No strong match found in knowledge base",
                    "agent": "faq",
                    "metadata": {"sources_found": len(sources), "fallback": True},
                }],
            }

        return {
            "response": answer,
            "sources": sources,
            "messages": [{
                "role": "assistant",
                "content": f"FAQ agent generated response using {len(sources)} sources",
                "agent": "faq",
                "metadata": {
                    "sources_found": len(sources),
                    "context_used": result.get("context_used", 0),
                    "fallback": fallback_used,
                },
            }],
        }

    except Exception as e:
        return {
            "response": (
                "I'm having trouble accessing the knowledge base right now. "
                "Please try again in a moment, or I can create a support ticket for you."
            ),
            "sources": [],
            "error": f"FAQ agent error: {str(e)[:200]}",
            "messages": [{
                "role": "system",
                "content": f"FAQ agent error: {str(e)[:100]}",
                "agent": "faq",
                "metadata": {"error": str(e)},
            }],
        }


def _build_contextual_fallback(message: str, category: str | None) -> str:
    """
    Build a contextual fallback when no KB matches.
    Uses the category hint to provide a helpful response.
    """
    msg_lower = message.lower()

    # Check for document-related queries specifically
    if any(w in msg_lower for w in [
        "document", "upload", "marksheet", "certificate",
        "aadhaar", "pan", "photocopy",
    ]):
        return (
            "I don't have specific information about that document in my knowledge base. "
            "For document-related queries:\n\n"
            "• Upload documents through the 'Documents' section in your dashboard\n"
            "• Required documents: 10th/12th marksheets, CET/JEE scorecard, "
            "domicile, caste certificate (if applicable), Aadhaar, PAN, photos\n"
            "• Documents are verified within 24-48 hours of upload\n"
            "• Check your document status in the 'Documents' section\n\n"
            "If you need specific help with a particular document, "
            "please contact the admission helpdesk."
        )

    # Check for fee-related queries
    if any(w in msg_lower for w in ["fee", "payment", "scholarship"]):
        return (
            "I couldn't find a specific answer about that in the knowledge base. "
            "For fee-related queries:\n\n"
            "• Check the 'Fee Structure' section in your dashboard\n"
            "• Payments can be made via UPI, Net Banking, Card, or DD\n"
            "• Installment options are available — contact the accounts office\n"
            "• Scholarships: Apply through the National Scholarship Portal (NSP)\n\n"
            "Contact accounts@college.ac.in or visit the Accounts section (Admin Block, Room 104)."
        )

    # Check for hostel queries
    if any(w in msg_lower for w in ["hostel", "room", "accommodation"]):
        return (
            "I don't have specific details about that in my knowledge base right now. "
            "For hostel-related queries:\n\n"
            "• Hostel is not mandatory for day scholars (within 30-50 km)\n"
            "• Apply through the hostel section after admission\n"
            "• Room types: Triple, Double, Single sharing available\n"
            "• Contact: hostel@college.ac.in or visit the Hostel Office\n\n"
            "You can also check the 'Hostel' section in your dashboard."
        )

    # Generic fallback by category
    category_help = {
        "cet": "CET (Common Entrance Test) information, exam patterns, merit lists, and cutoff ranks.",
        "jee": "JEE Main/Advanced information, NIT/IIIT admissions, and qualifying criteria.",
        "cap": "CAP round process, choice filling, seat allotment, freeze/float/slide options.",
        "eligibility": "Eligibility criteria including minimum percentages, category reservations, and lateral entry.",
        "placement": "Placement process, average packages, company visits, and training programs.",
        "exam": "Semester exams, grading system, backlog rules, and supplementary exams.",
        "academic": "Academic policies, attendance requirements, syllabus, and LMS access.",
        "branch": "Engineering branch selection guidance and comparative information.",
        "scholarship": "Scholarship schemes, eligibility, and application process.",
        "documents": "Required documents, upload process, and verification workflow.",
    }

    if category and category in category_help:
        return (
            f"I wasn't able to find a specific answer about that in my knowledge base. "
            f"However, I can help you with:\n\n"
            f"• {category_help[category]}\n\n"
            f"For more detailed information, try browsing the Knowledge Base section "
            f"or contact the relevant department. I can also create a support ticket "
            f"if you need further assistance."
        )

    return (
        "I wasn't able to find specific information about that in our knowledge base. "
        "You might want to:\n\n"
        "• Browse the 'Knowledge Base' section for related topics\n"
        "• Contact the relevant department directly\n"
        "• Create a support ticket for personalized assistance\n\n"
        "Would you like me to create a support ticket?"
    )
