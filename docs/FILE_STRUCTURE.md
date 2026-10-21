# File Structure & Changes Summary

## 📁 Complete Project Structure with Change Indicators

```
saarthi/
├── docs/                              # Documentation
│   ├── README.md                      # Project overview & API endpoints
│   ├── QUICKSTART.md                  # 5-min dev setup
│   ├── SETUP.md                       # Full installation guide
│   ├── PROJECT_BRAIN.md               # Full architecture & design
│   ├── ARCHITECTURE_REVIEW.md         # Architecture due-diligence
│   ├── FRONTEND_REDESIGN.md           # Frontend features & schemas
│   ├── FRONTEND_AUDIT.md              # Frontend audit report
│   ├── DOCUMENT_VERIFICATION_PIPELINE_DESIGN.md  # 9-stage pipeline
│   ├── AGENT_AUDIT.md                 # Agent layer audit
│   ├── PROJECT_TASKS_AND_PROGRESS.md  # Task tracking
│   ├── PRIORITIZED_ACTION_PLAN.md     # Action plan
│   ├── INSTITUTIONAL_ROLLOUT_PLAN.md  # Rollout plan
│   ├── IMPLEMENTATION_GUIDE.md        # Implementation guide
│   ├── IMPLEMENTATION_GAP_ANALYSIS.md # Gap analysis
│   ├── FULL_PROJECT_AUDIT_REPORT.md   # Full audit report
│   └── FILE_STRUCTURE.md              # This file
│
├── frontend/                          # Next.js 16.2.6
│   ├── app/
│   │   ├── page.js                    # Home (redirect)
│   │   ├── layout.js                  # Root layout
│   │   ├── globals.css                # Tailwind + custom styles
│   │   ├── login/page.js              # Login form
│   │   ├── signup/page.js             # Registration
│   │   ├── forgot-password/page.js    # Password recovery
│   │   ├── dashboard/page.js          # Student dashboard
│   │   ├── documents/page.js          # Doc upload + extraction UI (5 core types)
│   │   ├── admission/page.js          # Admission flow
│   │   ├── chat/page.js               # AI chat assistant
│   │   ├── tasks/page.js              # Task management
│   │   ├── messages/page.js           # Messaging
│   │   ├── admin/
│   │   │   ├── page.js                # Admin dashboard
│   │   │   ├── students/page.js       # Student management
│   │   │   ├── documents/page.js      # Document verification
│   │   │   ├── applications/[id]/page.js  # Application detail
│   │   │   ├── knowledge/page.js      # Knowledge base mgmt
│   │   │   └── ...
│   │   └── ...
│   ├── components/
│   │   ├── AppShell.js                # Layout wrapper
│   │   ├── Sidebar.js                 # Responsive nav
│   │   └── ui/                        # shadcn/ui primitives
│   ├── lib/
│   │   ├── api.js                     # API client
│   │   ├── auth.js                    # Auth context
│   │   ├── protected-route.js         # Route guards
│   │   └── ...
│   └── package.json
│
├── backend/
│   ├── app/
│   │   ├── main.py                    # FastAPI entry + middleware
│   │   ├── config.py                  # Pydantic Settings
│   │   ├── database.py                # Async engine + session
│   │   ├── seed.py                    # DB seeder (tasks, admin, FAQs)
│   │   ├── routers/                   # 15 route handlers
│   │   │   ├── auth.py                # Authentication
│   │   │   ├── chat.py                # Multi-agent chat
│   │   │   ├── documents.py           # Upload, OCR, checklist, verify
│   │   │   ├── merge.py               # Merge extracted fields → profile
│   │   │   ├── admission.py           # Admission application
│   │   │   ├── tasks.py               # Onboarding tasks
│   │   │   ├── messages.py            # Messaging
│   │   │   ├── knowledge.py           # Knowledge base
│   │   │   ├── admin.py               # Admin dashboard
│   │   │   ├── users.py               # User management
│   │   │   ├── tickets.py             # Support tickets
│   │   │   ├── roles.py               # Role management
│   │   │   ├── mentor.py              # Mentor assignment
│   │   │   ├── coordinator.py         # Coordinator functions
│   │   │   └── sysadmin.py            # System admin
│   │   ├── services/
│   │   │   ├── ocr/                     # OCR engines + quality gate
│   │   │   │   ├── pdf_text_layer.py     # Tier 0: PyMuPDF text-layer read + digital/scan verdict
│   │   │   │   ├── glm_ocr_service.py    # Tier 1: GLM-OCR perception + Qwen 2.5 structured JSON
│   │   │   │   ├── ocr_service.py       # Tier 2: PaddleOCR init, process_document() entry point
│   │   │   │   ├── paddle_regex_extractor.py  # Denoise, classify, extract per doc type
│   │   │   │   ├── image_quality.py     # Quality gate (TODO_CALIBRATE)
│   │   │   │   ├── ocr_types.py         # TypedDicts: OcrResult, OcrPage, OcrLine
│   │   │   │   ├── ocr_debug.py         # Debug/visualization utilities
│   │   │   │   └── ocr_eval.py          # Evaluation against ground truth
│   │   │   ├── extraction/              # Extraction pipeline (Phase 11)
│   │   │   │   ├── extraction_pipeline.py    # Orchestrates OCR→normalize→validate→confidence
│   │   │   │   ├── extraction_schemas.py    # Per-doc-type field schemas (5 types)
│   │   │   │   ├── document_classifier.py   # 35-type classifier + REQUIRED_DOCUMENTS
│   │   │   │   ├── document_extractor.py    # Legacy regex extractor (backward compat)
│   │   │   │   └── document_merge_service.py # Merge → unified profile
│   │   │   ├── core/                    # Cross-cutting services
│   │   │   │   ├── rule_validator.py    # 3-stage validation: Identity → Schema → Business
│   │   │   │   ├── audit_service.py     # Audit logging
│   │   │   │   ├── email_service.py     # Email (password reset, notifications)
│   │   │   │   └── task_service.py      # Onboarding task logic
│   │   │   ├── admission/               # Admission application services
│   │   │   ├── auth/                    # Auth logic
│   │   │   ├── conversation/            # Chat/conversation services
│   │   │   ├── knowledge/               # RAG: ollama_service, vector_store, rag_service
│   │   │   └── ...
│   │   ├── agents/                    # LangGraph agents
│   │   │   ├── graph.py               # Graph definition + run_agent()
│   │   │   ├── state.py               # AgentState (~54 fields)
│   │   │   ├── supervisor.py          # Keyword intent classifier
│   │   │   ├── greeting_handler.py    # Greeting node
│   │   │   ├── faq_agent.py           # FAQ/RAG node
│   │   │   ├── task_agent.py          # Task status node
│   │   │   ├── admission_agent.py     # Admission info node
│   │   │   ├── document_verification_agent.py  # Doc checklist node
│   │   │   └── escalation_agent.py    # Escalation/handoff node
│   │   ├── models/                    # 13 SQLModel tables
│   │   │   ├── document.py            # Documents (status, extracted_fields, etc.)
│   │   │   ├── user.py                # Users + roles
│   │   │   ├── admission_application.py
│   │   │   ├── task.py                # User tasks
│   │   │   └── ...
│   │   ├── schemas/                   # Pydantic DTOs
│   │   ├── middleware/                # JWT auth, rate limiter, logging
│   │   ├── data/                      # Static data (FAQs, knowledge)
│   │   └── socket/                    # Socket.IO manager
│   ├── alembic/                       # 7 migration scripts
│   ├── deployment/                    # Docker, K8s, Nginx
│   └── requirements.txt
│
└── AGENTS.md                          # Agent instructions
```

