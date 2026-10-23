# D — Analysis: student services (tasks, tickets, messaging, payments, chat/RAG)

**Project:** Saarthi — AI-assisted engineering-college admission & onboarding platform
**Phase:** UNDERSTAND. This file feeds the development plan, so downstream agents can rely on it without re-reading the sources.
**Scope of this file:** onboarding tasks, support tickets, messaging and realtime delivery, notifications, fee payments, the chat/agent/RAG path and the knowledge base.
**Date of analysis:** 2026-10-22

---

## 0. Conventions, sources and coverage

### 0.1 Citation keys

| Key | Source |
|---|---|
| `CODE path:line` | implementation truth |
| `FEAT §3` | student feature inventory |
| `AGENTS` | root engineering rules |
| `ROUTES` | FastAPI OpenAPI, 2026-10-22 (131 paths / 150 operations) |
| `SCHEMA` | 22-table SQLModel metadata, 2026-10-22 |
| `BRAIN §x` | architecture snapshot (partly stale) |
| `TODO §x` | gap analysis (partly stale) |

**derived** marks an inference, not a source fact.

### 0.2 Source coverage

| Source | Coverage |
|---|---|
| `backend/app/routers/tasks.py` | Read in full (11 endpoints) |
| `backend/app/services/core/task_service.py` | Read assignment, progress and auto-update paths |
| `backend/app/routers/tickets.py` | Read in full (8 endpoints) |
| `backend/app/models/ticket.py` | Read in full |
| `backend/app/routers/messages.py` | Read in full (7 endpoints) |
| `backend/app/services/conversation/message_service.py` | Read conversation creation, send, list, unread |
| `backend/app/models/message.py`, `message_conversation.py`, `conversation_participant.py` | Read in full |
| `backend/app/routers/notifications.py` | Read in full (5 endpoints) |
| `backend/app/services/notification/notification_service.py` | Read create/list/unread/mark paths |
| `backend/app/routers/payments.py`, `payment.py` | Read in full (5 + 4 endpoints) |
| `backend/app/services/payment_service.py` | Read order creation, signature verification, capture |
| `backend/app/services/fees/fee_catalog.py`, `receipt_pdf.py` | Read in full |
| `backend/app/routers/chat.py` | Read in full (4 endpoints) |
| `backend/app/services/knowledge/rag_service.py` | Read `query`, `query_stream`, document context, fallback |
| `backend/app/routers/knowledge.py` | Read in full (8 endpoints) |
| `backend/app/socket/manager.py` | Read in full |
| `frontend/app/payment/page.js`, `frontend/lib/api.js` | Read to see which payment surface is live |
| What does NOT exist | No notification preferences, no message edit/delete endpoints, no ticket SLA/escalation timer, no payment reconciliation/webhook, no real token streaming, no per-event analytics |

---

## 1. Onboarding tasks

**D-F1 — There are 12 seeded task templates, 10 mandatory.** The templates cover five documents, two fee tasks, one academic form, orientation, email/LMS setup and ID collection (`CODE backend/app/seed.py:27-136`; `SEED`). The two optional tasks are the caste certificate and hostel fee.

**D-F2 — Assignment is lazy and not backfilled.** `assign_all_tasks_to_user` runs on student registration and on the admin "assign all" endpoint (`CODE backend/app/routers/auth.py:101-102`; `CODE backend/app/routers/tasks.py:177-190`). A student created by any other path (seed, Google OAuth, admin create) has no tasks until an admin assigns them. `john@saarthi.dev` does not exist in the seed at all (F-F4).

**D-F3 — Auto-completion is a side effect of a GET.** `GET /tasks/my-tasks` and `/tasks/my-progress` call `auto_update_user_tasks`, which mutates `UserTask` rows (`CODE backend/app/routers/tasks.py:110-135`; `CODE backend/app/services/core/task_service.py:165-231`). A background job never runs, so a student who never opens the page keeps stale task state. Mutating inside a GET also makes caching/retries unsafe (Wave 2/4).

