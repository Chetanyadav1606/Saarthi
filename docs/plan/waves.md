# Saarthi — Wave backlog

The build broken into **stories**, wave by wave. Companion to [`../PLAN.md`](../PLAN.md) §11 (timeline and exit criteria) and [`../../TRACKER.md`](../../TRACKER.md) (what is done).

Saarthi already has a walking skeleton — 42 screens, 150 operations and 22 tables. Phase 0 therefore hardens the existing end-to-end slice (security, correctness, measurement) instead of building a greenfield skeleton; the performance and correctness waves follow.

How to read a story:

- **ID**: `P0-nn` (Phase 0), `W<wave>-nn`, `H-nn` (hardening). `TRACKER.md` ticks these IDs.
- **Layer**: `DB` migration/seed → `API` → `UI` → `WK` (worker/jobs) → `TEST` → `DOC`.
- **Endpoints / tables**: the API operations and tables the story touches; `—` for a docs-only or pure-test story.
- **Rules**: where the detailed acceptance criteria live. `A §5.6` = `docs/analysis/A_product_scope.md` section 5.6; `A-xx` = assumption in `PLAN.md` §3; `PERF Px.y` = legacy task in `plan.md`.
- **Size**: `S` ≤ 2 h, `M` ≈ half day, `L` ≈ 1–2 days (`PERF §6`; agent-assisted).
- Every story also meets the **Definition of Done** in `PLAN §11.4`.
- Every wave ends with the **wave gate** (`PLAN §10`): the full suite over Phase 0 and all earlier waves, plus the wave's **Exit** line. The next wave does not start until the gate passes.
- **Continuous execution within waves**: Do not stop or wait for user approval between individual stories within an active wave. Autonomously implement, test, commit, and advance from story to story. Only pause to solicit user approval at the wave exit gate before starting the next wave.

### Definition of Done (every story)

1. Code + tests exist and pass: unit, edge cases, and integration where the story touches a route/table; no weakened or deleted tests.
2. A new endpoint has an explicit guard plus an ownership/department check; a new screen is in `ROLE_ROUTES`/`NAV_CONFIG` and has loading, empty, error and forbidden states.
3. A new table/column has a model + Alembic revision (`IF NOT EXISTS`) and a `schema-usage.md` row.
4. Every staff mutation/export writes an audit row; lists are bounded; no new N+1.
5. The security suite (and, after Wave 2, the query-budget suite) is green.
6. `api-catalogue.md`/`schema-usage.md` and `TRACKER.md` are updated in the same commit.
7. UI stories pass the keyboard/viewport check; API stories have a manual role check where the guard changed.

> **Legacy IDs.** `plan.md` uses `P0.1…P6.7`. This backlog re-cuts those tasks into waves and adds security/correctness work. The mapping is at the end of this file. `TRACKER.md` uses the IDs below; the legacy tracker rows are preserved in its appendix.

---

## Phase 0 — Security and correctness foundations

**Goal:** close the exploitable holes before any optimization, fix the routing/health/audit gaps that make the app untrustworthy, and establish the measurement harness.

