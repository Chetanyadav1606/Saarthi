# F — Analysis: platform, data, testing and operations

**Project:** Saarthi — AI-assisted engineering-college admission & onboarding platform
**Phase:** UNDERSTAND. This file feeds the development plan, so downstream agents can rely on it without re-reading the sources.
**Scope of this file:** stack and pins, the 22-table data model, Alembic/seed drift, test inventory, deployment, observability, configuration and the performance baseline.
**Date of analysis:** 2026-10-22

---

## 0. Conventions, sources and coverage

### 0.1 Citation keys

| Key | Source |
|---|---|
| `CODE path:line` | implementation truth |
| `SCHEMA` | SQLModel metadata, 22 tables, 2026-10-22 |
| `ROUTES` | OpenAPI, 131 paths / 150 operations, 2026-10-22 |
| `PERF` | `plan.md` — performance programme |
| `TRACKER-PERF` | `TRACKER.md` §7 — pre-existing performance tracker (preserved) |
| `AGENTS` | root engineering rules |
| `README`, `QUICKSTART`, `SETUP` | setup docs |
| `BRAIN`, `AUDIT`, `TODO`, `PIPE` | legacy documents (partly stale) |

**derived** marks an inference, not a source fact.

### 0.2 Source coverage

| Source | Coverage |
|---|---|
| `backend/requirements.txt` | Read in full; pins recorded below |
| `backend/app/config.py` | Read in full |
| `backend/app/database.py`, `main.py` | Read in full |
| `backend/app/models/*.py` | Inventoried all 22 `__tablename__` declarations; read `user`, `document`, `payment`, `task`, `ticket`, `interview` |
| `backend/alembic/versions/*.py` | Read all 14 revision headers and the perf-index migration |
| `backend/app/seed.py` | Read in full |
| `backend/test_*.py` (33), `backend/tests/quantitative/*` (5), `frontend/tests/onboarding.spec.js` | Inventoried; read the Playwright spec |
| `backend/deployment/{docker,kubernetes,nginx}` | Inventoried |
| `.env.example` | Read in full (secrets redacted in this document) |
| `frontend/package.json`, `playwright.config.js`, `next.config.mjs` | Read |
| What does NOT exist | No CI/CD workflow, no staging description, no SLO/error budget, no APM/metrics endpoint, no backup/restore runbook, no data-retention policy, no load-test script |

---

## 1. Stack and load-bearing pins

**F-F1 — Backend.** FastAPI 0.115 + Starlette 0.38 + SQLModel 0.0.22 + SQLAlchemy 2.0.22 + Pydantic 2.8.2, on Python 3.11/3.12, PostgreSQL via `asyncpg` (`CODE backend/requirements.txt`; `AGENTS`).

**F-F2 — Frontend.** Next.js 16.2.6 (App Router), React 18.3, Tailwind 3.4, shadcn/Radix, `framer-motion` 10, `socket.io-client` 4.8 (`CODE frontend/package.json`). Next 16 has breaking changes from 14/15; consult `frontend/AGENTS.md` and `node_modules/next/dist/docs/` before writing frontend code (`AGENTS`).

**F-F3 — Load-bearing pins that must not be upgraded casually.**
- `protobuf==3.20.2` — newer versions break PaddleOCR (`AGENTS`).
- `pydantic<2.9`, `sqlalchemy==2.0.22` — SQLModel 0.0.22 breaks `default_factory` on newer versions (`AGENTS`).
- `paddlepaddle==2.6.2`, `paddleocr==2.8.1` — Windows GPU builds are inoperable; CPU only (`AGENTS`).
- `chromadb>=1.5,<2` — 0.5.x has no cp312 win_amd64 wheel (`AGENTS`).
- `reportlab==4.2.5` — the payments package imports it, so a missing pin breaks startup (`AGENTS`).
- `pymupdf==1.28.0` — Tier 0 renderer/text-layer reader (`CODE requirements.txt`).

**F-F4 — Infrastructure.** Docker, Kubernetes manifest and nginx config exist under `backend/deployment/`; there is no CI/CD workflow, no `render.yaml`/`vercel.json`/`fly.toml`, and no staging environment description (`MANIFEST: What does NOT exist`; `derived`: deployment is manual).

**F-F5 — The API surface is 150 operations.** 18 router modules plus the app-level `/` and `/api/v1/health` (`ROUTES`; `CODE backend/app/main.py:229-246`). The `payments` + `payment` pair is counted separately (D-F29).

