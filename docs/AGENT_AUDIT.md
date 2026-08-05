# Saarthi Agent Layer — Deep Architectural Audit

> **Audit date: Aug 2026 (refresh).** This is the second pass. The original audit described a
> 7-node, single-pass linear graph. Since then the system gained an **8th node
> (`admission_verification`) with a genuine multi-turn loop back to the supervisor**, which
> changes several of the original conclusions. Sections marked "▲ UPDATED" reflect the
> current code; everything else was re-verified against `backend/app/agents/`.

---

## 1. Current Architecture (verified flow diagram)

### LangGraph StateGraph Topology

```
                         ┌─────────┐
                         │  START  │
                         └────┬────┘
                              │
                         ┌────▼────┐
                         │Supervisor│  ← weighted keyword intent classification (NO LLM)
                         └────┬────┘
                              │
                   ┌──────────┼──────────┬──────────┬───────────────┬────────────┐
                   ▼          ▼          ▼          ▼               ▼            ▼
              ┌────────┐  ┌────────┐  ┌──────┐  ┌──────────┐   ┌──────────┐  ┌──────────┐
              │greeting│  │  faq   │  │ task │  │ admission│   │document  │  │escalation│
              └───┬────┘  └───┬────┘  └──┬───┘  └────┬─────┘   └───┬──────┘  └────┬─────┘
                  │           │         │            │             │              │
                  ▼           ▼         ▼            ▼             ▼              ▼
                   ┌──────────────────────────────────────────────────────────────┐
                   │                              END                             │
                   └──────────────────────────────────────────────────────────────┘

              ┌─────────────────────────────────────────────────────────────────────────┐
              │  admission_verification (interview) — LOOP, not a leaf node:             │
              │                                                                          │
              │  admission_verification ──_route_interview_next()──┬─ interview_active──► supervisor  │
              │                                                    └─ done────────────► END         │
              └─────────────────────────────────────────────────────────────────────────┘
```

**Verified from `app/agents/graph.py`:**

- **Entry point**: `supervisor` (line 98: `graph.set_entry_point("supervisor")`).
- **Nodes**: 8 total — `supervisor`, `greeting`, `faq`, `task`, `admission`,
  `admission_verification`, `document`, `escalation` (lines 86-93).
- **Edges**:
  - 1 conditional edge: `supervisor` → `_route_by_intent()` → one of 7 specialist nodes
    (lines 101-113).
  - 6 unconditional edges: `greeting/faq/task/escalation/admission/document` → `END`
    (lines 116-121).
  - 1 **cycle**: `admission_verification` → `_route_interview_next()` (lines 66-74, 125-132).
    While `state["interview_active"]` is truthy it routes back to `supervisor`; otherwise `END`.
- **Routing function** `_route_by_intent` (lines 40-63): checks `should_escalate` first, then
  maps `intent` through a hardcoded dict — `greeting/faq/task/admission/admission_verification/
  document/escalation`, default `faq`.
- **Multi-turn? Yes — but only inside a single invocation.** The graph cycles
  `supervisor → admission_verification → supervisor → ...` during one `graph.ainvoke()` call.
  There is **no state persistence across HTTP requests** (see §2 and §9).

### Bypass paths (verified from `app/routers/chat.py`)

The `/chat/` endpoint has two bypasses that completely skip the LangGraph:

1. **`request.stream == True`** (`chat.py:53-62`): SSE streaming → calls
   `rag_service.query_stream()` directly — no supervisor, no agents, no graph.
2. **`/chat/direct`** (`chat.py:211-249`): Separate endpoint → calls `rag_service.query()`
   directly — bypasses graph entirely.

### How the graph is actually invoked

`chat.py:72-82`:
```python
from app.agents.graph import run_agent
result = await run_agent(
    user_message=request.message,
    user_id=str(current_user.id),
    conversation_id=str(conv.id),
    session_id=conv.session_id,
    student_name=current_user.full_name,
    student_email=current_user.email,
    turn_count=conv.turn_count,
)
```

