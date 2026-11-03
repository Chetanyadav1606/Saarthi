# Saarthi — Agent Instructions

## Quick Start

```powershell
# Backend (Python 3.11/3.12, PostgreSQL, Ollama)
cd backend
python -m venv venv; .\venv\Scripts\Activate.ps1
pip install -r requirements.txt   # must include reportlab==4.2.5 (payments import fails without it)
python -m app.seed    # creates tables + default tasks + admin/student users
ollama pull nomic-embed-text      # REQUIRED for RAG — see RAG section
uvicorn app.main:app --reload --port 8000

# Frontend (Node 18+, Next.js 16.2.6)
cd frontend
npm install
npm run dev            # API proxy: /api/v1/* → localhost:8000 (next.config.mjs)
```

Seeded: `admin@saarthi.dev` / `Admin@123`, `student@saarthi.dev` / `Student@123`, plus `john@saarthi.dev` (system_admin) — see `backend/app/seed.py`.

## Testing

**Backend** — standalone scripts and pytest suites:
```powershell
cd backend
python test_agents.py -v   # legacy agent + sanitizer tests (run_sync()/run_async())
python test_pymupdf_capability.py   # Tier-0 text-layer/table/DPI capability check (no Ollama, no Paddle)
uv run pytest test_admin_router.py test_sysadmin_router.py -v # Fastapi pytest suites
```
- `test_agents.py` is legacy and not a pytest suite. Don't delete one-off `test_*.py`/`check_*.py` scripts.
- Scripts require a reachable PostgreSQL (see `app/config.py` `DATABASE_URL`).

**Frontend** — Playwright E2E tests:
```powershell
cd frontend
npx playwright test
```

**Lint**
- Backend: `ruff check <files you changed>` — the repo baseline is NOT clean. Don't run full-repo ruff as a gate.
- Frontend: `npm run lint` (ESLint 9) — fix errors in files you touch; pre-existing warnings elsewhere are out of scope.

## Development Methodology & Execution Rules

- **Execution autonomy:** Within an active wave, do **NOT** pause or wait for user approval between individual tasks/stories. Autonomously implement, test, commit, and advance from story to story. Only pause to solicit user approval at the wave exit gate before starting a new wave.
- **Engineering practices:**
  1. **Unit Testing:** Validate utility functions, pure algorithms, and schema transformations in isolation.
  2. **Integration Testing:** Validate router endpoints, database operations, worker queues, and permissions end-to-end against real PostgreSQL state and fixtures.
  3. **Test-Driven Development (TDD):** Define test contracts (happy path, boundary conditions, expected error codes like 400/409/422) first, implement minimal code to satisfy the tests, verify full suite passing, and refactor cleanly.

## Architecture

### Backend (`backend/`)
- **FastAPI** + **SQLModel 0.0.22** (== sqlalchemy 2.0.22, pydantic 2.8.2 — newer break `default_factory`).
- **17 routers** under `/api/v1`, all async + JWT-protected: admin, admission, auth, chat, coordinator, documents, knowledge, mentor, merge, messages, notifications, payments, roles, sysadmin, tasks, tickets, users.
- **LangGraph** (`app/agents/`): 8 nodes — supervisor, greeting, faq, task, admission, admission_verification, escalation, document. `AgentState` TypedDict is 54 fields — update BOTH `state.py` AND `graph.py:run_agent()` initializer (they can drift; the two MUST match).
- **No LLM in agents** — all deterministic (keyword/regex/DB queries). Ollama used for embeddings (`nomic-embed-text`), document perception & extraction (`glm-ocr:q8_0` + `qwen2.5:1.5b`), and vision OCR fallback (`qwen3-vl:4b`).
- **Socket.IO** (`/ws`, wired in `main.py` as `socketio.ASGIApp`): token-based auth, rooms per user (`user:{id}`). NOTE: `app` is wrapped — no `.routes` attr; use TestClient/openapi for route checks.
- **Document states**: `UPLOADED` → `PROCESSING` → `EXTRACTION_COMPLETED` / `FAILED` → `VERIFIED` / `REJECTED`.
- **Asynchronous Document Pipeline**: `POST /documents/start-extraction` returns 202 Accepted. Processing is dispatched to `DocumentJobWorker` with atomic database leasing (`status=RUNNING`, `lease_until`), crash recovery, and real-time Socket.IO progress. Synchronous debug path available at `POST /documents/{id}/process-ocr`.
- **Two-step verification (do NOT regress)**: mentor "accept" records `verification_details.mentor_review` and leaves status untouched — only the admin verify endpoint sets `VERIFIED`. Mentor reject still sets `REJECTED`.
- **Middlewares & Caching**: `RateLimitMiddleware` (atomic Redis sliding window with in-memory TTLCache fallback; exempts health endpoints), `CSRFMiddleware` (Origin/Referer check, fail-closed in production; no double-submit cookies per A-05), `CacheService` (Redis async caching for dashboards/stats with invalidation).
- **Audit logging & Sentry**: `services/core/audit_service.py` + `audit_logs` table; `services/core/logging_service.py` provides `SaarthiJsonFormatter` with automated Bearer, JWT, password & Aadhaar redaction; `services/core/sentry_service.py` env-gated error reporting with PII scrubbing in `before_send`.
- **Multi-Worker Readiness**: Clustered deployment supported with Gunicorn/Uvicorn, Redis rate limiting, shared cache, and DB leasing (`docs/MULTI_WORKER.md`).
- **Auth rules**: public `/auth/register` allowlists `{student, mentor, department_coordinator}` only (403 otherwise) + 8–16 char passwords with uppercase, digit, and special char. Admin/system_admin accounts come from seed or `/sysadmin/users/{id}/role`.
- **Global exception handler** (`main.py`): logs traceback, returns 500 with detail only when `APP_ENV=development`.
- **Merge endpoint** `POST /api/v1/merge`: stateless, takes per-doc extraction JSONs, returns unified profile.
- **Profile → application** `POST /api/v1/admission/apply-profile`: fills step-3 profile into `AdmissionApplication` **fill-if-empty only** (never clobbers manual edits); aadhaar masked `XXXX-XXXX-<last4>`.
- **Startup** (`main.py` lifespan): seeds knowledge base, auto-resets/rebuilds vector store if empty, background warm-up of embedding model.