| ID | Story | Layer | Endpoints / tables | Rules | Size | Done when |
|---|---|---|---|---|---|---|
| P0-01 | Resolve branch/working-tree state; freeze the source pack; record the decision | DOC | — | A-01; `PERF` P0.1 | S | `git status` clean except planning docs; branch/decision recorded in `TRACKER.md` |
| P0-02 | Restrict public registration to `student`, `mentor`, `department_coordinator`; 403 for admin/sysadmin | API/TEST | `POST /auth/register` | A-02; B-F2 | S | Tests cover all five roles + unknown role; no admin/sysadmin can be created via `/auth/register` |
| P0-03 | Replace `PATCH /users/me` body with a self-service allowlist (`full_name`, `phone`, `avatar_url`) | API/TEST | `PATCH /users/me`; `UserUpdate` | A-02; B-F25 | S | Tests prove `role`, `admission_id`, `admission_status`, `stage`, `fee_quota`, `hostel_room_type`, `mentor_id` are rejected/ignored |
| P0-04 | One role-change service: sysadmin-only, sets `is_system_admin`, syncs `UserRoleLink`, audits, protects the last sysadmin; remove `role` from admin/user PATCH | API/DB/TEST | `POST /sysadmin/users/{id}/role`, `/roles/users/{id}/assign`; `users`, `user_roles`, `audit_logs` | A-06; B-F15/B-F26 | M | Role change through any other route is 403/422; one audit row per change; flag+link consistent |
| P0-05 | Require `type == "access"` in HTTP and socket auth; gate `dev-token` behind development + explicit flag | API/TEST | `POST /auth/refresh`; `get_current_user`; socket handshake | A-03/A-04; B-F9 | S | Refresh token gets 401 on a protected route; dev token absent outside development |
| P0-06 | Payment integrity: server-derived amount, order ownership, idempotent verify, fail-closed test mode, remove committed keys; payment alone cannot set `ENROLLED` outside development | API/DB/TEST | `POST /payment/create-order`, `/payment/verify`; `fee_payments`, `users`, `notifications` | A-19/A-20/A-23; D-F30–D-F34 | L | ₹1 order cannot enroll; replay returns the same result; production config rejects test mode; keys removed/rotated; enrollment requires verified docs + admin approval |
| P0-07 | Authorize Socket.IO `join_conversation` by participant membership; socket CORS from config | API/TEST | Socket `join_conversation`; `message_conversations`, `conversation_participants` | A-07; D-F20 | S | Outsider join is refused; CORS no longer `*` |
| P0-08 | Two-step verification regression suite; coordinator cannot set `VERIFIED`/`ENROLLED`; shared document-access policy | API/TEST | `PATCH /documents/{id}/verify`, `/mentor/.../verify`, `/coordinator/.../status`; `documents` | A-18; C-F16; E-F13 | M | Mentor accept leaves status; admin verify is the only `VERIFIED` path; file access tests per role |
| P0-09 | Route/role map sync: `ROLE_ROUTES` authoritative, add schedule/permissions, remove cross-role previews | UI/TEST | `frontend/lib/roles.js`; `Sidebar` `NAV_CONFIG`; route wrappers | A-14–A-17; A-F10 | M | Every sidebar link resolves for its role; a role cannot open another role's route; test asserts it |
| P0-10 | Health cannot 500: fix missing `redis_client`, unbound `doc_count`, and bounded dependency probes | API/TEST | `GET /health`, `/chat/health` | F-F37/F-F38 | S | Simulated Chroma/Redis failure returns a structured degraded status, never `NameError` |
| P0-11 | CSRF/config fail-closed: reject state-changing requests without Origin/Referer in production; assert JWT secret/expiry, Razorpay mode, CORS at startup | API/TEST | `CSRFMiddleware`; `app/config.py` startup | A-05/A-39; B-F18/B-F23 | M | Production boot fails on default secret/test mode/wildcard CORS; dev unaffected |
| P0-12 | Audit coverage + shared file policy: application approve/reject/re-upload, coordinator status, mentor removal, payment capture, export, knowledge CRUD | API/TEST | `audit_service`; `audit_logs`; document/application/payment routes | A-27/A-40; E-F37 | M | Each event writes one `AuditLog` row with actor/entity/reason; export audited |
| P0-13 | Build `backend/scripts/perf_probe.py` (auth, iterations, p50/p95/min/max, suites) + dev SQL query counter | TEST | `backend/scripts/perf_probe.py`; SQL counter | A-41; `PERF` P0.2/P0.3 | M | Probe prints a markdown table; query count appears in the access log when enabled |
| P0-14 | Add the dev-only role/volume seed (mentor, coordinator, sysadmin, 500 students); capture baseline: cold start, endpoint p50/p95, query counts, route sizes, Lighthouse, waterfall; create `docs/PERF_BASELINE.md` + `docs/PERF_LOG.md` | DOC/TEST | dev seed; `docs/PERF_BASELINE.md`, `docs/PERF_LOG.md` | A-41/A-42; `PERF` P0.4/P0.5 | L | Seed is idempotent and dev-only; baseline committed; reproduced twice within 10%; linked from `TRACKER.md` |

**Phase 0 exit:** security suite green; manual five-role matrix passes; probe and baseline committed; no open critical finding from B/D/E. Tag `phase-0-complete`.

---

