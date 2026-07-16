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

**Prerequisites:** PostgreSQL with `saarthi` database. Ollama with `gemma4:e2b` (override via `.env`).

## Testing

Tests are standalone scripts in `backend/` root (no `tests/` directory):
```powershell
cd backend
pytest test_api.py -v           # API integration tests
pytest test_agents.py -v        # Agent + sanitizer tests
# etc.
```

Test conventions: sync functions prefixed `_test_` (run in `run_sync()`), async ones in `run_async()`. No fixtures, no conftest.

Linting: `ruff check .` (backend), `npm run lint` (frontend).

## Architecture

- **No LLM in agents** — all agents are deterministic (keyword/regex/DB queries). Ollama is used only for embeddings + vision OCR.
- **LangGraph structure:** `supervisor` → intent-based routing → 7 specialized nodes → `END`. `admission_verification` has multi-turn loop back to `supervisor`.
- **AgentState** is a TypedDict with 43 fields. When adding fields, update BOTH `state.py` AND `graph.py:run_agent()` initializer. Bump `GRAPH_BUILD_ID` when graph topology changes.
- **Input sanitizer** is wired in `graph.py:run_agent()` — applies to all incoming messages automatically.
- **Document pipeline:** Upload → `UPLOADED` (no OCR on upload). User clicks "Start Extraction" → OCR → classify → extract → `EXTRACTION_COMPLETED`. Admin verifies → `VERIFIED`/`REJECTED`.
- **23 test files** in `backend/` root (`test_*.py`). Not all are maintained — `test_agents.py` and `test_api.py` are the active ones.
- **OCR decision:** PaddleOCR only (Tesseract and VLM tiers dropped). Conf < 0.5 → admin review.
- **Rate limiter:** In-memory (200 req/60s), resets on restart. NOT Redis-backed.
- **DB init:** Hybrid — tries Alembic migrations, falls back to `SQLModel.metadata.create_all`. RBAC seeded on startup.
- **14 routers** registered in `main.py` under `/api/v1`. All async + JWT-protected.
- **Messaging (Phase 11):** Conversation-based real-time messaging via Socket.IO (`/ws`). Models: `MessageConversation`, `ConversationParticipant`, `Message`. Service layer in `services/message_service.py` with role-based auth in `services/authorization_service.py`. Socket events: `new_message`, `messages_read`, `conversation_updated`, `typing_start/stop`. Frontend at `/messages` with two-panel layout. REST endpoints at `/api/v1/messages/*`.

## Framework Quirks

- **pydantic < 2.9** — pinned at `2.8.2` because SQLModel 0.0.22 breaks on `default_factory` in 2.9+.
- **SQLAlchemy pinned at 2.0.22** — newer versions break SQLModel 0.0.22 `default_factory`.
- **chromadb >= 1.5,<2** — 0.5.x has no cp312 win_amd64 wheel (needs MSVC build tools).
- **Next.js 16.2.6** — breaking changes from 14/15. Read `node_modules/next/dist/docs/` before writing frontend code. See `frontend/AGENTS.md`.
- **JWT default expiry:** 60000 min (~42 days). Change to 60 for production.

## Config

All env vars in `backend/app/config.py` with defaults. `.env` file overrides. Key differences from defaults:
- DB: `postgres:root` (not `postgres:postgres`) — set in `.env`
- Docker DB: `saarthi_user:saarthi_password@postgres:5432/saarthi_db`
- Ollama: `gemma4:e2b` for all models (set in `.env`)
- `JWT_SECRET_KEY` dev placeholder — **must change in production**

## Project Structure

```
saarthi/
├── backend/
│   ├── app/
│   │   ├── agents/        # LangGraph (10 files): graph.py, state.py, supervisor.py, 7 agents
│   │   ├── routers/       # 14 FastAPI routers
│   │   ├── services/      # 16+ business logic modules
│   │   ├── models/        # 13 SQLModel ORM tables
│   │   ├── schemas/       # Pydantic request/response models
│   │   ├── socket/        # Socket.IO manager (manager.py)
│   │   └── middleware/    # Auth (JWT), rate limiting, request logging
│   ├── deployment/docker/ # Dockerfile + docker-compose.yml
│   └── test_*.py          # 23 standalone test scripts
├── frontend/              # Next.js 16.2.6 + TailwindCSS + Radix UI
│   ├── app/               # 33 pages
│   ├── components/        # AppShell + 15 UI primitives
│   ├── lib/               # api.js, auth.js, socket.js
│   └── AGENTS.md          # frontend-specific caveats
└── docs/                  # Task tracking, audit reports
```

## Task Tracking

Full per-person task list in `docs/PROJECT_TASKS_AND_PROGRESS.md`:
- **Vishank** — agents & graph
- **Shubham** — services & data
- **Chetan** — frontend & deployment
