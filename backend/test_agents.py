"""
Agent integration tests — tests each LangGraph node with mock AgentState.

Run: python test_agents.py
      pytest test_agents.py -v  (if pytest + deps installed)
"""

import asyncio
import uuid


def _make_state(overrides: dict = None) -> dict:
    base = {
        "conversation_id": str(uuid.uuid4()),
        "student_id": str(uuid.uuid4()),
        "session_id": str(uuid.uuid4()),
        "user_message": "hello",
        "messages": [],
        "current_phase": "initial_query",
        "turn_count": 0,
        "interaction_count": 0,
        "student_name": None,
        "student_email": None,
        "student_phone": None,
        "admitted_program": None,
        "admission_status": "pending",
        "current_agent": None,
        "supervisor_routing_decision": None,
        "intent": "",
        "query_category": None,
        "confidence": 0.0,
        "agent_sequence": [],
        "response": "",
        "agent_responses": [],
        "reasoning": None,
        "pending_tasks": [],
        "completed_tasks": [],
        "task_completion_percentage": 0.0,
        "next_priority_task": None,
        "uploaded_documents": [],
        "pending_document_approvals": [],
        "document_verification_results": None,
        "rag_search_query": None,
        "rag_search_results": [],
        "relevant_faq_ids": [],
        "sources": [],
        "should_escalate": False,
        "escalation_reason": None,
        "escalation_ticket_id": None,
        "error": None,
        "error_count": 0,
        "context": {},
        "interview_active": False,
        "interview_category_index": 0,
        "interview_question_index": 0,
        "interview_answers": {},
        "interview_category_order": [],
        "interview_completed_categories": [],
        "conversation_start_time": "2026-01-01T00:00:00",
        "last_updated": "2026-01-01T00:00:00",
        "enable_debug": False,
        "verbose_logging": False,
    }
    if overrides:
        base.update(overrides)
    return base


# =============================================================================
# Supervisor / Intent Classification (direct import, no langgraph dependency)
# =============================================================================

def _test_classify_greeting():
    from app.agents.supervisor import _classify_intent
    intent, conf, _ = _classify_intent("hello, how are you?")
    assert intent == "greeting", f"Expected greeting, got {intent}"
    assert conf > 0.5, f"Expected conf > 0.5, got {conf}"
    print("  PASS: classify_greeting")


def _test_classify_task():
    from app.agents.supervisor import _classify_intent
    intent, conf, _ = _classify_intent("what are my pending tasks?")
    assert intent == "task"
    print("  PASS: classify_task")


def _test_classify_admission():
    from app.agents.supervisor import _classify_intent
    intent, conf, _ = _classify_intent("I want to know about admission")
    assert intent == "admission"
    print("  PASS: classify_admission")


def _test_classify_document():
    from app.agents.supervisor import _classify_intent
    intent, conf, _ = _classify_intent("what documents do I need to upload?")
    assert intent == "document"
    print("  PASS: classify_document")


def _test_classify_escalation():
    from app.agents.supervisor import _classify_intent
    intent, conf, _ = _classify_intent("I want to speak to a human")
    assert intent == "escalation"
    print("  PASS: classify_escalation")


def _test_classify_faq():
    from app.agents.supervisor import _classify_intent
    intent, conf, _ = _classify_intent("what is the hostel fee?")
    assert intent == "faq"
    print("  PASS: classify_faq")


def _test_classify_interview():
    from app.agents.supervisor import _classify_intent
    intent, conf, cat = _classify_intent("help me fill the admission form step by step")
    assert intent == "admission_verification", f"Expected admission_verification, got {intent}"
    assert cat == "interview"
    assert conf > 0.5
    print("  PASS: classify_interview")


def _test_classify_short():
    from app.agents.supervisor import _classify_intent
    intent, conf, _ = _classify_intent("hi")
    assert intent == "greeting"
    assert conf == 0.99
    print("  PASS: classify_short_message")


# =============================================================================
# Input Sanitizer
# =============================================================================