## Wave 1 — Boot and per-request quick wins

**Goal:** remove work that happens on every boot/request regardless of traffic. Low risk, high certainty.

| ID | Story | Layer | Endpoints / tables | Rules | Size | Done when |
|---|---|---|---|---|---|---|
| W1-01 | Lazy-init PaddleOCR on first real OCR use; keep it off Tier 0/1 paths | API | OCR init; `app/main.py` | `PERF` P1.1 | M | `import app.main` does not initialize Paddle; scanned-fixture OCR still works |
| W1-02 | Async, cached, short-timeout Ollama probe; boot does not block when Ollama is down | API | startup Ollama probe | `PERF` P1.2 | S | Boot with Ollama stopped ≤8 s; one warning, no 5 s stall |
| W1-03 | Replace implicit SQL echo with `SQL_ECHO` (default false) | API | database engine config | `PERF` P1.3 | S | No SQL in default dev logs; `SQL_ECHO=1` works |
| W1-04 | Audit `get_session` auto-commit; commit only for mutating requests | API/TEST | `get_session`; all routers | `PERF` P1.4 | M | All suites green; create/update/delete per role tested |
| W1-05 | Replace per-request route-regex scan with a startup-built frozen set | API | `main.py` route scan | `PERF` P1.5 | S | `/api/v1/health` and trailing-slash variant both 200, no 307 |
| W1-06 | Separate `/health/live` (cheap) from `/health/ready` (bounded dependency checks) | API/TEST | `GET /health/live`, `/health/ready` | `PERF` P1.8; F-F37 | S | Liveness <20 ms; readiness bounded; old `/health` kept as alias |
| W1-07 | Batch startup seed: one existing-question select, batched embed, chunked Chroma add | API | startup seed; `knowledge_entries`, Chroma | `PERF` P1.9 | M | 75 FAQs use ≤5 SQL and ≤3 embed calls on an empty DB |
| W1-08 | Cache the Chroma collection handle instead of `get_or_create_collection()` per operation | API | vector store collection handle | `PERF` P1.10 | S | Query path performs no collection creation; KB CRUD tests pass |
| W1-09 | Move blocking startup work (Alembic/seed/file checks) off the event loop or make it lazy | API | `lifespan`; Alembic/seed | F-F39; `PERF` P1.1 | M | Cold start target met; no blocked `/health` during boot |
| W1-10 | Measure and record cold start with Ollama up/down; document the single-worker constraint | DOC/TEST | `docs/PERF_LOG.md` | A-41 | S | Numbers in `PERF_LOG`; constraint written in deployment docs |

**Wave 1 exit:** cold start ≤5 s (Ollama up) / ≤8 s (down); health split works; all suites + build green. Tag `wave-1-complete`.

---

## Wave 2 — Query budgets, caching and pagination

**Goal:** kill N+1s, stop recomputing aggregates, make lists bounded, and make the rate limiter multi-worker safe.

