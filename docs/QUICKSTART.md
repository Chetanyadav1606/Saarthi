# Saarthi — Quickstart

## Dev Setup (5 min)

```powershell
# Backend
cd backend
python -m venv venv; .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload --port 8000
# → http://localhost:8000/docs

# Frontend
cd frontend
npm install
npm run dev
# → http://localhost:3000
```

**Prerequisites:** PostgreSQL (DB: `saarthi`), Ollama (`gemma4:e2b`).

## Docker (production-like)

```powershell
docker-compose -f backend\deployment\docker\docker-compose.yml up -d
```

## Login Credentials

After `python -m app.seed`:
- **Admin:** `admin@saarthi.dev` / `admin123`
- **Student:** `student@saarthi.dev` / `student123`
- Or register at `http://localhost:3000/signup`

## Key Commands

| Task | Command |
|------|---------|
| Lint backend | `cd backend; ruff check .` |
| Lint frontend | `cd frontend; npm run lint` |
| Test agents | `cd backend; pytest test_agents.py -v` |
| Test API | `cd backend; pytest test_api.py -v` |
| Seed DB | `cd backend; python -m app.seed` |

## Architecture

- **No LLM in agents** — deterministic keyword/regex routing. Ollama only for embeddings.
- **LangGraph:** `supervisor` → 7 agents → `END`. `admission_verification` loops back for multi-turn interviews.
- **AgentState:** 54-field TypedDict. Adding fields = update `state.py` + `graph.py:run_agent()`. Bump `GRAPH_BUILD_ID` on topology changes.
- **Doc pipeline:** Upload → Quality Gate → PaddleOCR → Regex Extraction → Normalization → 3-Stage Validation → Merge → Auto-fill. No VLM/LLM involved.
- **PaddleOCR only** (no Tesseract, no VLM). CPU, `paddlepaddle==2.6.2`. Conf < 0.5 → admin review.
- **15 routers** under `/api/v1`, all async + JWT.
- **6 services subdirs**: `ocr/`, `extraction/`, `core/`, `admission/`, `auth/`, `conversation/`, `knowledge/`.

## Framework Quirks

- pydantic **2.8.2** (not 2.9+) — SQLModel 0.0.22 breaks on 2.9+
- SQLAlchemy **2.0.22** — newer versions break SQLModel `default_factory`
- chromadb **>=1.5,<2** — 0.5.x has no cp312 win_amd64 wheel
- Next.js **16.2.6** — breaking changes from 14/15. See `frontend/AGENTS.md`
- JWT default: **60000 min** (~42 days). Change to 60 for production.

## Config

Env vars in `backend/app/config.py` with `.env` override. Key differences from defaults:
- DB: `postgres:root` (local), `saarthi_user:saarthi_password` (Docker)
- Ollama model: `gemma4:e2b`
- JWT secret: **must change in production**