`graph.py:150-270` — `run_agent()` sanitizes the message, initializes ALL AgentState fields
(lines 185-241), compiles the graph (cached singleton via `get_agent_graph()`, `GRAPH_BUILD_ID = 3`),
calls `graph.ainvoke(initial_state)`, and extracts response fields from the result dict.
**The returned dict (lines 247-256) does NOT include `interview_answers` or the interview
progress fields** — see §2.

---

## 2. AgentState Schema Audit — Fields Used vs. Fields That Are Dead Weight

### ▲ UPDATED — Field inventory (`app/agents/state.py:72-188`)

The schema grew from **42 → 49 fields** with the addition of the interview block
(`interview_active`, `interview_category_index`, `interview_question_index`,
`interview_answers`, `interview_category_order`, `interview_completed_categories`,
`state.py:170-179`).

### Fields DEFINED in AgentState and actually READ or WRITTEN by any agent or routing code:

| Field | Written By | Read By | Actually Used? |
|-------|-----------|---------|---------------|
| `conversation_id` | `run_agent()` init | Not read by any agent (only initialized) | Init-only — passed from router |
| `student_id` / `user_id` | `run_agent()` init | task, admission, faq, document_verification, escalation agents | ✅ Yes — used to look up DB data |
| `session_id` | `run_agent()` init | **No agent reads this** | ❌ Dead — initialized, never consumed |
| `user_message` | `run_agent()` init | ALL agents | ✅ Yes |
| `messages` | All agents via reducer | Not read by decision logic; returned to chat.py | Partially used — serialized to response metadata |
| `current_phase` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `turn_count` | `run_agent()` init | escalation_agent (determines priority) | ✅ Used |
| `interaction_count` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `student_name` | `run_agent()` init | admission_agent (for personalization) | ✅ Used |
| `student_email` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `student_phone` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `admitted_program` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `admission_status` | `run_agent()` init | **No agent reads this** (agents fetch from DB) | ❌ Dead — stale initial value, never updated |
| `current_agent` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `supervisor_routing_decision` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `intent` | supervisor_node | `_route_by_intent()` in graph.py | ✅ Yes — drives routing |
| `query_category` | supervisor_node | faq_agent, admission_verification | ✅ Used |
| `confidence` | supervisor_node | chat.py serializes to response | ✅ Used (informational) |
| `agent_sequence` | reducer accumulator | chat.py reads from context | ⚠️ context has it; reducer never triggered by anything adding to it |
| `response` | All specialist agents | chat.py reads it | ✅ Yes |
| `agent_responses` | reducer accumulator | **No agent reads this** | ❌ Dead — unused |
| `reasoning` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `pending_tasks` | `run_agent()` init | **No agent reads or writes this** | ❌ Dead — unused |
| `completed_tasks` | init + reducer | **No agent reads this** | ❌ Dead — unused |
| `task_completion_percentage` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused; task_agent recalculates from DB |
| `next_priority_task` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `uploaded_documents` | init + reducer | **No agent reads this**; document_agent fetches from DB | ❌ Dead — unused |
| `pending_document_approvals` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `document_verification_results` | init | **No agent reads this** | ❌ Dead — unused |
| `rag_search_query` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `rag_search_results` | init + reducer | **No agent reads this** | ❌ Dead — unused |
| `relevant_faq_ids` | init | **No agent reads this** | ❌ Dead — unused |
| `sources` | faq_agent (writes) | chat.py (reads for response) | ✅ Used |
| `should_escalate` | graph init | `_route_by_intent()` reads it | ⚠️ Read, but **no node ever sets it True** (see §5E) |
| `escalation_reason` | graph init | escalation_agent | ✅ Used |
| `escalation_ticket_id` | graph init | escalation_agent (writes) | ⚠️ Written but never read back |
| `error` | faq_agent, admission_agent, escalation_agent | chat.py (informational) | ⚠️ Informational only |
| `error_count` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `context` | task_agent, admission_agent, document_agent | chat.py reads it | ✅ Used |
| `interview_active` | admission_verification_node | `_route_interview_next()` + supervisor_node | ✅ Used — drives the loop |
| `interview_category_index` | admission_verification_node | admission_verification_node | ✅ Used — loop cursor |
| `interview_question_index` | admission_verification_node | admission_verification_node | ✅ Used — loop cursor |
| `interview_answers` | admission_verification_node | admission_verification_node | ✅ Used — collects answers |
| `interview_category_order` | admission_verification_node | admission_verification_node | ✅ Used — question sequencing |
| `interview_completed_categories` | admission_verification_node | admission_verification_node | ✅ Used — progress tracking |
| `conversation_start_time` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `last_updated` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `enable_debug` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |
| `verbose_logging` | `run_agent()` init | **No agent reads this** | ❌ Dead — unused |