| ID | Story | Layer | Endpoints / tables | Rules | Size | Done when |
|---|---|---|---|---|---|---|
| W2-01 | Rewrite `/admin/dashboard` as one aggregate query | API | `GET /admin/dashboard`; `users`, `documents`, `tickets`, `user_tasks`, `conversations`, `knowledge_entries` | A-41; E-F19; `PERF` P2.1 | M | 16 → ≤3 queries; response JSON byte-identical |
| W2-02 | Fix `list_applications` N+1 with a join + document-count subquery | API | `GET /admin/applications`; `users`, `admission_applications`, `documents` | E-F20; `PERF` P2.2 | M | 101 → ≤4 at limit=50; same fields/order |
| W2-03 | Fix `admin_list_all_documents` N+1 with a join | API | `GET /admin/all-documents`; `documents`, `users` | E-F21; `PERF` P2.3 | S | 501 → ≤3 at limit=500; same payload |
| W2-04 | Fix `mentor_stats` N+1 with one grouped task aggregate | API | `GET /mentor/stats`; `users`, `user_tasks` | E-F3; `PERF` P2.4 | S | 1+N+1 → ≤3; same numbers for a seeded mentor |
| W2-05 | Add `cache_service.py` (async Redis get/set, JSON, namespace/TTL, no-op when down) | API | `app/services/core/cache_service.py`; Redis | `PERF` P2.5 | M | Unit tests with fakeredis/stub; app works with Redis down |
| W2-06 | Cache admin dashboard (30 s), mentor/coordinator stats (30 s), KB stats (5 min); invalidate on mutations | API | `GET /admin/dashboard`, `/mentor/dashboard`, `/coordinator/dashboard`; cache | `PERF` P2.6 | M | p95 met; stale window documented; KB CRUD invalidates |
| W2-07 | Redis-backed sliding-window rate limiter with in-memory fallback | API | `RateLimitMiddleware`; Redis | B-F19; `PERF` P2.7 | M | Two-worker test enforces one shared limit; 429 shape unchanged |
| W2-08 | Index audit: `pg_trgm` GIN on name/email; verify composite indexes; audit-log indexes | DB | `users`, `audit_logs`; Alembic | F-F20; `PERF` P2.8 | M | `EXPLAIN` uses index scan; migration re-runnable (`IF NOT EXISTS`) |
| W2-09 | Pagination audit: documents, mentor notes, messages contacts, any unbounded list | API/UI | `GET /documents/my-documents`, `/mentor/notes`, `/messages/contacts` | E-F4; D-F23; `PERF` P2.9 | M | No endpoint returns an unbounded table scan; UI still renders |
| W2-10 | Query-budget regression test for dashboard/applications/all-documents/mentor stats | TEST | `tests/query_budget` | A-37; `PERF` P2.10 | M | Test fails if any N+1 returns |
| W2-11 | Fix `GET /messages/conversations` N+1 (participants + unread count) | API | `GET /messages/conversations`; `message_conversations`, `conversation_participants`, `messages` | D-F17 | M | ~2N+1 → ≤4 for 20 conversations; same payload |

**Wave 2 exit:** all query targets met; cache invalidation verified after mutation; 2-worker limiter test green; lists bounded. Tag `wave-2-complete`.

---

## Wave 3 — Asynchronous document pipeline

**Goal:** uploads return immediately; OCR runs off the request path with visible progress and crash recovery. **Do not change the three-tier order or engine labels.**

| ID | Story | Layer | Endpoints / tables | Rules | Size | Done when |
|---|---|---|---|---|---|---|
| W3-01 | Stream uploads to disk in chunks with incremental SHA-256; run PIL quality checks in a thread | API | `POST /documents/upload` | C-F13; `PERF` P3.1 | M | Peak memory flat for a 10 MB upload; duplicate detection still works |
| W3-02 | Add `document_jobs` table + in-process worker started in `lifespan` with a broker interface | DB/API/WK | `document_jobs`; worker | A-10; `PERF` P3.2 | L | Enqueue/claim/complete/fail tested; worker starts/stops cleanly |
| W3-03 | `POST /documents/start-extraction` validates, enqueues, returns 202 `{job_id, document_ids}`; correct the old `/documents/extract` wording | API | `POST /documents/start-extraction` | A-10; C-F28; `PERF` P3.3 | L | Response ≤500 ms; documents reach `EXTRACTION_COMPLETED`/`FAILED` |
| W3-04 | Add job `stage`/`progress`; emit Socket.IO events to `user:{id}` on transitions | DB/API/WK | `document_jobs`; Socket.IO user room; `GET /documents/{id}` | A-10; `PERF` P3.4 | M | Frontend receives stage updates; DB matches |
| W3-05 | Crash recovery: re-queue stale `running` jobs; retry with backoff, max 3 attempts | WK/TEST | `document_jobs`; worker | A-10; `PERF` P3.5 | M | Kill mid-job → restart → completes; no double processing |
| W3-06 | Frontend per-file progress, retry, and non-blocking list | UI | `frontend/app/documents`; upload components | `PERF` P3.6 | L | Upload 5 files; page stays interactive; no reload needed |
| W3-07 | Keep a synchronous debug endpoint behind a flag for fixtures/tests | API | `POST /documents/{id}/process-ocr` | A-10; `PERF` P3.7 | S | `test_pymupdf_capability.py` and extraction tests still pass |
| W3-08 | Load test: 10 concurrent 5-doc uploads; record queue depth, p95 completion, memory | TEST | `tests/load` | `PERF` P3.8 | M | No request >1 s; throughput recorded in `PERF_LOG` |