---

## 2. Data model — 22 tables

**F-F6 — The database has 22 tables in nine groups.**

| Group | Tables |
|---|---|
| Identity / access | `users`, `roles`, `permissions`, `role_permissions`, `user_roles`, `password_reset_tokens` |
| Admission / documents | `admission_applications`, `documents` |
| Onboarding | `onboarding_tasks`, `user_tasks` |
| Support / staff | `support_tickets`, `mentor_notes`, `interviews` |
| AI chat | `conversations` |
| Human messaging | `message_conversations`, `conversation_participants`, `messages` |
| Notifications | `notifications` |
| Payments | `payments`, `fee_payments` |
| Knowledge / audit | `knowledge_entries`, `audit_logs` |

(`SCHEMA`; `CODE backend/app/models/*.py:__tablename__`.)

**F-F7 — Two conversation models are both called "conversation".** `conversations` stores AI chat turns and routing metadata; `message_conversations` + participants store human messaging (`SCHEMA`; D-F15). Joining the wrong one is a real onboarding hazard.

**F-F8 — Two payment models are both live.** `payments` is the legacy/mock model; `fee_payments` is Razorpay (`SCHEMA`; D-F29). Their `amount` columns have different units (D-F33/D-F35).

**F-F9 — `users` is the de-facto tenant boundary.** There is no `institution_id`, `department`, or RLS policy; `mentor_id` is a self-FK (`CODE backend/app/models/user.py:45-75`; `AGENTS`; `MULTI` is context only). Coordinator scoping cannot be enforced without a new column (E-F11).

**F-F10 — `AdmissionApplication` is 1:1 with `User`.** `user_id` is unique and carries personal, address, academic and guardian fields plus `pipeline_percent` (`SCHEMA`; `CODE backend/app/models/admission_application.py`). There is no immutable submitted version (C-G2).

**F-F11 — `Document` carries the OCR payload, quality and verification fields.** `extracted_fields`, `verification_details`, `quality_issues` are JSONB; `verification_errors` is JSONB but never written (`CODE backend/app/models/document.py:46-70`; `C-F17`). `file_hash` is indexed; `perceptual_hash` is indexed but unused (`C-F13`).

**F-F12 — There is no `document_jobs` table.** `PERF` P3.2 proposes one; today OCR runs inside the request (C-F12; `SCHEMA`). This is the single largest missing data object for the async pipeline.

**F-F13 — There is no progress/stage column on `documents`.** The only lifecycle signal is `status`; a UI cannot show per-tier progress without a new field or job table (C-G3; `PERF` P3.4).

**F-F14 — `audit_logs` is wired but partial.** The table exists and `audit_service.log` writes to it; coverage is limited to high-value events (B-F22; E-F37).

**F-F15 — `knowledge_entries.chroma_id` is the only link to the vector store.** There is no reconciliation job, and counts can diverge after a failed ingest (`AGENTS:RAG`; D-F47).

**F-F16 — `interviews.date`/`time` are strings.** `YYYY-MM-DD` / `HH:MM AM/PM` are documented in the field descriptions only (`CODE backend/app/models/interview.py:20-23`). There is no timezone, duration, panel table or conflict constraint (E-F15).

**F-F17 — `notifications` has no read-at timestamp; read state is a boolean.** `is_read` is enough for the badge but cannot answer "when was it read" (`CODE backend/app/models/notification.py`; `SCHEMA`). Minor audit gap.

**F-F18 — `payments.receipt_number` is unique; `fee_payments.receipt_number` is only indexed.** The mock surface enforces uniqueness; the Razorpay surface does not (`CODE backend/app/models/payment.py:30-58`, `61-100`). Duplicate receipt numbers are theoretically possible (D-F34).

---

## 3. Migrations, schema drift and seed

**F-F19 — There are 14 Alembic revisions in one linear chain.** `0001 → … → 0011`, with `b0e20cbcc792` between `0005` and `0006`, `3d95163b15d2` after `0008`, and `b2577bbdd8c0` before `0009` (`CODE backend/alembic/versions/*.py`). The naming is inconsistent (numeric + hash), but the chain is single-headed.

**F-F20 — `0011_perf_indexes` adds three composite indexes.** `documents(user_id,status)`, `fee_payments(user_id,status)`, `user_tasks(user_id,status)`, all with `IF NOT EXISTS` (`CODE backend/alembic/versions/20260806_0011_perf_indexes.py`). This is the model to copy for new migrations.