**D-F4 — Completion rules are hard-coded to task titles.** Document tasks complete on the presence of a document type in `UPLOADED`, `EXTRACTION_COMPLETED` or `VERIFIED` — a rejected or corrupt file that was later replaced still counts while the row exists (`CODE backend/app/services/core/task_service.py:181-214`). The fee task completes when `admission_status == ENROLLED`, which is itself set by payment (`CODE backend/app/services/core/task_service.py:218-221`). Renaming a seeded title silently disables its rule (`derived`: no rule table; title is the key).

**D-F5 — `OVERDUE` is a dead status.** `TaskStatus.OVERDUE` exists and is counted, but nothing transitions tasks to it; there is no scheduler and no deadline sweep (`CODE backend/app/models/task.py:26-31`; `CODE backend/app/services/core/task_service.py:139-162`). "Overdue" therefore only appears if a client PATCHes it manually.

**D-F6 — Progress is computed in Python.** `get_onboarding_progress` loads all tasks and counts them (`CODE backend/app/services/core/task_service.py:139-162`). At 12 tasks per student this is cheap; at cohort scale the mentor/admin rollups become N+1 (E-F5).

**D-F7 — Task endpoints are split correctly by audience.** Templates are admin-write/any-read; `my-*` is the current user; `/user/{id}/*` is admin-only (`CODE backend/app/routers/tasks.py:33-190`). There is no mentor read path for a student's tasks even though the mentor dashboard shows progress (`derived`: mentors compute it indirectly or not at all).

---

## 2. Support tickets

**D-F8 — Tickets have five states and four priorities.** `open → assigned → in_progress → resolved → closed`; `low/medium/high/urgent` (`CODE backend/app/models/ticket.py:13-45`). `source` records `manual` or the escalation agent (`FEAT §3.7`).

**D-F9 — Ticket creation fans out a notification to every admin.** One `Notification` row per admin is created and committed, then emitted (`CODE backend/app/routers/tickets.py:60-90`). This is a write-amplification pattern that will not scale to large admin teams (derived; acceptable at current size).

**D-F10 — Static subpaths are correctly ordered.** `/my-tickets`, `/assigned-to-me` and `/stats/summary` are registered before `/{ticket_id}` (`CODE backend/app/routers/tickets.py:100-180`). `AGENTS:Frontend` calls this out; the code currently complies.

**D-F11 — `stats/summary` loads every ticket into memory.** It selects all rows and counts statuses in Python (`CODE backend/app/routers/tickets.py:140-165`). A `GROUP BY status` would be one row per status. Minor today, a real cost with thousands of tickets (Wave 2).

**D-F12 — Ticket authorization is role- and ownership-aware.** Students can read/edit only their own tickets and cannot edit resolved/closed ones; admins/mentors can update; only admins/system admins can delete (`CODE backend/app/routers/tickets.py:190-320`). Mentors cannot delete, which is consistent with `FEAT §4.5`.

**D-F13 — Deleting a ticket is a hard delete.** There is no soft-delete column; audit evidence disappears (`CODE backend/app/routers/tickets.py:315-340`; `SCHEMA`). This conflicts with the audit expectations for support disputes (D-G2).

**D-F14 — The escalation agent can create tickets.** The chat escalation node writes a `SupportTicket` with `source="escalation"` (`FEAT §3.3`; `CODE backend/app/agents/escalation_agent.py`). The agent path is deterministic and does not call an LLM (`AGENTS`).

---

## 3. Messaging and realtime

**D-F15 — Messaging has its own conversation model, separate from chat.** `MessageConversation` + `ConversationParticipant` + `Message` back 1:1 messaging (`SCHEMA`; `CODE backend/app/models/message_conversation.py`), while the AI chat uses `Conversation` (`CODE backend/app/models/conversation.py`). Two "conversation" concepts with similar names is a standing source of confusion (D-G1).

**D-F16 — Conversation authorization is checked on REST reads.** `get_conversation_messages` loads participants and calls `authorization_service.can_access_conversation`; failures map to 403/404 (`CODE backend/app/services/conversation/message_service.py:179-205`; `CODE backend/app/routers/messages.py:38-56`).