**Wave 3 exit:** end-to-end upload → extract → mentor review → admin verify works for all roles; `ocr_engine` strings unchanged; crash recovery demonstrated. Tag `wave-3-complete`.

---

## Wave 4 — Frontend speed

**Goal:** stop blanking the screen on navigation and cut shipped JS.

| ID | Story | Layer | Endpoints / tables | Rules | Size | Done when |
|---|---|---|---|---|---|---|
| W4-01 | Add SWR/TanStack Query behind `lib/api.js`; cache keys; dedupe in-flight requests | UI | `frontend/lib/api.js`; SWR | B-F11; `PERF` P4.1 | M | Two components on one key issue one network call; refresh still single-flight |
| W4-02 | Route-level `loading.js` + section skeletons; remove full-screen `AppShell` gate for authenticated routes | UI | `frontend/app/**/loading.js`; `AppShell` | `PERF` P4.2 | M | Shell paints immediately; no “Loading Saarthi...” on internal nav |
| W4-03 | Replace `framer-motion` in shell/sidebar/topnav/metric cards with CSS transitions | UI | `Sidebar`, `TopNavbar`, metric cards | `PERF` P4.3 | L | No visual regression in screenshots; bundle delta recorded |
| W4-04 | `optimizePackageImports` for `lucide-react`/Radix; explicit image config; verify compression | UI | `next.config.mjs` | `PERF` P4.4 | S | First-load JS −25% on the heaviest route |
| W4-05 | Pilot RSC + route handler initial data on `/admin` and `/dashboard` | UI/API | `frontend/app/admin`, `/dashboard` | `PERF` P4.5 | L | TTFB/first paint improved; auth still correct via the documented compromise |
| W4-06 | Remove dead CSS modules after confirming zero imports | UI | `frontend/**/*.module.css` | `PERF` P4.6 | S | `grep -r "module.css"` returns only live imports; build clean |
| W4-07 | Per-route bundle budget table; fail the wave if the heaviest route grows | DOC/TEST | bundle budget doc | `PERF` P4.7 | S | Before/after table committed |

**Wave 4 exit:** lint + build + Playwright green; Lighthouse ≥90 on the two pilot pages; JS budget met. Tag `wave-4-complete`.

---

## Wave 5 — RAG, chat and realtime

**Goal:** repeated questions are cheap; retrieval failures are visible; no fake streaming.

| ID | Story | Layer | Endpoints / tables | Rules | Size | Done when |
|---|---|---|---|---|---|---|
| W5-01 | Cache `rag_service.query` (normalized question + category, TTL 1 h; bypass doc-context) | API | `POST /chat`; `rag_service` | A-25; D-F42; `PERF` P5.1 | M | Second identical query ≤50 ms; KB CRUD invalidates |
| W5-02 | Replace `except: pass` with structured logging, a counter, and a `/chat/health` status | API | `GET /chat/health`; `rag_service` | D-F43; `PERF` P5.2 | S | Forced Chroma failure is logged and reflected in health |
| W5-03 | Slim `_fetch_document_context`: selected columns, one query, no positional indexing | API | chat document context | `PERF` P5.3 | S | Same output; one query; no `r[8]` |
| W5-04 | Batch embeddings: one `/api/embed` request per list | API | embedding client | `PERF` P5.4 | S | 10 texts → 1 HTTP call; vectors identical |
| W5-05 | Warm the embedding model in a background startup task (non-blocking, retried) | API | startup warm-up; Ollama | D-F46; `PERF` P5.5 | S | First query warm; boot time unchanged |
| W5-06 | Remove the fake `stream` flag/SSE path from API + UI; return one JSON response | API/UI | `POST /chat`; frontend chat | A-24; D-F41; `PERF` P5.6 | M | No `stream` in the contract; chat page still works |
| W5-07 | Chat benchmark: cold/warm/cached p50/p95 + fallback rate | TEST | `tests/quantitative/chat` | `PERF` P5.7 | S | Numbers recorded; cached target met |

**Wave 5 exit:** `test_agents.py` green; chat flows for student/admin; KB invalidation verified; health surfaces failure. Tag `wave-5-complete`.