### Summary

**Of 49 fields defined in AgentState, roughly 18 are never read by any agent's decision logic.**
The interview block is the notable exception — all 6 interview fields are genuinely used, and
they are the first state fields that actually need LangGraph's in-graph state merging to work
across a cycle. The schema is still ~1.5x larger than what the system uses, but the "dead
weight" finding is now concentrated in the aspirational task/document/RAG/analytics blocks
rather than the routing core.

### ▲ UPDATED — Key finding: interview answers are ephemeral

`interview_answers` (and all interview cursor fields) are **in-memory only**:

1. **Not persisted to the DB.** A repo-wide search shows `interview_answers` is touched only in
   `state.py`, `admission_agent.py`, `graph.py`, and `test_agents.py`. Nothing writes the
   collected answers into `AdmissionApplication` or any other table — the interview never
   auto-fills the admission form.
2. **Not returned by `run_agent()`.** The result dict (`graph.py:247-256`) returns
   `response/intent/query_category/confidence/sources/context/messages/error` only. The
   collected answers are discarded when the request completes.
3. **State is re-initialized per request.** `run_agent()` starts with `interview_active: False`
   on every `/chat` call (graph.py:231). Therefore the loop cannot span two HTTP requests.

Practical consequence: with the current HTTP entry point, the interview loop runs to completion
**within a single request**, and every question is answered with the *same* `user_message`
(the graph never mutates `user_message`, so each `admission_verification` pass saves the
original message as the answer to the current question). The node unit tests
(`test_agents.py:_test_interview_advances`) exercise the loop by injecting a prepared state, so
the per-node logic is correct — it is the *cross-request* wiring that is incomplete. See §9.

---

## 3. Supervisor / Routing Logic — How It Actually Works

### ▲ UPDATED — Intent Classification Algorithm (`app/agents/supervisor.py`)

The supervisor is a **weighted keyword matcher** — no LLM call, no ML model, no embedding
similarity. It works as follows:

1. **Pattern-weight pairs** per intent (`INTENT_KEYWORDS`, lines 20-119):
   ```python
   INTENT_KEYWORDS = {
       "greeting": {
           "patterns": [(r"\bhello\b", 1), (r"\bhi\b", 1), (r"\bhow are you\b", 1), ...],
           "exclude": ["admission", "fee", "document", "task"],
       },
       "task": { "patterns": [(r"\btask\w*\b", 2), (r"\bonboarding\b", 3), ...], "exclude": [] },
       # ... admission, document, escalation, faq
   }
   ```
2. **Scoring** (`_classify_intent`, lines 222-278): for each intent, sum the weights of all
   patterns matching the (lowercased) message. An intent with score 0 is excluded.
3. **Exclusion logic** (lines 248-260): if the top-scoring intent has a non-empty `exclude`
   list AND an exclude keyword matches AND the second-best score is `>= 0.7 * best_score`,
   promote the second-best to best.
4. **Confidence formula** (line 262): `min(0.5 + best_score * 0.08, 0.98)`.
5. **Admission sub-category detection** (`ADMISSION_SUB_CATEGORIES`, lines 132-202;
   `_detect_admission_category`, lines 208-219): 11 sub-topics (cet, jee, cap, eligibility,
   fee, scholarship, hostel, placement, exam, academic, documents, branch). Runs only when
   intent is `admission` or `faq`.
6. **Interview routing** (`ADMISSION_INTERVIEW_KEYWORDS`, lines 122-131): if intent is
   `admission`/`faq` AND interview keywords match (`interview`, `form filling`, `fill.*form`,
   `ask me`, `show me the questions`, ...) with score ≥ 2, the classifier returns intent
   `"admission_verification"` with category `"interview"` (lines 270-276).