**D-F17 — The conversation list is N+1.** For each conversation it issues a query for the other participant(s) and another for the unread count (`CODE backend/app/services/conversation/message_service.py:85-176`). A user with 20 conversations issues ~41 queries per page load. This is not in `PERF` yet; add it to the query-budget wave (E-F6/D-G3).

**D-F18 — Sending a message persists the message and its notification in one transaction, then emits.** The commit precedes both socket emits (`CODE backend/app/routers/messages.py:58-110`). This is the right ordering and should be preserved.

**D-F19 — Socket.IO authentication trusts the JWT but does not check token type.** `connect` decodes the token and stores `sub`/`role` (`CODE backend/app/socket/manager.py:18-40`). It inherits B-F9: a refresh token can open a socket. CORS is `*` (`CODE backend/app/socket/manager.py:10-15`), which is broader than the HTTP allowlist.

**D-F20 — CRITICAL: `join_conversation` has no membership check.** Any authenticated socket can emit `join_conversation` with any `conversation_id` and join `conversation:{id}`, then receive `typing_*` and any future room broadcasts (`CODE backend/app/socket/manager.py:55-60`). REST is protected (D-F16) but the socket room is not. There is no test for this (D-G4).

**D-F21 — Typing events are room broadcasts, not user-targeted.** `typing_start`/`typing_stop` emit to the conversation room with `skip_sid` (`CODE backend/app/socket/manager.py:62-88`). With D-F20, an outsider who joined the room can observe typing metadata. No message content leaks today, but the room model must be fixed before adding message events to rooms.

**D-F22 — The message UI has no edit/delete path.** `Message.edited_at` and `deleted_at` exist (`SCHEMA`), but no endpoint sets them (`ROUTES`). This is an intentional scope cut, not a bug (D-Q3).

**D-F23 — `GET /messages/contacts` is a full user list filtered in the service.** It is paginated only by whatever the service does; the route has no `limit` (`CODE backend/app/routers/messages.py:209-230`). At institution scale this becomes an unbounded list; add a limit/search (Wave 2 pagination audit).

---

## 4. Notifications

**D-F24 — Notifications are DB-first.** `Notification` rows are created and committed before any socket emit; the module docstring states this explicitly (`CODE backend/app/routers/notifications.py:1-8`; `CODE backend/app/services/notification/notification_service.py:21-70`). Emits are a live-delivery optimization only.

**D-F25 — Pagination and unread filtering are implemented.** `GET /notifications?page=&page_size=&unread=` returns `NotificationPage`; `/unread-count` is separate (`CODE backend/app/routers/notifications.py:34-56`). Page size is capped at 100.

**D-F26 — Announcements fan out one row per recipient at write time.** `POST /notifications/announce` accepts roles and/or user IDs, resolves them, and inserts one row per recipient (`CODE backend/app/routers/notifications.py:85-130`). This is simple and query-friendly for reads, but a broadcast to 5,000 users writes 5,000 rows in one request. A fan-out job is the later fix (D-G5).

**D-F27 — There are no notification preferences or retention rules.** Every recipient gets every type; there is no mute, digest, or delete-after-N-days policy (`SCHEMA`; `ROUTES`). This is acceptable for the pilot but must be decided before scale (D-Q4).

**D-F28 — The event names are a contract.** `notification:new`, `notification:read`, `notification:unread_count`, `new_message`, `message_sent`, `conversation_updated`, `messages_read`, `payment_completed` (`CODE backend/app/socket/manager.py:92-190`; `CODE backend/app/services/payment_service.py:205-220`). The frontend socket client listens to these names; renaming requires a coordinated change.

---

## 5. Payments

