# Saarthi — Agent Instructions

## Quick Start

```powershell
# Backend (Python 3.11+, PostgreSQL, Ollama)
cd backend
python -m venv venv; .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.seed    # creates tables + default tasks + admin/student users
uvicorn app.main:app --reload --port 8000

# Frontend (Node 18+, Next.js 16.2.6)
cd frontend
npm install
npm run dev            # API proxy: /api/v1/* → localhost:8000 (next.config.mjs)
```

Admin: `admin@saarthi.dev` / `admin123`. Student: `student@saarthi.dev` / `student123` (both seeded in `backend/app/seed.py`).

## Testing

**Backend** — standalone scripts in `backend/` root (no `tests/` dir, no fixtures/conftest). They are NOT pytest suites:
```powershell
cd backend
python test_agents.py -v   # agent + sanitizer tests (run_sync()/run_async())
```
- `test_agents.py` functions are prefixed `_test_`, so `pytest test_agents.py` collects **0 tests** — pytest is the wrong runner; use `python test_agents.py`.
- `test_api.py` is a stub (`print("Testing...")`), not an integration suite.
- Scripts require a reachable PostgreSQL (see `app/config.py` `DATABASE_URL`).

**Lint**
- Backend: `ruff check <files you changed>` — the repo baseline is NOT clean (`ruff check .` reports ~170 errors, mostly `app/services/ocr/paddle_regex_extractor.py` + old test scripts). Don't run full-repo ruff as a gate.
- Frontend: `npm run lint` (ESLint 9) — passes with pre-existing warnings.

## Architecture

### Backend (`backend/`)
- **FastAPI** + **SQLModel 0.0.22** (== sqlalchemy 2.0.22, pydantic 2.8.2 — newer break `default_factory`).
- **16 routers** under `/api/v1`, all async + JWT-protected: admin, admission, auth, chat, coordinator, documents, knowledge, mentor, merge, messages, notifications, roles, sysadmin, tasks, tickets, users.
- **LangGraph** (`app/agents/`): 8 nodes — supervisor, greeting, faq, task, admission, admission_verification, escalation, document_verification. `admission_verification` has a multi-turn loop back to supervisor. `AgentState` TypedDict ~54 fields — update BOTH `state.py` AND `graph.py:run_agent()` initializer (they can drift; the two MUST match).
- **No LLM in agents** — all deterministic (keyword/regex/DB queries). Ollama used only for embeddings (nomic-embed-text) + vision OCR.
- **Socket.IO** (`/ws`, wired in `main.py` as `socketio.ASGIApp`): token-based auth, rooms per user (`user:{id}`).
- **Document states**: `UPLOADED` → `PROCESSING` → `EXTRACTION_COMPLETED` / `FAILED` → `VERIFIED` / `REJECTED`.
- **Rate limiter**: in-memory `RateLimitMiddleware` 200 req/60s (`main.py`), resets on restart.
- **Global exception handler** (`main.py`): logs traceback, returns 500 with detail only when `APP_ENV=development`.
- **Image quality gate** (`app/services/ocr/image_quality.py`): enforced on image upload; thresholds marked `TODO_CALIBRATE` — currently rejects many real scans.
- **Merge endpoint** `POST /api/v1/merge`: stateless, takes per-doc extraction JSONs, returns unified profile.
- **Profile → application** `POST /api/v1/admission/apply-profile`: fills step-3 profile into `AdmissionApplication` **fill-if-empty only** (never clobbers manual edits); aadhaar masked `XXXX-XXXX-<last4>`.
- **Startup** (`main.py` lifespan): seeds knowledge base, auto-resets/rebuilds vector store if empty.

### Frontend (`frontend/`)
- **Next.js 16.2.6** — breaking changes from 14/15. See `frontend/AGENTS.md` (dead CSS modules) and `node_modules/next/dist/docs/` before writing frontend code.
- App router, shadcn/ui, Tailwind CSS.
- **`@/*` alias maps to the repo ROOT, not `app/`** (`jsconfig.json`: `"@/*": ["./*"]`). So `@/components/AppShell` = `frontend/components/AppShell.js`. Never create duplicate components under `frontend/app/components/` — they'd be dead code. The live shell is `frontend/components/AppShell.js` (auth + RBAC redirect via `lib/roles.js`) + `frontend/components/Sidebar.js` (per-role menu in `NAV_CONFIG`).
- **Sidebar active-state logic** (`components/Sidebar.js`): single-winner longest-prefix match — `pathname === href || pathname.startsWith(href + '/')`, with `/` exact-only. Do NOT regress to bare `pathname.startsWith(href)`; it false-matches `/mentor` (Dashboard) on every `/mentor/*` page.
- **OneDrive path breaks the Next.js file watcher**: brand-new routes/files can 404 until you touch the file (`(Get-Item $f).LastWriteTime = Get-Date`) or restart `npm run dev`. Stale chunks can also serve old code — hard-refresh after frontend edits.
- **Theme colors**: `tailwind.config.js` maps `primary`/`accent`/etc. to `hsl(var(--primary))`; the HSL triplets live in `app/globals.css` (`:root` + `.dark`). `app/design_tokens.css` defines an unused `--color-*` scheme — don't extend it; put tokens in `globals.css`.

## Framework Quirks
- **protobuf pinned at 3.20.2** — newer versions break PaddleOCR. `os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"]="python"` must be set BEFORE all imports (done in `main.py:11`, `ocr_service.py:14`).
- **pydantic < 2.9, SQLAlchemy 2.0.22** — SQLModel 0.0.22 breaks on `default_factory` with newer versions.
- **PaddleOCR runs on CPU only** (Windows GPU builds incompatible/inoperable). `paddlepaddle==2.6.2` + `paddleocr==2.8.1`.
- **setuptools** required for PaddlePaddle 2.x on Windows (not bundled in Python 3.12+ venvs).
- **JWT default expiry:** 60000 min (~42 days). Change to 60 for production.

## Config
- `backend/app/config.py` — all env vars with defaults. `.env` overrides.
- DB: `postgres:postgres@localhost:5432/saarthi` (`.env` overrides to `postgres:root`).
- Ollama: defaults `gemma4:e2b` (text), `qwen3-vl:4b` (vision).
- Docker DB: `saarthi_user:saarthi_password@postgres:5432/saarthi_db`.