7. **Loop forcing** (`supervisor_node`, lines 290-294): if `state["interview_active"]` is True
   and the intent is not `escalation`/`greeting`, the supervisor **forces** intent to
   `admission_verification`. This is what keeps the in-graph loop on the interview path.

### Concrete Misrouting Examples

Based on the actual keyword lists in `supervisor.py:20-119`:

| User Message | Likely Intent | Why It May Be Misrouted |
|---|---|---|
| *"I need help with my task of uploading documents"* | Task vs Document | `task` scores "task"(2)+"upload"(2)+"document"(2)=6 vs `document` "upload"(2)+"document"(3)=5. Task wins by 1 point even when the user means document help. |
| *"What documents do I need?"* | Document | `document` "what documents"(5)+"document"(3)=8, wins cleanly. Correct. |
| *"Can I get admission with 60% in 12th?"* | Admission | `admission` "admission"(2)+"eligibility"(3)=5 vs `faq` "can i"(1). Correct. |
| *"What is the fee for hostel?"* | FAQ | `faq` "what is"(1)+"fee"(1)+"hostel"(2)=4 vs `admission` sub-category "fee"/"hostel". FAQ wins. Correct. |
| *"How do I check my progress?"* | Task | `task` "progress"(1) vs `faq` "how do"(1) → tie. Winner depends on dict insertion order (task inserted before faq). Fragile but currently correct. |
| *"I'm angry about the repeated fee deduction"* | Escalation | `escalation` "angry"(3)+"repeated"(1)=4 vs `faq` "fee"(1)=1. Correct. |
| *"help me fill the admission form"* | Interview | `admission` "admission"(2)+"form"(1)=3; interview keywords "fill.*form"(2)+"help.*fill"? — `ADMISSION_INTERVIEW_KEYWORDS` "fill.*form"(2)+"help.*fill"(2) → score ≥2 → `admission_verification`. Verified by `_test_supervisor_node_interview`. |

**Original finding (unchanged):** the escalation intent is reachable via `routing_map["escalation"]`
(graph.py:60), and `should_escalate` is checked *first* in `_route_by_intent` (graph.py:46-50).
In the original 7-node linear graph that flag could never be set before the supervisor ran. With
the interview loop that is no longer strictly true — a node CAN now run before a subsequent
supervisor pass (see §5E).

### Assessment: Is keyword-based routing a placeholder?

**No — deliberate cost-saving design.** Weighted patterns, exclusion lists, 11 admission
sub-categories, and a confidence formula show curated, iterated effort for the Indian
engineering admission domain. `supervisor.py` explicitly avoids an Ollama dependency. Messages
with few domain keywords still fall back to `faq` regardless of intent.

---

## 4. Per-Agent Breakdown

### Agent Comparison Table

| Agent | File | Real Function | Dependencies | LLM Call? | Agentic Necessity | Verdict |
|-------|------|--------------|--------------|-----------|-------------------|---------|
| **Supervisor** | `supervisor.py:281-309` | Weighted regex intent classification + interview detection | None (pure Python `re`) | **No** | Necessary — routing must happen somewhere | **Keep** |
| **FAQ** | `faq_agent.py:27-105` | Calls `rag_service.query()`, retries on empty, formats response | `rag_service` (ChromaDB + fallback text) | **No** | None — exact duplicate of `/chat/direct` | **Remove — replace with direct RAG call in router** |
| **Task** | `task_agent.py` | Opens DB session, fetches `UserTask` + `OnboardingTask`, formats bullet list | DB: `user_tasks`, `onboarding_tasks`, `task_service` | **No** | Low — template-based DB query with keyword formatting | **Simplify — merge into router or keep as thin service call** |
| **Admission** | `admission_agent.py:127-222` | Opens DB session, calls `process_admission_turn()`, adds stage-specific follow-up | DB: `User`, `admission_assistant_service` (heuristic/regex) | **No** | None — exact duplicate of `/admission/assistant/chat` | **Remove — replace with direct service call** |
| **Admission Verification** ▲ | `admission_agent.py:225-374` | Structured interview through ~33 predefined questions; the graph's only loop | `admission_questions.py` (static config) | **No** | **High — this is the one node that genuinely needs graph state + cycles** | **Keep (fix persistence — see §2)** |
| **Document Verification** | `document_verification_agent.py` | Opens DB session, fetches documents, calls `document_checklist`, formats checklist response | DB: `Document`, `User`, `document_classifier` | **No** | None — duplicates `/documents/checklist` endpoint | **Remove — replace with API call in chat post-processing** |
| **Escalation** | `escalation_agent.py:19-` | Opens DB session, creates `SupportTicket` with keyword-based priority/department | DB: `SupportTicket` | **No** | Low — creates a DB record and returns formatted message | **Keep but simplify — useful for ticket creation in chat flow** |
| **Greeting** | `greeting_handler.py:32-55` | Keyword detection → random template response | None | **No** | Minimal — 3 response lists and an `if/elif` | **Remove — 15 lines of logic, could be handled by FAQ fallback** |

