# Saarthi — Project Brain

## 1. One-Paragraph Summary

**Saarthi** is an AI-powered, multi-agent student onboarding and admission management platform for Indian engineering colleges. It provides a complete ecosystem where engineering aspirants can register, fill admission applications (with AI co-pilot assistance), upload and verify documents (with three-tier extraction: PyMuPDF text layer for born-digital PDFs, GLM-OCR primary, PaddleOCR fallback), track onboarding tasks, chat with an AI assistant (LangGraph-based multi-agent system with FAQ, task, admission, document verification, and escalation agents), make fee payments, get assigned to faculty mentors, and send real-time messages to their mentors via Socket.IO. Administrators, department coordinators, and mentors have role-specific dashboards for managing applications, documents, students, and support tickets. The system uses ChromaDB for RAG-powered FAQ retrieval, three-tier OCR (PyMuPDF text layer → GLM-OCR + Qwen 2.5 primary → PaddleOCR fallback), and LangGraph for agent orchestration — all without requiring external paid APIs.

---

## 2. Tech Stack

| Layer | Technology | Version (from requirements/package.json) |
|-------|-----------|----------------------------------------|
| **Backend Framework** | FastAPI | 0.115.0 |
| **Backend Server** | Uvicorn | 0.32.0 |
| **ORM / Data Layer** | SQLModel + SQLAlchemy | 0.0.22 / 2.0.22 |
| **Database** | PostgreSQL 15+ | (async via asyncpg) |
| **Migrations** | Alembic | 1.14.0 |
| **Frontend Framework** | Next.js | 16.2.6 |
| **Frontend UI** | TailwindCSS + Radix UI + Framer Motion | 3.4.x / various |
| **Authentication** | Google OAuth (google-auth) + JWT (python-jose) + bcrypt (8–16 chars policy) | |
| **AI Agent Framework** | LangGraph | 0.2.76 |
| **Vector DB / RAG** | ChromaDB | >=1.5.0 |
| **Embeddings** | Ollama (`nomic-embed-text` required) | |
| **OCR (Tier 0 Text Layer)** | PyMuPDF (`pymupdf==1.28.0`) — born-digital PDFs only, ≈40ms, no model calls | |
| **OCR (Tier 1 Primary)** | GLM-OCR (`glm-ocr:q8_0`) + Qwen 2.5 (`qwen2.5:1.5b`) | |
| **OCR (Tier 2 Fallback)** | PaddleOCR (`paddlepaddle==2.6.2`, CPU-only) + Regex Extractor | |
| **LLM (Chat & Vision)** | Ollama (`qwen3.5:4b` chat, `qwen3-vl:4b` vision fallback) | |
| **Caching** | Redis | 5.2.0 |
| **File Storage** | Local disk (`./storage/uploads`) or S3 (boto3) | |
| **Email** | SMTP (via aiosmtplib pattern in email_service.py) | |
| **Error Monitoring** | Sentry SDK | 2.14.0 |
| **Real-time** | python-socketio (Socket.IO over ASGI) | 5.11.0 |
| **Payment Gateway** | Razorpay (test/live mode) | |
| **Testing** | pytest + pytest-asyncio + Playwright | |
| **Linting** | Ruff + ESLint 9 | |
| **Deployment** | Docker + Docker Compose + Kubernetes | |
| **Reverse Proxy** | Nginx (with Let's Encrypt SSL) | |
| **Package Manager (Backend)** | pip | |
| **Package Manager (Frontend)** | npm | |

---

## 3. Architecture Overview

```
┌──────────────┐      ┌──────────────────────────────────────────────────────────────┐
│   Browser    │─────▶│                  Nginx (Reverse Proxy)                        │
│  (Next.js)   │      │  /app/* → frontend:3000   /api/v1/* → backend:8000           │
└──────────────┘      └──────────────────────────────────────────────────────────────┘
                              │                              │
                     ┌────────▼────────┐          ┌──────────▼───────────┐
                     │  Next.js App    │          │   FastAPI Backend    │
                     │  (port 3000)    │          │   (port 8000)        │
                     │                 │          │                      │
                     │  Pages:         │          │  Routers (17):       │
                     │  /login         │          │  /auth, /users,      │
                     │  /signup        │          │  /tasks, /documents, │
                     │  /dashboard     │          │  /tickets, /chat,    │
                     │  /admission     │          │  /admission, /admin, │
                     │  /chat          │          │  /mentor, /sysadmin, │
                     │  /admin/*       │          │  /coordinator, /merge│
                     │  /mentor/*      │          │  /payments, /messages│
                     │  /coordinator/* │          │                      │
                     │  /system-admin/*│          │  Services:           │
                     │                 │          │  Auth, GLM-OCR,      │
                     │  Components:    │          │  PaddleOCR, RAG,     │
                     │  AppShell,      │          │  Document Classifier,│
                     │  Sidebar,       │          │  Vector Store,       │
                     │  TopNavbar      │          │  Admission Co-pilot, │
                     └─────────────────┘          │  Task, Email, RBAC   │
                                                  │                      │
                                                  │  LangGraph Agents:   │
                                                  │  Supervisor→FAQ/Task│
                                                  │  →Admission/Doc/Esc │
                                                  └──────┬───┬────┬─────┘
                                                         │   │    │
                    ┌────────────────────────────────────┼───┼────┼──────────────┐
                    │              Data Stores           │   │    │              │
                    │                                    │   │    │              │
                    │  ┌────────────┐  ┌───────────┐    │   │    │              │
                    │  │ PostgreSQL │  │  Redis     │    │   │    │              │
                    │  │ (main DB)  │  │ (cache)    │    │   │    │              │
                    │  └────────────┘  └───────────┘    │   │    │              │
                    │  ┌────────────┐  ┌───────────┐    │   │    │              │
                    │  │ ChromaDB   │  │  Ollama    │◀───┘   │    │              │
                    │  │ (vectors)  │  │ (LLM/OCR)  │        │    │              │
                    │  └────────────┘  └───────────┘        │    │              │
                    │  ┌────────────┐                       │    │              │
                    │  │ Disk (files)│◀──────────────────────┘    │              │
                    │  └────────────┘                            │              │
                    └────────────────────────────────────────────┼──────────────┘
                                                                 │
                                                            ┌────▼────────┐
                                                            │   S3 (opt)  │
                                                            └─────────────┘
```

### Request Flow (typical)

1. **Login**: User authenticates via email/password (validates 8–16 chars & complexity) or Google OAuth → JWT tokens issued
2. **Dashboard**: Frontend routes to role-specific dashboard; API calls include `Authorization: Bearer <token>`
3. **Chat**: Message → FastAPI `/chat/` → LangGraph graph → Supervisor classifies intent → routes to specialized agent → response
4. **Document Upload**: File upload → saved to disk (status=UPLOADED) → user clicks "Start Extraction" → three-tier extraction pipeline (Quality Gate → Tier 0: PyMuPDF text layer for born-digital PDFs → Tier 1: GLM-OCR + Qwen 2.5 → Tier 2 Fallback: PaddleOCR + Regex → schema mapping → 3-stage validation → merge) → status=EXTRACTION_COMPLETED
5. **Admission Co-pilot**: Natural language input → heuristic regex extraction → directly updates DB → response with pipeline percentage
6. **Admin**: Dashboard stats → aggregate counts from PostgreSQL → return JSON

---

## 4. Folder Structure Map

### Backend (`backend/`)

| Folder / File | Responsibility |
|---|---|
| `app/main.py` | FastAPI app entry point, lifespan, middleware, router registration |
| `app/config.py` | Pydantic Settings — all env vars with defaults |
| `app/database.py` | Async SQLModel engine, session factory, `init_db()`, `close_db()` |
| `app/seed.py` | Database seeder — default onboarding tasks + admin user |
| `app/models/` | SQLModel ORM models (15 models in 14 files) |
| `app/models/user.py` | `User` — core user profile with role, admission_status, stage, mentor FK |
| `app/models/admission_application.py` | `AdmissionApplication` — one-per-user admission draft |
| `app/models/document.py` | `Document` — uploaded file metadata, OCR results, verification |
| `app/models/task.py` | `OnboardingTask` (templates) + `UserTask` (per-student assignments) |
| `app/models/ticket.py` | `SupportTicket` — helpdesk tickets (manual + AI-escalated) |
| `app/models/conversation.py` | `Conversation` — chat session tracking for multi-agent |
| `app/models/message.py` | `Message` — conversation-based messaging with message_type, edited_at, deleted_at |
| `app/models/message_conversation.py` | `MessageConversation` — conversation groups (student↔mentor) |
| `app/models/conversation_participant.py` | `ConversationParticipant` — user membership + last_read_message_id |
| `app/models/knowledge.py` | `KnowledgeEntry` — FAQ entries synced with ChromaDB |
| `app/models/role.py` | `Role`, `Permission`, `RolePermission`, `UserRoleLink` — RBAC |
| `app/models/audit_log.py` | `AuditLog` — audit trail (table exists but no integration yet) |
| `app/models/mentor_note.py` | `MentorNote` — mentor notes about students |
| `app/models/password_reset.py` | `PasswordResetToken` — hashed tokens for email password reset |
| `app/routers/` | 14 FastAPI router files, each mapped to a domain |
| `app/routers/auth.py` | `/auth/*` — Google OAuth, email login/register, password reset, refresh |
| `app/routers/users.py` | `/users/*` — profile management |
| `app/routers/tasks.py` | `/tasks/*` — onboarding task templates + user task assignments |
| `app/routers/documents.py` | `/documents/*` — upload, OCR extraction, classification, verification |
| `app/routers/tickets.py` | `/tickets/*` — support ticket CRUD |
| `app/routers/chat.py` | `/chat/*` — multi-agent chat endpoint + direct RAG + streaming |
| `app/routers/admission.py` | `/admission/*` — application CRUD, AI assistant chat, auto-fill |
| `app/routers/admin.py` | `/admin/*` — admin dashboard, app review, user management (~965 lines) |
| `app/routers/mentor.py` | `/mentor/*` — mentor dashboard, students, notes |
| `app/routers/coordinator.py` | `/coordinator/*` — department-level admission management |
| `app/routers/sysadmin.py` | `/sysadmin/*` — system-level admin, RBAC seeding, config |
| `app/routers/roles.py` | `/roles/*` — role/permission listing and assignment |
| `app/routers/knowledge.py` | `/knowledge/*` — FAQ/knowledge base CRUD |
| `app/routers/messages.py` | `/messages/*` — conversations, send, read, contacts, unread-count |
| `app/services/` | 7 service subdirectories organized by domain |
| `app/services/ocr/` | OCR subsystem — PyMuPDF text layer, GLM-OCR, PaddleOCR, regex extraction, image quality |
| `app/services/ocr/pdf_text_layer.py` | Tier 0 — born-digital PDF text layer read + digital/scan verdict |
| `app/services/ocr/ocr_service.py` | PaddleOCR init + process_document() entry point + Tier-0 `process_document_digital()` |
| `app/services/ocr/paddle_regex_extractor.py` | Deterministic regex extraction per doc type |
| `app/services/ocr/image_quality.py` | Quality gate — blur, brightness, contrast, resolution |
| `app/services/extraction/` | Extraction pipeline — schemas, merge, classifier |
| `app/services/extraction/extraction_pipeline.py` | Orchestrates OCR → normalize → validate → confidence |
| `app/services/extraction/extraction_schemas.py` | Per-doc-type field schemas (5 core types) |
| `app/services/extraction/document_merge_service.py` | Merge per-doc extractions → unified profile |
| `app/services/extraction/document_classifier.py` | Classifies documents by text/filename into 35 Indian doc types |
| `app/services/extraction/document_extractor.py` | Legacy regex extractor (backward compat) |
| `app/services/core/rule_validator.py` | 3-stage validation: Identity → Schema → Business |
| `app/socket/` | Socket.IO manager — real-time events, JWT auth, user rooms |
| `app/socket/manager.py` | Socket.IO ASGI server — `new_message`, `typing_start/stop`, `messages_read`, `conversation_updated` |
| `app/services/auth_service.py` | JWT creation/decode, Google OAuth verify, password hashing |
| `app/services/admission_assistant_service.py` | Heuristic/regex-based admission form co-pilot |
| `app/services/rag_service.py` | RAG pipeline — ChromaDB retrieval + fallback responses (no LLM) |
| `app/services/vector_store.py` | ChromaDB wrapper — add/query/delete/update collections |
| `app/services/ollama_service.py` | Stripped to health check + embeddings only |
| `app/services/knowledge_service.py` | Knowledge base CRUD syncing PostgreSQL ↔ ChromaDB |
| `app/services/conversation_service.py` | Conversation CRUD for turn tracking |
| `app/services/rbac_service.py` | Role/permission definitions, seeding, user permission queries |
| `app/services/task_service.py` | Task template and user assignment business logic |
| `app/services/email_service.py` | SMTP email sending for password reset |
| `app/services/password_reset_service.py` | Create/consume password reset tokens |
| `app/services/audit_service.py` | Audit logging (referenced but minimal usage) |
| `app/services/message_service.py` | Conversation CRUD, send/paginate messages, mark read, contacts |
| `app/services/authorization_service.py` | Role-based messaging auth — student→own mentor, mentor→own students + admins, etc. |
| `app/agents/` | LangGraph multi-agent system (7 agents) |
| `app/agents/graph.py` | Graph builder — `StateGraph` with supervisor + 6 agents |
| `app/agents/state.py` | `AgentState` TypedDict — shared state schema |
| `app/agents/supervisor.py` | Intent classification via weighted keyword matching (no LLM) |
| `app/agents/faq_agent.py` | FAQ agent — queries RAG pipeline |
| `app/agents/task_agent.py` | Task agent — checks user task progress |
| `app/agents/admission_agent.py` | Admission copilot agent — delegates to `admission_assistant_service` |
| `app/agents/document_verification_agent.py` | Document check agent |
| `app/agents/escalation_agent.py` | Escalation agent — creates support tickets |
| `app/agents/greeting_handler.py` | Simple greeting responses |
| `app/middleware/auth.py` | JWT verification, role guards: `require_admin`, `require_mentor`, `require_system_admin`, `require_coordinator`, `require_permission` |
| `app/middleware/ratelimit.py` | In-memory rate limiting (100 req/min default, configured to 200/60s in main.py) |
| `app/middleware/logging.py` | Request logging middleware |
| `app/schemas/` | Pydantic request/response DTOs per domain |
| `app/data/` | Static data: `admission_knowledge.py`, `default_faqs.py` |
| `config/settings.py` | Deprecated — re-exports from `app.config` with deprecation warning |
| `alembic/` | Migration scripts (5 migration files) |
| `deployment/docker/` | Dockerfile + docker-compose.yml |
| `deployment/kubernetes/` | k8s-manifest.yaml |
| `deployment/nginx/` | nginx.conf |
| `requirements.txt` | Python dependencies (88 lines, production + dev) |

### Frontend (`frontend/`)

| Folder / File | Responsibility |
|---|---|
| `app/layout.js` | Root layout — wraps `AuthProvider`, `ThemeProvider`, `ToastProvider` |
| `app/page.js` | Landing → redirects to role-specific dashboard or login |
| `app/globals.css` | TailwindCSS base styles |
| `app/login/`, `app/signup/`, `app/forgot-password/`, `app/reset-password/` | Auth pages |
| `app/dashboard/` | Student dashboard |
| `app/admission/` | Admission application form + AI assistant |
| `app/chat/` | Multi-agent chat UI |
| `app/documents/` | Document upload/checklist/extraction |
| `app/tasks/` | Onboarding task list + progress |
| `app/payment/` | Fee payment page |
| `app/messages/` | Mentor-student messaging |
| `app/admin/` | Admin panel — dashboard, applications, documents, mentors, students, tickets, knowledge, analytics |
| `app/mentor/` | Mentor panel — students, notes, schedule |
| `app/coordinator/` | Coordinator panel — applications, interviews, reports, students |
| `app/system-admin/` | Sysadmin panel — audit, monitoring, permissions, roles, settings, users |
| `components/AppShell.js` | Main layout shell with sidebar + navbar |
| `components/Sidebar.js` | Role-aware navigation sidebar |
| `components/TopNavbar.js` | Top navigation bar |
| `components/ThemeToggle.js` | Dark/light mode toggle |
| `components/ui/` | Reusable UI components — button, card, dialog, input, select, tabs, etc. |
| `lib/api.js` | API client — fetch wrapper with JWT refresh, all endpoint wrappers (includes `messages` export) |
| `lib/auth.js` | React context for auth state — login, register, logout |
| `lib/socket.js` | `useSocket` hook — Socket.IO client with auto-reconnect, user rooms, event handlers |
| `lib/protected-route.js` | `withProtectedRoute`, `withAdminRoute` HOCs |
| `lib/roles.js` | Role-based access helpers |
| `lib/theme.js` | Theme provider (dark mode) |
| `lib/sidebar-context.js` | Sidebar state context |
| `next.config.mjs` | Next.js config with API rewrites to backend |

---

## 5. Domain Model

### Entity-Relationship List

**Core Entities and their Relationships**

```
User (users)
├── id: UUID PK
├── email: string (unique)
├── full_name: string
├── google_id: string (unique)
├── hashed_password: string? (null for Google auth users)
├── role: enum(student|admin|mentor|system_admin|department_coordinator)
├── admission_status: enum(not_applied|applied|documents_uploaded|documents_verified|approved|rejected|enrolled)
├── stage: enum(pre_admission|documents|fee_payment|orientation|completed)
├── mentor_id: UUID? ─────────────────────────────────────────> User (self-referential FK)
├── is_system_admin: bool
│
├───< AdmissionApplication (1:1 — one per user)
│     ├── user_id: UUID FK → users.id (unique)
│     ├── full_name, email, phone, date_of_birth, address, ...
│     ├── program_choice, board_10, board_12, percentage_10, percentage_12, ...
│     ├── guardian_name, guardian_phone, ...
│     └── pipeline_percent: int (0-100, computed)
│
├───< Document (1:N)
│     ├── user_id: UUID FK → users.id
│     ├── task_id: UUID FK? → user_tasks.id
│     ├── filename, original_filename, file_path, file_type, file_size_bytes
│     ├── document_type: string? (classified — ssc_marksheet, aadhaar, hsc_marksheet, etc.)
│     ├── document_type_display: string?
│     ├── classification_confidence: float?
│     ├── status: enum(waiting_for_upload|uploaded|processing|ocr_completed|extraction_completed|failed|verified|rejected)
│     ├── ocr_text: string?
│     ├── ocr_confidence: float?
│     ├── extracted_fields: JSONB?
│     ├── verified_by: UUID FK? → users.id
│     └── verified_at: datetime?
│
├───< UserTask (1:N)
│     ├── user_id: UUID FK → users.id
│     ├── task_id: UUID FK → onboarding_tasks.id
│     ├── status: enum(pending|in_progress|completed|overdue)
│     ├── notes: string?, completed_at: datetime?
│     └───< Document (1:N — documents linked to tasks)
│
├───< SupportTicket (1:N)
│     ├── user_id: UUID FK → users.id
│     ├── subject, description
│     ├── priority: enum(low|medium|high|urgent)
│     ├── status: enum(open|assigned|in_progress|resolved|closed)
│     ├── assigned_to: UUID FK? → users.id
│     └── source: string(manual|ai_escalation)
│
├───< Conversation (1:N)
│     ├── user_id: UUID FK → users.id
│     ├── session_id, turn_count
│     ├── title, intent_summary, agent_sequence
│     ├── was_escalated, escalation_reason, escalation_ticket_id
│     └── timestamps
│
├───< PasswordResetToken (1:N)
│     ├── user_id: UUID FK → users.id
│     ├── token_hash, expires_at, used_at
│
├───< Message (1:N as sender or receiver)
│     ├── sender_id: UUID FK → users.id
│     ├── receiver_id: UUID FK → users.id
│     ├── content, is_read
│
├───< UserRoleLink (1:N — many-to-many with Role)
│     └── role_id: UUID FK → roles.id
│
└───> User (as mentor — 1:N via mentor_id)
      └── mentored_students: User[] (self-referential)

MentorNote
├── mentor_id: UUID FK → users.id
├── student_id: UUID FK → users.id
└── content: string

OnboardingTask (template)
├── id: UUID PK
├── title, description
├── category: enum(document|fee|academic|orientation|general)
├── sort_order, is_mandatory, deadline
└───< UserTask (1:N)

Role (roles)
├── id: UUID PK
├── name: string (unique) — student|admin|mentor|system_admin|department_coordinator
├── is_system: bool
├───< RolePermission (1:N)
│     └── permission_id: UUID FK → permissions.id
└───< UserRoleLink (1:N)

Permission (permissions)
├── id: UUID PK
├── code: string — "admission.apply", "documents.verify", etc. (30 defined)
├── name, description, resource, action
└───< RolePermission (1:N)

KnowledgeEntry (knowledge_entries)
├── id: UUID PK
├── question, answer
├── category: enum(admission|fee|hostel|academic|lms|exam|placement|document|general)
├── chroma_id: string? (reference to ChromaDB document)
├── is_active: bool
└── created_by: UUID FK? → users.id

AuditLog (audit_logs)
├── id: UUID PK
├── user_id: UUID FK? → users.id
├── action, resource, resource_id, details
├── ip_address, user_agent, success
└── created_at

Message (messages)
├── id: UUID PK
├── sender_id: UUID FK → users.id
├── receiver_id: UUID FK → users.id
├── content: string
└── is_read: bool
```

### Cross-Entity Notes

- **AdmissionApplication**: Exactly one per user (1:1, upsert pattern)
- **User.mentor_id**: Self-referential FK — a User who is a MENTOR has `mentored_students`; a User who is a STUDENT has a `mentor_id`
- **Role assignment**: Users have both a flat `role` enum column AND many-to-many `UserRoleLink` entries for RBAC
- **Document → Task**: Optional FK so documents can be associated with specific onboarding tasks
- **Conversation**: Tracks chat sessions across the multi-agent system; not 1:1 with messages

---

## 6. API Surface

All routes are prefixed with `/api/v1`. The full list below is sourced from actual router files.

### Authentication — `/api/v1/auth/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| POST | `/auth/google` | Login with Google OAuth token | None |
| POST | `/auth/register` | Email+password registration | None |
| POST | `/auth/login` | Email+password login | None |
| POST | `/auth/forgot-password` | Request password reset email | None |
| POST | `/auth/reset-password` | Reset password with token | None |
| POST | `/auth/refresh` | Exchange refresh token for new access token | None |
| GET | `/auth/me` | Get current user profile | JWT |
| GET | `/auth/permissions` | Get current user's permissions | JWT |

### Users — `/api/v1/users/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| GET | `/users/` | List all users (admin, optional role filter) | Admin |
| GET | `/users/me` | Get own profile | JWT |
| GET | `/users/{id}` | Get user by ID (students can only see own) | JWT |
| PATCH | `/users/me` | Update own profile | JWT |
| PATCH | `/users/{id}` | Update any user (admin) | Admin |

### Tasks — `/api/v1/tasks/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| POST | `/tasks/templates` | Create task template | Admin |
| GET | `/tasks/templates` | List all task templates | JWT |
| GET | `/tasks/templates/{id}` | Get task template | JWT |
| PATCH | `/tasks/templates/{id}` | Update task template | Admin |
| DELETE | `/tasks/templates/{id}` | Delete task template | Admin |
| GET | `/tasks/my-tasks` | Student's assigned tasks (with details) | JWT |
| GET | `/tasks/my-progress` | Onboarding progress summary | JWT |
| PATCH | `/tasks/my-tasks/{id}` | Update task status | JWT |
| GET | `/tasks/user/{id}/tasks` | Get student's tasks (admin) | Admin |
| GET | `/tasks/user/{id}/progress` | Get student's progress (admin) | Admin |
| POST | `/tasks/user/{id}/assign-all` | Assign all mandatory tasks to student | Admin |

### Documents — `/api/v1/documents/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| POST | `/documents/upload` | Upload document (no OCR) | JWT |
| POST | `/documents/start-extraction` | Start OCR on uploaded documents | JWT |
| PATCH | `/documents/{id}/change-type` | Manually change document type | JWT |
| POST | `/documents/generate-profile` | Generate consolidated admission profile | JWT |
| GET | `/documents/my-documents` | List own documents | JWT |
| GET | `/documents/checklist` | Get document checklist with status | JWT |
| GET | `/documents/pending` | List pending documents (admin) | Admin |
| PATCH | `/documents/{id}/verify` | Verify/reject document (admin) | Admin |
| GET | `/documents/{id}` | Get document detail | JWT |
| GET | `/documents/{id}/file` | Serve document file | JWT |
| DELETE | `/documents/{id}` | Delete document | JWT |
| POST | `/documents/{id}/process-ocr` | OCR on single document | JWT |

### Chat — `/api/v1/chat/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| POST | `/chat/` | Chat with multi-agent system (or SSE stream) | JWT |
| POST | `/chat/direct` | Bypass agents → direct RAG query | JWT |
| POST | `/chat/search` | Search knowledge base directly | JWT |
| GET | `/chat/health` | Health check for chat system | None |

### Admission — `/api/v1/admission/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| GET | `/admission/application` | Get current user's admission draft | JWT |
| PATCH | `/admission/application` | Manually edit application fields | JWT |
| POST | `/admission/assistant/chat` | One AI assistant conversational turn | JWT |
| POST | `/admission/auto-fill` | Auto-fill from OCR-extracted documents | JWT |

### Knowledge Base — `/api/v1/knowledge/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| POST | `/knowledge/ingest-defaults` | Ingest default FAQs | Admin |
| POST | `/knowledge/entries` | Create FAQ entry | Admin |
| GET | `/knowledge/entries` | List entries (optional category filter) | JWT |
| GET | `/knowledge/entries/{id}` | Get entry by ID | JWT |
| PATCH | `/knowledge/entries/{id}` | Update entry (syncs to ChromaDB) | Admin |
| DELETE | `/knowledge/entries/{id}` | Delete entry | Admin |
| PATCH | `/knowledge/entries/{id}/toggle` | Toggle active/inactive | Admin |
| GET | `/knowledge/stats` | Knowledge base statistics | Admin |

### Tickets — `/api/v1/tickets/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| POST | `/tickets/` | Create support ticket | JWT |
| GET | `/tickets/my-tickets` | List own tickets | JWT |
| GET | `/tickets/` | List all tickets (admin/mentor) | Admin/Mentor |
| GET | `/tickets/{id}` | Get ticket detail | JWT |
| PATCH | `/tickets/{id}` | Update ticket (assign, resolve, etc.) | Admin/Mentor |
| GET | `/tickets/stats/summary` | Ticket statistics | Admin |

### Messages — `/api/v1/messages/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| POST | `/messages/` | Send a message | JWT |
| GET | `/messages/` | Get own messages (sent + received) | JWT |

### Admin — `/api/v1/admin/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| GET | `/admin/dashboard` | Aggregated dashboard stats | Admin |
| GET | `/admin/dashboard/refresh` | Refresh dashboard stats | Admin |
| GET | `/admin/applications` | List applications (filter/search/paginate) | Admin |
| GET | `/admin/applications/{id}` | Full application detail + AI verification | Admin |
| POST | `/admin/applications/{id}/approve` | Approve application | Admin |
| POST | `/admin/applications/{id}/reject` | Reject application | Admin |
| POST | `/admin/applications/{id}/request-reupload` | Request document re-upload | Admin |
| GET | `/admin/users` | List users (filter by role) | Admin |
| GET | `/admin/users/{id}` | Get user detail | Admin |
| PATCH | `/admin/users/{id}` | Update user profile | Admin |
| POST | `/admin/users/{id}/assign-mentor` | Assign mentor to student | Admin |
| GET | `/admin/users/{id}/documents` | List student's documents | Admin |
| GET | `/admin/documents/{id}/file` | View document file | Admin |
| POST | `/admin/board-result/lookup` | Lookup board result by seat no + mother name | Admin |
| GET | `/admin/mentors` | List mentors with student counts | Admin |
| DELETE | `/admin/users/{id}` | Delete user | Admin |
| GET | `/admin/system` | System config + health info | Admin |
| GET | `/admin/analytics` | Admission funnel analytics | Admin |
| GET | `/admin/students/{id}/documents` | Student's documents | Admin |
| GET | `/admin/documents/{id}/download` | Download document file | Admin |
| GET | `/admin/all-documents` | List ALL documents across all students | Admin |

### Mentor — `/api/v1/mentor/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| GET | `/mentor/dashboard` | Mentor dashboard overview | Mentor |
| GET | `/mentor/students` | List assigned students | Mentor |
| GET | `/mentor/students/{id}` | Get student detail | Mentor |
| DELETE | `/mentor/students/{id}` | Unassign student | Mentor |
| POST | `/mentor/students/{id}/notes` | Add mentor note | Mentor |
| GET | `/mentor/notes` | List own notes | Mentor |
| GET | `/mentor/students/{id}/notes` | Get notes for a student | Mentor |
| GET | `/mentor/stats` | Mentor summary statistics | Mentor |

### Coordinator — `/api/v1/coordinator/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| GET | `/coordinator/dashboard` | Department admission stats | Coordinator |
| GET | `/coordinator/students` | List students (filter by status) | Coordinator |
| GET | `/coordinator/students/{id}` | Get student detail | Coordinator |
| PATCH | `/coordinator/students/{id}/status` | Update student admission status | Coordinator |

### System Admin — `/api/v1/sysadmin/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| GET | `/sysadmin/dashboard` | System-level stats | SysAdmin |
| GET | `/sysadmin/users` | List all users | SysAdmin |
| POST | `/sysadmin/users/{id}/role` | Change user role | SysAdmin |
| GET | `/sysadmin/roles` | List roles with user counts | SysAdmin |
| POST | `/sysadmin/roles/seed` | Re-seed RBAC | SysAdmin |
| GET | `/sysadmin/audit` | View audit logs | SysAdmin |
| GET | `/sysadmin/config` | View system config (sanitized) | SysAdmin |
| DELETE | `/sysadmin/users/{id}` | Delete user | SysAdmin |
| PATCH | `/sysadmin/users/{id}` | Update user | SysAdmin |

### Roles — `/api/v1/roles/*`

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| GET | `/roles/` | List all roles | Admin |
| GET | `/roles/permissions` | List all permissions | Admin |
| GET | `/roles/my` | Get own roles + permissions | JWT |
| POST | `/roles/seed` | Seed RBAC data | Admin |
| POST | `/roles/users/{id}/assign` | Assign role to user | Admin |
| GET | `/roles/users/{id}` | Get user's roles + permissions | Admin |

### Health — bare paths

| Method | Path | Purpose | Auth |
|--------|------|---------|------|
| GET | `/` | App root → name, status, version, env | None |
| GET | `/api/v1/health` | Health check (DB, Ollama, Vector Store) | None |

---

## 7. Auth & Security Model

### Authentication

- **Three methods**: Google OAuth, email+password registration, email+password login
- JWT tokens are **signed with HS256** using `JWT_SECRET_KEY` (configurable)
- **Access token**: short-lived (default 60,000 min — **extremely long**, likely a config bug), includes `sub` (user UUID) and `role`
- **Refresh token**: long-lived (7 days), type=refresh, used at `/auth/refresh`
- Frontend stores tokens in `localStorage` — not httpOnly cookies (XSS risk)
- Automatic 401 → refresh logic in `lib/api.js`

### Authorization

- **Role-based guards** in `app/middleware/auth.py`:
  - `require_admin` — ADMIN or SYSTEM_ADMIN
  - `require_mentor` — MENTOR only
  - `require_system_admin` — SYSTEM_ADMIN only
  - `require_coordinator` — DEPARTMENT_COORDINATOR only
  - `require_role(*roles)` — dynamic role check
  - `require_permission(code)` — permission-based guard
- **Permission system** (30 permissions defined in `rbac_service.py`):
  - `student`: admission.apply, admission.view, documents.upload, etc.
  - `admin`: admission.approve, documents.verify, users.manage, etc.
  - `mentor`: mentor.view_assigned, mentor.add_notes, etc.
  - `system_admin`: system.admin, system.settings, system.audit, system.backup
  - `department_coordinator`: admission.list_all, reports.generate, etc.
- **Flat role column** on `User` table is the primary auth mechanism; RBAC is supplementary
- Admin routes additionally check role, while permission checks in middleware also check role-based bypasses (admin bypasses all, coordinator bypasses admission-related)

### Security Measures Implemented

| Measure | Where | Notes |
|---------|-------|-------|
| CORS | `main.py:107` | Whitelist of specific origins (localhost + dev IPs) |
| Rate Limiting | `middleware/ratelimit.py` | In-memory, 200 req/60s, skip health/docs |
| Password Hashing | `auth_service.py` | bcrypt via passlib |
| Input Validation | Pydantic/SQLModel | Schema validation on all endpoints |
| File Upload Validation | `documents.py:57-69` | File type whitelist + size limit |
| JWT Auth | `middleware/auth.py` | Bearer token on all protected routes |
| Token Refresh | `auth.py:189-242` | Refresh token rotation |
| HTTPS Redirect | `nginx.conf:39-41` | Production only |
| Security Headers | `nginx.conf:65-70` | HSTS, X-Frame-Options, CSP, etc. |
| Audit Logging | `models/audit_log.py` | Table exists but NOT yet populated by any router |
| Sentry | `requirements.txt:70` | SDK installed, DSN configurable |

### Notable Gaps

- **JWT token expiry is set to 60,000 minutes (~41 days)** — excessively long, likely a development setting left in production
- **localStorage token storage** — vulnerable to XSS; httpOnly cookies would be more secure
- **Rate limit is in-memory** — resets on server restart; not shared across multiple instances
- **No CSRF protection** visible for cookie-based auth (though Bearer token pattern mitigates this)
- **Audit logging table exists but is never written to** from any router

---

## 8. Environment Variables

All defined in `backend/app/config.py` with defaults. The actual `.env` file is not in the repo (only `.env.example`).

| Variable | Default | Purpose | Where Used |
|----------|---------|---------|------------|
| `APP_NAME` | `"Saarthi"` | Application name | main.py, sysadmin.py, admin.py |
| `APP_ENV` | `"development"` | Environment (dev/staging/production) | various (error detail, DB echo, dev token) |
| `DEBUG` | `True` | Debug mode | sysadmin.py config endpoint |
| `FRONTEND_URL` | `"http://localhost:3000"` | Frontend origin for CORS + password reset URL | main.py, auth.py, config.py |
| `BACKEND_URL` | `"http://localhost:8000"` | Backend URL | config.py |
| `SERVER_HOST` | `"0.0.0.0"` | Bind address | config.py |
| `SERVER_PORT` | `8000` | Port | config.py |
| `DATABASE_URL` | `"postgresql+asyncpg://postgres:postgres@localhost:5432/saarthi"` | Async DB URL | database.py |
| `DATABASE_URL_SYNC` | `"postgresql://postgres:postgres@localhost:5432/saarthi"` | Sync DB URL | (for Alembic) |
| `JWT_SECRET_KEY` | `"change-this-in-production-use-a-strong-random-key"` | JWT signing key | auth_service.py |
| `JWT_ALGORITHM` | `"HS256"` | JWT algorithm | auth_service.py |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | `60000` | Access token TTL (~41 days) | auth_service.py |
| `JWT_REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token TTL | auth_service.py |
| `GOOGLE_CLIENT_ID` | `""` | Google OAuth client ID | auth_service.py |
| `GOOGLE_CLIENT_SECRET` | `""` | Google OAuth client secret | config.py |
| `UPLOAD_DIR` | `"./storage/uploads"` | File upload directory | documents.py |
| `MAX_UPLOAD_SIZE_MB` | `10` | Max file upload size | documents.py |
| `ALLOWED_FILE_TYPES` | `["pdf","jpg","jpeg","png","webp","tiff"]` | Allowed file extensions | documents.py |
| `OLLAMA_BASE_URL` | `"http://localhost:11434"` | Ollama server URL | ollama_service.py, vector_store.py |
| `OLLAMA_MODEL` | `"gemma4:e2b"` | Default text model | ollama_service.py |
| `OLLAMA_VISION_MODEL` | `"qwen3-vl:4b"` | Vision model (standalone pipeline only) | config.py |
| `LLM_TEMPERATURE` | `0.7` | LLM temperature | config.py |
| `LLM_MAX_TOKENS` | `1000` | Max tokens | config.py |
| `LLM_TIMEOUT` | `60` | LLM request timeout | config.py |
| `CHROMA_PERSIST_DIR` | `"./chroma_data"` | ChromaDB persist directory | vector_store.py |
| `VECTOR_DB_TYPE` | `"chromadb"` | Vector DB type | config.py |
| `EMBEDDING_MODEL` | `"ollama"` | Embedding provider | config.py |
| `EMBEDDING_MODEL_NAME` | `"nomic-embed-text"` | Embedding model name | vector_store.py |
| `ENABLE_OCR` | `True` | Enable OCR feature | ocr_service.py |
| `USE_S3` | `False` | Use S3 for file storage | config.py |
| `AWS_ACCESS_KEY_ID` | `""` | AWS access key | config.py |
| `AWS_SECRET_ACCESS_KEY` | `""` | AWS secret key | config.py |
| `AWS_S3_BUCKET` | `"saarthi-uploads"` | S3 bucket name | config.py |
| `AWS_S3_REGION` | `"us-east-1"` | S3 region | config.py |
| `REDIS_URL` | `"redis://localhost:6379"` | Redis connection URL | config.py |
| `SMTP_HOST` | `""` | SMTP server host | email_service.py |
| `SMTP_PORT` | `587` | SMTP port | email_service.py |
| `SMTP_USER` | `""` | SMTP username | email_service.py |
| `SMTP_PASSWORD` | `""` | SMTP password | email_service.py |
| `SMTP_FROM` | `"noreply@localhost"` | From address | email_service.py |
| `SMTP_USE_TLS` | `True` | SMTP TLS flag | email_service.py |
| `PASSWORD_RESET_TOKEN_HOURS` | `24` | Reset token TTL | auth.py |
| `LOG_LEVEL` | `"INFO"` | Logging level | main.py |
| `SENTRY_DSN` | `None` | Sentry DSN | config.py |
| Feature flags | Various `ENABLE_*` | Toggle features | admin.py, sysadmin.py |
| `LANGGRAPH_DEBUG` | `False` | LangGraph debug mode | config.py |

Frontend env vars:

| Variable | Default | Purpose |
|----------|---------|---------|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000/api/v1` | Backend API URL |

---

## 9. How to Run Locally

### Prerequisites
- Python 3.11+
- PostgreSQL 15+
- Node.js 18+
- PostgreSQL (for data storage)
- Ollama (for embeddings only — no VLM/LLM in agents or OCR)

### Backend

```bash
# 1. Navigate to backend
cd backend

# 2. Create and activate virtual environment
python -m venv venv
.\venv\Scripts\activate  # Windows
# source venv/bin/activate  # macOS/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
copy .env.example .env  # Windows
# cp .env.example .env  # macOS/Linux
# Edit .env with your database credentials

# 5. Create PostgreSQL database
# CREATE DATABASE saarthi;

# 6. Run the seed script (creates tables, default tasks, admin user, FAQs)
python -m app.seed

# 7. Start the development server
uvicorn app.main:app --reload --port 8000

# API docs at http://localhost:8000/docs
```

### Frontend

```bash
# In a separate terminal
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev

# App at http://localhost:3000
```

### Docker (Full Stack)

```bash
docker-compose -f backend/deployment/docker/docker-compose.yml up -d
```

This starts: PostgreSQL, Redis, Ollama, Backend (port 8000), Frontend (port 3000).

### Seed Commands

```bash
# From the backend directory with venv active:
python -m app.seed
```

This creates 12 default onboarding tasks + an admin user (admin@saarthi.dev).

---

## 10. How to Test

### Backend Tests

Test files are Python scripts in `backend/` (not organized under a `tests/` directory):

```bash
cd backend
pytest test_api.py -v          # API endpoint tests
pytest test_ocr.py -v          # OCR processing tests (legacy)
pytest test_extraction.py -v   # Document extraction tests
pytest test_regex.py -v        # Regex/heuristic extraction tests
pytest test_extractor_regex.py -v
pytest test_classifier*.py -v  # Document classifier tests
# etc.
```

Available test files: `test_api.py`, `test_ocr.py`, `test_autofill.py`, `test_extraction.py`, `test_extraction_logic.py`, `test_extractor_regex.py`, `test_regex.py`, `test_pdf_text.py`, `test_upload.py`, `test_fitz.py`, `test_tesseract.py`, `test_vision_model.py`, `test_sample_docs.py`, `test_strategy_selection.py`, `test_school_extraction.py`, `test_results_ocr.py`, `test_extracted_names.py`, `test_aadhaar_ocr.py`, `test_psm_6.py`, `test_ocr_run.py`, `test_upload_pdf.py`, `test_tesseract_lang.py`, `test_doc_enum.py`, and more.

No pytest config file (`pytest.ini`, `pyproject.toml` section, or `conftest.py`) found in the backend directory — tests likely rely on default pytest behavior.

### Frontend

Playwright is configured for End-to-End testing of critical user flows. Tests live in `frontend/tests/`.

```bash
cd frontend
npx playwright test
```

### Linting

```bash
# Backend
cd backend
ruff check .           # Fast linting
black --check .        # Format check
flake8                 # Classic linting

# Frontend
cd frontend
npm run lint           # ESLint
```

---

## 11. How Deployment Works

### Docker Deployment

- **Backend**: Multi-stage Dockerfile (`backend/deployment/docker/Dockerfile`) — builder stage installs wheels, runtime stage runs uvicorn with 4 workers
- **Frontend**: Multi-stage Dockerfile (`frontend/Dockerfile`) — Node.js 20 Alpine build + runner
- **Docker Compose** (`backend/deployment/docker/docker-compose.yml`): orchestrates Ollama, PostgreSQL, Redis, Backend, Frontend, and optionally Qdrant (production profile)
- Nginx config (`backend/deployment/nginx/nginx.conf`) provides: HTTPS/SSL via Let's Encrypt, reverse proxy to frontend (`/app`) and backend (`/api/`), rate limiting (100r/m for API), security headers, gzip compression, static asset caching

### Kubernetes

- Single YAML manifest (`backend/deployment/kubernetes/k8s-manifest.yaml`) defines all k8s resources

### Production Architecture (from nginx.conf + docker-compose)

```
User → HTTPS (443) → Nginx
  ├── /app/* → frontend:3000 (Next.js)
  └── /api/v1/* → backend:8000 (FastAPI via least_conn load balancing)
```

### CI/CD

No CI/CD configuration files were found (no GitHub Actions, GitLab CI, Jenkinsfile, etc.). Deployment appears to be manual via Docker Compose or Kubernetes manifests.

### Infrastructure Dependencies in Production

| Service | Purpose | Connection |
|---------|---------|------------|
| PostgreSQL 15+ | Primary database | `DATABASE_URL` |
| Redis 7+ | Caching (TTL 3600s) | `REDIS_URL` |
| Ollama | Embeddings (only) | `OLLAMA_BASE_URL` |
| ChromaDB (persistent) | Vector store | `CHROMA_PERSIST_DIR` (local disk) |
| Qdrant (optional, prod profile) | Alternative vector DB | Config |

---

## 12. Known Rough Edges / Tech Debt Observed

### Code Quality & Patterns

1. **`JWT_ACCESS_TOKEN_EXPIRE_MINUTES` default is 60000 (~41 days)** — `backend/app/config.py:40`. This is clearly a development setting and is dangerously long for production. `.env.example` shows 60 minutes, but the actual code default overrides it.

2. **No `conftest.py` or `pytest.ini`** found — tests exist as standalone scripts in `backend/` root but lack shared fixtures/discovery config.

3. **`config/settings.py`** is a deprecated shim that just re-exports from `app.config` — can be removed.

4. **Audit logging**: `AuditLog` model exists (`models/audit_log.py`) but no router or service actually writes to it. The `audit_service.py` file exists but appears unused.

5. **`__init__.py` in `backend/app/data/`** exists but the module appears to be a data holder for static knowledge (`admission_knowledge.py`, `default_faqs.py`) — pattern is inconsistent with the rest of the app.

6. **`backend/app/routers/messages.py`** defines Pydantic models (`MessageCreate`, `MessageRead`) inline inside the router file rather than in `schemas/message.py` — inconsistent with every other router.

7. **`backend/app/routers/admin.py:965`** is extremely long — consolidates admin dashboard, application review, user management, document management, board result lookup, and analytics into a single file.

### Potential Bugs

8. **`backend/app/routers/mentor.py:213-238`** — There are TWO `@router.get("/notes")` methods defined in the same file (lines 114-132 and 213-238). FastAPI will use the last registered one, making the first unreachable.

9. **`conversation_service.increment_turn`** is called after `run_agent` in `chat.py:85` but the turn count fed INTO the agent (`turn_count=conv.turn_count` on line 81) reflects the pre-increment value. This may be intentional but looks like an off-by-one.

10. **`models/document.py` lists `WAITING_FOR_UPLOAD` and `READY`** as enum values but they are never set by any router code — documents always start as `UPLOADED`.

11. **Password reset emails sent via `send_email` (`auth.py:165`)** pass both `html` content AND `reset_url` as positional args — the `send_email` function's signature needs verification.

### Testing Gaps

12. **No frontend tests** — no test framework configured in `frontend/package.json`.

13. **Backend tests** are standalone scripts in `backend/` root, not in a `tests/` directory. Many appear to be manual/ad-hoc.

### Documentation/Code Discrepancies

14. **`.env.example`** lists `JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60` but the actual default in `config.py` is `60000`. The example is correct for production; the code default is wrong.

15. **`README.md`** says frontend is "coming in next phase" but `frontend/` is fully built with pages, components, and auth.

16. **`README.md`** only lists auth, users, tasks, documents, and tickets endpoints — missing chat, admission, knowledge, admin, mentor, coordinator, sysadmin, roles, messages.

### Security

17. **Tokens stored in `localStorage`** (`lib/api.js`, `lib/auth.js`) — vulnerable to XSS; httpOnly cookies would be more secure.

18. **In-memory rate limiting** (`middleware/ratelimit.py:21`) — resets on server restart, not shared across instances.

### Dead Code / Orphaned Scripts

19. **One-off repair scripts removed (2026-10-03)** — deleted `clear_prev_inst.py`, `cleanup_docs.py`, `fix_data.py`, `fix_doc_enum.py`, `fix_enum.py`, `fix_regex.py` (targeted the old `app/services/document_extractor.py` location), `patch_*.py`, `refactor_extractor.py` (hardcoded a dead absolute path), `reset_fields.py`. Their fixes are superseded by Alembic migrations. Kept the read-only inspectors (`check_db.py`, `check_enum.py`, `check_ocr_data.py`, `check_uploaded_docs.py`, `dump_ocr.py`, `get_doc_enum.py`) and all `test_*.py` scripts per `AGENTS.md`.

20. **`raw_ocr_dump/`** — contains raw OCR text dumps used for testing.

---

## 13. Open Questions

These are things I could NOT fully verify from code alone:

1. **What version of Next.js 16 is this?** The project uses Next.js 16.2.6 (latest as of mid-2026). There may be breaking changes from Next.js 14/15 that the `AGENTS.md` hint system mentions. I did not verify every frontend page against Next.js 16 API compatibility.

2. **Is Ollama actually required for basic operation?** The `admission_assistant_service.py` and `rag_service.py` explicitly avoid Ollama (they use regex heuristics and pre-stored fallback responses). Ollama is only needed for embeddings (ChromaDB). No VLM is used for OCR — all extraction is PaddleOCR + regex. The system can function without Ollama if using the HuggingFace DefaultEmbeddingFunction fallback.

3. **Is the frontend fully functional?** I verified the layout, auth, API client, and page routing exist, but I did not render or functionally test every interactive component. Some pages may be stubs or have incomplete logic.

4. **Are there any missing migration files?** Alembic versions exist for 6 migrations (up to `20260601_0006_admission_autofill_fields.py`), but `database.py` falls back to `create_all` if Alembic fails. The migration strategy is hybrid and may cause drift.

5. **What SMTP library is used?** `email_service.py` is imported in `auth.py` but I did not read its contents to verify the implementation. The requirements.txt includes `aiosmtplib`? (Not explicitly — it may use Python's built-in `smtplib`).

6. **RAG service says "NO Ollama dependency"** (rag_service.py:1) but the vector_store.py uses Ollama embeddings by default. The RAG service itself doesn't call Ollama for text generation, but the retrieval pipeline depends on Ollama for embeddings unless the HuggingFace fallback kicks in.

7. **What is the actual deployment target?** No cloud-specific config (render.yaml, vercel.json, fly.toml) exists. The nginx.conf references `saarthi.edu.in` as the domain, suggesting a self-hosted or VPS deployment. No CI/CD pipeline was found.