### Document Processing & OCR Architecture
- **Three-tier extraction pipeline** (`extraction_pipeline.py`):
  - **Tier 0 (Text layer):** `pdf_text_layer.py` + `ocr_service.process_document_digital()`. For born-digital PDFs only — reads the embedded text layer with real bounding boxes and skips OCR entirely (≈40ms, no model calls). Gated on `settings.PDF_TEXT_LAYER_ENABLED`. Falls through when a page has no real text layer (word-count / mean-token-length / alnum-ratio gates, so a scanner footer or a bad embedded OCR layer is NOT mistaken for text) or when fewer than `MIN_TEXT_LAYER_FIELDS` (3) fields come back. This module only *reads* text — it does no rendering. PyMuPDF is also the renderer for the other tiers, called directly (not through this module) at `glm_ocr_service.py:62` (110 dpi), `ocr_service.py:367` (150 dpi, `pdf2image` fallback at 373) and `image_quality.py:152`.
  - **Tier 1 (Primary):** Two-stage VLM/LLM pipeline via `glm_ocr_service.py` — Stage 1 optical perception with `glm-ocr:q8_0` (clamped 1024px) + Stage 2 structured reasoning with `qwen2.5:1.5b` (strict schema, zero-hallucination nulls).
  - **Tier 2 (Fallback):** PaddleOCR (`ocr_service.py`) running CPU-only with layout-aware regex extractor (`paddle_regex_extractor.py`) triggered when GLM-OCR produces insufficient output, low confidence, or errors.
- **All 5 bundled fixtures in `backend/test pdf/` are scans** (0 extractable chars each) — Tier 0 never fires on them. Verify with `python test_pymupdf_capability.py`.
- **Engine Tagging**: Stored in `document.ocr_engine` as `"GLM-OCR + Qwen 2.5"`, `"PaddleOCR + Qwen 2.5"`, or `"PyMuPDF text layer"` (formatted via `_format_engine_name()`). The `+ Qwen 2.5` half of the Paddle tag is a legacy label — `ocr_service.py` makes no LLM call, so a doc can be tagged that way with Ollama down and no Qwen inference having run.
- **Flat→nested mapping is decided by KEY CASING, never by value type** (`_to_schema()` → `_looks_structured()`): regex output is snake_case (`candidate_name`), Qwen output is schema camelCase (`candidateName`). Do NOT test `isinstance(v, (dict, list))` — regex output also has lists (`subjects`) and dicts (`admission`, `place_of_birth`, `address_components`), so that test is always true and silently skips `_flat_to_nested()`, leaving **every** document failing its required-field check.

### RAG (read this before touching anything retrieval-related)
- **Embeddings MUST be `nomic-embed-text`.** Chat/generative models (e.g. `qwen3.5:4b`) are rejected by Ollama's `/api/embeddings` (`this model does not support embeddings`) — every ingest silently fails and Chroma stays empty. Enforced via `.env` `EMBEDDING_MODEL_NAME=nomic-embed-text` (config default matches).
- **Dual store**: PostgreSQL `KnowledgeEntry` (`chroma_id` pointer) + ChromaDB `saarthi_knowledge_base` at `./chroma_data`. Counts MUST match; orphans happen after failed ingests — reset + NULL-out + `re_embed_existing()`.
- **Seeds**: `app/data/default_faqs.py` (30) + `admission_knowledge.py` (45). Ingest via `POST /knowledge/ingest-defaults` or `knowledge_service`.
- **Retrieval-only, no LLM synthesis** — returns stored answers verbatim + `FALLBACK_RESPONSES` on miss. `rag_service.query()` has a bare `except: pass`: Chroma outages surface as canned replies, NOT errors. No minimum-relevance threshold (off-topic queries return low-score sources).
- **Cold start**: first nomic embed takes ~11s; Chroma's client can time out concurrent adds on a cold model. Warm up Ollama before bulk ingest.
- **Diagnostics**: `GET /api/v1/chat/health` (vector status, agent graph) and `GET /api/v1/health` (DB, redis, ollama).