### Per-Agent Detailed Analysis

#### Greeting Agent (`greeting_handler.py`)
Detects "thank/thanks" → random thanks response; "bye/goodbye/see you/later" → random goodbye
response; anything else → random greeting. ~23 lines of conditionals + 3 response arrays.
**Agentic necessity: none.** A 5-line `if` block in the router would replace it.

#### FAQ Agent (`faq_agent.py`)
Calls `rag_service.query()` — the same function `/chat/direct` calls (chat.py:221). If the
result is `< 20` characters, retries without category filter. If still empty, calls
`_build_contextual_fallback()` (lines 108-187), a keyword-driven hardcoded answer system
covering documents/fee/hostel + the 11 admission sub-categories.
**Agentic necessity: none.** It is a wrapper around `rag_service.query()`; the retry + fallback
logic belongs on `RAGService` or in the router. `/chat/direct` already proves the graph-free
path works.

#### Task Agent (`task_agent.py`)
Opens its own DB session, fetches `UserTask` records joined with `OnboardingTask` data, groups
by status (pending/in_progress/completed/overdue), and formats a chat-friendly bullet list
based on message keywords ("progress"/"next"/"deadline"/"list"...). The `_format_tasks_response`
formatter (~100 lines) is the real value; the node wrapper is not.

#### Admission Agent (`admission_agent.py:127-222`)
Opens its own DB session, fetches the `User`, calls `process_admission_turn()` — the exact
function behind `/admission/assistant/chat` — then layers stage-aware messaging
(`_detect_admission_stage`, `_build_personalized_context`, `_generate_stage_specific_followup`,
lines 61-124) on top. **Thin wrapper around an existing service.**

#### Admission Verification Agent (`admission_agent.py:225-374`) ▲ NEW
The structured interview node. Reads the interview cursor fields, builds a flat question list in
`CATEGORY_ORDER` (admission_questions.py), and on each pass:
1. **Start** (`interview_active` False): sets `interview_active=True`, returns Question 1/N with
   options + category label.
2. **Active**: saves the current `user_message` as the answer to the current question's
   `field_key`, advances `q_idx`/`cat_idx`, emits progress %, and returns the next question.
3. **Complete** (all questions answered): sets `interview_active=False` and returns a per-category
   summary of every collected answer.
No LLM, no DB writes. **This is the node that justifies LangGraph** — it is stateful across graph
iterations and needs the cycle to make progress. Its real defect is the ephemerality described
in §2: answers never reach the application record and never cross request boundaries.

#### Document Verification Agent (`document_verification_agent.py`)
Opens its own DB session, fetches `User` + `Document`, calls
`document_checklist.compute_checklist()`/`get_completion_percentage()`, and formats
uploaded-vs-missing text via `_build_document_status_response()`.
**Agentic necessity: none.** Formatted version of the JSON `/documents/checklist` endpoint; the
formatter is the only reusable part.

#### Escalation Agent (`escalation_agent.py`)
Creates a `SupportTicket` with priority (MEDIUM → HIGH after 3 turns → URGENT on urgency words)
and auto-detected department (`_detect_department`). Returns a formatted ticket-confirmation
message. Genuine action (DB insert) triggered by intent — but the router could call a service
directly.