**D-F29 — There are two payment systems.** `/api/v1/payments/*` uses the `Payment` model and a mock "always succeeds" flow (`CODE backend/app/routers/payments.py:1-240`; `CODE backend/app/models/payment.py:30-58`). `/api/v1/payment/*` uses `FeePayment` and Razorpay (`CODE backend/app/routers/payment.py:1-180`; `CODE backend/app/models/payment.py:61-100`). The student UI calls the **Razorpay** surface (`CODE frontend/app/payment/page.js:10`, `42-130`; `CODE frontend/lib/api.js:404-410`). The `/payments` surface is legacy/dead UI-wise (D-Q1).

**D-F30 — CRITICAL: the order amount is client-supplied and never validated.** `POST /payment/create-order` passes `request.amount` straight into `create_order`, which calls Razorpay for that amount (`CODE backend/app/routers/payment.py:39-53`; `CODE backend/app/services/payment_service.py:46-110`). A student can create a ₹1 order. `verify_and_capture_payment` then marks the user `ENROLLED` regardless of amount or fee type (`CODE backend/app/services/payment_service.py:143-235`). The server-side `fee_catalog`/`TOTAL_ADMISSION_FEE` is not used to validate the order. **This must be fixed before any real deployment** (PLAN A-19).

**D-F31 — CRITICAL in the default configuration: test signatures are accepted and enroll the student.** `verify_signature` returns `True` for `test_signature`/`mock_signature` when `RAZORPAY_TEST_MODE` is true, and `RAZORPAY_TEST_MODE` defaults to `True` (`CODE backend/app/services/payment_service.py:118-140`; `CODE backend/app/config.py:80-83`). The frontend test-payment path sends `mock_signature` (`CODE frontend/app/payment/page.js:100-118`). With the default config, an authenticated student can enroll without paying. This is acceptable only as a demo mode; production must fail closed (PLAN A-19).

**D-F32 — Razorpay test credentials are committed in three places.** `.env.example` contains a `rzp_test_...` key/secret, `payment_service.py` falls back to the same key/secret when config is empty, and the config defaults are empty (`CODE .env.example`; `CODE backend/app/services/payment_service.py:41-43`). Test keys do not move real money, but they are still credentials and must be rotated/removed (F-F8; PLAN A-40).

**D-F33 — The two fee catalogues disagree on units and values.** `fee_catalog` returns **paise** (`121_000_00` = ₹121,000) and exposes only `admission`/`hostel`/`mess` (`CODE backend/app/services/fees/fee_catalog.py:12-60`), while `payment_service` uses **rupees** and a seven-line breakdown totalling ₹121,000 (`CODE backend/app/services/payment_service.py:24-35`). The mock `/payments` returns paise-shaped amounts, the Razorpay summary returns rupees. A caller that mixes the two surfaces is off by 100× (D-Q2).

**D-F34 — Duplicate payments are blocked on the mock surface, not on Razorpay.** `/payments/pay` returns 409 for an existing `(user, fee_type, semester)` (`CODE backend/app/routers/payments.py:115-130`), but `/payment/create-order` has no idempotency key and `/payment/verify` can be called repeatedly with the same order; it will keep updating the same row and re-enrolling (`derived`: no duplicate guard; confirm with a test). Add an idempotency/replay rule (PLAN A-20).

**D-F35 — `Payment.amount` has no unit annotation.** The column is an `int`; the mock surface stores paise, the Razorpay surface stores rupees (`CODE backend/app/models/payment.py:45-50`; `CODE backend/app/services/payment_service.py:97`). The name says nothing. This is a schema-clarity gap to fix with a comment or a new column (D-G6).

**D-F36 — Receipts exist in two formats.** The mock surface generates a PDF via ReportLab (`CODE backend/app/services/fees/receipt_pdf.py`; `reportlab==4.2.5` is a hard dependency per `AGENTS`), while the Razorpay surface returns printable HTML (`CODE backend/app/routers/payment.py:79-180`). If the mock surface is removed, the PDF dependency can be removed with it (D-Q1).

**D-F37 — Fee amounts are static constants.** Merit ₹121,000 vs management ₹150,000, hostel single/double/triple ₹37,500/₹27,500/₹20,000, mess ₹15,000 (`CODE backend/app/services/fees/fee_catalog.py:12-18`). There is no fee-cycle, currency, or per-program table; changing a fee is a code deploy (D-G7).

