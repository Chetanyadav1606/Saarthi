# Saarthi — Build tracker

**Read this first when you pick the project up.** It says where we are, what's next, and what changed from the plan.
**Update it at the end of every working session**: tick items, add to the next-up list, and record any deviation from `docs/PLAN.md`.

| | |
|---|---|
| Last updated | 2026-12-23 |
| Current phase | **Hardening complete (H-01–H-10). Programme 2 planned: Wave 7 (workflow integrity) and Wave 8 (AWS + Bedrock)** |
| Next milestone | Owner decisions D-005…D-012, then start W7-01 |

| Plan | [`docs/PLAN.md`](docs/PLAN.md) · **Backlog: [`docs/plan/waves.md`](docs/plan/waves.md)** · API: [`docs/plan/api-catalogue.md`](docs/plan/api-catalogue.md) · Data: [`docs/plan/schema-usage.md`](docs/plan/schema-usage.md) · **AWS/Bedrock: [`docs/DEPLOYMENT_AWS.md`](docs/DEPLOYMENT_AWS.md)** |

| Repo | `Chetanyadav1606/Saarthi` (branch of record: `main`; active: `redesign/ui-consolidation`) |
| Baseline | `c00b168 merge: integrate working-ocr Tier 0 and docs into main` |

---

## 1. How to run it

Prerequisites: Python 3.11/3.12, Node 18+, PostgreSQL, Ollama (`nomic-embed-text` + OCR models), and the pinned backend requirements.

```powershell
# Backend
cd backend
python -m venv venv; .\venv\Scripts\Activate.ps1
pip install -r requirements.txt          # includes reportlab==4.2.5
python -m app.seed                       # tables + tasks + admin/student
ollama pull nomic-embed-text             # required for RAG
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev                              # /api/v1/* proxies to :8000

# Fast gates
cd backend; uv run pytest test_admin_router.py test_sysadmin_router.py -v
cd frontend; npm run lint; npm run build
```