---

## 5. Redundancy & Coupling Findings

### 5A. Direct Bypass Paths Undermine the Graph

`/chat/direct` (chat.py:211-249) and `stream=True` → `_stream_response()` (chat.py:252-265)
bypass LangGraph entirely, calling `rag_service` directly. The FAQ node does the same work. The
graph is still the *default* path, but the project already ships two proven non-graph paths.

### 5B. Every Specialist Agent Opens Its Own DB Session

- `task_agent.py`: `async with async_session() as session:`
- `admission_agent.py:149`: `async with async_session() as session:`
- `document_verification_agent.py:40`: `async with async_session() as session:`
- `escalation_agent.py:43`: `async with async_session() as session:`

Meanwhile `chat.py` already holds an `AsyncSession` from `get_session`. The session is not passed
via state, so each agent takes its own pool lease and transactions are not coordinated.

### 5C. Agent ↔ Endpoint Duplication Matrix

| Agent | Duplicates REST Endpoint | Same Service Function | Same DB Queries | Format Differs? |
|-------|------------------------|----------------------|----------------|----------------|
| FAQ | `/chat/direct` (chat.py:211) | `rag_service.query()` | ChromaDB | No — identical response format |
| Task | `/tasks/my-progress` (tasks.py) | `get_onboarding_progress()` | Yes | Yes — agent returns text, endpoint returns JSON |
| Admission | `/admission/assistant/chat` (admission.py) | `process_admission_turn()` | Yes | Nearly identical |
| Document | `/documents/checklist` (documents.py) | `document_checklist.*` | Yes | Yes — agent returns text, endpoint returns JSON |
| Escalation | `/tickets/` (tickets.py) | Creates `SupportTicket` | Yes | Agent adds auto-department/priority |
| Greeting | Nowhere | N/A | N/A | N/A |
| Admission Verification ▲ | Nowhere (interview is chat-only) | `admission_questions.py` config | No | N/A — no REST twin |

Two agents (FAQ, Admission) are **exact duplicates of existing REST endpoints**. Three
(Task, Document, Escalation) are **text-formatting wrappers** over the same data REST serves as
JSON. The interview node has **no REST twin** — it is the only genuinely agent-specific piece.

### 5D. Overlap Between FAQ Agent and Greeting Agent

FAQ's `_build_contextual_fallback()` already contains assistant-style intro text. The greeting
handler is a separate response pool. Redundant; one formatter could cover both.

### 5E. `should_escalate` — From Dead Code to a Latent Capability ▲ UPDATED

Original finding: `_route_by_intent` checks `should_escalate` before `intent` (graph.py:46-50),
but in the old linear graph no node ran before the supervisor, so the flag was always `False`.

**This changed with the loop.** On a loop iteration, nodes (including `admission_verification`)
run *before* the next supervisor pass. So `should_escalate` is now a *live* escalation path in
principle: any node could set `should_escalate=True` and the next supervisor pass would route to
the escalation node. **However, no node currently sets it to `True`** — `faq_agent.py:67` even
sets it to `False` explicitly. The mechanism works; it is simply never triggered. The
`escalation` intent keyword path (via `routing_map`) remains the only functioning route today.

---

## 6. Failure Handling Assessment

### Per-Node Exception Handling

| Node | Has try/except? | Failure behavior | Fallback response? |
|------|----------------|------------------|-------------------|
| Supervisor | No | Unhandled exception → `graph.ainvoke()` fails → outer try/except in `run_agent()` → generic error response | Yes — generic graph error |
| FAQ | Yes (faq_agent.py:91-105) | Returns error dict with `error` key, graceful message | Yes — "trouble accessing knowledge base" |
| Task | Implicit (via `_fetch_task_data` try/except) | Node returns error message | Yes — "unable to fetch tasks" |
| Admission | Yes (admission_agent.py:167-181) | Returns error dict with `error` key, graceful message | Yes — "something went wrong" |
| Admission Verification ▲ | No | No external deps — pure state math; cannot meaningfully fail | N/A |
| Document | Implicit (via `_fetch_user_docs` try/except) | Returns graceful message | Yes — "unable to fetch documents" |
| Escalation | Yes (escalation_agent.py:61-75) | Returns error dict with graceful fallback | Yes — "couldn't create ticket, contact admin" |
| Greeting | No | No external dependencies — can't fail | N/A |