**F-F21 — `init_db` tries Alembic and then always runs `create_all`.** A migration failure is printed and swallowed; `create_all` creates missing tables but **does not add columns to existing tables** (`CODE backend/app/database.py:38-77`; `AGENTS:Alembic`). Production schema drift is therefore silent. `alembic_version` can also hold multiple rows after a bad history; scalar reads hide it (`AGENTS:Alembic`).

**F-F22 — Model↔DB drift has happened before.** `documents.*` columns (quality, hash, verification errors) were added by migrations 0005/0009/3d951; a fresh `create_all` on a DB that already has `documents` will not add them (`AGENTS:Alembic`). Any new column needs `ADD COLUMN IF NOT EXISTS` plus a matching revision.

**F-F23 — The seed creates two users, not three.** `admin@saarthi.dev` / `Admin@123` and `student@saarthi.dev` / `Student@123`; `john@saarthi.dev` (system_admin) is claimed by `AGENTS` but is not in `backend/app/seed.py` (`SEED`; `CODE backend/app/seed.py:146-190`). A five-role smoke test needs a human to create mentor/coordinator/sysadmin accounts.

**F-F24 — The seed creates 12 onboarding tasks and assigns them to the student.** Re-running the seed re-hashes both passwords and skips tasks if any exist (`CODE backend/app/seed.py:192-240`). It is not idempotent in the strict sense (password reset each run).

**F-F25 — The seed ingests 75 knowledge entries.** 30 general FAQs + 45 admission entries; if Chroma is empty, startup resets the collection and re-embeds (`CODE backend/app/main.py:57-100`; `AGENTS:RAG`). This requires Ollama and `nomic-embed-text` to be up, or the ingest silently fails.

**F-F26 — There is no fixture generator for volume.** The seed is the only data source; there is no script to create 500 students/documents for the `PERF` query-count tests (`MANIFEST`; `PERF` P0.4). A load test must create its own data.

**F-F27 — The 5 bundled OCR fixtures are all scans.** They have zero extractable characters; Tier 0 never fires on them (`AGENTS`; `PIPE §1`; `TEST test_pymupdf_capability.py`). Any Tier 0 change must be verified with a separate born-digital PDF.

---

## 4. Testing

**F-F28 — There are 33 standalone backend test scripts.** They cover OCR, extraction, regex, validation, autofill, Razorpay, upload, agents, admin and sysadmin (`TEST`; `backend/test_*.py`). They require a reachable PostgreSQL and, for OCR tests, Paddle/GLM/Ollama. They are not a unified suite and many are exploratory.

**F-F29 — There are two FastAPI pytest suites.** `test_admin_router.py` and `test_sysadmin_router.py` are the only merge-gate candidates today (`AGENTS:Testing`; `PERF §4.1`). There are no pytest suites for documents, admission, tasks, tickets, messages, payments or chat.

**F-F30 — There are five quantitative benchmark modules.** `backend/tests/quantitative/` covers AI/RAG, concurrency, load, OCR and security (`TEST`). They are not wired into a CI gate and have no recorded baseline in the repo (`derived`: `run_all.py` is manual).

**F-F31 — The only Playwright spec is not a valid E2E test.** `frontend/tests/onboarding.spec.js` injects a fake `test-student-token` into `localStorage`, then asserts UI elements. Every API call will 401, `AppShell` will redirect to `/login`, and the test does not mock the backend (`CODE frontend/tests/onboarding.spec.js:11-25`). It is a UI smoke skeleton, not a passing flow.

**F-F32 — There is no CI pipeline.** No `.github/workflows`, no test/lint/build gate, no coverage threshold, no migration check (`MANIFEST`; `derived`). `PERF` P0.1's "revert on failure" workflow assumes a human runs the commands.

**F-F33 — The test DB story is undocumented.** The pytest suites import the app and use the configured `DATABASE_URL`; there is no isolated test database, transaction rollback fixture, or factory (`derived`: tests share the dev DB). This makes destructive tests risky and CI harder.

**F-F34 — The frontend has lint and build but no test script.** `package.json` scripts are `dev/build/start/lint`; Playwright is invoked directly (`CODE frontend/package.json:5-10`). There is no unit/component test runner.

**F-F35 — The observability of test failures is weak.** Standalone scripts print to stdout; pytest suites use the default runner; there is no JUnit XML or artifact upload (no CI anyway). A failing OCR test can take minutes and leave no machine-readable result (`derived`).

