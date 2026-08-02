# Saarthi — Agent Instructions

## Quick Start

```powershell
# Backend (Python 3.11+, PostgreSQL, Ollama)
cd backend
python -m venv venv; .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.seed    # creates tables + default tasks + admin user
uvicorn app.main:app --reload --port 8000

# Frontend (Node 18+, Next.js 16.2.6)
cd frontend
npm install
npm run dev            # API proxy: /api/v1/* → localhost:8000 (next.config.mjs)
```

Admin: `admin@saarthi.dev` / `admin123`. Student: `student@saarthi.dev` / `student123` (both seeded in `backend/app/seed.py`).

## Testing

**Backend** — standalone scripts in `backend/` root (no `tests/` dir, 24+ files):
```powershell
cd backend
pytest test_api.py -v           # API integration tests
pytest test_agents.py -v        # Agent + sanitizer tests
```
Conventions: sync test functions prefixed `_test_` (run in `run_sync()`), async in `run_async()`. No fixtures, no conftest.

Lint: `ruff check .` (backend), `npm run lint` (frontend — ESLint 9).

## Architecture

### Backend (`backend/`)
- **FastAPI** + **SQLModel 0.0.22** (== sqlalchemy 2.0.22, pydantic 2.8.2 — newer break `default_factory`).
- **15 routers** under `/api/v1`, all async + JWT-protected. Routers listed in `main.py:21`.
- **LangGraph** (`app/agents/`): 8 nodes — supervisor, greeting, faq, task, admission, admission_verification, escalation, document_verification. `admission_verification` has multi-turn loop back to supervisor. `AgentState` TypedDict ~54 fields — update BOTH `state.py` AND `graph.py:run_agent()` initializer (they can drift; the two MUST match).
- **No LLM in agents** — all deterministic (keyword/regex/DB queries). Ollama used only for embeddings (nomic-embed-text) + vision OCR.
- **Socket.IO** (`/ws`): Token-based auth, rooms per user (`user:{id}`).
- **Document states**: `UPLOADED` → `PROCESSING` → `EXTRACTION_COMPLETED` / `FAILED` → `VERIFIED` / `REJECTED`.
- **Rate limiter**: In-memory 200 req/60s (`main.py:191`), resets on restart.
- **Global exception handler** (`main.py:156`): logs traceback, returns 500 with detail only when `APP_ENV=development`.
- **Image quality gate** (`app/services/ocr/image_quality.py`): enforced on upload for images. Thresholds marked `TODO_CALIBRATE` — currently rejects many real scans.
- **Merge endpoint** `POST /api/v1/merge`: Stateless, takes per-doc extraction JSONs, returns unified profile.
- **Profile → application** `POST /api/v1/admission/apply-profile`: fills step-3 profile into `AdmissionApplication` **fill-if-empty only** (never clobbers manual edits); aadhaar masked `XXXX-XXXX-<last4>`; wired to "Save to Application Form" button in `frontend/app/documents/page.js`.
- **Startup** (`main.py:38-83`): lifespan seeds knowledge base and auto-resets/rebuilds the vector store if empty.

### Frontend (`frontend/`)
- **Next.js 16.2.6** — breaking changes from 14/15. See `frontend/AGENTS.md` (dead CSS modules) and `node_modules/next/dist/docs/` before writing frontend code.
- App router, shadcn/ui, Tailwind CSS.

## Framework Quirks
- **protobuf pinned at 3.20.2** — newer versions break PaddleOCR. `os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"]="python"` must be set BEFORE all imports (done in `main.py:11`, `ocr_service.py:16`).
- **pydantic < 2.9, SQLAlchemy 2.0.22** — SQLModel 0.0.22 breaks on `default_factory` with newer versions.
- **PaddleOCR runs on CPU only** (Windows GPU builds incompatible/inoperable). `paddlepaddle==2.6.2` + `paddleocr==2.8.1`.
- **setuptools** required for PaddlePaddle 2.x on Windows (not bundled in Python 3.12+ venvs).
- **JWT default expiry:** 60000 min (~42 days). Change to 60 for production.

## Config
- `backend/app/config.py` — all env vars with defaults. `.env` overrides.
- DB: `postgres:postgres@localhost:5432/saarthi` (`.env` overrides to `postgres:root`).
- Ollama: defaults `gemma4:e2b` (text), `qwen3-vl:4b` (vision).
- Docker DB: `saarthi_user:saarthi_password@postgres:5432/saarthi_db`.