### Graph-Level Failure

The outer try/except in `run_agent()` (graph.py:258-269) catches all unhandled exceptions and
returns a single generic string, losing error context:

```
"I encountered an unexpected error while processing your request.
Please try again, or contact the admin office for immediate assistance."
```

---

## 7. Improvement Options Compared

| Criteria | (a) Upgrade supervisor to cheap LLM | (b) Remove LangGraph, use if/else dispatcher | (c) Keep LangGraph, consolidate agents | (d) Embedding-similarity classifier |
|----------|--------------------------------------|---------------------------------------------|-----------------------------------------|--------------------------------------|
| **Effort** | Medium | Low | Medium | Low-Medium |
| **What it fixes** | Misrouted queries from keyword overlap | Eliminates LangGraph dependency and dead state | Reduces node count while keeping the interview loop | Better intent classification without LLM |
| **New risk/cost** | Requires Ollama for every chat request; latency; contradicts "no LLM for routing" | **Loses the interview cycle** — a plain if/elif cannot implement `admission_verification → supervisor` looping without reimplementing state | Still has LangGraph dependency | Adds ~100ms embedding latency per request |
| **Fits "avoid expensive LLM calls"?** | ❌ No | ✅ Yes | ✅ Yes | ✅ Yes |
| **LangGraph dependency remains?** | Yes | No | Yes | Depends |

### Nuanced Assessment of Each Option

**(a) Upgrade supervisor to small/cheap LLM call**
Still not recommended. Same latency/cost objections as before; keyword routing works adequately
for this domain.

**(b) Remove LangGraph entirely, replace with plain Python if/else**
**No longer recommended.** The original audit recommended this when the graph was a linear
7-node DAG. The interview loop changed the calculus: `admission_verification` iterates over 33
questions, mutating `interview_answers`/cursor fields on every pass, with a conditional
`supervisor` route back. Reimplementing that stateful cycle in the router means hand-rolling
what LangGraph gives for free (state merging via reducers, conditional looping, cursor
bookkeeping). The cheap if/elif dispatcher works for the 6 leaf nodes but not for the loop.

**(c) Keep LangGraph, consolidate thin-wrapper agents**
**Now the recommended option.** Collapse the pure-duplicate leaf nodes (FAQ→direct RAG,
Greeting→FAQ fallback, Document/Task→router formatters, Admission→service call, Escalation→
service call) into router-level service calls, while keeping the graph for exactly two things:
supervisor intent routing + the admission_verification interview loop. This keeps the cycle and
kills the dead weight.

**(d) Replace keyword routing with embedding-similarity classifier**
Still the best cost-benefit upgrade for *routing quality*: 5-10 example queries per intent →
embeddings at startup → cosine-similarity to the message. Uses existing Ollama
nomic-embed-text + ChromaDB, ~100ms per request, no LLM call. Complements (c) — the interview
node is unchanged regardless of how the supervisor decides.

---

## 8. Recommendation (revised)

**Keep LangGraph, but shrink it to what actually needs it: the supervisor router + the
admission_verification interview loop. Move every other specialist node to direct service
calls in the chat router.**

### What changed since the original audit

The original recommendation ("remove LangGraph entirely") was based on a linear graph with zero
cycles. That is no longer the architecture. The interview loop is the first feature that
*legitimately* uses LangGraph — stateful multi-turn orchestration. Removing LangGraph today
would mean reimplementing the loop by hand.

### What to keep