---

## 5. Deployment, health and observability

**F-F36 — The app is wrapped in Socket.IO, so `app` has no `.routes`.** `main.py` rebinds `app` to `socketio.ASGIApp(_sio, other_asgi_app=app)`; route checks must use `app.other_asgi_app` or OpenAPI (`CODE backend/app/main.py:300-302`; `AGENTS`).

**F-F37 — Health is one endpoint that probes DB, Redis, Ollama and Chroma.** There is no cheap liveness endpoint; a slow Ollama or Chroma call makes `/api/v1/health` slow (`CODE backend/app/main.py:260-297`; `PERF` P1.8). `redis_client` is imported from `app.database` but does not exist, so the Redis branch always reports an error (`PERF` P1.6; `CODE backend/app/database.py`).

**F-F38 — The health endpoint can raise `NameError` on a Chroma failure.** `doc_count` is assigned inside a `try` and read outside it in the lifespan; if the vector-store check throws before assignment, the next read is unbound (`CODE backend/app/main.py:57-80`; `PERF` P1.7). This is still live in the code.

**F-F39 — Startup does synchronous-ish work in the event loop.** `init_db` runs Alembic (blocking) and seeding/embedding on every boot; `PERF` Phase 1 targets lazy Paddle init, async Ollama probe and batched seeding (`PERF` P1.1–P1.10; `CODE backend/app/main.py:36-100`).

**F-F40 — Sentry is dead config.** `sentry-sdk` is installed and `SENTRY_DSN` exists, but there is no `sentry_sdk.init()` call (`AUDIT:Phase 6`; `CODE backend/app/main.py`; `derived`: grep finds no init). `PERF` P6.2 targets this.

**F-F41 — Logging is plain text, not structured JSON.** `logging.basicConfig` uses a text format; `python-json-logger`/`structlog` are installed but unused (`CODE backend/app/main.py:21-33`; `requirements.txt`). `LOG_DIR`/`LOG_FILE` are configured but not used for a file handler. Tokens/passwords are not explicitly scrubbed (`derived`; no scrub filter).

**F-F42 — There is no metrics/tracing endpoint.** No Prometheus, OpenTelemetry or LangSmith integration; request logging middleware gives method/path/status/duration only (`CODE backend/app/middleware/logging.py`; `AUDIT:Phase 6`). Capacity debugging is manual.

**F-F43 — The Docker/K8s/nginx assets are not a deployment pipeline.** They exist but there is no documented image build/push, migration step, secret injection or rollback (`backend/deployment/*`; `MANIFEST`). The compose file does not pull the Ollama models (TODO §3).

---

## 6. Configuration and security-relevant defaults

**F-F44 — JWT access expiry defaults to ~42 days.** `60000` minutes (`CODE backend/app/config.py:40`); `.env.example` says 60 (`CODE .env.example`). `JWT_SECRET_KEY` defaults to a known placeholder (`config.py:38`). Neither is rejected at startup (B-F23).

**F-F45 — Razorpay test credentials are committed.** `.env.example` contains a `rzp_test_...` key/secret; `payment_service.py` falls back to the same values when config is empty (`CODE .env.example`; `CODE backend/app/services/payment_service.py:41-43`). Test keys do not move real money but are credentials and should be rotated/removed (D-F32).

**F-F46 — `RAZORPAY_TEST_MODE` defaults to true.** With the mock-signature branch, an authenticated student can enroll without payment (D-F31; `config.py:80-83`; `payment_service.py:118-140`).

**F-F47 — CORS and CSRF allowlists include a hard-coded LAN IP.** `http://192.168.0.104:3000/3001` appears in `main.py` alongside `FRONTEND_URL` (`CODE backend/app/main.py:183-220`; `B-F21`). A production build must replace this list; there is no startup assertion.

**F-F48 — SQL echo is on whenever `APP_ENV=development`.** `create_async_engine(..., echo=(APP_ENV == "development"))` floods logs and slows requests (`CODE backend/app/database.py:14-20`; `PERF` P1.3).

**F-F49 — The connection pool is 20 + 10 overflow per process.** At N workers, the DB sees N×30 connections; there is no PgBouncer (`CODE backend/app/database.py:14-20`; `PERF` P6.1). Multi-worker mode also breaks the in-memory rate limiter (B-F19).

