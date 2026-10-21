# Saarthi — Smart Student Onboarding Agent

> An AI-powered, multi-agent student onboarding system for engineering colleges.

## Project Structure

```
Saarthi/
├── backend/              # FastAPI + SQLModel + PostgreSQL
│   ├── app/
│   │   ├── main.py       # App entry + middleware + Socket.IO mount
│   │   ├── config.py     # Pydantic Settings (env vars)
│   │   ├── database.py   # Async engine + session factory
│   │   ├── seed.py       # DB seeder
│   │   ├── models/       # 15 SQLModel ORM tables
│   │   ├── schemas/      # Pydantic request/response DTOs
│   │   ├── routers/      # 17 API route handlers
│   │   ├── services/     # 16+ business logic modules
│   │   ├── agents/       # LangGraph layer
│   │   ├── socket/       # Socket.IO real-time manager
│   │   └── middleware/   # JWT auth, rate limiter, logging
│   ├── requirements.txt
│   └── .env.example
└── frontend/             # Next.js 16.2.6 + TailwindCSS
    ├── app/              # 33 pages
    ├── components/       # UI primitives + AppShell
    ├── lib/              # api.js, auth.js, socket.js
    └── package.json
```

## Quick Start

```powershell
# Backend
cd backend
python -m venv venv; .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev
```

**Prerequisites:** PostgreSQL (DB: `saarthi`), Ollama (`nomic-embed-text` for embeddings, `glm-ocr:q8_0` + `qwen2.5:1.5b` for document OCR, `qwen3.5:4b` for chat, `qwen3-vl:4b` for vision fallback).

## API Endpoints

### Auth
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/google` | Google OAuth login |
| POST | `/api/v1/auth/register` | Email registration (8–16 chars, uppercase, number, special char) |
| POST | `/api/v1/auth/login` | Email login (8–16 chars, uppercase, number, special char) |
| POST | `/api/v1/auth/forgot-password` | Request password reset token |
| POST | `/api/v1/auth/reset-password` | Reset password using token |
| POST | `/api/v1/auth/refresh` | Refresh access token |
| GET | `/api/v1/auth/me` | Current user profile |

### Chat
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/chat/` | Multi-agent chat |
| POST | `/api/v1/chat/direct` | Direct RAG (bypass agents) |
| GET | `/api/v1/chat/health` | System health |

### Documents
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/documents/upload` | Upload document |
| POST | `/api/v1/documents/{id}/process-ocr` | Trigger three-tier extraction (PyMuPDF text layer → GLM-OCR + Qwen 2.5 → PaddleOCR fallback) |
| GET | `/api/v1/documents/my-documents` | My documents |
| GET | `/api/v1/documents/checklist?category=` | Document checklist by admission category |
| POST | `/api/v1/documents/{id}/change-type` | Manually change document type |
| POST | `/api/v1/merge` | Merge extracted fields into unified profile |

**35 supported doc types** across academic, entrance exam, identity, category, and other groups.
**6 admission categories** — `general`, `obc`, `sc_st`, `ews`, `lateral`, `nri` — each with a tailored required-document list (10–15 per category).

### Messages
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/messages/conversations` | List conversations |
| GET | `/api/v1/messages/conversations/{id}` | Get messages (paginated) |
| POST | `/api/v1/messages/` | Send message |
| PATCH | `/api/v1/messages/conversations/{id}/read` | Mark as read |
| GET | `/api/v1/messages/unread-count` | Unread count |
| GET | `/api/v1/messages/contacts` | Valid contacts |

### Admission
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/admission/application` | Get application |
| PATCH | `/api/v1/admission/application` | Update application |
| POST | `/api/v1/admission/auto-fill` | Auto-fill from docs |
| POST | `/api/v1/admission/apply-profile` | Apply unified profile (fill-if-empty) |
| POST | `/api/v1/admission/assistant/chat` | Interview assistant |

### Payments
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/payments/create-order` | Create Razorpay payment order |
| POST | `/api/v1/payments/verify` | Verify payment signature and mark fee paid |
| GET | `/api/v1/payments/history` | User payment receipts & status |

### Tasks
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/tasks/my-tasks` | My tasks |
| GET | `/api/v1/tasks/my-progress` | Progress summary |

### Knowledge
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/knowledge/entries` | List entries |
| POST | `/api/v1/knowledge/entries` | Create entry (admin) |

### Admin
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/admin/dashboard` | Dashboard stats |
| GET | `/api/v1/admin/applications` | Application list |
| GET | `/api/v1/admin/users` | User list |
| GET | `/api/v1/admin/mentors` | Mentor list |
| POST | `/api/v1/admin/mentors/assign` | Assign mentor |

### Socket.IO (`/ws`)
| Event | Description |
|-------|-------------|
| `new_message` | Real-time message received |
| `messages_read` | Read receipt |
| `conversation_updated` | Conversation list refresh |
| `typing_start` | Typing indicator |
| `typing_stop` | Typing stopped |

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | FastAPI + SQLModel (async) |
| Database | PostgreSQL + Alembic |
| Auth | JWT + Google OAuth |
| Frontend | Next.js 16.2.6 + TailwindCSS |
| AI Agents | LangGraph (keyword-based intent routing) |
| RAG | ChromaDB + Ollama embeddings |
| OCR | PyMuPDF text layer (Tier 0) → GLM-OCR + Qwen 2.5 (Tier 1) → PaddleOCR (Tier 2) |
| Real-time | python-socketio |
| Container | Docker + Docker Compose |
| Testing | Playwright (Frontend) + Pytest (Backend) |

## Documentation
- **Architecture & Agents:** Read `AGENTS.md` in the root and `frontend/` directory.
- **Future Roadmap:** See `docs/MULTI_TENANT_ISOLATION.md` for our proposed Multi-Tenant PostgreSQL RLS strategy.
