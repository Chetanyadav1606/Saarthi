# Saarthi — Agent Instructions

## Project Structure

```
saarthi/                  # Root — Python 3.11+, PostgreSQL 15+, Node 18+
├── backend/              # FastAPI + LangGraph + SQLModel + ChromaDB
│   ├── app/
│   │   ├── agents/       # LangGraph multi-agent system (10 files)
│   │   │   ├── graph.py          # StateGraph builder + run_agent() entrypoint
│   │   │   ├── state.py          # AgentState TypedDict (50+ fields)
│   │   │   ├── supervisor.py     # Intent classifier (keyword/regex, NO LLM)
│   │   │   ├── faq_agent.py      # RAG-based FAQ answering
│   │   │   ├── task_agent.py     # Onboarding task management
│   │   │   ├── admission_agent.py # Admission form co-pilot (regex-based)
│   │   │   ├── document_verification_agent.py  # Doc checklist + status
│   │   │   ├── escalation_agent.py # Support ticket creation
│   │   │   └── greeting_handler.py  # Greeting/thanks/goodbye responses
│   │   ├── routers/      # 14 FastAPI routers (auth, chat, admin, etc.)
│   │   ├── services/     # 16 business logic modules
│   │   ├── models/       # 13 SQLModel ORM tables
│   │   └── middleware/   # Auth (JWT), rate limiting, request logging
│   └── requirements.txt
├── frontend/             # Next.js 16.2.6 + TailwindCSS + Radix UI
│   ├── app/              # Pages: login, dashboard, chat, documents, admin, etc.
│   └── lib/              # api.js (fetch wrapper + JWT refresh), auth.js (context)
└── docs/                 # Audit reports, implementation plans, task tracking
```

## CRITICAL BUGS (Fix before touching anything else)

These will cause silent failures or incorrect behavior:

1. **`user_id` vs `student_id` mismatch** — AgentState TypedDict defines `student_id`, but 4 agents read `state.get("user_id")` which always returns `""`:
   - `admission_agent.py:121`
   - `task_agent.py:161`
   - `escalation_agent.py:24`
   - `document_verification_agent.py:205`

2. **Escalation tickets never persisted** — `escalation_agent.py` creates a `SupportTicket` object but never calls `session.add()` or `session.commit()`.

3. **Silent `except: pass`** — `rag_service.py:201,347` swallow all exceptions without logging.

4. **Hardcoded column index `r[8]`** — `rag_service.py:138-145` accesses `r[8]` by positional index. Will silently break on schema changes.

5. **Deprecated Ollama endpoint** — `vector_store.py:62` uses `/api/embeddings` (old); should be `/api/embed`.

6. **Pseudo-streaming** — `rag_service.py:370-382` collects full answer then yields once, not token-by-token.

## How to Run

### Backend
```powershell
cd backend
python -m venv venv; .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Requires PostgreSQL running with database "saarthi"
# Requires Ollama running with llama3:8b, nomic-embed-text, llama3.2-vision
python -m app.seed       # Creates tables + default tasks + admin user
uvicorn app.main:app --reload --port 8000
# API docs: http://localhost:8000/docs
```

### Frontend
```powershell
cd frontend
npm install
npm run dev              # http://localhost:3000
# API proxy: /api/v1/* → http://localhost:8000/api/v1/* (configured in next.config.mjs)
```

### Docker
```powershell
docker-compose -f backend/deployment/docker/docker-compose.yml up -d
```

## Testing

Tests are **standalone scripts** in `backend/` root (no `tests/` dir, no pytest.ini):
```powershell
cd backend
pytest test_api.py -v
pytest test_ocr.py -v
# etc.
```
No frontend tests configured. Linting: `ruff check .` (backend), `npm run lint` (frontend).

## Key Architecture Facts

- **No LLM in agent system** — All agents are deterministic (keyword/regex/DB). Ollama is used only for embeddings + vision OCR fallback.
- **AgentState**: LangGraph TypedDict with 50+ fields. When adding new fields, update both `state.py` AND `graph.py:run_agent()` initializer.
- **Document pipeline**: Upload → UPLOADED (no OCR). User clicks "Start Extraction" → OCR → classify → extract → EXTRACTION_COMPLETED. Admin manually verifies → VERIFIED/REJECTED.
- **14 routers** registered in `main.py` under `/api/v1`. All async. All JWT-protected.
- **Rate limiter**: In-memory, 200 req/60s, resets on restart. NOT Redis-backed.
- **DB init**: Hybrid — tries Alembic migrations, falls back to `SQLModel.metadata.create_all`. RBAC seeded on startup.
- **JWT default**: 60000 min expiry (~41 days). Intentionally wrong for dev. Change to 60 for production.

## Team Task Assignments

From `docs/PROJECT_TASKS_AND_PROGRESS.md`:
- **Vishank** — Backend agents & graph (18 tasks: fix user_id bugs, structured interview agent, multi-turn LangGraph, supervisor enhancements)
- **Shubham** — Backend services & data (29 tasks: image quality gate, PaddleOCR, cross-verifier, duplicate detector, RAG fixes, audit service)
- **Chetan** — Frontend & deployment (23 tasks: payment page, verification UI, admin queue, Docker fixes, JWT cookies, rate limiter, CI/CD)

## Frontend Caveats

This project uses **Next.js 16.2.6** which has breaking changes from 14/15. Read `node_modules/next/dist/docs/` before writing frontend code. See `frontend/AGENTS.md`.

## Config

All env vars in `backend/app/config.py` with defaults. `.env` file overrides. Key settings:
- `DATABASE_URL` — Docker uses `saarthi_user:saarthi_password@postgres:5432/saarthi_db` (different from local default)
- `CHROMA_PERSIST_DIR` — uses relative path `./chroma_data` (breaks in Docker without volume)
- `OLLAMA_BASE_URL` — Docker: `http://ollama:11434`

## Task Tracking

Full task list with per-person assignment in `docs/PROJECT_TASKS_AND_PROGRESS.md`. Phases:
- Phase 0: Critical bug fixes (Vishank + Shubham + Chetan)
- Phase 1: Image quality + type gate (Shubham)
- Phase 2: PaddleOCR tier (Shubham)
- Phase 3: Structured interview agent (Vishank + Chetan)
- Phase 4: Cross-verification + auto-fill (Shubham + Vishank + Chetan)
- Phase 5: Explainability + payment (Chetan)
- Phase 6: Security hardening (Chetan)
- Phase 7: Tests + CI/CD (all)