---

## Wave 6 — Correctness and data integrity

**Goal:** fix the product gaps that make data wrong or invisible, after the performance gates.

| ID | Story | Layer | Endpoints / tables | Rules | Size | Done when |
|---|---|---|---|---|---|---|
| W6-01 | Coordinator department model: add `users.department`, backfill, filter every coordinator query, replace `asyncio.gather` with one grouped dashboard query, update UI | DB/API/UI/TEST | `users.department`; `/coordinator/*`; `users`, `admission_applications`, `documents` | A-28/A-29; E-F11/E-F12/E-F17 | L | A coordinator sees only their department; admin sees all; cross-dept request is 404/403; dashboard uses one session-safe query |
| W6-02 | Approval state machine: preconditions for approve/reject; no jumping to `ENROLLED`; audit every transition | API/TEST | `POST /admin/applications/{id}/approve` and `/reject`; `admission_applications`, `audit_logs` | A-08/A-27; E-F23 | M | Approve without application/verified docs is 409; transitions enforced; audit rows |
| W6-03 | Re-upload targets selected documents; set `REJECTED` + reason; write structured `verification_errors` | DB/API/UI | `POST /admin/applications/{id}/request-reupload`; `documents.verification_errors` | A-27; C-F17; E-F24 | M | Student sees per-doc reason; `verification_errors` populated; no whole-account reset |
| W6-04 | Interview validation + notifications: date/time types, conflict check, notify student | API/TEST | `POST/PATCH /coordinator/interviews`; `interviews`, `notifications` | A-30; E-F15/E-F16 | M | Invalid slot is 422; duplicate slot 409; student gets notification |
| W6-05 | Fee unit + surface consolidation: rupees in payloads, one catalogue, deprecate legacy `/payments` in the client | API/UI/TEST | `GET/POST /payment/*`, `/payments/*`; `fee_payments`, `payments` | A-19/A-20; D-F33–D-F36 | M | No mixed-unit call; UI uses one surface; legacy client namespace removed |
| W6-06 | Move task auto-update off GET into a periodic job; set `OVERDUE`; add read-only mentor task list; preserve title rules | WK/API/TEST | `GET /tasks/my-tasks`, `/mentor/students/{id}/tasks`; `user_tasks` | A-32; D-F3–D-F5 | M | GET is read-only; job completes tasks and marks overdue; mentor can read an assigned student's tasks; tests cover both |
| W6-07 | Batch notification announce fan-out (one bulk insert, chunked emits) | API/WK | `POST /notifications/announce`; `notifications` | D-F26 | M | 1,000 recipients in one bulk insert; no per-row commit |
| W6-08 | RAG relevance floor + no-answer response; mark `/chat/direct` debug-only | API/UI | `POST /chat`; `rag_service`; frontend chat | A-25/A-26; D-F44 | S | Low-score query returns “not found”, not a bad citation; `direct` absent from UI |
| W6-09 | Known OCR defects: LC reason, Aadhaar address, SSC subject header, Tier-0 tables | API/TEST | `extraction_pipeline.py`; Tier 0/1/2 | A-11; C-F24–C-F27 | L | Fixture assertions pass; no tier/engine regression |
| W6-10 | Perceptual duplicate decision: wire `duplicate_detector.py` with a policy or delete it; exact hash stays | API/TEST | `duplicate_detector.py`; `documents.file_hash/perceptual_hash` | A-13; C-F13 | S | No dead module; exact dedup still 409 |

**Wave 6 exit:** department isolation test; approval state machine; no OCR regression; all suites + build. Tag `wave-6-complete`.

---

## Hardening

**Goal:** prove the app is faster **and** still correct; make production config safe.