**F-F50 — `ALLOWED_FILE_TYPES` includes `doc`/`docx`, but OCR reads PDF/images.** Upload accepts Word files, then the OCR tiers cannot process them (`CODE backend/app/config.py:52-56`; `PIPE`). Either convert or reject at upload.

**F-F51 — `MAX_UPLOAD_SIZE_MB=10`, but uploads are read into memory.** There is a size check, but the route reads the whole file and hashes it synchronously (`CODE backend/app/routers/documents.py`; `PERF` P3.1). A 10 MB cap limits the damage; streaming is still the right fix.

**F-F52 — There is no retention/deletion policy.** Documents, OCR text, extracted JSON, audit logs, chat transcripts and notifications are kept indefinitely (`SCHEMA`; `MANIFEST`). Aadhaar is masked in `admission_applications` but may remain in `documents.ocr_text`/`extracted_fields` (B-F24).

---

## 7. Performance baseline and targets

**F-F53 — `PERF` is the forward programme, not a description of current state.** Its targets are estimates until Phase 0 measures them (`PERF §1`, `§5`). The known starting points are:

| Surface | Current evidence | Target |
|---|---|---|
| `GET /admin/dashboard` | 16 sequential queries | ≤3 |
| `GET /admin/applications?limit=50` | 1 + 2N (≈101) | ≤4 |
| `GET /admin/all-documents?limit=500` | 1 + N (≈501) | ≤3 |
| `GET /mentor/stats` | 1 + N + 1 | ≤3 |
| `POST` OCR path | synchronous, seconds–minutes | 202 ≤500 ms |
| Chat repeated question | full embed + retrieve | ≤50 ms cached |
| Frontend `/admin` first paint | full-screen "Loading Saarthi..." | shell ≤1 s |
| Rate limiter with 2 workers | per-process | shared |
| Backend cold start | unmeasured; Paddle/Ollama/seed on boot | ≤5 s (Ollama up) / ≤8 s (down) |

(`PERF §5`; `CODE` as cited in E-F19–E-F21, D-F43; `CODE frontend/components/AppShell.js:56-66`.)

**F-F54 — There is no probe harness yet.** `backend/scripts/perf_probe.py` does not exist; `PERF` P0.2 creates it (`PERF §4.1`; `derived`: no `scripts/` directory). Until then, every "before" number is anecdotal.

**F-F55 — Frontend bundle/first-paint numbers are unmeasured.** No route-size table or Lighthouse report is committed (`MANIFEST`; `PERF` P4.7). `framer-motion` is imported by the shell and many cards, and the AppShell gate blanks the page while `useAuth` resolves (`CODE frontend/components/AppShell.js:56-66`; `PERF` P4.2–P4.3).

**F-F56 — The chat/RAG path has no cache and no threshold.** Every question embeds and queries Chroma; a Chroma failure silently falls back (D-F43/D-F44; `PERF` P5.1). The first embed after boot is ~11 s (`AGENTS:RAG`).

---

## 8. Source-document drift (code is authoritative)

**F-F57 — The source pack contradicts the code in several places.** These are not documentation bugs to fix in `docs/source/`; they are findings the plan must account for:

| Source claim | Actual code | Consequence |
|---|---|---|
| `AGENTS`: 17 routers | 18 router modules (`payments` + `payment`) | Route inventory must include both |
| `AGENTS`/`FEAT`: public register allowlists 3 roles (403 otherwise) | No allowlist; any `UserRole` accepted (`B-F2`) | **Critical privilege escalation** |
| `AGENTS`: CSRF is double-submit cookies | Origin/Referer check; absent headers pass (`B-F18`) | Documentation/control mismatch |
| `AGENTS`: `john@saarthi.dev` seeded | Seed has only admin + student (`F-F23`) | Role smoke needs manual users |
| `FEAT`: 30 permission codes | 29 in `PERMISSION_DEFINITIONS` (`B-F13`) | Matrix count is off by one |
| `BRAIN`: 13 models / 7 migrations | 22 tables / 14 revisions (`F-F6`, `F-F19`) | Stale architecture snapshot |
| `BRAIN`: audit unused | Audit service wired for high-value events (`B-F22`) | Stale |
| `BRAIN`: document states include `waiting_for_upload`/`ocr_completed` | Six-state enum without them (`C-F15`) | Stale |
| `TODO`: duplicate detection not implemented | Exact SHA-256 dedup is live; perceptual is not (`C-F13`) | Half stale |
| `TODO`: analytics/export missing | `/admin/analytics` and `/admin/export` exist (`E-F28`, `E-F27`) | Stale |
| `TODO`: security audit logging / CSRF missing | Audit service + CSRF middleware exist (partial) | Stale/partial |
| `PIPE`: "no LLM for field extraction" | Tier 1 uses Qwen 2.5 for schema mapping (`C-F7`) | Internal contradiction |
| `PIPE`: `PaddleOCR + Qwen 2.5` tag | Paddle path makes no LLM call (`C-F8`) | Misleading engine label |
| `PERF` P3.3: `POST /documents/extract` | No such route; live paths are `start-extraction` and `{id}/process-ocr` (`C-F28`) | Wave 3 must be corrected |
| `AUDIT`: no analytics/export, no CSRF, 13 models, 7 migrations | All changed since 2026-07-16 (`F-F6`, `F-F19`, `E-F27`) | Snapshot is ~3 months stale |