def _test_sanitize_strips_html():
    from app.services.conversation.input_sanitizer import sanitize_message
    cleaned = sanitize_message("<script>alert('xss')</script>hello")
    assert "script" not in cleaned
    assert "hello" in cleaned
    print("  PASS: sanitize_strips_html")


def _test_sanitize_strips_sql():
    from app.services.conversation.input_sanitizer import sanitize_message
    cleaned = sanitize_message("DROP TABLE users; --")
    assert "DROP" not in cleaned
    print("  PASS: sanitize_strips_sql")


def _test_sanitize_truncates_long():
    from app.services.conversation.input_sanitizer import sanitize_message
    long_msg = "a" * 5000
    cleaned = sanitize_message(long_msg)
    assert len(cleaned) <= 2000
    print("  PASS: sanitize_truncates_long")


def _test_sanitize_handles_non_string():
    from app.services.conversation.input_sanitizer import sanitize_message
    assert sanitize_message(None) == ""
    assert sanitize_message(123) == ""
    print("  PASS: sanitize_handles_non_string")


def _test_sanitize_normalizes_whitespace():
    from app.services.conversation.input_sanitizer import sanitize_message
    cleaned = sanitize_message("  hello    world  ")
    assert cleaned == "hello world"
    print("  PASS: sanitize_normalizes_whitespace")


# =============================================================================
# Async tests — require full agent graph import
# =============================================================================

async def _test_supervisor_node_greeting():
    from app.agents.supervisor import supervisor_node
    state = _make_state({"user_message": "hello"})
    result = await supervisor_node(state)
    assert result["intent"] == "greeting"
    assert result["confidence"] > 0
    print("  PASS: supervisor_node_greeting")


async def _test_supervisor_node_interview():
    from app.agents.supervisor import supervisor_node
    state = _make_state({"user_message": "help me fill the admission form"})
    result = await supervisor_node(state)
    assert result["intent"] == "admission_verification"
    print("  PASS: supervisor_node_interview")


async def _test_supervisor_keeps_interview_active():
    from app.agents.supervisor import supervisor_node
    state = _make_state({
        "user_message": "my name is Rahul",
        "interview_active": True,
    })
    result = await supervisor_node(state)
    assert result["intent"] == "admission_verification"
    print("  PASS: supervisor_keeps_interview_active")


async def _test_interview_starts():
    from app.agents.admission_agent import admission_verification_node
    state = _make_state({"user_message": "start interview"})
    result = await admission_verification_node(state)
    assert result["interview_active"] is True
    assert "Question 1/" in result["response"]
    print("  PASS: interview_starts")


async def _test_interview_advances():
    from app.agents.admission_agent import admission_verification_node
    state = _make_state({
        "user_message": "Sharma",
        "interview_active": True,
        "interview_answers": {},
        "interview_category_index": 0,
        "interview_question_index": 0,
        "interview_category_order": ["personal"],
        "interview_completed_categories": [],
    })
    result = await admission_verification_node(state)
    assert result["interview_active"] is True
    assert "surname" in result.get("interview_answers", {})
    assert result["interview_answers"]["surname"] == "Sharma"
    print("  PASS: interview_advances")


# =============================================================================
# Main
# =============================================================================

def run_sync():
    print("\n--- Sync tests ---")
    _test_classify_greeting()
    _test_classify_task()
    _test_classify_admission()
    _test_classify_document()
    _test_classify_escalation()
    _test_classify_faq()
    _test_classify_interview()
    _test_classify_short()
    _test_sanitize_strips_html()
    _test_sanitize_strips_sql()
    _test_sanitize_truncates_long()
    _test_sanitize_handles_non_string()
    _test_sanitize_normalizes_whitespace()


async def run_async():
    print("\n--- Async tests ---")
    await _test_supervisor_node_greeting()
    await _test_supervisor_node_interview()
    await _test_supervisor_keeps_interview_active()
    await _test_interview_starts()
    await _test_interview_advances()


if __name__ == "__main__":
    print("=" * 50)
    print("Agent Integration Tests")
    print("=" * 50)
    run_sync()
    asyncio.run(run_async())
    print("\n" + "=" * 50)
    print("All tests passed!")
    print("=" * 50)
