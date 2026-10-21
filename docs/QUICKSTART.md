# Saarthi — Quickstart

## Dev Setup (5 min)

```powershell
# Backend
cd backend
python -m venv venv; .\venv\Scripts\Activate.ps1
pip install -r requirements.txt   # includes reportlab (required by payments)
python -m app.seed
ollama pull nomic-embed-text      # REQUIRED — RAG embeddings (chat models are rejected)
uvicorn app.main:app --reload --port 8000
# → http://localhost:8000/docs

# Frontend
cd frontend
npm install
npm run dev
# → http://localhost:3000
```

**Prerequisites:** PostgreSQL (DB: `saarthi`), Ollama (`nomic-embed-text` for embeddings, `glm-ocr:q8_0` + `qwen2.5:1.5b` for document OCR/extraction, `qwen3.5:4b` for chat, `qwen3-vl:4b` for vision fallback).

## Docker (production-like)

```powershell
docker-compose -f backend\deployment\docker\docker-compose.yml up -d
```

## Login Credentials

After `python -m app.seed`:
- **Admin:** `admin@saarthi.dev` / `Admin@123`
- **Student:** `student@saarthi.dev` / `Student@123`
- Or register at `http://localhost:3000/signup` (enforces 8–16 chars, 1 uppercase, 1 number, 1 special symbol)

## Key Commands

| Task | Command |
|------|---------|
| Lint backend | `cd backend; ruff check .` |
| Lint frontend | `cd frontend; npm run lint` |
| Test agents | `cd backend; pytest test_agents.py -v` |
| Test API | `cd backend; pytest test_api.py -v` |
| Seed DB | `cd backend; python -m app.seed` |

## Architecture

- **No LLM in agents** — deterministic keyword/regex routing. Ollama used for embeddings (`nomic-embed-text`) and document extraction.
- **LangGraph:** `supervisor` → 7 agents → `END`. `admission_verification` loops back for multi-turn interviews.
- **AgentState:** 54-field TypedDict. Adding fields = update `state.py` + `graph.py:run_agent()`. Bump `GRAPH_BUILD_ID` on topology changes.
- **Doc pipeline:** Upload → Quality Gate → **Tier 0 Text Layer:** PyMuPDF (born-digital PDFs, no OCR) → **Tier 1 Primary:** GLM-OCR (`glm-ocr:q8_0`) + Qwen 2.5 (`qwen2.5:1.5b`) → **Tier 2 Fallback:** PaddleOCR (CPU) + Layout-aware Regex → Normalization → Schema Mapping → 3-Stage Validation → Merge → Auto-fill.
- **Three-tier OCR:** Tier 0 reads a born-digital PDF's own text layer (≈40ms, no model calls) — all bundled `backend/test pdf/` fixtures are scans, so it never fires there. Tier 1 GLM-OCR + Qwen 2.5 is primary. Tier 2 PaddleOCR (`paddlepaddle==2.6.2`, CPU-only) is the offline fallback when Ollama is unavailable or confidence is low.
- **Two-step verification:** Mentor "accept" records review notes without changing status; Admin verify endpoint marks `VERIFIED`.
- **17 routers** under `/api/v1`, all async + JWT-protected.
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
- Ollama models: `nomic-embed-text` (embeddings), `glm-ocr:q8_0` (OCR perception), `qwen2.5:1.5b` (extraction LLM), `qwen3.5:4b` (chat), `qwen3-vl:4b` (vision)
- JWT secret: **must change in production**