**D-F38 — Payment success sets `ENROLLED` in both surfaces.** The mock sets it directly (`CODE backend/app/routers/payments.py:155-175`); Razorpay sets `ENROLLED` + `ORIENTATION` and completes the fee task (`CODE backend/app/services/payment_service.py:187-210`). This bypasses the admin approval step and the document-verification gate. For a real admissions product, payment should not be the sole enrollment authority (D-Q5).

---

## 6. Chat, agents and RAG

**D-F39 — Chat is a deterministic LangGraph, not an LLM chat.** `POST /chat` classifies intent in a supervisor and routes to greeting/faq/task/admission/document/escalation nodes (`AGENTS:Architecture`; `CODE backend/app/agents/graph.py`). No node calls an LLM for response generation; Ollama is used for embeddings and OCR only. This is fast and predictable, and it is the product's design choice, not a gap.

**D-F40 — Chat conversations persist turn count and routing metadata.** `Conversation` stores `intent_summary`, `agent_sequence`, `was_escalated`, `escalation_reason` and `turn_count` (`CODE backend/app/routers/chat.py:70-100`; `SCHEMA`). This is useful for evaluation; there is no retention rule (D-G8).

**D-F41 — `stream: true` is not real streaming.** The SSE path calls `rag_service.query_stream`, which awaits the full query and yields the entire answer as one chunk (`CODE backend/app/routers/chat.py:53-70`, `263-276`; `CODE backend/app/services/knowledge/rag_service.py:370-382`). The UI therefore gets a single SSE event, not token-by-token output. `PERF` P5.6 lists this; it is a correctness-of-label issue, not just performance (D-Q6).

**D-F42 — RAG is retrieval-only and returns stored answers verbatim.** `_build_response_from_sources` stitches stored Q/A text; there is no generative synthesis (`AGENTS:RAG`; `CODE backend/app/services/knowledge/rag_service.py:200-285`). Fallback responses are canned by category (`CODE backend/app/services/knowledge/rag_service.py:27-125`).

**D-F43 — Retrieval failures are silently swallowed.** `query()` wraps the vector-store call in `try/except Exception: pass` and falls through to a canned answer (`CODE backend/app/services/knowledge/rag_service.py:322-368`). A Chroma outage is indistinguishable from a genuine no-match. `PERF` P5.2 and `AUDIT` both flag this; it is still live.

**D-F44 — There is no minimum-relevance threshold.** Any returned source is used if Chroma returns rows; the code only special-cases a second source above 0.25 for one response branch (`CODE backend/app/services/knowledge/rag_service.py:350-358`). Off-topic queries can therefore cite irrelevant FAQs with a low score. Add a threshold + "no answer" behaviour (D-Q7).

**D-F45 — The knowledge base has 75 seed entries.** 30 general FAQs (`app/data/default_faqs.py`) + 45 admission entries (`app/data/admission_knowledge.py`), ingested into PostgreSQL `knowledge_entries` and ChromaDB (`AGENTS:RAG`; `SCHEMA`). The startup lifespan resets an empty Chroma collection and re-embeds (`CODE backend/app/main.py:57-100`).

**D-F46 — Embeddings must be `nomic-embed-text`.** Chat models are rejected by Ollama's `/api/embeddings`; a wrong model makes every ingest fail silently (`AGENTS:RAG`; `CODE backend/app/config.py:64-70`). The first embed takes ~11 s, so bulk ingest needs a warm-up (D-G9).

**D-F47 — Knowledge CRUD is dual-write and can drift.** PostgreSQL rows carry `chroma_id`; create/update/delete sync both stores (`CODE backend/app/routers/knowledge.py`; `CODE backend/app/services/knowledge/knowledge_service.py`). There is no reconciliation job and `/knowledge/stats` reports both counts but does not fail on mismatch (D-G10).