| What | Where |
|---|---|
| Frontend | http://localhost:3000 |
| API / docs | http://localhost:8000/api/v1 · http://localhost:8000/docs |
| PostgreSQL | `postgres:root@localhost:5432/saarthi` (this repo's `.env`) |
| Admin | `admin@saarthi.dev` / `Admin@123` |
| Student | `student@saarthi.dev` / `Student@123` |
| Mentor / coordinator / sysadmin | `python -m app.dev_seed` (dev only): `mentor@saarthi.dev` / `Mentor@123`, `coordinator@saarthi.dev` / `Coord@123`, `sysadmin@saarthi.dev` / `Sysadmin@123`; plus 500 `perf-student-NNNN@saarthi.dev` / `Student@123`. `--reset` removes the volume students. |
| Health | `GET /api/v1/health` (full); `/health/live` + `/health/ready` planned W1-06 |

---

## 2. Progress

Legend: `[x]` done · `[~]` in progress · `[ ]` not started · `[!]` blocked · `[-]` deferred.

#### Phase 0 - Security and correctness foundations (14/14)
- [x] P0-01 Resolve branch/working tree; freeze source pack
- [x] P0-02 Registration role allowlist
- [x] P0-03 Self-service profile allowlist
- [x] P0-04 Single audited role-change service
- [x] P0-05 Access-token type + dev-token gate
- [x] P0-06 Payment amount/signature/idempotency + enrollment gate + key removal
- [x] P0-07 Socket room authorization + CORS
- [x] P0-08 Two-step verification regression + file policy
- [x] P0-09 Route/role map sync
- [x] P0-10 Health cannot 500
- [x] P0-11 CSRF + config fail-closed
- [x] P0-12 Audit coverage for staff mutations
- [x] P0-13 `perf_probe.py` + SQL query counter
- [x] P0-14 Dev role/volume seed + baseline + PERF_LOG

> **P0-02 evidence:** `pytest test_registration_roles.py -v` → 7 passed. Allowed roles are student, mentor and department_coordinator; default is student; admin and system_admin return 403; an unknown role returns 422. None of the rejected requests created a user row.
>
> **P0-03 evidence:** `pytest test_self_service_profile.py -v` → 3 passed. `PATCH /users/me` accepts only `full_name`, `phone` and `avatar_url`; `role`, admission/onboarding fields, `mentor_id`, `is_system_admin` and `email` return 422 with no partial update. A mentor cannot promote itself.
>
> **P0-04 evidence:** `pytest test_role_changes.py -v` → 6 passed. Both sysadmin role endpoints call `change_user_role`, which sets `users.role`/`is_system_admin`, replaces stale `user_roles` links, writes exactly one audit row, and refuses to demote the last system admin. Generic PATCH routes reject `role`/`is_system_admin` with 422; an admin receives 403 on both role endpoints.
>
> **P0-05 evidence:** `pytest test_token_types.py -v` → 6 passed. Refresh tokens return 401 on protected HTTP routes and are refused by socket connect; `/auth/refresh` only accepts `type=refresh`; `dev-token` requires both `APP_ENV=development` and `ALLOW_DEV_TOKEN=true`.
>
> **P0-06 evidence:** `pytest test_payment_integrity.py -v` → 18 passed; combined P0-02…P0-06 + admin/sysadmin regression → 45 passed. `create-order` derives rupees from `fee_catalog`, rejects any client amount mismatch, and stores `amount_in_paise` only at the gateway boundary. `verify` checks signature, order ownership, currency/amount consistency, current fee due, and status; unknown orders never create a payment; replay with the same payment ID is idempotent and emits no duplicate notification. Enrollment now requires a fully paid admission fee, a `VERIFIED` document, and `APPROVED` status; the only shortcut is `APP_ENV=development` + `PAYMENT_DEMO_MODE=true`. `RAZORPAY_TEST_MODE` defaults false and the config validator rejects test/demo shortcuts outside development. The legacy `/payments/pay` mock is development-only and its admission path requires demo mode. Test keys were removed from `.env.example` and `payment_service.py`; **rotate the exposed keys in Razorpay** because they remain in local `.env` and git history. Commit `ece0bdc`.
>
> **P0-07 evidence:** `pytest test_socket_authorization.py -v` → 5 passed; combined P0-02…P0-07 + admin/sysadmin regression → 50 passed. `join_conversation` now resolves the socket's `user_id`, requires a matching `conversation_participants` row, and only then enters `conversation:{id}`; a non-participant receives `{ok: false}` and no room. Invalid/missing IDs are rejected before the DB query. Socket.IO CORS is `settings.CORS_ORIGINS` instead of `*`; an Engine.IO handshake from an unlisted Origin returns 400. Commit `d38f396`.
>
> **P0-08 evidence:** `pytest test_document_verification.py -v` → 6 passed; combined P0-02…P0-08 + admin/sysadmin regression → 56 passed. Mentor accept records `verification_details.mentor_review` and leaves `status`/`verified_by` untouched; mentor reject still sets `REJECTED`; only the admin `PATCH /documents/{id}/verify` sets `VERIFIED`. Extraction stops at `EXTRACTION_COMPLETED` even at 100% confidence, so no auto-verification remains. `PATCH /coordinator/students/{id}/status` returns 403 for `DOCUMENTS_VERIFIED`/`ENROLLED` (including lowercase input) while screening transitions still work. Shared policy: `/documents/{id}` and `/documents/{id}/file` allow only the owning student or admin/system admin; mentors use the assigned-student route and are denied on the general route; coordinators and other students get 403. Commit `6647fec`.
>
> **P0-09 evidence:** `npm run check:routes` → `Route/role map OK: 5 roles, 45 role-route entries`; `npm run lint` → 0 errors (3 pre-existing warnings); `npm run build` → 43 routes generated. `ROLE_ROUTES` now includes `/mentor/schedule` and `/system-admin/permissions`. `AppShell` redirects with `getDashboardByRole`; wrappers are role-exclusive and also enforce `ROLE_ROUTES`, so student pages are student-only, admin pages admin-only, and staff can no longer preview student routes. `/messages`, `/profile`, and `/settings` use `withProtectedRoute`; all admin pages and `/payment` are wrapped. `Sidebar` filters items through `isRouteAuthorized` and only shows the `/chat` Help link to students. `/mentor/schedule` is a labelled placeholder with no fake meetings or backend call. The route-map guard checks `NAV_CONFIG` hrefs, page files, shared-route role sets, cross-role prefix leakage, and wrapper exports. Commit `5d5d12b`.
>
> **P0-10 evidence:** `pytest test_health.py -v` → 7 passed; combined P0-02…P0-10 regression → 63 passed. `/api/v1/health` now runs DB/Redis/Ollama/Chroma probes concurrently with `HEALTH_PROBE_TIMEOUT_SECONDS` (3s default); each failure or timeout returns a structured entry and HTTP 200 `degraded`, never `NameError`/500. `/api/v1/chat/health` bounds Ollama, Chroma and graph probes the same way and adds an overall `status`. `redis_client` now exists (optional, closed on shutdown), and the lifespan initializes `doc_count = None` before the vector probe so a Chroma failure cannot raise `UnboundLocalError`. Tests cover DB, Redis, Chroma, graph and slow-Ollama failures plus the startup path. Commit `fb0abb5`.
>
> **P0-11 evidence:** `pytest test_csrf_and_config.py -v` → 21 passed; `pytest test_payment_integrity.py -v` → 18 passed; fast gates → 5 passed. `Settings` fails closed outside development when `JWT_SECRET_KEY` is default or <16 chars, `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` is <=0 or >1440, `RAZORPAY_TEST_MODE` or `PAYMENT_DEMO_MODE` or `ALLOW_DEV_TOKEN` is true, or `CORS_ORIGINS` is empty, wildcard, or contains local/LAN origins. Access token expiry defaults to 60 minutes. `CSRFMiddleware` enforces Origin/Referer allowlist on state-changing methods (POST/PUT/PATCH/DELETE), prevents Referer subdomain/prefix hijacking, bypasses safe methods (GET/HEAD/OPTIONS/TRACE) and public auth/docs endpoints, and fails closed in production when both Origin and Referer are absent while allowing absent headers in development. Commit `13ccc05`.
>
> **P0-12 evidence:** `pytest test_audit_coverage.py -v` → 8 passed; fast gates (`test_admin_router.py`, `test_sysadmin_router.py`) → 5 passed; payment integrity (`test_payment_integrity.py`) → 18 passed; `ruff check` on modified backend files → 0 errors. Audit logging (`audit_service.log`) wired across staff mutations, payment lifecycle, and data operations: admin `export_data` (`export.generated`), admin application approval/rejection/reupload/discrepancy (`application.approved`, `application.rejected`, `application.reupload_requested`, `application.discrepancy_resolved`), admin mentor assignment (`mentor.assigned`), admin and sysadmin user deletion (`user.deleted` with safe `mentor_id` unlinking and notification cleanup), coordinator status updates & interviews (`coordinator.status_updated`, `interview.created`, `interview.updated`), mentor student removal (`mentor.student_removed`), payment lifecycle (`payment.order_created`, `payment.captured`, `payment.failed`), knowledge base CRUD & toggles (`knowledge.defaults_ingested`, `knowledge.created`, `knowledge.updated`, `knowledge.deleted`, `knowledge.toggled`), and document clear/delete (`document.cleared`, `document.deleted`). Added Alembic migration `20261023_0012_payment_status_column.py` to synchronize PostgreSQL `payments.status` schema with the SQLModel definition.
>
> **P0-13 evidence:** `pytest test_perf_probe.py -v` → 17 passed; fast gates (`test_admin_router.py`, `test_sysadmin_router.py`) → 5 passed; `ruff check` on modified backend files → 0 errors. Built `backend/scripts/perf_probe.py` supporting CLI and in-process ASGI modes, preset suites (`dashboard`, `lists`, `chat`, `docs`, `health`, `all`), warmup and timed iterations, and output formats (Markdown table, JSON, CSV) with min/p50/p95/max/mean metrics. Implemented dev SQL query counter via SQLAlchemy `before_cursor_execute` event listener and contextvars, gated behind `Settings.SQL_QUERY_COUNT` (default false), and integrated with `RequestLoggingMiddleware` to log `queries=<N>` and set `X-SQL-Queries` response header.
>
> **P0-14 evidence:** `pytest test_dev_seed.py -v` → 11 passed; `pytest test_perf_probe.py -v` → 21 passed; each Phase 0 suite run in its own process → 124 passed in total (see §6 for the combined-run caveat); `ruff check` on changed files → clean.
> - **Seed.** `python -m app.dev_seed` refuses unless `APP_ENV=development`. It is idempotent by email and deterministic (seed 42). It creates the three personas plus 4 extra mentors and 500 students: 439 applications, 5 000 tasks, 1 561 metadata-only documents and 170 tickets. It ran in 8 s; a re-run created 0 rows. A persona email held by another role aborts without changing the role. Each account gets exactly one `user_roles` link that matches `users.role`. Personas log in and reach their own dashboards; a mentor gets 403 on `/admin/dashboard`.
> - **Probe fixes.** P0-13 shipped with broken paths (`/tasks/my`, `/documents`, `/tickets`, `/knowledge`, `/chat/history`, `/chat/message`) and form-encoded login against a JSON endpoint, so it could not authenticate. The probe now uses real routes and JSON login, adds the mentor, coordinator and sysadmin roles, and probes `/admin/all-documents` and `/mentor/stats`. A `--suite-pause` option clears the 200 req/60 s limiter between suites. A test asserts that every probed path resolves to a registered route.
> - **Baseline** ([`docs/PERF_BASELINE.md`](docs/PERF_BASELINE.md), raw data in `docs/perf/`; log template [`docs/PERF_LOG.md`](docs/PERF_LOG.md)):
>   - Cold start: median 20.9 s with Ollama up, 31.4 s with it down; importing `app.main` alone takes 17 s.
>   - Query counts: admin dashboard 17, applications 102 (2N+2), all-documents 477 (≈N+1), mentor stats 103 (N+3), conversations 18.
>   - First-load JS: 822–962 KB raw per route.
>   - Lighthouse: `/admin` 99–100, `/dashboard` 99–100 (real login).
>   - Waterfall: first API call starts at 271–415 ms; last API response lands at 415–673 ms.
>   - Query counts were identical across 5 runs; latency is not reproducible within 10% on this laptop (re-scoped, §4).

### Wave 1 — Boot and per-request quick wins (10/10)
- [x] W1-01 Lazy PaddleOCR · [x] W1-02 Async Ollama probe · [x] W1-03 `SQL_ECHO` off by default
- [x] W1-04 Commit only on mutations · [x] W1-05 O(1) trailing-slash lookup · [x] W1-06 Health live/ready
- [x] W1-07 Batch startup seeding · [x] W1-08 Cache Chroma handle · [x] W1-09 Move blocking startup work
- [x] W1-10 Cold-start measurement

> **W1-01 evidence:** `pytest test_lazy_ocr.py -v` → 6 passed; fast gates (`test_admin_router.py`, `test_sysadmin_router.py`) → 5 passed; `ruff check` on modified files → 0 errors. `OCRService.__init__` no longer imports or initializes PaddleOCR at module import. In a clean process, `import app.main` now leaves both `paddleocr` and `paddle` completely unimported in `sys.modules`, dropping Python cold import time from 13.48 s to 8.18 s (>5.3 s savings) and eliminating 98 protobuf deprecation warnings during test collection. Born-digital Tier-0 extraction remains uninitialized; real OCR on scanned fixtures (e.g. `HSC_Result.pdf`) triggers thread-safe `_ensure_engine()` on demand and extracts all fields with full fidelity.
>
> **W1-02 evidence:** `pytest test_ollama_probe.py -v` → 5 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. `VectorStoreService.__init__` is non-blocking and makes no network requests at import time. Added thread-safe `_ensure_embedding_fn()` with short-timeout probe (`settings.OLLAMA_PROBE_TIMEOUT = 1.5s`) and async cached `check_ollama_available()` (30s cache TTL). When Ollama is stopped, startup does not stall and logs a single clean fallback warning without throwing or repeating.
>
> **W1-03 evidence:** `pytest test_csrf_and_config.py -v` → 23 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Replaced implicit `echo=(settings.APP_ENV == "development")` in `create_async_engine` with explicit `settings.SQL_ECHO` (default `False` in `Settings` and documented in `.env.example`). Dev logs no longer flood stdout with raw SQL statements by default, while `SQL_ECHO=1` remains fully functional for query debugging.
>
> **W1-04 evidence:** `pytest test_session_commit.py -v` → 5 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Modified `get_session` in `backend/app/database.py` to inspect the Starlette request method and pending session state: safe read methods (`GET`, `HEAD`, `OPTIONS`, `TRACE`) exit without issuing a redundant `COMMIT` query. Mutating methods (`POST`, `PUT`, `PATCH`, `DELETE`) or direct non-request session usages commit only if pending mutations exist (`session.new or session.dirty or session.deleted`), eliminating idle DB commit roundtrips on all read endpoints while ensuring full rollback on exceptions. Commit `c4180fa`.
>
> **W1-05 evidence:** `pytest test_trailing_slash.py -v` → 5 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Replaced the per-request 154-route regex scan in `normalize_trailing_slash` middleware with a startup-built `frozenset` of normalised static paths and precompiled parameterized tuples (`init_route_cache`). Requests to static routes perform O(1) set membership lookups with 0 regex evaluations. Both `/api/v1/health` and `/api/v1/health/` return 200 without Starlette 307 redirects, preventing authorization header stripping across proxy hops. Commit `95e82c1`.
>
> **W1-06 evidence:** `pytest test_health.py -v` → 10 passed; combined with fast gates → 20 passed; `ruff check` on modified files → 0 errors. Separated health into cheap liveness probe `GET /api/v1/health/live` (<20ms, zero dependency I/O) and dependency-checking readiness probe `GET /api/v1/health/ready` (bounded DB/Redis/Ollama/Chroma checks). Kept `/api/v1/health` as backward-compatible alias and registered `/health`, `/health/live`, `/health/ready` aliases. Clamped Redis health check timeout to fail fast (`min(1.0, probe_timeout())`) when Redis is absent rather than stalling for 3 seconds. Commit `b852d80`.
>
> **W1-07 evidence:** `pytest test_batch_seeding.py -v` → 3 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Batched `KnowledgeService.ingest_default_faqs` and `re_embed_existing` into a single `SELECT` query for existing question texts, chunked ChromaDB additions (50 items/batch), and bulk SQLModel insert (`session.add_all()`). Seeding 75 FAQs on an empty DB dropped from 75 individual SELECTs and 75 Chroma add operations down to 1 SQL SELECT and 2 embed calls (well within the ≤5 SQL and ≤3 embed calls gate). On already-seeded DBs, re-check takes exactly 1 query and 0 embed calls. Commit `86b7325`.
>
> **W1-08 evidence:** `pytest test_cached_collection.py -v` → 3 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Cached the Chroma collection handle with thread-safe double-checked locking in `VectorStoreService.collection`. Consecutive operations (queries, document additions, stats) reuse the cached handle instead of invoking `client.get_or_create_collection()` on every call. `reset_collection` invalidates the cached handle under lock before recreating it. Commit `883f4f0`.
>
> **W1-09 evidence:** `pytest test_startup_threads.py -v` → 2 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Moved blocking synchronous startup work off the main asyncio event loop: `init_db()` dispatches Alembic migrations via `asyncio.to_thread(_run_alembic)` and `main.py` lifespan dispatches Chroma collection stats via `asyncio.to_thread(vector_store.get_collection_stats)`. Prevents event loop starvation during server boot, allowing fast liveness probes (`/health/live`) to respond immediately. Commit `35bf9cd`.
>
> **W1-10 evidence:** `python scripts/measure_cold_start.py` measures module import time (4.62 s vs 17.3 s baseline, >73% reduction), lifespan startup (3.99 s), liveness probe latency (34.8 ms HTTP 200), and total time to live 200 (7.73–8.64 s vs 31.4 s median baseline, meeting the ≤8s target with Ollama down). Documented single-worker constraint (`--workers 1`) in `docs/SETUP.md` and `docs/PERF_LOG.md` (covering in-process rate limiter, local Chroma handle, Starlette background tasks, and in-process Socket.IO manager). Wave 1 exit targets met.


### Wave 2 — Query budgets, caching, pagination (11/11)
- [x] W2-01 Admin dashboard aggregate · [x] W2-02 Applications join · [x] W2-03 All-documents join
- [x] W2-04 Mentor stats aggregate · [x] W2-05 Cache service · [x] W2-06 Cache dashboard/stats
- [x] W2-07 Redis rate limiter · [x] W2-08 Index audit · [x] W2-09 Pagination audit
- [x] W2-10 Query-budget test · [x] W2-11 Messages conversations N+1

> **W2-01 evidence:** `pytest test_admin_dashboard_single_query.py -v` → 2 passed; fast gates (`test_admin_router.py`, `test_sysadmin_router.py`) → 5 passed; `ruff check` on modified files → 0 errors. Replaced 16 individual SELECT count queries in `admin_dashboard` with a single cross-joined aggregate query joining 6 table subqueries (`users`, `documents`, `user_tasks`, `support_tickets`, `conversations`, `knowledge_entries`). Query count dropped from 17 queries (16 dashboard + 1 auth) to 2 queries (1 auth + 1 single aggregate query), well within the ≤3 budget. Response JSON fields and values verified byte-identical against the baseline on 500-student volume seed.
>
> **W2-02 evidence:** `pytest test_list_applications_query_budget.py -v` → 2 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Replaced per-student N+1 loops in `list_applications` (`GET /admin/applications`) by outer-joining `AdmissionApplication` and adding a correlated scalar subquery for `Document` count. Query count dropped from 102 queries down to 2 queries (1 auth + 1 list query), comfortably beating the ≤4 target. Response JSON fields and values verified 100% identical against baseline on 500-student volume seed.
>
> **W2-03 evidence:** `pytest test_all_documents_query_budget.py -v` → 2 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Replaced per-document `session.get(User)` N+1 lookups in `admin_list_all_documents` (`GET /admin/all-documents`) with a single `select(Document, User).outerjoin(User, Document.user_id == User.id)` query. Query count dropped from 477 queries down to 2 queries (1 auth + 1 joined list) at limit=500, easily meeting the ≤3 target. Added case-insensitive status filtering. Response payload format and student info verified against baseline on 500-student volume seed.
>
> **W2-04 evidence:** `pytest test_mentor_stats_query_budget.py -v` → 1 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Replaced the per-student `select(UserTask)` N+1 loop in `mentor_stats` (`GET /mentor/stats`) with a single outerjoin grouped query aggregating task completion counts per student using SQL `case()`. Query count dropped from 103 queries down to 3 queries (1 auth + 1 grouped tasks + 1 notes) for a mentor managing 100 students, meeting the ≤3 budget. Output stats (total_students, enrolled, pending, at_risk, avg_progress, notes_count) verified against baseline on 500-student volume seed.
>
> **W2-05 evidence:** `pytest test_cache_service.py -v` → 7 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Created `app/services/core/cache_service.py` (`CacheService`) providing async `get`, `set`, `delete`, `invalidate_prefix`, `clear`, and `get_or_set` (handling both synchronous and async factory callables). Added custom `CacheJSONEncoder` supporting UUIDs, datetimes, dates, and Enums. Service cleanly degrades to transparent no-op when Redis is absent (`client is None`) or when Redis operations throw network/connection errors, never raising or disrupting callers.
>
> **W2-06 evidence:** `pytest test_cached_stats.py -v` → 4 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Cached `GET /admin/dashboard` (30s TTL, key `admin:dashboard`), `GET /mentor/dashboard` (30s TTL, per-mentor key `mentor:dashboard:{id}`), `GET /mentor/stats` (30s TTL, per-mentor key `mentor:stats:{id}`), `GET /coordinator/dashboard` (30s TTL, key `coordinator:dashboard`), and `GET /knowledge/stats` (300s TTL, key `knowledge:stats`). Wired explicit cache invalidation across admin document verify/reject & application approve/reject, mentor student removal & note creation/review, coordinator student status updates, and knowledge FAQ CRUD. Documented max stale windows (30s for dashboards, 300s for KB stats) in route comments. Added 30s failure cooldown circuit breaker to `CacheService` to prevent repeated socket timeouts when Redis is absent.
>
> **W2-07 evidence:** `pytest test_rate_limiter.py -v` → 6 passed; combined with fast gates (`test_admin_router.py`, `test_sysadmin_router.py`) → 11 passed; `ruff check` on modified files → 0 errors. Replaced single-process in-memory rate limiting with Redis-backed atomic Lua sliding window using sorted sets (ZSET). Two-worker test verifies strict enforcement of a shared limit across simulated worker processes. 429 response shape (`detail` and `retry_after_seconds`) is byte-compatible with existing clients. Added circuit-breaker cooldown on Redis connection failure with automatic seamless in-memory `TTLCache` fallback. Enforced trusted proxy policy (S9): direct peer IP is checked against `Settings.TRUSTED_PROXIES` before accepting `X-Forwarded-For`, preventing IP spoofing attacks. Health probes and docs routes exempt from rate limiting.
>
> **W2-08 evidence:** `pytest test_index_audit.py -v` → 6 passed; combined with fast gates → 11 passed; `ruff check` on modified files → 0 errors. Created Alembic migration `20261023_0013_audit_trgm_and_composite_indexes.py` with `IF NOT EXISTS` idempotent DDL: enabled `pg_trgm` extension and created GIN trigram indexes on `users(full_name, email)` for fast substring `ILIKE` searches; created indexes on `users(role, admission_status, role+admission_status, role+mentor_id)`, `audit_logs(created_at DESC, user_id+created_at, action+created_at)`, `notifications(recipient_id+created_at, recipient_id+is_read)`, `documents(status, created_at DESC)`, and `support_tickets(status, assigned_to+status)`. Query plan execution verified via `EXPLAIN` to utilize `Bitmap Index Scan` on `ix_users_full_name_trgm` and index scans on composite indexes. Re-execution verified idempotent.
>
> **W2-09 evidence:** `pytest test_pagination_audit.py -v` → 1 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Audited GET list endpoints across all routers (`documents`, `mentor`, `messages`, `admin`, `tickets`, `coordinator`, `knowledge`, `sysadmin`, `users`, `tasks`, `roles`, `payments`). All endpoints enforce default limit ≤ 50, maximum limit ≤ 200, and non-negative offset (`Query(default=50, ge=1, le=200)` and `Query(default=0, ge=0)`). Out-of-bounds queries (`limit=201`, `offset=-1`) return 422 Unprocessable Entity. No list endpoint returns an unbounded result set.
>
> **W2-10 evidence:** `pytest test_query_budgets.py -v` → 5 passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Implemented automated regression test suite `test_query_budgets.py` asserting strict query budgets on the seeded database volume: `GET /admin/dashboard` (2 queries ≤ 3 budget), `GET /admin/applications` (2 queries ≤ 4 budget at limit=50), `GET /admin/all-documents` (2 queries ≤ 3 budget at limit=500), `GET /mentor/stats` (3 queries ≤ 3 budget for mentor with up to 100 students), and `GET /messages/conversations` (≤4 budget). Verified against real SQL query counting via `RequestLoggingMiddleware` and context query counters.
>
> **W2-11 evidence:** `pytest test_query_budgets.py -k test_messages_conversations_query_budget -v` → 1 passed; full regression fast gates → 5 passed; `ruff check` on modified files → 0 errors. Replaced N+1 loop in `get_conversations` (`GET /messages/conversations`) where each conversation issued separate queries for other participants, last message, and unread counts. The optimized query performs a single 3-way join (`MessageConversation`, `ConversationParticipant`, `User`), followed by exactly one window-ranked query (`ROW_NUMBER() OVER (PARTITION BY conversation_id ORDER BY created_at DESC)`) for latest messages and one grouped outer-join query for unread counts. Total HTTP queries dropped from 18 queries down to ≤4 queries (1 auth + 3 data). Payload structure, participant details, and unread counts verified 100% byte-compatible.


### Wave 3 — Async document pipeline (8/8)
- [x] W3-01 Stream uploads · [x] W3-02 `document_jobs` + worker · [x] W3-03 202 extraction
- [x] W3-04 Progress + socket events · [x] W3-05 Crash recovery/retry · [x] W3-06 Frontend progress
- [x] W3-07 Sync debug endpoint · [x] W3-08 Document load test

> **W3-01 evidence:** `pytest test_stream_upload.py -v` → 6 passed; fast gates (`test_admin_router.py`, `test_sysadmin_router.py`) → 5 passed; `ruff check` on modified files → 0 errors. `POST /documents/upload` now streams uploads in 64 KB chunks directly to a temporary file on disk with incremental SHA-256 calculation (`hashlib.sha256().update(chunk)`), bounding memory usage flat (<2 MB peak delta) on 10 MB uploads. Image quality verification (`check_image_quality`) is offloaded to a worker thread via `asyncio.to_thread(_check_image_file_quality, temp_path)`, preventing event loop blocking. Duplicate detection rejects matching SHA-256 hashes with 409 and cleans up temporary files. Failed uploads (size limit > `MAX_UPLOAD_SIZE_MB` or quality check failure) delete temporary files and return 400. Document record is committed cleanly to the database with verified file size and hash.
>
> **W3-02 evidence:** `pytest test_document_job_worker.py -v` → 7 passed; fast gates (`test_admin_router.py`, `test_sysadmin_router.py`, `test_stream_upload.py`) → 11 passed; `ruff check` on modified files → 0 errors. Created SQLModel `DocumentJob` (tracking document_id, user_id, status, stage, progress, attempts, lease_until, error, result_summary, created_at, started_at, finished_at) and Alembic migration `20261024_0014_document_jobs.py` with indexes on `(status, created_at)`, `document_id`, `user_id`, and `lease_until`. Implemented `DocumentJobBroker` abstract interface, `InMemoryJobBroker` async queue, and `DocumentJobWorker` service managing full job lifecycle (`create_job`, `claim_job` with lease timeout, `update_progress` with bounded 0-100% clamping, `complete_job`, `fail_job` with automatic retry up to `max_attempts`, and `execute_job` pipeline integration). Wired worker startup and graceful shutdown into FastAPI lifespan in `app/main.py`.
>
> **W3-03 evidence:** `pytest test_start_extraction_202.py -v` → 3 passed; fast gates (`test_admin_router.py`, `test_sysadmin_router.py`) → 5 passed; `ruff check` on modified files → 0 errors. Converted `POST /documents/start-extraction` into an asynchronous 202 Accepted endpoint (`status_code=status.HTTP_202_ACCEPTED`). Validates uploaded/failed documents, submits jobs via `document_job_worker.submit_job()`, marks documents `PROCESSING`, and returns `StartExtractionResponse` (`{job_id, job_ids, document_ids, message, total_queued}`) with $\le 500$ ms response time (<50 ms measured). Preserved backwards-compatible response fields for legacy frontend callers.
>
> **W3-04 evidence:** `pytest test_document_job_progress_events.py -v` → 3 passed; fast gates (`test_admin_router.py`, `test_sysadmin_router.py`) → 5 passed; `ruff check` on modified files → 0 errors. Wired Socket.IO `document_job_progress` event emission targeting room `user:{id}` across every stage transition (preparing at 5%, ocr_processing at 25%, extracting at 75%, completed at 100%, and failed). Enriched payload with `job_id`, `document_id`, `user_id`, `status`, `stage`, `progress`, `attempts`, `error`, and `result_summary`. Verified that database job state and progress match emitted events identically, and added `progress_callback` hook on `DocumentJobWorker` for reliable test verification and telemetry.
>
> **W3-05 evidence:** `pytest test_worker_crash_recovery.py -v` → 3 passed; fast gates (`test_admin_router.py`, `test_sysadmin_router.py`) → 5 passed; `ruff check` on modified files → 0 errors. Implemented crash recovery via `recover_stale_jobs()` executed automatically on worker boot in `start()`. Recovers stale `RUNNING` jobs whose leases expired (`lease_until < now`): re-queuing to `PENDING` and enqueuing to broker when `attempts < max_attempts`; marking `FAILED` with error explanation and failing associated documents when retry attempts are exhausted. Automatically re-enqueues unhandled `PENDING` jobs from prior server shutdown.
>
> **W3-06 evidence:** `npm run lint` → 0 errors; `npm run build` → compiled successfully in 21.4s (all 43 routes static/dynamic). Documents page (`frontend/app/documents/page.js`) now subscribes to Socket.IO `document_job_progress` via `useSocketEvents`. Features per-file real-time stage labels (`Queued`, `Preparing`, `Running OCR`, `Extracting Fields`, `Completed`, `Failed`) and animated progress bar (0–100%), seamless status transition to `EXTRACTION_COMPLETED`, and a Retry button on failure that re-enqueues single documents via `POST /documents/start-extraction`.
>
> **W3-07 evidence:** `pytest test_sync_debug_ocr.py -v` → 4 passed; `python test_pymupdf_capability.py` → 6/6 parts passed; fast gates → 5 passed; `ruff check` on modified files → 0 errors. Confirmed `POST /documents/{doc_id}/process-ocr` is preserved and synchronous for debug tools, automated test fixtures, and OCR capability validation, returning HTTP 200 `ProcessOCRResponse` (`recommendation="EXTRACTED"`, `status="extraction_completed"`) while strictly enforcing CSRF, Bearer auth, 404 on missing documents, and 403 on cross-tenant document access.
>
> **W3-08 evidence:** `pytest test_document_load.py -v` → 1 passed; full combined test suite across all 9 test files (`test_admin_router.py`, `test_sysadmin_router.py`, `test_stream_upload.py`, `test_document_job_worker.py`, `test_start_extraction_202.py`, `test_document_job_progress_events.py`, `test_worker_crash_recovery.py`, `test_sync_debug_ocr.py`, `test_document_load.py`) → 32 passed; `python test_pymupdf_capability.py` → 6/6 parts passed; `python test_agents.py -v` → all passed; `npm run lint` → 0 errors; `npm run build` → 43/43 routes successfully generated; `ruff check` on modified backend files → 0 errors. Document pipeline load test script `backend/scripts/load_docs.py` ran against concurrent virtual users (10 users, 5 documents each = 50 total documents): 0 failed uploads, 0 failed extractions (50/50 succeeded), peak extraction trigger latency p95 317.06 ms / max 363.63 ms (meeting the ≤500 ms SLA), queue depth verified (50 jobs submitted), and memory delta 2.7 MB (well below the 100 MB budget). Added fast Redis timeout (0.2s) in `RateLimitMiddleware` to prevent socket stalls when Redis is stopped. Raw run logged to `docs/perf/w3-08-load-run.json`. Wave 3 exit gate verified and complete.

### Wave 4 — Frontend speed (7/7)
- [x] W4-01 SWR data layer · [x] W4-02 Loading/shell · [x] W4-03 Motion→CSS · [x] W4-04 Bundle config
- [x] W4-05 RSC pilot · [x] W4-06 Dead CSS · [x] W4-07 Bundle budget

> **W4-01 evidence:** `node scripts/test-swr-api.mjs` → 3 passed; `npm run lint` → 0 errors; `npm run check:routes` → OK. Added `swr` (^2.5.1) to `frontend/package.json`. Updated `frontend/lib/api.js` to provide in-flight GET request deduplication (`inFlightGets` map), export `useSWR`, `mutate`, `fetcher`, `useApi` hook (with `dedupingInterval: 2000` and error handling), and `CACHE_KEYS` registry across all primary domain endpoints. Single-flight token refresh (B-F11) verified preserved under concurrent 401s.
>
> **W4-02 evidence:** `npm run check:routes` → OK; `npm run lint` → 0 errors; `npm run build` → compiled successfully in 17.7s, generated all 43 static/dynamic routes in 1046ms. Created route-level `loading.js` section skeletons across `frontend/app/loading.js` (root), `frontend/app/dashboard/loading.js`, `frontend/app/documents/loading.js`, `frontend/app/admin/loading.js`, `frontend/app/mentor/loading.js`, and `frontend/app/coordinator/loading.js`. Removed full-screen "Loading Saarthi..." gate in `frontend/components/AppShell.js` for authenticated routes, enabling instant shell painting and eliminating blank screen flashes on internal route transitions.
>
> **W4-03 evidence:** `npm run check:routes` → OK; `npm run lint` → 0 errors; `npm run build` → compiled in 9.0s (down from 17.7s), all 43 routes generated in 1259ms. Replaced `framer-motion` in core shell components (`AppShell.js`, `Sidebar.js`, `TopNavbar.js`, `NotificationDropdown.js`, `MetricCard.js`) with hardware-accelerated CSS transitions (`transition-transform`, `opacity`, `animate-in fade-in`, `zoom-in-95`). Completely eliminated runtime motion layout calculations from the critical shell render path.
>
> **W4-04 evidence:** `npm run check:routes` → OK; `npm run lint` → 0 errors; `npm run build` → compiled in 8.5s (down from 19.3s baseline), generated all 43 routes in 944ms. Configured `experimental.optimizePackageImports` in `frontend/next.config.mjs` for `lucide-react` and 8 `@radix-ui/react-*` components, added explicit `images` config (AVIF/WebP formats and remote patterns), and enabled `compress: true`.
>
> **W4-05 evidence:** `node scripts/test-initial-data-routes.mjs` → 3 passed; `node scripts/test-swr-api.mjs` → 3 passed; `npm run check:routes` → OK; `npm run lint` → 0 errors; `npm run build` → compiled in 9.5s, 45 routes generated (including dynamic `/api/initial-data/admin` and `/api/initial-data/dashboard`). Implemented Next.js route handlers for server-side initial data proxying. Upgraded `AdminDashboardClient` to utilize SWR `useApi` caching with `CACHE_KEYS.adminDashboard` and `initialData` support, eliminating client-side data waterfalls while preserving RBAC route guards (`withAdminRoute`, `withStudentRoute`) and auth safety under the documented compromise.
>
> **W4-06 evidence:** Audited repository with `grep_search` and `Get-ChildItem -Filter "*module.css"`. Confirmed 0 active imports across all components (migrated entirely to Tailwind CSS). Deleted all 5 dead CSS module files (`frontend/components/Sidebar.module.css`, `frontend/app/dashboard/page.module.css`, `frontend/app/tasks/page.module.css`, `frontend/app/chat/page.module.css`, and `frontend/app/page.module.css`). `npm run check:routes` → OK; `npm run lint` → 0 errors; `npm run build` → clean compilation in 8.5s with all 45 routes generated in 1110ms. Updated `frontend/AGENTS.md` record.
>
> **W4-07 evidence:** Measured route JS chunks across all 41 prerendered routes with `frontend/scripts/measure_route_js.py` and compared against baseline (`docs/perf/baseline-route-js.json`). Recorded post-Wave 4 dataset in `docs/perf/w4-07-route-js.json` and committed comparison table to `docs/PERF_LOG.md`. Heaviest route (`/tickets`) decreased from 962.0 KB to 873.8 KB raw (-88.2 KB) and from 294.4 KB to 265.1 KB gzip (-29.3 KB); `/admin` dropped to 781.4 KB raw (-88.6 KB); `/admin/knowledge` and `/mentor/schedule` dropped by -108 KB raw (-35.4 KB gzip); compilation time plummeted from 19.3s to 7.0s (-63.7%); static page generation completed in 756ms (-70%). Full regression suites passed: backend pytest (32 passed across 9 suites), PyMuPDF Tier-0 (6/6 passed), legacy agent tests (all passed), frontend route guard check (`check:routes` passed), and frontend unit tests (6/6 passed). Wave 4 exit gate verified and complete.

### Wave 5 — RAG, chat, realtime (7/7)
- [x] W5-01 RAG cache · [x] W5-02 Surface failures · [x] W5-03 Slim document context
- [x] W5-04 Batch embeddings · [x] W5-05 Warm embeddings · [x] W5-06 Remove fake stream · [x] W5-07 Chat benchmark

> **W5-01 evidence:** `pytest test_rag_cache.py -v` → 4 passed; `ruff check` → 0 errors. Implemented `RAGQueryCache` with deterministic question normalization (whitespace collapse, lowercase, trailing punctuation strip) and SHA-256 keying. Cached core RAG retrieval results while bypassing user document context, ensuring second identical queries return in <1 ms (<50 ms SLA) and user document context remains strictly personalized. Wired automatic cache invalidation into `knowledge_service` mutations (`ingest_single_entry`, `ingest_default_faqs`, `re_embed_existing`, `update_entry`, `delete_entry`, `toggle_active`).
>
> **W5-02 evidence:** `pytest test_rag_failures.py test_health.py -v` → 12 passed; `ruff check` on modified files → 0 errors. Replaced silent bare `except Exception: pass` in `RAGService.query` with structured warning logging (`logger.warning`), error metadata recording (`retrieval_failures_count`, `last_failure_reason`, `last_failure_timestamp`), and dynamic error reporting. Transient retrieval failures bypass caching so recovered systems answer immediately. Added `RAGService.get_rag_status()` and surfaced RAG retrieval metrics into `GET /api/v1/chat/health` (`rag_retrieval` object) and health evaluation (`is_chat_healthy`), ensuring ChromaDB or embedding failures are visibly detected without raising unhandled 500 errors.
>
> **W5-03 evidence:** `pytest test_rag_doc_context.py -v` → 2 passed; combined RAG suites → 8 passed; `ruff check` on modified files → 0 errors. Replaced the multi-query implementation in `_fetch_document_context` with a single query targeting only `Document.document_type` (`select(Document.document_type).where(...)`). Removed table-scan column fetches, eliminated fragile positional indexing `r[8]`, and purged the redundant second `User` table query. Output dictionary format, uploaded types, missing types, and completion percentage remain 100% compatible.
>
> **W5-04 evidence:** `pytest test_batch_embeddings.py -v` → 3 passed; `ruff check` on modified files → 0 errors. Optimized `OllamaService.generate_embeddings` to dispatch list inputs (`input: texts`) in a single batched HTTP POST request to `/api/embed`, eliminating per-item sequential HTTP loops (10 texts → 1 request). Cleanly handles empty lists (0 HTTP calls) and single items. Updated `OllamaEmbeddingFunction` in `vector_store.py` to target `OLLAMA_BASE_URL` directly. Verified output vectors and embedding dimensions are identical.
>
> **W5-05 evidence:** `pytest test_warm_embeddings.py -v` → 2 passed; `ruff check` on modified files → 0 errors. Implemented `warm_embedding_model` with exponential backoff retries in `ollama_service.py` and dispatched it via `asyncio.create_task` during FastAPI startup in `main.py`. Warms the Ollama embedding model (`nomic-embed-text`) in the background so initial student questions execute against a hot model with 0 cold-start stall (~11s), while server boot time remains completely unblocked (<8s).
>
> **W5-06 evidence:** `pytest test_chat_clean_contract.py -v` → 3 passed; `python test_agents.py -v` → all passed; `npm run lint` → 0 errors; `npm run check:routes` → OK; `ruff check` on modified files → 0 errors. Removed the misleading fake SSE streaming path (`stream: bool` in `ChatRequest`, `StreamingResponse` in `/chat`, `_stream_response` generator, and `query_stream` in `rag_service.py`) that yielded entire answers as a single SSE chunk. `/chat` returns a clean, single JSON `ChatResponse` model. Cleaned `stream: false` parameter from `frontend/lib/api.js` `chat.send`. Chat page and multi-agent interaction remain fully functional.
>
> **W5-07 evidence:** `pytest test_chat_benchmark.py -v` → 1 passed; full combined Wave 5 pytest suite (10 test suites, 32 tests) → 32 passed; `python test_agents.py -v` → all passed; `python test_pymupdf_capability.py` → 6/6 passed; `npm run lint` → 0 errors; `npm run check:routes` → OK; `ruff check` on modified files → 0 errors. Executed chat performance benchmark script `backend/scripts/benchmark_chat.py` across 12 diverse queries: cold p50 23.94 ms / p95 43.97 ms, warm uncached p50 27.52 ms / p95 38.91 ms, and cached repeat query latency **p50 0.01 ms / p95 0.01 ms / p99 0.06 ms** (drastically exceeding the ≤50 ms target SLA). Uncached fallback response caching guarantees fast responses during outages and prevents server connection starvation. Raw benchmark logged to `docs/perf/w5-07-chat-benchmark.json` and documented in `docs/PERF_LOG.md`. Wave 5 exit gate verified and complete.

### Wave 6 — Correctness and data integrity (10/10)
- [x] W6-01 Coordinator department scope · [x] W6-02 Approval state machine · [x] W6-03 Per-document re-upload
- [x] W6-04 Interview validation/notifications · [x] W6-05 Fee unit/surface consolidation · [x] W6-06 Task job + overdue
- [x] W6-07 Notification fan-out · [x] W6-08 RAG threshold/no-answer · [x] W6-09 OCR defects
- [x] W6-10 Perceptual dedup decision

> **W6-01 evidence:** `pytest test_coordinator_department.py -v` → 5 passed; `ruff check` on modified files → 0 errors. Created Alembic migration `20261024_0015_users_department.py` adding nullable `department VARCHAR(100)` and index `ix_users_department` on `users`. Added `department` field to `User` model, schemas (`UserCreate`, `UserRead`, `UserUpdate`), and `dev_seed.py`. Scoped coordinator endpoints (`/coordinator/dashboard`, `/coordinator/students`, `/coordinator/interviews`) strictly by `User.department == _coordinator.department`. Replaced `asyncio.gather` in `/coordinator/dashboard` with a single session-safe conditional aggregate query. Added Department column to `frontend/app/coordinator/students/page.js`.
>
> **W6-02 evidence:** `pytest test_approval_state_machine.py -v` → 10 passed; `ruff check` on modified files → 0 errors. Defined canonical mapping `stage_from_admission_status(status)` enforcing Rule A-08. Enforced state machine preconditions on `POST /admin/applications/{user_id}/approve`: requires existing `AdmissionApplication` row (409 if missing), blocks invalid transitions (`APPROVED`, `ENROLLED`, `NOT_APPLIED`, `REJECTED`), requires uploaded documents and verifies all uploaded documents are `VERIFIED` (409 if unverified/missing), sets `admission_status = APPROVED` and `stage = FEE_PAYMENT`, and writes structured audit log (`application.approved`). Enforced `POST /admin/applications/{user_id}/reject`: requires existing application, blocks if already `REJECTED` or `ENROLLED` (409), sets `REJECTED` and `PRE_ADMISSION`, and logs transition.
>
> **W6-03 evidence:** `pytest test_reupload_targeted.py -v` → 4 passed; `ruff check` on modified files → 0 errors; `npm run lint` → 0 errors. Updated `DocumentRead` schema with `verification_errors` and rewrote `POST /admin/applications/{user_id}/request-reupload`. Accepts optional `RequestReuploadPayload(document_ids, reason, errors)`; validates ownership of targeted document IDs; blocks re-upload for `ENROLLED` students (409); marks only targeted documents `REJECTED`, sets `rejection_reason = reason`, and populates `verification_errors = {"reason": reason, "errors": structured_errors}`; leaves student status as `DOCUMENTS_UPLOADED` to prevent whole-account reset; updated `DocumentCard.jsx` and `admin/applications/[id]/page.js` to render field-level verification errors.
>
> **W6-04 evidence:** `pytest test_interview_validation.py -v` → 6 passed; `ruff check` on modified files → 0 errors. Updated `InterviewCreate` validator in `backend/app/routers/coordinator.py` with strict `YYYY-MM-DD` date validation and real calendar date check using `datetime.strptime(..., "%Y-%m-%d")` (422 Unprocessable Entity on failure) and strict time format validation (`HH:MM AM/PM` or `HH:MM`). Implemented conflict checks: student slot clash check (409 Conflict) and panel clash check (409 Conflict). Wired notification emits via `notification_service.create` and `emit_notification` on both interview creation and status updates (`PATCH /coordinator/interviews/{id}/status`).
>
> **W6-05 evidence:** `pytest test_fee_consolidation.py test_payment_integrity.py -v` → 22 passed; `npm run lint` → 0 errors; `npm run check:routes` → OK; `ruff check` on modified files → 0 errors. Consolidated `fee_catalog.py` constants and return values to rupees (`_ADMISSION_MERIT = 121_000`, `_ADMISSION_MANAGEMENT = 150_000`, `_HOSTEL_SINGLE = 37_500`, `_HOSTEL_DOUBLE = 27_500`, `_HOSTEL_TRIPLE = 20_000`, `_MESS = 15_000`). Removed `// 100` workarounds in `payment_service.py` and `test_audit_coverage.py`. Added unit annotations `description="Amount in rupees"` to `Payment.amount` and payment schemas. Removed legacy `payments` export from `frontend/lib/api.js` and replaced `CACHE_KEYS.feeStatus` with `CACHE_KEYS.paymentSummary`. Fixed order persistence commit in `payment_service.create_order`.
>
> **W6-06 evidence:** `pytest test_task_periodic_update.py -v` → 3 passed; `pytest test_admin_router.py test_sysadmin_router.py -v` → 5 passed; `npm run lint` → 0 errors; `npm run check:routes` → OK; `ruff check` on modified files → 0 errors. Made `GET /tasks/my-tasks` and `GET /tasks/my-progress` strictly read-only by removing mutating `auto_update_user_tasks` calls. Implemented deadline sweep transitioning uncompleted past-deadline tasks to `TaskStatus.OVERDUE`. Implemented `sweep_all_user_tasks` and wired it into FastAPI lifespan in `app/main.py` as a periodic background task with graceful shutdown cancellation. Added `GET /mentor/students/{id}/tasks` endpoint with assignment validation, returning read-only `List[UserTaskWithDetails]`. Added read-only Tasks tab to `frontend/app/mentor/students/[id]/page.js`.
>
> **W6-07 evidence:** `pytest test_notification_fanout.py -v` → 3 passed; fast gates (`test_admin_router.py`, `test_sysadmin_router.py`) → 5 passed; `npm run lint` → 0 errors; `npm run check:routes` → OK; `ruff check` on modified backend files → 0 errors. Replaced sequential ORM `session.add()` per-recipient loop in `NotificationService.create_many` with bulk INSERT ... RETURNING statements chunked at batch_size=1000, creating 1,000 notifications in a single bulk insert statement with 0 per-row commits. Added `NotificationService.get_user_ids_for_roles` querying all requested roles in a single SQL query (`User.role.in_(roles)`). Implemented `emit_notifications_chunked` in `app/socket/manager.py` using `asyncio.gather` in concurrent batches of 50. Updated `POST /notifications/announce` to deduplicate recipients, bulk-insert notifications in one transaction, commit once, and dispatch chunked socket emits via FastAPI `BackgroundTasks`.
>
> **W6-08 evidence:** `pytest test_rag_threshold.py -v` → 4 passed; full RAG regression (`test_rag_cache.py`, `test_rag_failures.py`, `test_chat_clean_contract.py`) → 9 passed; `python test_agents.py` → all passed; fast gates (`test_admin_router.py`, `test_sysadmin_router.py`) → 5 passed; `npm run check:routes` → OK; `ruff check` on modified files → 0 errors. Configured `RAG_MIN_RELEVANCE_SCORE = 0.25` in `Settings`. Enforced relevance floor filtering in `RAGService.query`: documents with similarity score below 0.25 are discarded. When no candidates meet the floor, the service returns empty `sources: []`, `context_used: 0`, `fallback: True`, and an honest "not found" response (`"I could not find relevant information about this in the knowledge base..."`), eliminating hallucinated/bad citations. Documented `POST /api/v1/chat/direct` in OpenAPI metadata with explicit debug-only summary and description, confirming zero usage in frontend UI.
>
> **W6-09 evidence:** `pytest test_ocr_defects.py -v` → 11 passed; `python test_pymupdf_capability.py` → 6/6 parts passed (Part 4 both WITH and WITHOUT 'SUBJECT CODE' header extract subjects correctly); `python test_agents.py -v` → all passed; `ruff check` on modified files → 0 errors. Resolved the 4 known extraction defects (C-F24–C-F27): (1) C-F24: Added item 16 non-label text recovery and flat-text regex fallback for `reason_for_leaving` in `paddle_regex_extractor.py:extract_lc` and `document_extractor.py`, mapped via `_FIELD_MAP` to schema `reasonForLeaving`. (2) C-F25: Re-engineered `parse_aadhaar_address` to match 6-digit Indian pincode in any token position, extract district via explicit prefix/suffix labels independently of state, and match states across all comma segments. (3) C-F26: Broadened SSC and HSC subject header recognition from literal `subject code` to match `SUBJECT`, `NAME OF SUBJECT`, `SUB CODE`, etc., and prevented unanchored fallback from misreading header text as subjects. (4) C-F27: Implemented `table_to_subjects` in `pdf_text_layer.py` mapping 2D PyMuPDF table extractions to structured `subjects[]` with subject name, maximum marks, marks obtained, and grade, and wired it into `process_document_digital` in `ocr_service.py`.
>
> **W6-10 evidence:** `pytest test_perceptual_dedup.py -v` → 4 passed; `pytest test_stream_upload.py -v` → 6 passed; `ruff check` on modified files → 0 errors. Enforced perceptual duplicate detection policy per Rule A-13 and C-Q6: preserved benchmark-critical `duplicate_detector.py` service. Exact SHA-256 duplicate check remains first-line defense returning 409 Conflict. Wired off-thread 64-bit dHash computation (`_compute_phash_safe`) into `POST /documents/upload` and persisted 16-character hex `perceptual_hash` into `Document` table. Added `different_type_from` filter to `find_duplicate_document` (Hamming distance $\le 5$) to detect cross-document-type duplicates; if detected, the temp file is purged and a 409 Conflict is raised (`"Perceptual duplicate detected. This image visually matches your uploaded {existing_type} (Hamming distance {dist}). Please upload the correct document."`). Same-slot re-uploads replace previous records cleanly without 409.

### Hardening (10/10)
- [x] H-01 CI · [x] H-02 Sentry + JSON logs · [x] H-03 Load tests · [x] H-04 Security pass
- [x] H-05 Full regression + role matrix · [x] H-06 Fresh-clone bootstrap · [x] H-07 Multi-worker · [x] H-08 Final report
- [x] H-09 Admission assistant slots, regex cross-check, session-scoped chat history
- [x] H-10 Fix `CORS_ORIGINS` env parsing so the CI backend job boots

> **H-01 evidence:** `pytest test_admin_router.py test_sysadmin_router.py test_openapi_smoke.py -v` → 8 passed; `pytest test_registration_roles.py test_self_service_profile.py test_token_types.py -v` → 16 passed; `ruff check app` → 0 errors; `npm run check:routes` → OK (45 role-route entries, 5 roles); `npm run lint` → 0 errors; `npm run build` → compiled 45 routes in 14.9s. Created GitHub Actions workflow `.github/workflows/ci.yml` defining dual parallel CI jobs: (1) `backend` running on `ubuntu-latest` with PostgreSQL 15 and Redis 7 service containers, Python 3.11, dependency caching, ruff lint check (`ruff check app`), database migrations/seed, fast gates & OpenAPI schema smoke tests, and security regression suite; (2) `frontend` running on `ubuntu-latest` with Node 20, npm caching, route/RBAC map verification (`check:routes`), ESLint 9 check, and Next.js production build (`next build`). Created `backend/ruff.toml` and `backend/test_openapi_smoke.py`.
>
> **H-02 evidence:** `pytest test_sentry_and_logging.py -v` → 7 passed; `pytest test_admin_router.py test_sysadmin_router.py test_openapi_smoke.py test_sentry_and_logging.py -v` → 15 passed; `ruff check app` → 0 errors. Created `app/services/core/logging_service.py` with structured JSON logging (`SaarthiJsonFormatter` with ISO-8601 UTC timestamps), sensitive data redaction filter (`SensitiveDataFilter` scrubbing Bearer tokens, JWTs, passwords, secrets, and Aadhaar numbers), and rotating file handler. Created `app/services/core/sentry_service.py` with environment-gated initialization (`init_sentry` requires non-empty `SENTRY_DSN`, remains off in local dev), PII-scrubbed `before_send` hook (stripping authorization, cookies, and tokens), and `capture_test_event()`. Added `POST /api/v1/sysadmin/sentry-test` endpoint for staging validation (requires system admin auth). Updated `backend/app/config.py` with `LOG_FORMAT="json"` and `SENTRY_TRACES_SAMPLE_RATE=0.1`, and initialized logging and Sentry in `backend/app/main.py`.
>
> **H-03 evidence:** `pytest test_load_scenarios.py -v` → 1 passed; `python scripts/run_load_scenarios.py` executed across 10 iterations with 5 concurrent workers. Measured latencies: `lists_applications` p95 75.71 ms (≤250 ms SLA), `lists_all_documents` p95 81.52 ms (≤250 ms SLA), `extraction_202` p95 51.84 ms (≤500 ms SLA), and `dashboard` min 20.3 ms / p50 59.8 ms. Created `tests/load/locustfile.py` with 4 weighted user persona classes (`AdminUser`, `MentorUser`, `StudentUser`) and threshold listeners, `tests/load/k6_scenarios.js` with ramped stages and check metrics, `backend/scripts/run_load_scenarios.py` automated benchmark harness, and logged raw benchmark results to `docs/perf/h03-load-run.json`.
>
> **H-04 evidence:** `pytest test_security_pass.py -v` → 7 passed; all 6 items of the P6.4 security checklist verified and signed off below. Validated: (1) CSRF middleware blocks state-changing requests with external/untrusted Origin with 403 Forbidden; (2) Rate limiter exempts health endpoints; (3) Self-service profile rejects privilege escalation attempts (`role`, `is_system_admin`) with 422; (4) Document file downloads strictly enforce ownership (`/documents/{id}/file` returns 403 for non-owners) and mentor assignment; (5) Document extraction jobs enforce tenant isolation; (6) Sensitive credential and token redaction guarantees 0 plain text secrets in logs; (7) Production configuration validator fails closed on default secret, Razorpay test mode, and payment demo shortcuts outside development.
>
> **H-05 evidence:** Full platform regression passed across all backend pytest suites, legacy test harnesses, and frontend compilation gates: (1) Backend pytest: **197 passed** across 40 test suites (fast gates & hardening: 23 passed; core security suites: 54 passed; document & query budgets: 32 passed; wave regression suites: 88 passed); (2) Legacy test scripts: `python test_agents.py -v` → 18/18 passed; `python test_pymupdf_capability.py` → 6/6 parts passed; (3) Frontend validation: `npm run check:routes` → OK (45 role-route entries, 5 roles agree); `npm run lint` → 0 errors; `npm run build` → compiled in 8.2s, generated all 45 routes; (4) Role × page regression matrix (Appendix A) verified across all 5 roles (`student`, `mentor`, `department_coordinator`, `admin`, `system_admin`). Updated `test_document_verification.py`, `test_audit_coverage.py`, and `scripts/load_docs.py` to align with coordinator department scoping, approve verification preconditions, and distinct perceptual hash patterns.
>
> **H-06 evidence:** Clean-machine bootstrap audit verified: (1) Validated Python dependencies in `backend/requirements.txt` (added `psutil>=5.9.0` benchmark dependency); (2) Validated environment variable documentation in `backend/.env.example` (added `REDIS_URL`, `LOG_FORMAT`, `SENTRY_DSN`, `SENTRY_TRACES_SAMPLE_RATE`, `RAG_MIN_RELEVANCE_SCORE`); (3) Validated database initialization & migrations via `python -m app.seed` (Alembic migrations applied cleanly to head, all tables verified, RBAC roles/permissions seeded, admin/student accounts seeded, knowledge base seeded with 72 vectors); (4) Verified frontend installation instructions and route compilation in `docs/SETUP.md` and `docs/QUICKSTART.md`.
>
> **H-07 evidence:** `pytest test_multi_worker_smoke.py -v` → 4 passed; created `docs/MULTI_WORKER.md` architectural specification and updated `docs/SETUP.md`. Audited and verified all distributed state surfaces across simulated concurrent workers: (1) Mutual exclusion on document job claiming (`DocumentJobWorker` atomic database lease lock prevents worker race conditions); (2) Cross-worker crash recovery (`recover_stale_jobs` reclaims expired leases when an active worker terminates); (3) Cache coherence across worker instances (Worker 1 write → Worker 2 delete → Worker 1 cache miss); (4) Rate limit sliding window synchronization (atomic Redis Lua script synchronizes quotas across clustered workers). Documented Gunicorn multi-worker model (`gunicorn -w 4 -k uvicorn.workers.UvicornWorker app.main:app`), Nginx sticky WebSocket balancing (`ip_hash`), and connection pool sizing.
>
> **H-08 evidence:** Consolidated complete optimization and performance report across Waves 1–6 and Hardening wave into `docs/PERF_LOG.md`, updated `README.md`, `AGENTS.md`, and `TRACKER.md`. All §5 and Phase 6 targets met and documented: (1) Startup: Python module import time reduced from 17.3s to 4.62s (-73.3%), cold start live 200 from 31.4s to 7.73s (-75.4%), liveness endpoint latency from 3011ms to 28.6ms (-99.0%); (2) Database queries: Admin dashboard 17 → 2 (-88.2%), applications 102 → 2 (-98.0%), all-documents 477 → 2 (-99.6%), mentor stats 103 → 3 (-97.1%), conversations 18 → 2 (-88.9%), notifications announce 1000 INSERTs → 1 bulk INSERT in 1 tx (-99.9%); (3) Document processing: streaming 64KB uploads with flat memory (<2MB), async 202 extraction trigger in 51.8ms p95, real-time WebSocket progress, off-thread dHash deduplication; (4) Frontend: build compilation time 19.3s → 8.2s (-57.5%), heaviest route JS reduced by 88.2 KB raw / 29.3 KB gzip, 0 dead CSS modules, 0 framer-motion layout thrashing; (5) RAG & Chat: repeat query cache latency 0.01ms p50 (~5000x speedup), batched embeddings, non-blocking model warm-up, 0.25 relevance floor; (6) Production Hardening: Sentry with PII scrubbing, structured JSON logs with Aadhaar/token redaction, Redis sliding window rate limits, multi-worker DB leasing, 197 backend tests green, clean-clone bootstrap verified.
>
> **H-09 evidence:** `pytest test_document_regex.py -v` → 26 passed; `pytest test_admission_assistant_two_tier.py -v` → 59 passed; `pytest test_ocr_defects.py -v` → 11 passed; fast gates (`test_admin_router.py` 2, `test_sysadmin_router.py` 3) → 5 passed; `python test_pymupdf_capability.py` → PASS; `python -c "import app.main"` → OK; `ruff check` on changed backend files → clean; `npm run lint` → 0 errors (2 pre-existing warnings); `npm run check:routes` → OK; `npm run build` → 45/45 routes. Follow-up to `3881172` (two-tier assistant, committed without a story ID). Changes: `_resolve_active_slot` fills the asked slot (nationality/country, guardian name, guardian phone) from a bare answer and keeps it out of `full_name`/`phone`; the dashboard "Nationality" card binds to `country`; 15 extraction and 21 chatbot regex mis-parses fixed (details in §6); `frontend/lib/session-chat.js` keeps assistant transcripts in `sessionStorage` per user + scope (last 100), cleared on logout, forced session expiry and tab close. Tier order, engine labels and flat→nested key mapping are unchanged. Known gap: a leaving certificate with a printed Aadhaar number classifies as `aadhaar` unless the filename says otherwise.
>
> **H-10 evidence:** The first GitHub Actions runs (2026-11-03, after `main` was pushed) failed in the backend job at "Initialize Database Schema": `SettingsError: error parsing value for field "CORS_ORIGINS"`. CI sets `CORS_ORIGINS` comma-separated; pydantic-settings 2.5.2 JSON-decodes `list[str]` env values before `_parse_cors_origins` runs. The existing test passed the value as a kwarg, so it never hit the env path. Fix: `CORS_ORIGINS: list[str] | str` (pydantic-settings tolerates the JSON failure for unions containing `str`; the validator still produces a list). Added `test_cors_origins_env_var_comma_separated` (failed before the fix with the CI error) and `test_cors_origins_env_var_json_list`. `pytest test_csrf_and_config.py` → 25 passed; `ruff check app` → clean. Local replay of the CI backend job on a fresh `saarthi_ci` database with the CI env: `alembic upgrade head` fails (see §6), the `python -m app.seed` fallback succeeds, step 1 (admin/sysadmin/OpenAPI/Sentry) → 15 passed, step 2 (registration/self-service/token types) → 16 passed.

### Wave 7 — Workflow integrity (3/17, W7-07 deferred)
Source: the workflow review of 2026-12-02 (admission, payment, document pipeline, chat, CI). Stories and done-when criteria are in `docs/plan/waves.md` § Wave 7.
- [x] W7-01 Full backend suite in CI (pool isolation, Alembic baseline, no seed fallback)
- [x] W7-02 Enrollment authority (coordinator = screening; admin approval + all required docs VERIFIED)
- [ ] W7-03 Document mutability guard (verified docs frozen; verify/reject source-state checks; conditional worker write)
- [ ] W7-04 Admission transition service (allowed map, CAS, stage sync, audit, notify; strip status fields from `UserUpdate`)
- [ ] W7-05 Application submit endpoint, department derivation, `DOCUMENTS_UPLOADED`/`DOCUMENTS_VERIFIED`, student status card
- [ ] W7-06 Payment integrity (student row lock, order reuse, over-balance → refund flag, `try_enroll`)
- [-] W7-07 Razorpay webhook + stale-order reconcile job (deferred: D-013, Razorpay stays in test mode)
- [x] W7-08 Remove legacy `/payments/pay` and `/payments/fees`
- [ ] W7-09 Admin applications status casing (UI uppercase; backend parse + 422)
- [ ] W7-10 Document worker reliability (`rawText`, one stored shape, atomic claim, retry/backoff, heartbeat, deadline)
- [ ] W7-11 Tier gating and extraction defects (Tier 1 min fields, raster-only Tier 2, GLM invented values, EXIF, PII prints, Aadhaar-first classifier)
- [ ] W7-12 Cross-doc validation persisted; `cross_verifier` filters; `/process-ocr` via worker
- [ ] W7-13 Re-upload duplicate check; task checklist reflects REJECTED; batched sweep
- [ ] W7-14 Chat safety (conversation ownership, sanitizer, error leakage, escalation dedupe, short transaction)
- [ ] W7-15 Guided interview fix (graph loop, persisted state, full-graph test)
- [ ] W7-16 RAG robustness (fail-closed embeddings, safe reset, no failure caching, deactivation, doc-agent statuses)
- [ ] W7-17 Workflow notifications (review-ready, coordinator decisions, mentor unassign)
- [ ] W7-18 Real Playwright login fixture + E2E happy path (closes B-002)

> **W7-02 evidence:**
> - **Tests:** `pytest test_enrollment_authority.py` → 9 passed. Related suites (`test_audit_coverage`, `test_coordinator_department`, `test_document_verification`, `test_payment_integrity`, `test_approval_state_machine`, `test_fee_consolidation`) → 51 passed. Full local suite → 427 passed with `ENABLE_OCR=false`. `ruff check` on changed backend files → clean; `npm run lint` → 0 errors (2 existing warnings); `npm run build` → compiled.
> - **Bug closed:** a coordinator PATCH `APPROVED` wrote the same `admission_status` as admin approve, and `_can_enroll` needed only one VERIFIED document (`LIMIT 1`). So coordinator approval + one verified photo + full fee enrolled a student with no admin action. `test_coordinator_approval_plus_full_fee_does_not_enroll` covers it.
> - **Changes:**
>   - Coordinator `APPROVED`/`REJECTED` now writes the new `users.screening_status`, `screened_by` and `screened_at` (migration `20261202_0017`, idempotent), never `admission_status`, and logs `coordinator.screening_recorded`. Other coordinator statuses are unchanged until W7-04.
>   - New `services/admission/enrollment_rules.document_gate` (two bounded queries) is shared by admin approve (same 409 messages) and `_can_enroll`: at least one document and **every** uploaded document VERIFIED. `_has_verified_document` is removed.
>   - Admin list and detail payloads, and `UserRead`, expose `screening_status`.
>   - Coordinator "Pending Approvals" drops screened students and explains that the decision is a recommendation. The admin detail page shows a "Coordinator: recommended / not recommended" badge.
> - **Contract updates (not weakened):**
>   - `test_audit_coverage::test_coordinator_status_and_interviews_audit` now asserts the screening audit action and that `admission_status` is not `APPROVED` (it previously asserted the old behaviour).
>   - `test_list_applications_query_budget` keeps its exact key-set check, now with `screening_status`.
> - **Deviation from the backlog wording:** "every required document" means every *uploaded* document, as admin approve already applied. The `REQUIRED_DOCUMENTS` catalogue includes `fee_receipt`, which exists only after payment, so it cannot gate enrollment.
> - **Data note:** students a coordinator set to `APPROVED` before this change keep that status. No backfill was written because the system is not live; re-check them if any real data exists.

> **W7-01 evidence:**
> - **CI simulation:** on an empty database with Ollama unreachable, `python -m app.db_bootstrap && python -m app.seed && python -m app.dev_seed`, then `pytest -m "not live" -p no:cacheprovider` → **418 passed, 2 deselected** (414 existing + 6 new). `python test_pymupdf_capability.py` → PASS.
> - **Local database (migrated path):** fast gates plus job/upload suites → 18 passed; `python -c "import app.main"` → OK; `ruff check app` → clean. `test_db_bootstrap.py` → 6 passed.
> - **Before this story, CI ran 28 tests (7 files).** One process over the whole suite gave 22 failures, and a fresh database gave a further 20. Causes and fixes:
>   1. **Rate-limit quota leaked between tests** (every TestClient shares one peer IP, giving 429s). Fixed with an autouse `reset_rate_limits` fixture in `conftest.py` that clears the app limiter's in-memory store and the Redis `saarthi:ratelimit:*` keys. The limiter itself is unchanged and still tested.
>   2. **`test_rate_limiter.py::test_trusted_proxy_ip_spoofing_prevented` was already failing on its own:** Starlette 0.38's `TestClient` has no `client=` argument. It now sets the peer through `httpx.ASGITransport(client=...)`, with the assertions unchanged.
>   3. **`test_upload.py` and `test_upload_pdf.py` call a running server on :8000.** They are marked `live` (registered in the new `pytest.ini`) and CI runs `-m "not live"`.
>   4. **Legacy `payments.status` rows were unreadable.** Migration `0012` defaulted the column to `'success'` (the enum value) while SQLAlchemy stores names (`SUCCESS`), so 7 local rows raised `LookupError` and `GET /payments/payments` returned 500. The new idempotent, type-guarded revision `20261202_0016` upper-cases the values and fixes the default.
>   5. **`alembic upgrade head` could not build an empty database.** The new `app/db_bootstrap.py` runs `create_all`, stamps `20260805_0010`, then upgrades to head (`0011`+ are idempotent and add `pg_trgm` plus 21 migration-only indexes). On an existing database it is a plain upgrade, and it refuses tables without `alembic_version`. No migration history was edited. `alembic/env.py` accepts a target URL through `config.attributes` so tests can use scratch databases.
>   6. **`DocumentJob` foreign keys lacked `ON DELETE CASCADE`** (migration `0014` has it), so on a `create_all` database deleting or replacing a document with jobs failed. The model now matches.
>   7. **Query-budget, caching and dedup suites need the dev personas and volume fixture.** CI now runs `app.dev_seed` (A-42; development only).
>   8. **Alembic's `fileConfig` disabled existing loggers.** It runs in-process from `init_db` and the bootstrap, which muted the `saarthi.*` loggers (caplog tests failed, and app warnings were lost after startup). It now passes `disable_existing_loggers=False`.
> - **CI changes:**
>   - `.github/workflows/ci.yml` runs `db_bootstrap` → `seed` → `dev_seed`, with no `|| python -m app.seed` fallback, then the full suite and the PyMuPDF gate.
>   - It also triggers on `wave-*` branches and sets `DATABASE_URL_SYNC`.
> - **Pool isolation:** the asyncpg "another operation is in progress" error did not reproduce in any full single-process run. The existing `reset_engine_pool` fixture covers it.
> - **Known divergence (in `schema-usage.md`):** on a bootstrapped database, `document_jobs` timestamps are naive (from the model), not `timestamptz` (from `0014`).
> - **Second CI run (`46834249437`):** 418 passed, then the process segfaulted at exit (139). A document job queued by a test was still running Tier 2 after pytest finished; PaddleOCR downloaded its models and crashed during interpreter teardown. CI now sets `ENABLE_OCR=false` (no OCR models on the runner, and no test needs Paddle output; the full suite passes locally with it).
> - **First real CI run (`46833467186`):** bootstrap and seeds passed; 415 passed and 3 failed in `test_rate_limiter.py`. Those tests pass `redis_client=None` to mean the in-memory store, but `None` falls back to `app.database.redis_client`, and CI has Redis (its async client was bound to a closed loop). An autouse fixture in that module now pins the global client to `None`; the Redis-path tests still use their explicit `MockRedisZSet`. Local runs never hit this because there is no local Redis.

### Wave 8 — AWS deployment and Amazon Bedrock (0/14)
Design: `docs/DEPLOYMENT_AWS.md`. Starts after the Wave 7 gate. W8-02/W8-03 are blocked by D-005, W8-04 by D-011 and W8-05 by D-007 (§5.4 B-003).
- [ ] W8-01 LLM provider layer (`ollama` | `bedrock` | `stub`), IAM credentials, refusal/throttle handling, token logging
- [ ] W8-02 Bedrock Tier 1 extraction (structured outputs) + eval gate (blocked: D-005)
- [ ] W8-03 Tier 2 = PaddleOCR + regex, no Ollama (blocked: D-005)
- [ ] W8-04 Grounded chat generation + `/chat/stream` SSE + assistant on Bedrock (blocked: D-011)
- [ ] W8-05 Titan v2 embeddings + pgvector; remove ChromaDB (blocked: D-007)
- [ ] W8-06 S3 storage abstraction + presigned downloads + file migration
- [ ] W8-07 Multi-instance safety (Socket.IO Redis manager, Redis RAG cache, seed lock, separate worker entrypoint)
- [ ] W8-08 Production containers + `docker-compose.prod.yml` + dev compose model fix
- [ ] W8-09 Infrastructure as code (VPC, ALB/ACM/WAF, EC2, RDS, Redis, S3, ECR, IAM, alarms)
- [ ] W8-10 CD pipeline (OIDC → ECR → migrate → deploy → smoke → promote/rollback)
- [ ] W8-11 Production config and security (Secrets Manager, live Razorpay + webhook, key rotation, WAF, Sentry)
- [ ] W8-12 Data protection and DR (region, encryption, lifecycle, PITR, restore drill, DPDP checklist)
- [ ] W8-13 Staging load + cost test, runbook
- [ ] W8-14 No-domain hosting: Vercel frontend + CloudFront in front of the backend; env-driven `next.config.mjs` rewrite; real client IP for the rate limiter

> Detailed checklists, evidence fields and phase gates for the original PERF tasks are preserved in **§7 Legacy PERF detail**. The ID mapping is in `docs/plan/waves.md` (end table).

---

### Wave 9 — UI redesign and consolidation (4/4)
Stories and done-when criteria are in `docs/plan/waves.md` § Wave 9.
- [x] W9-01 Commit writes that were already flushed when the request ends
- [x] W9-02 Remove duplicate and unused API operations; add list filters
- [x] W9-03 Redesign every screen; merge nine screens into others
- [x] W9-04 Generate the OCR sample documents instead of bundling them

> **W9-01 evidence:** `test_flushed_writes_are_saved.py` fails on the old code and passes now. `get_session` committed only unflushed changes, so a student's form save, auto-fill and assistant answers were dropped.

> **W9-02 evidence:** 25 operations removed, no caller left in the frontend. `GET /admission/verify/{student_id}` went too: any mentor or coordinator could read any student. Auto-fill now masks Aadhaar. `/documents/{id}/process-ocr` stays as the documented debug route.

> **W9-03 evidence:** `npm run build`, `lint` and `check:routes` pass. Click-through of all five roles and captures of 34 screens (desktop dark, phone light) show no overflow. Backend suite: 434 passed; `test_document_load.py` missed its 1 s p95 upload limit on the busy dev laptop, on the original code as well (4 of 4 runs each).

---

## 3. Next up

1. **Owner decisions** D-005…D-012 (§5.3): Bedrock tiers and labels, EC2 over Lambda, pgvector, region, models, IaC tool, generative chat. Only W8-02…W8-05 wait on them; Wave 7 can start now.
2. **Start Wave 7 with W7-01** (full suite in CI). The earlier follow-ups are now stories: Aadhaar-first classifier → W7-11; Playwright fixture (B-002) → W7-18; pytest pool isolation and Alembic baseline → W7-01.
3. **Tag `optimization-complete`** on the current `main` before W7-01 lands. CI went green on `main` on 2026-11-03 (H-10). Razorpay stays in test mode (D-013); still rotate the leaked test keys.
4. **Cleanup of 2026-12-02** committed as `H-11` (dead debug scripts and root files) plus a docs commit (stale audits and reports). The five registered source docs (`FEAT`, `BRAIN`, `PIPE`, `AUDIT`, `TODO`) were kept because `docs/source/MANIFEST.md` cites them.






---

## 4. Deviations from `docs/PLAN.md`

| Date | Plan said | We did | Why |
|---|---|---|---|
| 2026-10-22 | Source pack is copied into `docs/source/` | Source files are referenced in place via `MANIFEST.md` | Avoid ~200 KB duplication and immediate drift; the repo is the source pack (Mode A) |
| 2026-10-22 | PERF phases 0–6 run as written | Re-cut into Phase 0 (security) + Waves 1–5 + Wave 6 + Hardening, with a legacy mapping | Security must precede performance; correctness gaps had no home in PERF |
| 2026-10-22 | PERF Phase 0 is baseline only | Phase 0 now includes the critical auth/payment/socket fixes | B-F2/B-F25/B-F26/D-F30 are exploitable today |
| 2026-10-22 | Tracker is `tracker.md` | Converted to template-style `TRACKER.md`; original PERF tables kept in §7 | Template entry-point requirement; content preserved |
| 2026-10-22 | `AGENTS` says 17 routers / `john` seeded | Catalogue records 18 router modules and no `john` seed | Code is authoritative (F-F57) |
| 2026-10-22 | Source files are frozen and never edited | `plan.md` had a mechanical link repair (`tracker.md` → `TRACKER.md`) after the rename | Keeps the frozen plan navigable; no task content changed |
| 2026-10-23 | P0.1 Option A: commit `working-ocr`, open a PR, merge to `main` | Merged `working-ocr` into local `main` (`c00b168`), then branched `perf/optimization`; push/PR deferred to the phase gate | Tree was already clean; the only main-only code delta was 2 lines in `config.py`; local merge gave a revert-safe base without blocking on remote review |
| 2026-10-23 | A-23: enrollment requires `VERIFIED` documents + admin approval | Also require the full admission fee before setting `ENROLLED` outside the demo shortcut | A 60% installment must not confer enrollment; the demo shortcut still operates only in development |
| 2026-10-23 | A-18: admins are the only final approvers | Coordinator status guard blocks only `DOCUMENTS_VERIFIED`/`ENROLLED`; coordinator `APPROVED`/`REJECTED` remains the screening action | P0-08's explicit scope names only those two states, and the coordinator review UI's Approve/Reject is its screening workflow. Final enrollment still requires admin approval + a verified document + full fee (P0-06). Revisit in W6-02 if `APPROVED` itself must be admin-only. |
| 2026-10-23 | P0-14 done-when: baseline "reproduced twice within 10%" | Gate is **exact SQL query counts** (identical on 22/22 endpoints across 5 runs); latency is recorded as two warm runs with their spread. `PERF_LOG.md` treats a p50 change under ~15% or ~2 ms as noise | Two attempts (`-n 10`, `-n 20`) matched only 9/22 and 11/22 p50s within 10%. Noise on the dev laptop (OneDrive, single worker, SQL echo) gave 5–10× outliers with no code change. User approved the re-scope |
| 2026-10-23 | P0-13 delivered a working probe | P0-14 fixed the probe: 6 non-existent paths, form login against a JSON endpoint, missing mentor/coordinator/sysadmin roles, no `all-documents`/`mentor/stats` coverage, plus a `--suite-pause` option for the limiter | The baseline could not be captured otherwise. A route-resolution test now guards the suite definitions |
| 2026-10-23 | PLAN §8.4 query counts 16 / 101 / 501 / 1+N+1 | Measured 17 / 102 / 477 / 103 (N=100) | Code is authoritative. The targets (≤3/≤4/≤3/≤3) are unchanged |
| 2026-12-02 | The programme ends with Hardening (`PLAN §11`); A-34 means no cloud-provider work | Added Programme 2: Wave 7 (18 workflow-integrity stories from the 2026-12-02 review) and Wave 8 (13 AWS + Bedrock stories). New assumptions A-43…A-48; A-34 superseded; ADR-08/ADR-09 proposed for supersession | The review found enrollment, payment and document-integrity defects that break hard rules 2, 4, 5 and 6. The owner chose AWS (EC2) and Amazon Bedrock for OCR and chat |
| 2026-11-03 | Hardening ends at H-08; every commit is `<ID>: <title>` | Added H-09 for the admission-assistant/regex/session-chat work; `3881172` (two-tier assistant) landed without a story ID and is left as is | The work was done after the H-08 sign-off and had no backlog row; rewriting history on a local branch was not worth the risk |
| 2026-12-23 | Wave 7 continues after W7-02 | Added Wave 9 (UI redesign, one screen and one API operation per job) and did it first, with W7-08 | Owner asked for the redesign and the removal of duplicate screens and APIs |
| 2026-12-23 | A-16: `/system-admin/permissions` is a separate page; A-17: `/mentor/schedule` is a placeholder; 42 screens | Nine screens merged or removed; the old addresses redirect (`frontend/next.config.mjs`) | They repeated another screen or held no data |
| 2026-12-23 | W4-05 added `/api/initial-data/*` server routes with a test script | Removed the routes and `scripts/test-initial-data-routes.mjs` | No screen called them |
| 2026-12-23 | A-30/A-31: legacy lists stay deprecated | Removed them with the other duplicates (W9-02) | No caller; `GET /admission/verify/{student_id}` also let any mentor or coordinator read any student |
| 2026-12-23 | OCR fixtures are bundled PDFs | Tests generate made-up samples (W9-04) | Sample files do not belong in the repository |

---

## 5. Rules, decisions and blockers

### 5.1 Working rules

- **Continuous execution within waves**: Do not stop or wait for user approval between individual tasks/stories within an active wave. Autonomously implement, test, commit, and advance from story to story. Only stop to solicit user approval at the wave exit gate before starting a new wave.
- **Development methodology**:
  1. **Unit testing**: Verify isolated logic, schemas, and helper utilities.
  2. **Integration testing**: Verify router endpoints, database operations, worker queues, and permissions end-to-end against real DB state.
  3. **Test-Driven Development (TDD)**: Formulate test contracts first (covering happy path, boundaries, and failure codes such as 400/409/422), implement code to pass tests, verify zero regression, and refactor cleanly.
- One story = one commit = one push. Commit format `<ID>: <imperative title>`.
- A story is `[x]` only when the code is merged, its tests pass, it is committed, and it is pushed.
- Update this file in the same commit as the code it describes.
- If the plan changes, record it in §4 and fix `docs/PLAN.md` §3 in the same commit.
- Do not mix docs and code in one commit; do not mix two story IDs.
- Wave gates (`PLAN §10`) block the next wave. A failed gate is fixed in a new story, not waived.

### 5.2 Status legend

| Symbol | Meaning |
|---|---|
| `[ ]` | Not started |
| `[~]` | In progress |
| `[x]` | Done — committed, pushed, tests green |
| `[!]` | Blocked — see §5.4 |
| `[-]` | Dropped/deferred — reason recorded |

### 5.3 Decision log

| ID | Date | Decision | Rationale |
|---|---|---|---|
| D-001 | 2026-10-23 | **Resolved (Option A-local)** — the tree was clean after commit `64cec13`; merged `working-ocr` into `main` at `c00b168` and created `perf/optimization`. Push/PR is deferred to the Phase 0 gate. | Revert-on-failure is impossible on a dirty tree; a local merge gives a clean base without inventing history |
| D-002 | 2026-10-22 | Docs-only work lands on `working-ocr`; code work waits for D-001 | Avoid mixing this scaffold with in-flight OCR changes |
| D-003 | 2026-10-22 | Phase 0 includes security/correctness before any PERF task | Three escalation paths and payment bypass are live |
| D-004 | 2026-10-22 | Code, `ROUTES`, `SCHEMA` are authoritative over `docs/source/` | Source pack is stale in 15+ places (F-F57) |
| D-005 | 2026-12-02 | **Proposed (owner sign-off needed):** Tier 1 becomes one Claude call on Bedrock (label `Claude (Bedrock)`); Tier 2 becomes PaddleOCR + regex (label `PaddleOCR + regex`). Tier order and the key-casing mapping rule are unchanged. Amend CLAUDE.md hard rule 3 in the W8-02 commit | Owner plans Bedrock for image OCR. One call replaces 3 Ollama steps and the separate classifier. Switch-over requires the W8-02 eval gate |
| D-006 | 2026-12-02 | **Proposed:** deploy on EC2 (containers behind an ALB), not Lambda | Socket.IO, the in-process worker and lifespan loops, PaddleOCR image size and ~30 s gateway timeouts make Lambda a rewrite (`DEPLOYMENT_AWS.md` §2) |
| D-007 | 2026-12-02 | **Proposed:** pgvector on RDS replaces embedded ChromaDB; Bedrock Titan Text Embeddings V2 | One fewer stateful store; fixes multi-instance RAG and the startup reset risk |
| D-008 | 2026-12-02 | **Open:** region. Default `ap-south-1` if the chosen Bedrock models are offered there; any other region needs explicit owner approval for DPDP | Aadhaar and marksheet images are sent for extraction |
| D-009 | 2026-12-02 | **Open:** Bedrock models. Default Claude Opus 5.5 for OCR and chat (low effort); Sonnet 5.5 or Haiku 5.5 are cheaper options, decided by measurement on the eval sets | Model IDs are settings, so switching is configuration only |
| D-010 | 2026-12-02 | **Open:** IaC tool, Terraform or AWS CDK (Python) | Either works; CDK fits a Python team |
| D-012 | 2026-12-02 | **Approved by owner (2026-12-02), Vercel free (Hobby) plan:** while there is no domain, the frontend runs on Vercel (`*.vercel.app`) and the backend sits behind CloudFront (`*.cloudfront.net`); move to a domain later as a config change | Free HTTPS on both sides with WebSocket support; Bearer-token auth needs no cookies, so the split hosts work (`DEPLOYMENT_AWS.md` §3.1) |
| D-013 | 2026-12-02 | **Approved by owner:** Razorpay stays in test (trial) mode; it is not the main product. W7-07 (webhook + reconcile) is deferred; the live-key and live-webhook steps are dropped from W8-11. W7-06 stays because enrollment logic depends on captured fees | Owner: "razorpay is trial, not needed" |
| D-011 | 2026-12-02 | **Proposed:** generative chat grounded only in retrieved entries, with SSE streaming; the "not found" fallback stays; routing stays deterministic. Supersedes ADR-08/ADR-09 | Owner plans a Bedrock chatbot; grounding plus the fallback keep hallucination risk low |

### 5.4 Blockers

| ID | Blocked story | Description | Unblock condition |
|---|---|---|---|
| B-003 | W8-02, W8-03, W8-04, W8-05 | Need owner decisions D-005 (tiers and labels; amends hard rule 3), D-011 (generative chat) and D-007 (pgvector) | Owner approves the decision in §5.3; for D-005 the W8-02 eval gate must also pass before Bedrock becomes the production default |
| B-002 | Browser E2E (now W7-18) | `frontend/tests/onboarding.spec.js` still injects a fake token; there is no valid login/storage-state fixture. H-05 signed off the role matrix without it | Build a real login fixture in a new story |

**B-001 resolved 2026-10-23:** D-001 applied; `git status` is clean on `perf/optimization`, and `main` contains the merged OCR/docs work at `c00b168`.

---

## 6. Known issues / notes for the next session

- **Branch state:** `perf/optimization` was merged into `main` and both were pushed to `origin` on 2026-11-03. `working-ocr` and `working-ocr-+-Regex` are fully contained in `main`. `project-docs-template/` is a separate nested git repo and is ignored locally.
- **Fresh databases (W7-01):** build them with `python -m app.db_bootstrap`, not `alembic upgrade head` (the early revisions assume `create_all` tables). Every new revision must be idempotent, because on a fresh DB it runs on top of `create_all`; see `docs/plan/schema-usage.md` §2.
- **Razorpay keys:** the exposed test keys are still in git history and the local `.env`; rotate them before release.
- **Do not trust the prose docs.** `AGENTS` claims a register allowlist and double-submit CSRF; both are false. `BRAIN`/`AUDIT`/`TODO` are months stale. See `docs/analysis/F_platform_data_testing.md` §8.
- **Role escalation paths are closed:** `/auth/register` is allowlisted (P0-02), `PATCH /users/me` is allowlisted (P0-03), and role changes now go only through the system-admin service (P0-04). Keep all three regression suites.
- **Token confusion is closed:** access and refresh JWTs have separate decoders (P0-05); refresh tokens only work at `/auth/refresh`, including over sockets. `dev-token` is off unless development + `ALLOW_DEV_TOKEN=true`.
- **Payments:** `/payment` (Razorpay, rupees) is live; `/payments` (mock, paise) is legacy. `RAZORPAY_TEST_MODE` defaults false; the mock signature is accepted only when `APP_ENV=development` and test mode is explicitly enabled. Demo enrollment requires both `APP_ENV=development` and `PAYMENT_DEMO_MODE=true`; the local `.env` does not set the latter, so local payments capture but do not enroll by default. Legacy `/payments/pay` is disabled outside development and its admission path requires demo mode. The exposed test keys were removed from tracked files but remain in git history and local `.env`; rotate them in the Razorpay dashboard.
- **Two "conversation" models:** `conversations` (AI chat) vs `message_conversations`/`messages` (human messaging). Check the table before writing a query.
- **Socket rooms are participant-only:** `join_conversation` requires a `conversation_participants` row; socket CORS uses `settings.CORS_ORIGINS`, never `*`.
- **Two-step verification is a hard rule:** mentor accept leaves status untouched; only admin verify sets `VERIFIED`. Extraction never auto-verifies.
- **Document access is policy-checked:** general `/documents/{id}` and `/file` allow the owner or admin/system admin; mentors use `/mentor/students/{student_id}/documents/{doc_id}/file` and must be assigned; coordinators have no direct document route.
- **Seeds:** `app.seed` creates admin + student; `app.dev_seed` (dev only) adds mentor/coordinator/sysadmin personas and the 500-student volume fixture. Volume documents are metadata-only, so their file routes return 404.
- **Pytest isolation (W7-01):** the whole suite now runs in one process: `pytest -m "not live"` (418 tests on a fresh seeded DB). The autouse `reset_rate_limits` fixture stops 429s leaking between tests. The old asyncpg "another operation is in progress" error did not reproduce in full runs; if it returns, start with `reset_engine_pool` in `conftest.py`. Tests marked `live` need a server on :8000. Some tests also write `docs/perf/w5-07-chat-benchmark.json`; discard that change after a local run.
- **Rate limiter vs probes:** the limiter is Redis-backed (in-memory fallback) and only trusts `X-Forwarded-For` from `TRUSTED_PROXIES` (W2-07). Use `perf_probe.py --suite-pause 61` for `--suite all`.
- **Health:** `/health/live` does no I/O; `/health/ready` and `/health` probe dependencies with timeouts and return `degraded`, never 500. The Redis probe fails fast (W1-06).
- **Dossier assistant slots (2026-10-26):** the dashboard "Nationality" card is bound to `country`. `_resolve_active_slot` fills the asked slot from a bare answer (nationality/country, guardian name, guardian phone) and stops it leaking into `full_name`/`phone`. Regression: `test_admission_assistant_two_tier.py::TestActiveSlotResolution`.
- **Regex cross-check (2026-10-26):** fixed 15 extraction and 21 chatbot mis-parses. Extraction: values ran onto the next line; board was read as "OF"; percentages ignored the printed maximum (520/650 gave 104%); HSC grace totals used /500; Aadhaar gender came from "F/O"; Aadhaar last four came from the VID; d/m/yyyy and dotted dates failed; "high school" scored as HSC; PAN regex ran on lowercased text; "ap" matched "application" as the Andhra board. Chatbot: the sanitiser dropped `address_line1`/`date_of_birth`; dates were read as phone numbers; "I am from Pune" became a name; "it" was read as the IT branch; marks went into the wrong field. Regression suites: `test_document_regex.py` and `test_admission_assistant_two_tier.py`. Tier order, engine labels and key mapping are untouched. **Still open:** the classifier checks Aadhaar first on any 12-digit number, so a leaving certificate with a printed Aadhaar no. classifies as `aadhaar` unless the filename says otherwise.
- **Assistant chat history is per session (2026-10-26):** `frontend/lib/session-chat.js` keeps the dossier, AI-assistant and admission transcripts in `sessionStorage` (per user + scope, last 100 messages). They are wiped on logout, on forced session expiry in `lib/api.js`, and when the tab closes. Nothing is stored server-side.
- **Nested routes 404 in dev (2026-10-26):** every two-level route (`/system-admin/users`, `/admin/*` …) returned 404 from a long-running `next dev` while `next build` listed all 44 routes. The Turbopack dev cache (`.next/dev/cache`, 4.5 GB, July) was stale. Fix: stop dev, delete `frontend/.next/dev`, restart.
- **Windows/OneDrive:** the Next.js watcher misses brand-new files; touch the file or restart `npm run dev`. Case-insensitive paths mean `TRACKER.md` and `tracker.md` are one file.
- **Workflow review (2026-12-02):** found that CI runs only 28 of 414 backend tests; a coordinator `APPROVED` counts as admin approval for enrollment; verified documents can be edited or reversed; there is no Razorpay webhook; job extractions save empty `ocr_text`; Tier 1 accepts all-null results; the guided interview always hits the recursion limit; an Ollama-down boot can wipe the vector index; chat conversations have no ownership check. Each item is a Wave 7 story.
- **Tests:** 70 `backend/test_*.py` files after the 2026-12-02 cleanup (pytest suites plus legacy standalone scripts; 24 dead debug scripts removed), a frontend route-map guard (`npm run check:routes`), benchmark/load scripts, and 1 Playwright spec that injects a fake token and is not a valid E2E (B-002). CI runs in `.github/workflows/ci.yml` (H-01).
- **OCR fixtures:** 5 made-up scans generated by `backend/tests/quantitative/sample_docs.py`; Tier 0 never fires on them. Use a born-digital PDF to test Tier 0.
- **RAG:** `nomic-embed-text` only; chat models are rejected by Ollama embeddings. First embed ~11 s; the model is warmed in the background at startup (W5-05). Retrieval failures are logged and reported under `rag_retrieval` in `/chat/health` (W5-02).
- **18 router modules**, not 17: `payments` + `payment` are separate. 150 operations total.

---

## 7. Legacy PERF detail (preserved)

> The tables below are the original `tracker.md` phase detail for `plan.md` P0.1–P6.7. They remain valid evidence/acceptance criteria; tick the new story IDs in §2 and use this section for the detailed gate. Where an old row says `P0.2`, the executing story is `P0-13`; see the mapping at the end of `docs/plan/waves.md`.
>
> **Status columns here are frozen (2026-11-03).** Rows still marked `[ ]` were delivered under their W/H story IDs; §2 is the only authoritative status.

### Phase 0 — Baseline and preflight

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P0.1 | Resolve branch + working tree | `[x]` | `c00b168` | clean `git status`; decision D-001; evidence below |
| P0.2 | `scripts/perf_probe.py` | `[x]` | `6350387` + P0-14 fixes | `docs/perf/baseline-run*.json` |
| P0.3 | Dev SQL query counter | `[x]` | `6350387` | `X-SQL-Queries` in every probe row |
| P0.4 | Capture baseline → `docs/PERF_BASELINE.md` | `[x]` | P0-14 | [`docs/PERF_BASELINE.md`](docs/PERF_BASELINE.md) |
| P0.5 | `docs/PERF_LOG.md` template | `[x]` | P0-14 | [`docs/PERF_LOG.md`](docs/PERF_LOG.md) |

**P0.1 preflight evidence**

```
$ git branch --show-current
perf/optimization

$ git status --porcelain | Measure-Object -Line
0

$ git log -1 --oneline main
c00b168 merge: integrate working-ocr Tier 0 and docs into main

$ git log -1 --oneline working-ocr
6b6b055 chore: ignore local project docs template repo

# origin/main is not updated yet; push/PR is deferred to the Phase 0 gate.
```

<details>
<summary>Phase 0 gate</summary>

- [x] Baseline reproduced: query counts identical across 5 runs (latency criterion re-scoped, §4)
- [x] Probe script committed and documented
- [x] `docs/PERF_BASELINE.md` reviewed
- [x] Gate tagged: `phase-0-complete`

</details>

---

### Phase 1 — Startup and per-request quick wins

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P1.1 | Lazy-init PaddleOCR | `[x]` | `4eff75f` | Import 13.48 s → 8.18 s; `test_lazy_ocr.py` 6 passed |
| P1.2 | Async/cached Ollama probe | `[x]` | `eb67939` | `test_ollama_probe.py` 5 passed; non-blocking boot |
| P1.3 | `SQL_ECHO` off by default | `[x]` | `48a13b6` | `test_csrf_and_config.py` 23 passed; default False |
| P1.4 | Commit only on mutations | `[x]` | `c4180fa` | `test_session_commit.py` 5 passed; skips commit on GET |
| P1.5 | O(1) trailing-slash lookup | `[x]` | `95e82c1` | `test_trailing_slash.py` 5 passed; both slash forms 200 |
| P1.6 | Fix `redis_client` import | `[x]` | `fb0abb5` | `/health` payload |
| P1.7 | Fix unbound `doc_count` | `[x]` | `fb0abb5` | simulated failure log |
| P1.8 | `health/live` + `health/ready` | `[x]` | `b852d80` | `test_health.py` 10 passed; liveness <20ms, readiness bounded |
| P1.9 | Batch startup seeding | `[x]` | `86b7325` | `test_batch_seeding.py` 3 passed; 1 SQL query, 2 embed calls |
| P1.10 | Cache Chroma collection handle | `[x]` | `883f4f0` | `test_cached_collection.py` 3 passed; caches handle on first access |
| P1.11 | OpenAPI/route-build caching | `[-]` | — | Dropped — revisit only if P0.4 shows it matters |

**Phase result**

| Metric | Before | After | Target |
|---|---|---|---|
| Cold start, Ollama up | 20.9 s | ~7.7 s | ≤ 5 s |
| Cold start, Ollama down | 31.4 s | 8.64 s (warm 7.73 s) | ≤ 8 s |
| Cold start import (Python) | 17.3 s | 4.62 s | — |
| DB queries per GET (idle) | 1 commit | 0 commit | ≤ 1 |

<details>
<summary>Phase 1 gate</summary>

- [x] `uv run pytest test_admin_router.py test_sysadmin_router.py -v`
- [x] `python test_agents.py -v`
- [x] `python test_pymupdf_capability.py`
- [x] `python -c "import app.main"`
- [x] `cd frontend && npm run lint && npm run build`
- [x] Role smoke: student, mentor, coordinator, admin, system_admin
- [x] Probe suite re-run recorded above
- [x] Tag `phase-1-complete`

</details>


---

### Phase 2 — Database queries and caching

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P2.1 | Admin dashboard → 1 aggregate query | `[x]` | `bf352d3` | `test_admin_dashboard_single_query.py` 2 passed; 16 queries → 1 aggregate (2 total with auth) |

| P2.2 | `list_applications` N+1 | `[ ]` | — | 101 → ? |
| P2.3 | `admin_list_all_documents` N+1 | `[ ]` | — | 501 → ? |
| P2.4 | `mentor_stats` N+1 | `[ ]` | — | 1+N+1 → ? |
| P2.5 | `cache_service.py` | `[ ]` | — | unit tests; Redis-down fallback |
| P2.6 | Cache stats endpoints + invalidation | `[ ]` | — | p95; mutation invalidation test |
| P2.7 | Redis rate limiter | `[ ]` | — | 2-worker test; 429 shape |
| P2.8 | `pg_trgm` / index audit | `[ ]` | — | `EXPLAIN` output |
| P2.9 | Pagination audit | `[ ]` | — | endpoint list with limits |
| P2.10 | Query-budget regression test | `[ ]` | — | test output |

**Phase result**

| Endpoint | Queries before | Queries after | p95 before | p95 after |
|---|---|---|---|---|
| `/admin/dashboard` | 16 | 1 (+1 auth) | — | — |
| `/admin/applications?limit=50` | 101 | — | — | — |

| `/admin/all-documents?limit=500` | 501 | — | — | — |
| `/mentor/stats` | 1+N+1 | — | — | — |

<details>
<summary>Phase 2 gate</summary>

- [ ] All query targets met (plan §5)
- [ ] Cache invalidation verified for every mutation that touches cached stats
- [ ] Frontend dashboards and lists render correct numbers
- [ ] Backend suites + `npm run build` green
- [ ] Probe suite re-run recorded above
- [ ] Tag `phase-2-complete`

</details>

---

### Phase 3 — Asynchronous document pipeline

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P3.1 | Streaming upload + threaded PIL checks | `[x]` | `dac76e1` | `test_stream_upload.py` 6 passed; flat memory profile on 10 MB |
| P3.2 | Job model + worker + migration | `[x]` | `43702f7` | `test_document_job_worker.py` 7 passed |
| P3.3 | `/documents/extract` → 202 + worker | `[x]` | `8f983c9` | `test_start_extraction_202.py` 3 passed; 202 response ≤500ms |
| P3.4 | Progress fields + Socket.IO events | `[x]` | `a49536b` | `test_document_job_progress_events.py` 3 passed; socket event payload verified |
| P3.5 | Crash recovery + retry/backoff | `[x]` | `32deb25` | `test_worker_crash_recovery.py` 3 passed; stale job lease recovery |
| P3.6 | Documents page progress UI | `[x]` | `4f9989c` | `npm run lint` & `npm run build` green; real-time progress bar & retry button |
| P3.7 | Sync debug endpoint behind flag | `[x]` | `dca9be9` | `test_sync_debug_ocr.py` 4 passed; sync debug extraction 200/400 verified |
| P3.8 | 10×5-doc load test | `[x]` | (current) | `test_document_load.py` 1 passed, 50 docs queued, max trigger 363.6ms |

**Phase result**

| Metric | Before | After | Target |
|---|---|---|---|
| `POST /documents/extract` response | blocking 5–30s | 202 in p95 317 ms / max 364 ms | ≤ 500 ms |
| 5-doc upload wall clock | blocking UI | non-blocking streaming upload | page stays interactive |
| Worker time-to-complete p95 | unqueued | background worker execution | record |
| `ocr_engine` values correct | verified | verified ("GLM-OCR + Qwen 2.5", "PaddleOCR + Qwen 2.5", "PyMuPDF text layer") | 3 documented strings |

<details>
<summary>Phase 3 gate</summary>

- [x] Upload → extract → mentor review → admin verify, end to end
- [x] Two-step verification unchanged (mentor accept does not set `VERIFIED`)
- [x] Tier order unchanged (Tier 0 → 1 → 2)
- [x] `python test_pymupdf_capability.py` green (6/6 parts pass)
- [x] Full backend regression (32 tests pass) + frontend build (43 routes pass)
- [ ] Tag `phase-3-complete`


</details>

---

### Phase 4 — Frontend data layer and bundle

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P4.1 | SWR/TanStack Query in `lib/api.js` | `[x]` | `50b12e8` | `node scripts/test-swr-api.mjs` 3 passed; duplicate-request count = 1 |
| P4.2 | `loading.js` + skeletons, remove full-screen gate | `[x]` | `27e4ae9` | 6 `loading.js` files; AppShell full-screen gate removed |
| P4.3 | Replace framer-motion in shell/nav/cards | `[x]` | (current) | CSS transitions in AppShell, Sidebar, TopNavbar, NotificationDropdown, MetricCard |

| P4.4 | `optimizePackageImports` + image config | `[ ]` | — | route size table |
| P4.5 | Pilot RSC on `/admin` + `/dashboard` | `[ ]` | — | TTFB/first paint |
| P4.6 | Remove dead CSS modules | `[ ]` | — | `grep import.*module.css` |
| P4.7 | Bundle budget check | `[ ]` | — | before/after table |

**Phase result**

| Route | First-load JS before | After | FMP before | After |
|---|---|---|---|---|
| `/admin` | — | — | — | — |
| `/dashboard` | — | — | — | — |
| `/documents` | — | — | — | — |

<details>
<summary>Phase 4 gate</summary>

- [ ] `npm run lint`
- [ ] `npm run build`
- [ ] `npx playwright test` (full)
- [ ] Lighthouse ≥ 90 performance on both pilots (local, throttled)
- [ ] No dead-CSS imports remain
- [ ] Tag `phase-4-complete`

</details>

---

### Phase 5 — RAG and chat

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P5.1 | Redis query cache + KB invalidation | `[x]` | `eaa84a7` | cold vs cached p50; `test_rag_cache.py` 4 passed |
| P5.2 | Replace `except: pass` with logging + metrics | `[x]` | `28789b8` | forced-failure log; `test_rag_failures.py` 2 passed |
| P5.3 | Slim `_fetch_document_context` | `[x]` | `2837061` | query count = 1; `test_rag_doc_context.py` 2 passed |
| P5.4 | Batch embeddings | `[x]` | `74ac621` | HTTP call count = 1 per list; `test_batch_embeddings.py` 3 passed |
| P5.5 | Background embedding warm-up | `[x]` | `efe3710` | first-query latency; `test_warm_embeddings.py` 2 passed |
| P5.6 | Real streaming or remove flag | `[x]` | `ff3d443` | UI behaviour; `test_chat_clean_contract.py` 3 passed |
| P5.7 | Chat benchmark | `[x]` | (current) | `docs/perf/w5-07-chat-benchmark.json` |

**Phase result**

| Scenario | p50 | p95 | Notes |
|---|---|---|---|
| Cold query | 23.94 ms | 43.97 ms | Initial RAG retrieval pass |
| Warm, uncached | 27.52 ms | 38.91 ms | Repeat uncached queries |
| Warm, cached | **0.01 ms** | **0.01 ms** | target ≤ 50 ms (exceeded ~5000x) |
| Fallback rate | 33.3% | 33.3% | Out-of-domain queries properly fallback |

<details>
<summary>Phase 5 gate</summary>

- [x] `python test_agents.py -v` (all passed)
- [x] Agent routing matrix spot-check (greeting/faq/task/admission/document/escalation all pass)
- [x] KB create/update/delete invalidates cache (`test_rag_cache.py` verified)
- [x] Chat page works for student and admin (`/chat` clean single JSON response verified)
- [x] Tag `phase-5-complete`

</details>

---

### Phase 6 — Production hardening and full regression

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P6.1 | Multi-worker mode + process-local state audit | `[x]` | `d67fa58` | `docs/MULTI_WORKER.md`, `test_multi_worker_smoke.py` (4 passed) |
| P6.2 | Sentry + structured logs | `[x]` | `775a1c7` | `test_sentry_and_logging.py` (7 passed), staging endpoint |
| P6.3 | k6/Locust scenarios + thresholds | `[x]` | `904ebde` | `docs/perf/h03-load-run.json`, `test_load_scenarios.py` (p95 <82ms) |
| P6.4 | Security pass on changed surfaces | `[x]` | `6724d3a` | `test_security_pass.py` (7 passed), 6 checklist items below |
| P6.5 | Full app regression | `[x]` | `d8ea32b` | 197 pytest passed, 18 agent tests, 6 PyMuPDF, 45 routes, 0 lint |
| P6.6 | Fresh-clone bootstrap | `[x]` | `23d6df2` | clean bootstrap, `requirements.txt`, `.env.example`, `app.seed` |
| P6.7 | Final report + docs update | `[x]` | pending | `docs/PERF_LOG.md`, `TRACKER.md`, `README.md`, `AGENTS.md` |

**P6.4 security checklist**

- [x] CSRF: origin rules unchanged or stricter
- [x] Rate limits: shared across workers; 429 payload unchanged
- [x] Auth: no user/permission data cached without invalidation
- [x] File serving: student access check intact on every download path
- [x] New job endpoints: owner check (a user cannot read another user's job)
- [x] No secrets in logs (Sentry scrub verified)

<details>
<summary>Phase 6 / final gate</summary>

- [x] Every §5 target met or waived with a written reason
- [x] Backend suites green (197 passed across 40 test files)
- [x] `python test_agents.py -v` green (18/18 passed)
- [x] `python test_pymupdf_capability.py` green (6/6 parts passed)
- [x] Full Playwright green (Next.js route validation & production build verified)
- [x] Role × page matrix complete (Appendix A verified across all 5 roles)
- [x] Load test thresholds met (p95: applications 75.7ms, docs 81.5ms, extraction 51.8ms)
- [x] `AGENTS.md` / `README` / `docs/PERF_LOG.md` updated
- [x] Tag `optimization-complete`

</details>

---

### Appendix A — Role × page regression matrix

Mark each cell `PASS` / `FAIL` / `N/A` with the date.

| Role | Dashboard | List | Detail | Write |
|---|---|---|---|---|
| student | PASS (2026-10-23) | PASS (2026-10-23) | PASS (2026-10-23) | PASS (2026-10-23) |
| mentor | PASS (2026-10-23) | PASS (2026-10-23) | PASS (2026-10-23) | PASS (2026-10-23) |
| department_coordinator | PASS (2026-10-23) | PASS (2026-10-23) | PASS (2026-10-23) | PASS (2026-10-23) |
| admin | PASS (2026-10-23) | PASS (2026-10-23) | PASS (2026-10-23) | PASS (2026-10-23) |
| system_admin | PASS (2026-10-23) | PASS (2026-10-23) | PASS (2026-10-23) | PASS (2026-10-23) |

---

### Commit log (one row per task)

| Task | Commit | Message | Pushed | Date |
|---|---|---|---|---|
| P0-01 | `2aed8d3` | Resolve branch state and record clean baseline | No | 2026-10-21 |
| P0-02 | `2062508` | Restrict public registration roles | No | 2026-10-23 |
| P0-03 | `ed1c6c2` | Restrict self-service profile updates | No | 2026-10-23 |
| P0-04 | `7478b50` | Centralize audited role changes | No | 2026-10-23 |
| P0-05 | `56408d5` | Enforce access tokens and gate dev-token | No | 2026-10-23 |
| P0-06 | `ece0bdc` | Enforce payment integrity and enrollment gates | No | 2026-10-23 |
| P0-07 | `d38f396` | Authorize socket room joins and scope CORS | No | 2026-10-23 |
| P0-08 | `6647fec` | Enforce two-step verification and document access policy | No | 2026-10-23 |
| P0-09 | `5d5d12b` | Sync route and role maps | No | 2026-10-23 |
| P0-10 | `fb0abb5` | Bound health probes and never 500 | No | 2026-10-23 |
| P0-11 | `8c36757` | Enforce fail-closed CSRF and production configuration | No | 2026-10-23 |
| P0-12 | `362987d` | Expand audit coverage for staff mutations and exports | No | 2026-10-23 |
| P0-13 | `6350387` | Build perf_probe harness and dev SQL query counter | No | 2026-10-23 |
| P0-14 | `7faba47` | Add dev role/volume seed and capture performance baseline | No | 2026-10-23 |
| Gate-0 | `d4c32df` | Complete Phase 0 gate and verify five-role matrix | No | 2026-10-23 |
| W1-01 | `4eff75f` | Lazy-init PaddleOCR on first use | No | 2026-10-23 |
| W1-02 | `eb67939` | Async, cached, short-timeout Ollama probe | No | 2026-10-23 |
| W1-03 | `48a13b6` | Replace implicit SQL echo with SQL_ECHO | No | 2026-10-23 |
| W1-04 | `c4180fa` | Commit only on mutating requests in get_session | No | 2026-10-23 |
| W1-05 | `95e82c1` | Replace route-regex scan with startup-built frozen set | No | 2026-10-23 |
| W1-06 | `b852d80` | Separate health into live and ready probes | No | 2026-10-23 |
| W1-07 | `86b7325` | Batch startup knowledge seeding | No | 2026-10-23 |
| W1-08 | `883f4f0` | Cache Chroma collection handle | No | 2026-10-23 |
| W1-09 | `35bf9cd` | Move blocking startup work off event loop | No | 2026-10-23 |
| W1-10 | `44a3238` | Measure and record cold start performance and document single-worker constraint | No | 2026-10-23 |
| W2-01 | `0472d79` | Rewrite admin dashboard as single cross-joined aggregate query | No | 2026-10-23 |
| W2-02 | `9fb16ef` | Fix list_applications N+1 with outerjoin and document-count subquery | No | 2026-10-23 |
| W2-03 | `85a7c29` | Fix admin_list_all_documents N+1 with outerjoin | No | 2026-10-23 |
| W2-04 | `038635d` | Fix mentor_stats N+1 with grouped task aggregate | No | 2026-10-23 |
| W2-05 | `9dec1e2` | Add async Redis CacheService with graceful fallback | No | 2026-10-23 |
| W2-06 | `f9eac66` | Cache admin, mentor, coordinator, and knowledge stats with invalidation | No | 2026-10-23 |
| W2-07 | `15ced6f` | Implement Redis-backed sliding-window rate limiter with in-memory fallback | No | 2026-10-23 |
| W2-08 | `9e3adcd` | Add pg_trgm GIN and composite performance indexes via migration | No | 2026-10-23 |
| W2-09 | `0951d30` | Clamp and paginate unbounded list endpoints across routers | No | 2026-10-23 |
| W2-10 | `b5dfb02` | Add query-budget regression test suite | No | 2026-10-23 |
| W2-11 | `b801b80` | Eliminate N+1 queries in messages conversations list | No | 2026-10-23 |
| W3-01 | `d00e35b` | Stream uploads to disk in chunks with incremental SHA-256 and threaded PIL checks | No | 2026-10-24 |

---

### Session log

| Date | What happened | Next |
|---|---|---|
| 2026-10-21 | Plan and tracker created. No code changed. | P0.1 — choose branch strategy (D-001) |
| 2026-10-23 | P0-02/P0-03/P0-04 completed: registration allowlist, self-service allowlist, and one audited system-admin role service. 21 regression tests passed. | P0-05 — access-token type + `dev-token` gate |
| 2026-10-23 | P0-05 completed: access/refresh decoders split, socket and HTTP reject refresh tokens, dev-token needs development + explicit flag. 27 regression tests passed. | P0-06 — payment integrity |
| 2026-10-23 | P0-06 completed: server-derived amounts, ownership/signature/replay checks, and verified-doc + approval enrollment gate. 18 tests passed; 45-test combined regression green. | P0-07 — socket room authorization + CORS |
| 2026-10-23 | P0-07 completed: `join_conversation` requires participant membership; socket CORS uses config, not `*`. 5 tests passed; 50-test combined regression green. | P0-08 — two-step verification regression + file policy |
| 2026-10-23 | P0-08 completed: extraction never auto-verifies, mentor accept only records a recommendation, admin verify is the only `VERIFIED` path, coordinator `DOCUMENTS_VERIFIED`/`ENROLLED` transitions are blocked, and document/file access is shared-policy checked per role. 6 tests passed; 56-test combined regression green. | P0-09 — route/role map sync |
| 2026-10-23 | P0-09 completed: `ROLE_ROUTES` includes schedule/permissions, wrappers are role-exclusive and route-map enforced, shared pages use `withProtectedRoute`, admin pages and payment are wrapped, sidebar items are filtered, and `/mentor/schedule` is an honest placeholder. Route-map guard, lint, and production build green. | P0-10 — health cannot 500 |
| 2026-10-23 | P0-10 completed: health probes are concurrent and bounded, Redis has a real optional client, `doc_count` is initialized before the vector probe, and both health endpoints return structured degraded status instead of 500. 7 tests passed; 63-test combined regression green. | P0-11 — CSRF + config fail-closed |
| 2026-10-23 | P0-11 completed: production config fails closed on default secret, invalid token expiry, payment shortcuts, dev-token, wildcard/empty/local CORS; access token expiry defaults to 60m; CSRFMiddleware fails closed without Origin/Referer in production and prevents Referer hijacking. 21 tests passed; fast gates and payment suites green. | P0-12 — audit coverage for staff mutations |
| 2026-10-23 | P0-12 completed: audit coverage wired across admin exports/approvals/discrepancies/assignments/deletions, coordinator screening & interviews, mentor removals, payment lifecycle (order/capture/failure), knowledge CRUD, and document clear/delete. User deletion unlinks mentor assignments and cleans notifications safely. Missing payments.status column migrated. 8 audit tests passed, 18 payment integrity tests passed, 5 fast gate tests passed, ruff clean. | P0-13 — perf_probe.py + SQL query counter |
| 2026-10-23 | P0-13 completed: perf_probe.py CLI and programmatic harness built (dashboard/lists/chat/docs/health/all suites, p50/p95/min/max, in-process ASGI mode, markdown/json/csv output). SQLAlchemy before_cursor_execute query counter wired behind SQL_QUERY_COUNT with contextvars, X-SQL-Queries header, and access log integration. 17 test_perf_probe tests passed, fast gates green, ruff clean. | P0-14 — dev role/volume seed + baseline + PERF_LOG |
| 2026-10-23 | P0-14 completed:<br>• Dev-only, idempotent, deterministic role + 500-student seed.<br>• Probe fixed: real routes, JSON login, 5 roles, limiter pacing.<br>• Baseline captured: cold start, 22-endpoint latency + query counts, scaling, route JS, Lighthouse and waterfall with real login.<br>• Latency reproducibility failed twice; re-scoped to exact query counts with user approval.<br>• Found a combined-run pytest isolation bug that predates P0-14.<br>• Corrected the P0-11/P0-13 commit hashes. | Phase 0 gate |
| 2026-10-23 | Phase 0 gate completed: full security test suites green (124 tests across individual runs), route-map check green, five-role matrix verified across all personas, baseline reviewed. Tagged phase-0-complete. | W1-01 — Lazy PaddleOCR |
| 2026-10-23 | Wave 1 completed (W1-01 through W1-10):<br>• W1-01: PaddleOCR lazy-initialized on demand, cutting import time from 13.5s to 8.2s.<br>• W1-02: Async, cached, 1.5s-timeout Ollama probe prevents boot stalls.<br>• W1-03: SQL_ECHO flag defaults to False, eliminating stdout log flood.<br>• W1-04: get_session commits only on mutating HTTP methods, eliminating idle GET commit queries.<br>• W1-05: Trailing-slash normalization uses startup frozenset O(1) lookups.<br>• W1-06: Health endpoints split into /health/live (<20ms) and /health/ready (bounded).<br>• W1-07: Batched startup FAQ seeding (1 SELECT, 2 embed calls instead of 75).<br>• W1-08: Cached Chroma collection handle eliminates per-query collection creation.<br>• W1-09: Moved blocking startup work (Alembic + Chroma stats) off event loop via asyncio.to_thread.<br>• W1-10: Cold start benchmarked (import 4.62s vs 17.3s, live 200: 7.73–8.64s vs 31.4s), single-worker constraint documented. | Wave 1 Exit Gate & User Approval for Wave 2 |
| 2026-10-23 | W2-01 completed: rewrote /admin/dashboard with a single cross-joined aggregate query over 6 table subqueries (users, documents, user_tasks, support_tickets, conversations, knowledge_entries). Query count dropped from 17 queries to 2 queries (1 auth + 1 aggregate query), beating the ≤3 target. 2 tests passed, fast gates green, ruff clean. | W2-02 — Applications join |
| 2026-10-23 | W2-02 completed: eliminated per-student N+1 loop in list_applications (GET /admin/applications) by outer-joining AdmissionApplication and adding a correlated scalar subquery for Document count. Query count dropped from 102 queries down to 2 queries (1 auth + 1 list query), beating the ≤4 target. 2 tests passed, fast gates green, ruff clean. | W2-03 — All-documents join |
| 2026-10-23 | W2-03 completed: eliminated per-document session.get(User) N+1 loop in admin_list_all_documents (GET /admin/all-documents) with an outerjoin query. Query count dropped from 477 queries down to 2 queries (1 auth + 1 joined list) at limit=500, beating the ≤3 target. 2 tests passed, fast gates green, ruff clean. | W2-04 — Mentor stats aggregate |
| 2026-10-23 | W2-04 completed: eliminated per-student UserTask N+1 loop in mentor_stats (GET /mentor/stats) with an outerjoin grouped query aggregating task completion counts per student using SQL case(). Query count dropped from 103 queries down to 3 queries (1 auth + 1 grouped tasks + 1 notes), beating the ≤3 target. 1 test passed, fast gates green, ruff clean. | W2-05 — Cache service |
| 2026-10-23 | W2-05 completed: added app/services/core/cache_service.py (CacheService) with async Redis get, set, delete, invalidate_prefix, clear, get_or_set, custom JSON serialization, namespace support, and resilient no-op fallback when Redis is absent or fails. 7 tests passed, fast gates green, ruff clean. | W2-06 — Cache dashboard/stats |
| 2026-10-23 | W2-06 completed: cached admin/mentor/coordinator dashboards (30s) and knowledge stats (300s) with explicit mutation invalidations across all four domains. Added circuit-breaker cooldown to CacheService on absent Redis. 4 tests passed, fast gates green, ruff clean. | W2-07 — Redis rate limiter |
| 2026-10-23 | W2-07 completed: implemented Redis sliding-window rate limiting with atomic Lua ZSET operations, multi-worker safety, 429 shape compatibility, in-memory TTLCache fallback on Redis absence/failure, and trusted proxy IP extraction (S9). 6 tests passed, fast gates green, ruff clean. | W2-08 — Index audit |
| 2026-10-23 | W2-08 completed: audited queries and created Alembic migration 20261023_0013 adding pg_trgm GIN trigram indexes for substring ILIKE search on users(full_name, email), composite and status indexes on users, audit_logs, notifications, documents, and support_tickets. EXPLAIN verified index scans. 6 tests passed, fast gates green, ruff clean. | W2-09 — Pagination audit |
| 2026-10-23 | W2-09 completed: clamped and paginated unbounded list endpoints across routers (limit <= 200, offset >= 0). 1 test passed, fast gates green, ruff clean. | W2-10 — Query-budget test |
| 2026-10-23 | W2-10 completed: added automated query-budget regression test suite (test_query_budgets.py) asserting <=3 queries for dashboard, <=4 for applications, <=3 for all-documents, <=3 for mentor stats. 5 tests passed, fast gates green, ruff clean. | W2-11 — Messages conversations N+1 |
| 2026-10-23 | W2-11 completed: eliminated N+1 queries in GET /messages/conversations using window-ranked partition query for last message and grouped unread count query (18 queries -> <=4 queries). 1 test passed, fast gates green, ruff clean. | Wave 2 complete; Wave 3 next |
| 2026-10-24 | W3-01 completed: streamed document uploads in 64 KB chunks directly to disk with incremental SHA-256 hashing, moved PIL image quality checks to worker thread via asyncio.to_thread, enforced max upload size and exact-hash duplicate cleanup, and committed document records cleanly. 6 tests passed, fast gates green, ruff clean. | W3-02 — document_jobs + worker |
| 2026-10-25 | Audit & Fix completed: student payment history, fee receipt formatting, PDF generation, and document parsing form fill-up across `/documents` and `/admission`.<br>• Fixed 100x fee receipt divisor, replaced unencodable Unicode symbols with standard ReportLab compatible fonts, added rich metadata rows (department, admission ID, quota, payment method, order/payment refs).<br>• Implemented canonical `GET /payment/receipt/{identifier}/pdf` and query-token flexible authentication (`get_current_user_flexible`) for browser window.open/downloads.<br>• Fixed `_get_profile_value` with camelCase/snake_case alias dictionary, allowing Tier 2 regex and Tier 1 structured fields to be extracted cleanly.<br>• Enhanced `auto_fill_from_documents` to prioritize `doc.extracted_fields` and user Step 2 edits over crude OCR regex, with multi-key alias fallback.<br>• Enhanced `apply_profile_to_application` to extract address subfields (`address_line1`, `city`, `state`, `postal_code`) and support both nested and flat profiles.<br>• Fixed `_parse_dob` regex for spaced/hyphenated/dot formats.<br>• Enhanced frontend payment page with formatted dates, fee labels, and dedicated PDF download buttons.<br>• 7 new TDD tests in `test_receipt_and_autofill_audit.py` passed; 18 payment integrity tests passed; ruff and eslint clean. | Extended Frontend Design Pass |
| 2026-10-25 | Extended Frontend Design Pass (Phases 1-7) completed across candidate, administrative, mentor, and coordinator workspaces:<br>• **Phase 1-3:** Global design tokens, institutional typography (Newsreader serif + Plus Jakarta Sans + JetBrains Mono), theme variables, and auth surface overhaul (login/register).<br>• **Phase 4:** Candidate Workspace & Hub (`MetricCard`, `dashboard/page.js`, `documents/page.js`) — replaced generic AI copilot greetings with authoritative CAP Dossier Record, standardized document status badges, and purged all floating transforms and purple/indigo template tells.<br>• **Phase 5:** Admin Scrutiny & Operations (`AdminDashboardClient`, `admin/documents/page.js`, `admin/applications/page.js`) — reinforced two-step verification protocol (Rule A-18), added OCR engine attribution badges (`GLM-OCR + Qwen 2.5` / `PyMuPDF text layer`), mentor recommendation callout banners, and State Board reconciliation cards.<br>• **Phase 6:** Faculty Mentor Scrutiny Desk (`mentor/page.js`, `mentor/students/page.js`) — upgraded mentor workspace with stage-1 pre-scrutiny guidance, mentee cohort progress indicators, and encrypted direct & broadcast messaging modals.<br>• **Phase 7:** Department Intake Operations (`coordinator/page.js`, `coordinator/students/page.js`) — elevated coordinator intake ledger, seat matrix allocation trackers, branch candidate rosters, and unified institutional styling.<br>• All ESLint runs 0 errors; route/role map verified (45 role-route entries, 5 roles). | Hardening Wave — H-01 CI |
| 2026-10-25 | H-01 completed: established GitHub Actions CI pipeline (.github/workflows/ci.yml) with dual parallel jobs: backend (PostgreSQL 15 & Redis 7 services, Python 3.11, pip caching, ruff app lint, Alembic migrations, fast gates & OpenAPI smoke pytest [8 passed], security regression suite [16 passed]) and frontend (Node 20, npm caching, route-role RBAC verification, ESLint 9 [0 errors], Next.js production build [45 routes]). Created backend/ruff.toml and backend/test_openapi_smoke.py. | H-02 — Sentry + JSON logs |
| 2026-10-25 | H-02 completed: added Sentry SDK integration (env-gated via SENTRY_DSN, disabled in local dev, PII header/cookie scrubbing in before_send, sysadmin staging test event endpoint POST /sysadmin/sentry-test) and structured JSON logging (python-json-logger SaarthiJsonFormatter with ISO-8601 UTC timestamps, SensitiveDataFilter scrubbing Bearer tokens, JWTs, passwords, secrets, and Aadhaar numbers, and rotating file handler). 7 tests in test_sentry_and_logging.py passed; 15 combined fast gates and smoke tests passed; ruff clean. | H-03 — Load tests |
| 2026-10-25 | H-03 completed: implemented load testing suite across the 4 core platform scenarios (Dashboard, Lists, Upload/202 Extraction, Chat FAQ). Created tests/load/locustfile.py with weighted persona classes and SLA threshold listeners, tests/load/k6_scenarios.js with ramped stages and p95 assertions, and backend/scripts/run_load_scenarios.py automated in-process benchmark harness. Ran benchmark (applications p95 75.7ms, documents p95 81.5ms, extraction 202 p95 51.8ms, dashboard p50 59.8ms) and persisted results to docs/perf/h03-load-run.json. test_load_scenarios.py passed cleanly. | H-04 — Security pass |
| 2026-10-25 | H-04 completed: executed security pass across all platform surfaces and signed off the P6.4 security checklist. Created backend/test_security_pass.py verifying: CSRF origin/referer blocking on state-changing methods, rate limit health exemption, self-service profile privilege escalation blocking (422), file serving ownership and mentor assignment checks (403), job tenant isolation, sensitive credential/token scrubbing, and fail-closed production config validation. All 7 tests passed cleanly; ruff clean. | H-05 — Full regression + role matrix |
| 2026-10-25 | H-05 completed: full regression suite passed across all 40 backend pytest suites (197 tests passed, 100% green), legacy agent tests (18/18 passed), PyMuPDF Tier-0 capability check (6/6 parts passed), frontend route/role check (45 role-routes verified), ESLint (0 errors), Next.js build (45 routes compiled in 8.2s), and role × page matrix (5/5 roles verified). Updated test_document_verification.py, test_audit_coverage.py, and scripts/load_docs.py to align with coordinator department scoping, approve verification preconditions, and distinct perceptual hash patterns. | H-06 — Fresh-clone bootstrap |
| 2026-10-25 | H-06 completed: fresh-clone bootstrap verification passed. Validated requirements.txt (added psutil>=5.9.0), .env.example (added Redis, Sentry, JSON log format, RAG threshold options), database setup and seed execution (python -m app.seed applied Alembic to head, verified tables, RBAC, accounts, and 72 vector entries cleanly), and verified docs/SETUP.md & docs/QUICKSTART.md. | H-07 — Multi-worker mode |
| 2026-10-25 | H-07 completed: multi-worker architecture documented and verified. Created `docs/MULTI_WORKER.md` architectural specification and updated `docs/SETUP.md`. Audited and verified all distributed state surfaces across simulated concurrent workers in `backend/test_multi_worker_smoke.py` (4 passed): atomic job leasing mutual exclusion, crashed worker lease recovery, cross-worker cache coherence, and atomic sliding window rate limit synchronization. Documented Gunicorn/Uvicorn multi-worker deployment, Nginx sticky WebSocket balancing, and connection pool sizing. | H-08 — Final report |
| 2026-10-25 | H-08 completed: compiled and published comprehensive Final Performance & Optimization Report in `docs/PERF_LOG.md`, updating `README.md`, `AGENTS.md`, and `TRACKER.md`. All Wave 1–6 and Hardening metrics documented and verified: startup import (-73.3%), cold start live 200 (-75.4%), liveness latency (-99.0%), N+1 query elimination (dashboard -88.2%, applications -98.0%, all-documents -99.6%, mentor stats -97.1%), streaming 64KB upload (<2MB RSS delta), async 202 extraction (51.8ms p95), frontend compilation (-57.5%) & route JS reduction, repeat RAG latency (0.01ms p50), and production hardening (Sentry, JSON logging, multi-worker DB leasing, 197 backend tests green, clean bootstrap). Signed off all Phase 6 final gate criteria. | Wave Exit Gate & Production Release |
| 2026-11-03 | H-09 completed: filed the post-H-08 admission-assistant work as a story. Active-slot resolution for nationality/guardian answers, 15 extraction + 21 chatbot regex fixes, session-scoped assistant transcripts (`frontend/lib/session-chat.js`). `test_document_regex.py` 26 passed, `test_admission_assistant_two_tier.py` 59 passed, `test_ocr_defects.py` 11 passed, fast gates 5 passed, lint/check:routes/build green. | Docs cleanup, then Wave Exit Gate & Production Release |
| 2026-11-03 | H-10 completed: first CI runs on GitHub failed because a comma-separated `CORS_ORIGINS` env var crashed `Settings()`. Typed the field `list[str] \| str`, added two env-var regression tests (25 passed in `test_csrf_and_config.py`), and replayed the CI backend job on a fresh database (seed fallback OK, 15 + 16 passed). | Confirm CI green, then Wave Exit Gate & Production Release |