**F-F58 — The pattern is consistent: documents describe intent, code describes reality.** The plan must treat `CODE`/`ROUTES`/`SCHEMA` as truth, cite the contradiction, and never silently "fix" a source doc in `docs/source/` (`docs/source/README.md` rule 2).

---

## 9. Findings summary

| # | Finding | Why it matters |
|---|---|---|
| F-F1–F-F5 | Pinned stack; 150 operations; deployment assets but no pipeline | Upgrade and release risk |
| F-F6–F-F18 | 22 tables; two conversation/payment models; no job/progress/department | Data model gaps block Waves 2–3 and coordinator scoping |
| F-F19–F-F27 | 14 linear migrations; create_all fallback; seed has 2 users, 12 tasks, 75 FAQs | Drift and non-reproducible demos |
| F-F28–F-F35 | 33 scripts, 2 pytest suites, 5 benchmarks, 1 invalid Playwright spec, no CI | Quality gates are aspirational |
| F-F36–F-F43 | Health probes everything; Sentry/logging/metrics gaps; no deployment runbook | Operability is manual |
| F-F44–F-F52 | JWT/Razorpay defaults; CORS LAN IP; SQL echo; pool; file types; retention | Security/config debt |
| F-F53–F-F56 | No measured baseline or probe harness | `PERF` targets cannot be verified yet |
| F-F57 | Source docs are stale in 15+ places | Agents must not trust prose over code |

---

## 10. Gaps — what the sources do NOT provide

- **F-G1 — No deployment target or environment contract.** Local Windows dev is documented; production is not.
- **F-G2 — No CI/CD or release process.**
- **F-G3 — No migration runbook for production** (backup, rollback, multi-row `alembic_version`).
- **F-G4 — No isolated test database or factories.**
- **F-G5 — No performance harness or committed baseline.**
- **F-G6 — No observability stack** (Sentry/metrics/tracing/log shipping).
- **F-G7 — No data retention, backup or restore policy.**
- **F-G8 — No seed for mentor/coordinator/sysadmin or volume data.**
- **F-G9 — No accessibility/responsive test matrix.**

## 11. Open questions

| ID | Question | Resolution |
|---|---|---|
| F-Q1 | What is the production deployment target? | Document Docker/K8s as the supported path; no cloud-specific work this phase (PLAN A-34) |
| F-Q2 | Is CI in scope? | Yes: a minimal GitHub Actions gate (lint, pytest, build) in the hardening wave (PLAN A-35) |
| F-Q3 | How are migrations made safe? | Forward-only, `IF NOT EXISTS`, one revision per group, verify `alembic_version` (PLAN A-36) |
| F-Q4 | What is the merge-blocking test set? | Two pytest suites + import/OpenAPI smoke + frontend lint/build; add query-budget and E2E in hardening (PLAN A-37) |
| F-Q5 | Is Sentry/metrics in scope? | Sentry env-gated + structured logs; no full APM (PLAN A-38) |
| F-Q6 | Which config defaults must fail closed? | JWT secret/expiry, Razorpay test mode, CORS origins (PLAN A-39) |
| F-Q7 | How is PII retained? | No deletion this phase; document retention and mask OCR text where feasible (PLAN A-40) |
| F-Q8 | Which performance numbers are the gate? | `PERF §5` targets, measured by `perf_probe.py` (PLAN A-41) |
| F-Q9 | Who seeds the missing roles? | Add a dev-only seed command for mentor/coordinator/sysadmin, not production data (PLAN A-42) |

These become assumptions A-34…A-42 in `PLAN.md` §3.