---

## 📊 Statistics

### Files by Status

| Status | Count | Details |
|--------|-------|---------|
| **Backend** | 60+ | 15 routers, 7 service subdirs, 13 models, 9 agents |
| **Frontend** | 30+ | 15 pages, 15+ components, 5 lib modules |
| **Documentation** | 18 | Full doc suite covering all aspects |
| **Total** | 110+ | Complete working system |

### Key Changes (Phase 10-11)

| Category | Count | Details |
|----------|-------|---------|
| **Extraction pipeline** | 5 new files | extraction_pipeline.py, extraction_schemas.py, document_merge_service.py, rule_validator.py, image_quality.py |
| **Merge endpoint** | 2 new files | merge.py router + merge.py schema |
| **Document model** | Updated | Added perceptual_hash, verification_errors fields |
| **Frontend documents** | Updated | Improved extraction display, 5 core doc types |
| **OCR service** | Updated | PaddleOCR primary, VLM fallback |

### Lines of Code (approximate)

| Component | Lines |
|-----------|-------|
| Backend | ~12,000 |
| Frontend | ~5,000 |
| Documentation | ~12,000 |
| **Total** | **~29,000** |

---

## 🔄 Key Changes (Phases 10-11)

### Extraction Pipeline Rewrite

- **Before**: Tesseract-only OCR, ad-hoc extraction, no merge
- **After**: PaddleOCR → regex extraction (no VLM), per-type extraction schemas, unified profile merge