| ID | Story | Layer | Endpoints / tables | Rules | Size | Done when |
|---|---|---|---|---|---|---|
| H-01 | GitHub Actions: backend lint + 2 pytest suites + import/OpenAPI smoke; frontend lint + build | TEST | `.github/workflows` | A-35; F-F32 | M | CI green on a PR; no deploy step |
| H-02 | Sentry (`SENTRY_DSN`, env-gated) + JSON logs with token/password scrubbing | API | Sentry; logging | A-38; F-F40/F-F41 | M | Sentry off locally; one test event in staging; no secrets in logs |
| H-03 | k6/Locust scenarios for dashboard, lists, upload, chat with p95 thresholds | TEST | `tests/load` | `PERF` P6.3 | M | Script runs; thresholds documented next to targets |
| H-04 | Security pass over changed surfaces: CSRF, rate limits, file auth, socket rooms, payment mode | TEST | security checklist | A-05/A-39; `PERF` P6.4 | M | Checklist signed; no new bypass |
| H-05 | Full regression: all backend suites, `test_agents.py`, `test_pymupdf_capability.py`, real Playwright flows, role matrix | TEST | all suites; Playwright | A-37; `PERF` P6.5 | L | Matrix + reports attached to tracker |
| H-06 | Fresh-clone bootstrap against a clean DB (README steps, Ollama pull, seed, migrations) | DOC/TEST | README; seed; Alembic | `PERF` P6.6 | M | Clean-machine log; no manual undocumented step |
| H-07 | Multi-worker mode: remove/replace process-local state; document single-worker worker constraint | API | `main.py`; Redis; document worker | F-F49; `PERF` P6.1 | M | 2-worker smoke; shared limits; constraint written |
| H-08 | Final report + docs update (`docs/PERF_LOG.md`, tracker, plan deviations) | DOC | `docs/PERF_LOG.md`; `TRACKER.md` | `PERF` P6.7 | S | Before/after table; known issues; next programme |
| H-09 | Admission assistant active-slot filling, extraction/chatbot regex cross-check, session-scoped chat history (added 2026-11-03, after H-08) | API/UI | `admission_assistant_service.py`; `services/extraction/*`; `frontend/lib/session-chat.js` | TRACKER §4/§6 | M | `test_document_regex.py` + `test_admission_assistant_two_tier.py` green; tier order/engine labels/key mapping unchanged |

**Hardening exit:** CI green, staging event captured, load thresholds met, fresh clone works, final report committed. Tag `v1.1-docs-and-hardening`.

---

## Legacy PERF mapping

`plan.md` remains the frozen performance source. This table maps its task IDs to the stories that execute them.

| Legacy | Story | Legacy | Story |
|---|---|---|---|
| P0.1 | P0-01 | P2.6 | W2-06 |
| P0.2 | P0-13 | P2.7 | W2-07 |
| P0.3 | P0-13 | P2.8 | W2-08 |
| P0.4 | P0-14 | P2.9 | W2-09 |
| P0.5 | P0-14 | P2.10 | W2-10 |
| P1.1 | W1-01 | P3.1 | W3-01 |
| P1.2 | W1-02 | P3.2 | W3-02 |
| P1.3 | W1-03 | P3.3 | W3-03 |
| P1.4 | W1-04 | P3.4 | W3-04 |
| P1.5 | W1-05 | P3.5 | W3-05 |
| P1.6 | P0-10/W1-06 | P3.6 | W3-06 |
| P1.7 | P0-10 | P3.7 | W3-07 |
| P1.8 | W1-06 | P3.8 | W3-08 |
| P1.9 | W1-07 | P4.1 | W4-01 |
| P1.10 | W1-08 | P4.2 | W4-02 |
| P2.1 | W2-01 | P4.3 | W4-03 |
| P2.2 | W2-02 | P4.4 | W4-04 |
| P2.3 | W2-03 | P4.5 | W4-05 |
| P2.4 | W2-04 | P4.6 | W4-06 |
| P2.5 | W2-05 | P4.7 | W4-07 |
| P5.1 | W5-01 | P6.1 | H-07 |
| P5.2 | W5-02 | P6.2 | H-02 |
| P5.3 | W5-03 | P6.3 | H-03 |
| P5.4 | W5-04 | P6.4 | H-04 |
| P5.5 | W5-05 | P6.5 | H-05 |
| P5.6 | W5-06 | P6.6 | H-06 |
| P5.7 | W5-07 | P6.7 | H-08 |

**Dropped:** `P1.11` (route/OpenAPI build cache) — revisit only if the baseline shows it matters. `P4.5` (RSC pilot) stays in scope but is measured as an experiment, not a hard requirement; if auth makes it unsafe, record the deviation.