| Keep | Why |
|------|-----|
| `supervisor.py` intent classification (as a graph node or standalone function) | Well-tuned keyword matching + interview detection for this domain |
| `admission_verification_node` + the `supervisor ↔ admission_verification` cycle | The only genuinely agentic behavior; needs graph state + cycles |
| `faq_agent._build_contextual_fallback()` | Useful hardcoded fallback responses |
| `task_agent._format_tasks_response()` | Good chat-friendly task formatting |
| `document_verification_agent._build_document_status_response()` | Good chat-friendly document formatting |
| `escalation_agent._detect_department()` | Useful department routing |
| `admission_agent._generate_stage_specific_followup()` + `_build_personalized_context()` | Good stage-aware messaging |

### What to remove or move to the router

| Remove / Move | Why |
|--------------|-----|
| `faq_node`, `greeting_node`, `task_node`, `admission_node`, `document_verification_node`, `escalation_node` as graph nodes | Each is a thin wrapper around an existing REST endpoint/service; call the service directly from `chat.py` after `_route_by_intent` |
| The ~18 dead `AgentState` fields (task/document/RAG/analytics blocks) | Never read by decision logic; keep only routing + interview + `response/context/sources/error` fields |
| Duplicate `AgentType`/`ConversationPhase`/`DocumentStatus`/`TaskStatus` enums in state.py | Already exist in `app/models` |

### Must-fix before relying on the interview ▲ NEW

1. **Persist `interview_answers`.** Either write them into `AdmissionApplication` field-by-field
   (fill-if-empty, matching the `/admission/apply-profile` behavior) or persist them in the
   conversation/message record so a refresh doesn't lose 33 answers.
2. **Decide the cross-request model.** Either (a) accept the single-request loop and stop
   looping the graph for the interview (ask one question per response, return `END`), or (b) load
   interview cursor state from the DB/redis at the start of `run_agent()` so the loop can span
   messages. As written, one HTTP request drives the whole interview with a single repeated
   `user_message`.

### Revised architecture after consolidation

```
chat.py: POST /chat/
├── 1. supervisor.classify(message) → intent, confidence, category
├── 2. Conversation tracking (same as today)
├── 3a. If intent == "admission_verification":
│        run the LangGraph subgraph (supervisor ↔ admission_verification loop)
├── 3b. Else — plain dispatch (no graph):
│        greeting → greeting_handler(...)
│        faq     → rag_service.query(...)
│        task    → task_formatter(user_id)
│        admission → admission_assistant_service.process_admission_turn(...)
│        document → doc_formatter(user_id)
│        escalation → escalation_handler(user_id, message)
├── 4. Build ChatResponse (same as today)
└── 5. Return response
```

This preserves the interview loop (the feature that justifies LangGraph), eliminates the
duplicate-leaf overhead, and drops the dead state schema.

---

## 9. Open Questions

1. **Was the interview meant to persist answers to the admission application?** The node saves
   answers into `interview_answers` but nothing ever writes them into `AdmissionApplication`.
   The `/admission/apply-profile` fill-if-empty mechanism already exists — wiring the interview
   into it (or into `/admission/auto-fill`) would make the collected data actually useful.
2. **Is the single-request loop behavior intended?** A user message like "start the interview"
   will run the loop to completion inside one `ainvoke`, answering all ~33 questions with the
   same message, because `user_message` is never mutated and state is re-initialized per HTTP
   request. Either the frontend is expected to drive it one question at a time (but then the
   state must survive between requests, which it currently doesn't), or the loop should be
   short-circuited to one question per request.
3. **Should `should_escalate` become a real escalation path?** It is now technically live (a
   node can set it before a later supervisor pass), but nothing sets it. Using it — e.g., the
   interview node flagging when a user repeatedly refuses an option — would give mid-loop
   escalation without the user having to phrase a new escalation request.
4. **Are there any non-code uses of LangGraph?** Visualization/monitoring/tracing tools that
   would be lost if the graph were removed? (Only the interview loop keeps it now, so this is
   less critical than before.)
5. **Is there a plan for LLM-based agents in the future?** If the project intends agents that
   actually call an LLM for reasoning or tool selection, LangGraph-as-infrastructure becomes
   more valuable — the interview loop proves the pattern works.
6. **Is the interview question bank (`admission_questions.py`, ~33 questions) kept in sync with
   the `AdmissionApplication` schema?** A `field_key` that doesn't match a real column (or a new
   column with no interview question) would silently produce answers that can never be applied.