### New Files Added

| File | Purpose |
|------|---------|
| `backend/app/services/extraction/extraction_pipeline.py` | Orchestrates OCR → normalize → validate → confidence → result |
| `backend/app/services/extraction/extraction_schemas.py` | Per-doc-type extraction schemas (5 types) |
| `backend/app/services/extraction/document_merge_service.py` | Merge per-doc extractions → unified StudentProfile |
| `backend/app/services/core/rule_validator.py` | Rule-based field validation |
| `backend/app/services/ocr/image_quality.py` | Quality gate for uploaded images |
| `backend/app/routers/merge.py` | `POST /api/v1/merge` endpoint |

### Document Pipeline

**Before**: Upload → OCR → Extraction → Admin Verify
**After**: Upload → Quality Gate → Type Classification → PaddleOCR → Field Extraction → Cross-Field Validation → Merge → Profile Auto-fill

### Required Documents

- **Backend**: 35 document types across 5 groups, per-category required lists (6 categories: general, obc, sc_st, ews, lateral, nri)
- **Frontend**: 5 core extractable types (aadhaar, ssc_marksheet, hsc_marksheet, ssc_leaving_certificate, hsc_leaving_certificate)

---

## 🎯 What Was Accomplished

### ✅ Core Features

- [x] Modern UI with Tailwind CSS + shadcn/ui
- [x] Email/password + Google OAuth authentication
- [x] JWT-based protected routes with role-based access
- [x] Student dashboard with progress tracking
- [x] Document upload & extraction pipeline (PaddleOCR → regex)
- [x] 35 document types classified with per-category required lists (6 categories)
- [x] 5 core extractable doc types with structured field schemas
- [x] Document merge → unified student profile
- [x] AI chatbot with 7-agent LangGraph (deterministic, no LLM)
- [x] RAG knowledge base with ChromaDB + Ollama embeddings
- [x] Real-time messaging (Socket.IO)
- [x] Admin panel (students, documents, applications, knowledge)
- [x] Database migrations (Alembic)
- [x] Comprehensive documentation (18 docs)

### ✅ Quality Metrics

- [x] Clean 3-layer separation (routers → services → models)
- [x] Consistent REST conventions across 15 routers
- [x] Pydantic validation on all endpoints
- [x] Centralized config via Pydantic Settings
- [x] Global exception handler
- [x] In-memory rate limiter
- [x] Comprehensive static analysis (ruff, ESLint)
- [x] 18 documentation files covering all aspects

---

## 🚀 Deployment

- **Docker Compose** at `backend/deployment/docker/docker-compose.yml`
- **Dockerfile** for backend in `backend/deployment/docker/`
- **Nginx config** in `backend/deployment/nginx/`
- **K8s manifests** in `backend/deployment/kubernetes/`
- Database: PostgreSQL (asyncpg, required)

---

## 📝 Documentation Included

1. **README.md** - Project overview with API endpoints
2. **QUICKSTART.md** - 5-minute dev setup
3. **SETUP.md** - Full installation guide
4. **PROJECT_BRAIN.md** - Full architecture & design
5. **ARCHITECTURE_REVIEW.md** - Architecture due-diligence (9 phases)
6. **FRONTEND_REDESIGN.md** - Frontend features & database schemas
7. **FRONTEND_AUDIT.md** - Frontend audit report
8. **DOCUMENT_VERIFICATION_PIPELINE_DESIGN.md** - 9-stage pipeline design
9. **AGENT_AUDIT.md** - Agent layer audit
10. **CODE_CHANGES_SUMMARY.md** - Detailed changes
11. **FILE_STRUCTURE.md** - This document

---

## 💡 Next Steps

### Immediate
1. Calibrate image quality thresholds (TODO_CALIBRATE in image_quality.py)
2. Add CI/CD pipeline (GitHub Actions)
3. Build test suite (pytest fixtures, test DB)

### Short-term
1. Add DigiLocker integration (Phase 8)
2. Implement caching layer (Redis)
3. Add multi-turn admission interview loop
4. Set up Sentry for error monitoring

### Medium-term
1. Production deployment with Docker Compose
2. Horizontal scaling (shared rate limiting, S3 storage)
3. Mobile app
4. Advanced analytics dashboard

---

**Note**: See `docs/PROJECT_TASKS_AND_PROGRESS.md` for the full task/feature tracking board and `docs/ARCHITECTURE_REVIEW.md` for the architecture due-diligence report.