### Alembic (gotchas that have bitten before)
- `alembic upgrade head` can fail on **orphaned revisions** (`Can't locate revision...`) — check `SELECT version_num FROM alembic_version` (the table can hold MULTIPLE rows; scalar reads hide this). Delete orphan rows for deleted migrations; never invent history.
- `init_db` falls back to `create_all` when migrations fail — and `create_all` does NOT add columns to existing tables. Model↔DB drift (e.g. missing `documents.*` columns) must be fixed with `ADD COLUMN IF NOT EXISTS` + a matching migration file.
- New migrations: use `IF NOT EXISTS` DDL so they are re-runnable.

### Frontend (`frontend/`)
- **Next.js 16.2.6** — breaking changes from 14/15. See `frontend/AGENTS.md` (dead CSS modules) and `node_modules/next/dist/docs/` before writing frontend code.
- App router, shadcn/ui, Tailwind CSS.
- **`@/*` alias maps to the repo ROOT, not `app/`** (`jsconfig.json`: `"@/*": ["./*"]`). Never create duplicate components under `frontend/app/components/` — they'd be dead code. The live shell is `frontend/components/AppShell.js` (auth + RBAC redirect via `lib/roles.js`) + `frontend/components/Sidebar.js` (per-role menu in `NAV_CONFIG`).
- **All API calls go through `frontend/lib/api.js`** (`api`, `admin`, `mentor`, `sysadmin`, `rbac`, `knowledge`, `documents`, `tickets`, `messages` namespaces + `getBlob()` for authed downloads). Never use raw `fetch` + `localStorage` tokens in pages (breaks 401-refresh). Socket code is the only exception (needs the raw token).
- **Route guards**: wrap pages with `withStudentRoute` / `withMentorRoute` / `withAdminRoute` / `withSystemAdminRoute` from `lib/protected-route.js`, and keep `ROLE_ROUTES` in `lib/roles.js` in sync when adding/removing pages.
- **Tickets router convention**: static subpaths (`/stats/summary`, `/assigned-to-me`) MUST stay registered above `/{ticket_id}` or they get shadowed.
- **`GET /admin/users/{id}/documents` returns a bare array**, not `{documents: [...]}` — handle both shapes.
- **Sidebar active-state logic** (`components/Sidebar.js:180`): single-winner longest-prefix match — `pathname === href || pathname.startsWith(href + '/')`, with `/` exact-only. Do NOT regress to bare `pathname.startsWith(href)`; it false-matches `/mentor` (Dashboard) on every `/mentor/*` page.
- **OneDrive path breaks the Next.js file watcher**: brand-new routes/files can 404 until you touch the file (`(Get-Item $f).LastWriteTime = Get-Date`) or restart `npm run dev`. Stale chunks can also serve old code — hard-refresh after frontend edits.
- **Theme colors**: `tailwind.config.js` maps `primary`/`accent`/etc. to `hsl(var(--primary))`; the HSL triplets live in `app/globals.css` (`:root` + `.dark`). `app/design_tokens.css` defines an unused `--color-*` scheme — don't extend it; put tokens in `globals.css`.

## Framework Quirks
- **protobuf pinned at 3.20.2** — newer versions break PaddleOCR. `os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"]="python"` must be set BEFORE all imports (done in `main.py:11`, `ocr_service.py:14`).
- **pydantic < 2.9, SQLAlchemy 2.0.22** — SQLModel 0.0.22 breaks on `default_factory` with newer versions.
- **PaddleOCR runs on CPU only** (Windows GPU builds incompatible/inoperable). `paddlepaddle==2.6.2` + `paddleocr==2.8.1`.
- **chromadb >=1.5,<2** — 0.5.x has no cp312 win_amd64 wheel (see `docs/QUICKSTART.md`).
- **setuptools** required for PaddlePaddle 2.x on Windows (not bundled in Python 3.12+ venvs).
- **JWT default expiry:** 60000 min (~42 days). Change to 60 for production.

## Config
- `backend/app/config.py` — all env vars with defaults. `.env` overrides.
- DB: `postgres:root@localhost:5432/saarthi` (config default is `postgres:postgres`; this project's `.env` uses `root`).
- Ollama: this project's `.env` sets `OLLAMA_MODEL=qwen3.5:4b` (chat/generation — NOT embeddings), `qwen3-vl:4b` (vision), `EMBEDDING_MODEL_NAME=nomic-embed-text`.
- Docker DB: `saarthi_user:saarthi_password@postgres:5432/saarthi_db`.