**D-F48 — `POST /chat/direct` bypasses the agent graph.** It calls RAG directly and exists as a fallback (`CODE backend/app/routers/chat.py:222-260`). If the graph is the product contract, this is a second response path with different behaviour; keep it debug-only or remove it (D-Q8).

**D-F49 — Chat health is shallow.** `/chat/health` checks Ollama, vector stats and graph compilation, but not a round-trip message (`CODE backend/app/routers/chat.py:297-330`; `AUDIT:Phase 6`). A compiled graph can still fail at runtime (D-G11).

---

## 7. Findings summary

| # | Finding | Why it matters |
|---|---|---|
| D-F1–D-F4 | 12 tasks, lazy assignment, title-keyed auto-complete, GET side effects | Task state can be stale or wrong without a job |
| D-F5 | `OVERDUE` never set | The status is decorative |
| D-F8–D-F13 | Tickets are functional; stats load all rows; hard delete | Minor perf + audit gap |
| D-F15–D-F18 | Two conversation models; messages are N+1; DB-first emit | Confusion + query cost |
| D-F20/D-F21 | **Socket room join has no membership check** | Cross-user realtime metadata leak |
| D-F24–D-F28 | Notifications are DB-first and paginated; write-time fan-out | Good baseline; scale limits |
| D-F29–D-F36 | **Two payment systems; client-set amount; mock signature; committed test keys** | Revenue and enrollment integrity |
| D-F38 | Payment alone enrolls the student | Bypasses approval/verification |
| D-F41 | "Streaming" is one chunk | UI contract is misleading |
| D-F43/D-F44 | Silent RAG failure; no relevance floor | Wrong answers look authoritative |
| D-F45–D-F47 | 75 seeds; dual store; no reconciliation | Empty/partial KB possible |
| D-F49 | Shallow chat health | Failures surface late |

---

## 8. Gaps — what the sources do NOT provide

- **D-G1 — No naming/ownership rule for the two conversation models.** `conversations` (AI chat) vs `message_conversations` (human messaging).
- **D-G2 — No support-ticket retention/audit policy.** Hard delete and no immutable event log.
- **D-G3 — No query budget for messaging.** The conversation list N+1 is undocumented in `PERF`.
- **D-G4 — No socket authorization test.** No test proves a user cannot join another conversation room.
- **D-G5 — No broadcast fan-out design.** Announcements write one row per recipient synchronously.
- **D-G6 — No unit contract for money.** `Payment.amount` and `FeePayment.amount` are both `int` with different units.
- **D-G7 — No fee configuration model.** Amounts are code constants.
- **D-G8 — No chat/transcript retention policy.**
- **D-G9 — No embedding warm-up/ingest job.** Startup blocks on the first embed.
- **D-G10 — No Chroma/PostgreSQL reconciliation.**
- **D-G11 — No end-to-end chat smoke in CI.**

## 9. Open questions

| ID | Question | Resolution |
|---|---|---|
| D-Q1 | Which payment surface is the product of record? | Razorpay `/payment`; keep `/payments` only until the mock UI is removed (PLAN A-19) |
| D-Q2 | Which unit is authoritative for money? | Rupees in the API and schema; convert paise only at the Razorpay boundary (PLAN A-20) |
| D-Q3 | Is message edit/delete in scope? | No; columns stay unused until a later wave (PLAN A-21) |
| D-Q4 | Are notification preferences/retention in scope? | Not this phase; document the omission (PLAN A-22) |
| D-Q5 | Can payment alone set `ENROLLED`? | No in production: require verified documents + admin approval; keep the demo shortcut behind a flag (PLAN A-23) |
| D-Q6 | Is real token streaming required? | No; remove the `stream` flag and the misleading SSE path, or implement real chunks later (PLAN A-24) |
| D-Q7 | What relevance floor should RAG use? | 0.25 as a starting point, configurable; below it return "not found" (PLAN A-25) |
| D-Q8 | Is `/chat/direct` public API? | No; mark debug-only or remove (PLAN A-26) |

These become assumptions A-19…A-26 in `PLAN.md` §3.
