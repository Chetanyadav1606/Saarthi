# Saarthi — Architecture Due-Diligence Review

**Reviewer**: Principal Software Engineer
**Date**: 2026-07-16
**Method**: Static code analysis — all claims verified against actual files
**Constraint**: This is NOT a review of AI response quality. It is a review of code structure, separation of concerns, maintainability, and production readiness.

---

## Phase 1 — Project Structure & Organization 🟡 Needs attention

### Repository Topology

```
Saarthi/
├── backend/
│   ├── app/
│   │   ├── main.py              ← FastAPI app entry, middleware, exception handler
│   │   ├── config.py            ← Pydantic Settings (single source of truth)
│   │   ├── database.py          ← Async engine + session factory
│   │   ├── seed.py              ← DB seeder (tables + default tasks + admin)
│   │   ├── models/              ← 13 SQLModel ORM tables (user, doc, task, etc.)
│   │   ├── schemas/             ← Pydantic request/response models
│   │   ├── routers/             ← 14 route handlers (auth, docs, chat, admin, etc.)
│   │   ├── services/            ← 16 business logic modules
│   │   ├── agents/              ← LangGraph layer (7 agents + graph + state)
│   │   ├── middleware/          ← Auth (JWT), rate limiter, request logging
│   │   ├── data/                ← Static data (admission_knowledge.py, default_faqs.py)
│   │   └── __init__.py
│   ├── alembic/                 ← 7 migration scripts
│   ├── deployment/              ← Docker, Kubernetes, Nginx configs
│   ├── config/                  ← Deprecated shim (re-exports from app.config)
│   ├── test_*.py                ← 23 standalone test scripts
│   └── raw_ocr_dump/            ← Raw OCR text dumps for testing
├── frontend/                    ← Next.js 16 (app router)
│   ├── app/                     ← 33 page files
│   ├── components/              ← AppShell + 15 UI primitives
│   ├── lib/                     ← API client, auth context, roles, theme
│   └── ...
└── docs/                        ← Documentation (moved from root per earlier task)
```

### Strengths

1. **Clean three-layer separation**: `routers/` (HTTP) → `services/` (business logic) → `models/` (data). This is the single best architectural decision in the project. A new developer can find any feature by tracing this chain. For example, `documents.py` router calls `ocr_service.py` which calls `document_classifier.py` — each layer is a separate file with a single responsibility. (`routers/documents.py:33-34` imports `ocr_service`, `document_classifier`; `ocr_service.py:150` calls `document_classifier.classify()`).

2. **Centralized config**: `config.py` uses `pydantic_settings.BaseSettings` with `.env` file loading. One file to check for every environment variable. (`config.py:12-118`)

3. **Consistent naming conventions**: Files are lowercase with underscores (`snake_case`), models are singular (`document.py`, `user.py`), routers match their domain (`chat.py`, `documents.py`, `tickets.py`).

### Concerns

1. **Logic tangling in routers**: Several routers contain business logic that belongs in services. `admin.py` (~965 lines) has inline DB queries, status transitions, and response formatting mixed with route definitions. `documents.py:76-124` has file-save logic, directory creation, and DB writes directly in the route handler — not delegated to a service. This is the most common maintenance pain point in the codebase.

2. **Agent layer sits outside the service hierarchy**: The LangGraph agents in `agents/` call into services (e.g., `faq_agent.py` calls `rag_service.query()`), but they are not themselves services. They are called from `routers/chat.py` via an import of `app.agents.graph.run_agent` (`chat.py:72`). This means the agent layer has a direct dependency on the DB session via service calls, creating a hard-to-trace call chain: `router → agent wrapper → service function → DB`.

3. **Deprecated `config/settings.py`**: A shim file that re-exports from `app.config` (`config/settings.py`). It exists only to not break old imports and should be removed. Its existence creates ambiguity about which config module to import.

4. **`app/data/` is an orphan module**: Contains static Python files (`admission_knowledge.py`, `default_faqs.py`) but no `__init__.py` consistent with the rest of `app/`. These are data files used as Python modules, not actual data (CSV/JSON) — a small but confusing inconsistency.

---

## Phase 2 — Configuration & Secrets Management 🟢 Solid

### How it works

- Single `config.py` with `class Settings(BaseSettings)` — Pydantic v2 Settings (`config.py:12-118`).
- `get_settings()` is cached via `@lru_cache()` (`config.py:121-124`), so `.env` is read once on first import.
- `.env.example` exists at `backend/.env.example` (43 lines) with all required vars documented.
- Sensible defaults for development (localhost URLs, dummy secrets).
- `.env` is loaded at `config.py:116`: `env_file = ".env"`.

### What's good

- **Single source of truth** for all configuration. No scattered `os.environ.get()` calls. ✅
- **Type-validated**: `int`, `float`, `bool`, `Optional[str]` — wrong types fail at startup, not at runtime.
- **`.env.example` is accurate and documented** — a new developer can copy it and get running.
- **Secrets are never in source code**: `JWT_SECRET_KEY` has a placeholder default (`"change-this-in-production-use-a-strong-random-key"`), production must override via `.env`.
- **AWS keys are empty by default** (`config.py:77-78`) — no accidental cloud charges.

### What needs attention

1. **JWT default expiry is dangerously wrong**: `JWT_ACCESS_TOKEN_EXPIRE_MINUTES = 60000` (~41 days) at `config.py:40`. The `.env.example` correctly shows `60` minutes. The code default contradicts the example. This is a **production security bug** if someone deploys without setting the env var — tokens would be valid for 41 days.

2. **`JWT_SECRET_KEY` default is a dev placeholder**: `"change-this-in-production-use-a-strong-random-key"` (`config.py:38`). If someone deploys without setting this, JWT signing is trivially forgeable. This should at minimum warn on startup if still using the default.

3. **Sentry DSN is configurable but Sentry SDK may not be wired**: `SENTRY_DSN: Optional[str] = None` at `config.py:101` — the SDK is in `requirements.txt` but there is no `sentry_sdk.init()` call visible in `main.py`. Sentry is dead config.

4. **No startup validation**: The app starts even if `DATABASE_URL` points to a non-existent database (the `init_db()` error is caught silently at `main.py:66-67`). A hard fail on missing critical config would be better.

---

## Phase 3 — Agent/Orchestration Architecture 🔴 Fragile

### LangGraph topology (verified from `agents/graph.py`)

```
START → supervisor (keyword classifier, no LLM)
              ↓
        6 specialist nodes (greeting, faq, task, admission, document, escalation)
              ↓ (each → END)
         Linear DAG, no cycles, single-turn only
```

### What's genuinely wrong

1. **LangGraph is the wrong tool for this workload**: The graph is a linear DAG with 7 nodes executing exactly 2 deep (supervisor → one specialist → END). There are no cycles, no conditional edges (beyond intent routing), no shared state accumulation across turns, no tool selection. This is an `if/elif` chain dressed as a graph framework. The entire LangGraph dependency (`langgraph 0.2.76`) exists to implement what a 40-line `match/case` block would do.

2. **42-field AgentState, 24 fields never read**: `agents/state.py:72-177` defines a TypedDict with 42 fields. My audit (`docs/AGENT_AUDIT.md`) traced every field against every agent and found 24 are initialized to empty/false values and never consumed by any agent's decision logic. Fields like `current_phase`, `agent_sequence`, `pending_tasks`, `uploaded_documents`, `rag_search_results` exist for a multi-turn pattern that was never built. This is aspirational scaffolding that makes the schema look comprehensive while actually being dead weight.

3. **Every agent opens its own DB session**: `task_agent.py:21`, `admission_agent.py:141`, `document_verification_agent.py:39`, `escalation_agent.py:42` — each calls `async_session()` independently. The `chat.py` router already has an open session from `Depends(get_session)`, but it's never passed to the agents. This means 4 separate connection pool leases per chat request, with no transaction coordination.

4. **Bypass paths prove the graph is optional**: `chat.py:53-62` (streaming) and `chat.py:211-249` (`/chat/direct`) both bypass LangGraph entirely and call `rag_service.query()` directly. If the graph were removed tomorrow, these endpoints would continue working unchanged. The project has already validated that the non-graph path is sufficient.

5. **The "Groq → Cerebras → Ollama fallback chain" does not exist**: The only LLM service in the codebase is `ollama_service.py:76`, which is explicitly stripped to "only health check and embeddings" (docstring line 3). There is no Groq client, no Cerebras client, no LLM fallback chain anywhere. The LLM provider chain described in the project's marketing documentation is fictional relative to the actual code.

### What's actually well-designed within the agent layer

6. **The supervisor's keyword classifier is well-engineered for what it does**: `supervisor.py:19-118` defines weighted pattern lists with exclusion rules, admission sub-category detection, and a confidence formula. It explicitly avoids LLM calls (line 9: "No Ollama dependency required"). For a domain-specific chatbot with ~6 intents, this is a pragmatic cost-saving choice.

7. **Individual agent failure handling is decent**: Every agent with external dependencies wraps its logic in try/except and returns graceful fallback messages (`faq_agent.py:90-104`, `admission_agent.py:135-169`, `escalation_agent.py:61-75`). No agent silently crashes the graph.

---

## Phase 4 — Data Layer 🟡 Needs attention

### Database Schema

- 13 SQLModel ORM models in `app/models/` — one file per model.
- Foreign keys are explicit: `User.mentor_id → User.id` (`models/user.py`), `Document.user_id → User.id` (`models/document.py:34`), `UserTask.user_id → User.id`.
- 7 Alembic migration scripts in `alembic/versions/` with sequential version IDs.

### Migration Strategy

**Hybrid approach** (`database.py:43-77`):
1. Try `alembic upgrade head` (line 53-55)
2. If that fails, fall back to `SQLModel.metadata.create_all` (line 60-61)
3. Then seed RBAC (lines 70-77)

This is pragmatic for development but dangerous for production: `create_all` is a no-op for existing tables (it won't add missing columns or migrate data). If Alembic fails silently, the schema silently diverges from migrations. The migration scripts cover column additions (`add column classification_confidence`, `add column document_type_display`) but there's no guarantee these ran if Alembic errored.

### Specific concerns

1. **`Document` model defines but never uses `OCR_COMPLETED` and `READY` statuses**: `models/document.py:22-23` defines `ocr_completed` and `ready` in the `DocumentStatus` enum. The actual pipeline transitions directly from `PROCESSING` to `EXTRACTION_COMPLETED` (`documents.py:210`). The enum is aspirational.

2. **`AuditLog` model exists but is never written to**: `models/audit_log.py` defines a full audit trail table. No router, service, or middleware ever inserts into it. The `audit_service.py` file exists but is unused. This is a compliance gap disguised as a feature.

3. **Data validation in the admission assistant is heuristic/regex only**: `admission_assistant_service.py` processes user input to update `AdmissionApplication` fields. There's no backend validation that extracted percentages are realistic (e.g., > 100%), that phone numbers have the right format, or that email addresses are valid. The frontend has minimal validation too (`login/page.js` uses only `type="email"`). Invalid data can enter the database.

4. **Document OCR output is validated only for format, not correctness**: `document_extractor.py` validates that extracted years are in range 2000-2030 (line 585-586) and percentages are 0-100 (line 575). But there is no cross-field validation — a marksheet claiming 95% in 10th grade and 45% in 12th grade from the same student would pass all validation checks, even though the drop is suspicious. The system trusts extracted data and stores it without sanity checks.

5. **DB connection pool size**: `database.py:18-19` sets `pool_size=20, max_overflow=10`. For a single-instance deployment with async endpoints, this is reasonable. For horizontal scaling, each instance gets its own pool, which is correct.

---

## Phase 5 — API Design 🟢 Solid

### API Contract

- All routes under `/api/v1/` prefix (`main.py:132-145`).
- 14 routers, each registered with `include_router(router, prefix="/api/v1")`.
- Consistent REST conventions: `POST` for create, `GET` for read, `PATCH` for partial update, `DELETE` for delete.
- Response models via Pydantic `response_model=` on every endpoint.
- Error format is consistent: `{"detail": "message"}` — standard FastAPI.
- HTTP status codes are used correctly (201 for create, 400 for validation, 401/403 for auth, 404 for not found, 500 for server errors).

### Input Validation

- **Excellent**: Every endpoint uses Pydantic request models from `app/schemas/` — typed, validated, documented.
- No endpoints accept raw dicts or `**kwargs`.
- `documents.py:57-69` validates file type and size at the route level before any processing.

### Versioning

- Current version is hardcoded to `"2.0.0"` in `main.py:84`.
- API prefix is `/api/v1` — no `/api/v2` exists.
- **No versioning strategy**: Breaking changes would require migrating all endpoints simultaneously. There is no middleware or router-level mechanism to support multiple API versions.

### Route sprawl note

14 routers is a lot but reasonable for the domain scope. The outlier is `admin.py` (~965 lines) which consolidates dashboard stats, application review, user management, document management, and analytics into a single router file. This should be split into `admin_dashboard.py`, `admin_applications.py`, `admin_documents.py`, etc.

---

## Phase 6 — Error Handling, Logging & Observability 🟡 Needs attention

### Error Handling

**Global exception handler** at `main.py:95-104`:
```python
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logging.error(f"Unhandled error on {request.method} {request.url.path}: {exc}\n{tb}")
    detail = str(exc) if settings.APP_ENV == "development" else "Internal server error..."
    return JSONResponse(status_code=500, content={"detail": detail})
```

This catches everything not handled lower down. The dev/production distinction on error detail is correct.

**Per-function error handling is inconsistent**:
- Some routers wrap entire handler bodies in try/except (`chat.py:188-203`).
- Others let exceptions propagate to the global handler (`documents.py` — most endpoints have no try/except).
- Service functions vary: `rag_service.py:347` silently passes exceptions (`except Exception: pass`). `ollama_service.py:47-48` catches and returns a dict. `ocr_service.py:124-133` catches and returns an error dict.

**The silent `except Exception: pass` at `rag_service.py:347` is a data loss bug**: If the vector store query fails (e.g., ChromaDB is down, embedding model unavailable), the error is swallowed, the function falls through to `_build_fallback_answer`, and the user gets a canned response with no indication that the knowledge base was unavailable. The error is invisible to ops.

### Logging

- `main.py:21-24`: Basic `logging.basicConfig()` — stdout only, no log file rotation, no structured format (JSON).
- `middleware/logging.py:15-28`: Request logging middleware — logs method, path, status, duration, IP. Good for access patterns.
- Service-level logging is sparse: `rag_service.py` has a logger but uses it sparingly (line 168 for warnings). `document_classifier.py` has no logging. `document_extractor.py` has no logging.

### Observability gaps

1. **No tracing**: LangGraph debugging (`LANGGRAPH_DEBUG: False` at `config.py:111`) is a boolean flag with no visible output mechanism. There's no LangSmith integration, no OpenTelemetry traces, no structured event log for agent decisions.

2. **No health check for the agent graph end-to-end**: `/chat/health` (`chat.py:286-314`) checks Ollama connectivity, vector store stats, and graph compilation. But it does not test a round-trip message through the graph (supervisor → intent → response). A compiled graph does not mean a working graph.

3. **No Sentry initialization**: `SENTRY_DSN` is configurable, `sentry-sdk` is in `requirements.txt`, but there's no `sentry_sdk.init()` call in `main.py`. Sentry is dead config — if someone sets `SENTRY_DSN`, nothing will happen.

4. **No structured/JSON logging**: All logs are plain text. Parsing with log aggregators (ELK, Datadog, etc.) would require text parsing rather than structured field extraction.

### What happens when everything fails end-to-end?

| Failure point | What user sees | What ops sees |
|---------------|---------------|---------------|
| DB down at startup | App starts, requests fail with 500 | `main.py:67`: "Database initialization skipped" (printed, not logged) |
| ChromaDB query fails | Canned "general" fallback answer | `rag_service.py:347`: silent `pass` — **nothing logged** |
| Ollama down | Embeddings use HuggingFace fallback (if configured) or ChromaDB returns 0 results | `vector_store.py` logs nothing about fallback |
| PaddleOCR fails | Status=`FAILED`, retry button shown | Document status updated, but no alert |

**The end-to-end failure story is mixed**: Individual node failures in the agent layer are well-handled with user-visible messages. But infrastructure failures (ChromaDB down, Ollama unreachable) can be silent, with the system falling back to hardcoded responses without the user or operator knowing.

---

## Phase 7 — Testing & CI 🔴 Fragile

### Test Inventory

- **23 test files** in `backend/` root (`test_*.py`).
- **Zero test infrastructure**: No `pytest.ini`, no `conftest.py`, no shared fixtures, no test database configuration.
- **Test quality is near-zero**: `test_api.py:9-12` is literally:
  ```python
  def test():
      print("Testing...")
  if __name__ == "__main__":
      test()
  ```
- Most test files are ad-hoc scripts that test specific component behaviors (OCR, extraction regex, classifier, etc.) but cannot run as part of a CI pipeline because they depend on specific file paths, running services, or developer intervention.

### Test Coverage Reality

There is **no meaningful automated test suite**. The 23 test files are debugging scripts written during development, not regression tests. They may prove that a specific regex pattern works on a specific sample document, but they do not provide safety for refactoring.

### CI

**No CI/CD pipeline exists.** There are no GitHub Actions, GitLab CI, Jenkins, or other CI configuration files in the repository. A developer can commit code that breaks every test, and nothing will catch it until runtime.

### What this means

A new developer cannot make a change and know within minutes whether they broke something. They would only find out by:
1. Running the backend locally and manually testing the affected endpoint.
2. Deploying to a staging environment and running manual tests.
3. Deploying to production and monitoring error logs.

This is the single biggest risk in the codebase for a team > 1 developer.

---

## Phase 8 — Documentation & Handoff Readiness 🟡 Needs attention

### README

- Located at `docs/README.md` (moved from root).
- **Outdated**: Line 22 says "Frontend: Next.js (coming in next phase)" — the frontend is fully built with 33 pages, auth, chat, admin panels, etc.
- **Missing endpoints**: Only documents auth, users, tasks, documents, and tickets. Does not list chat, admission, knowledge, admin, mentor, coordinator, sysadmin, roles, messages (the other 9 routers).
- **Setup instructions are correct**: Backend setup steps (venv, pip, seed, uvicorn) match the actual code.
- **No Docker Compose instructions**: The `docker-compose.yml` exists at `backend/deployment/docker/` but is not mentioned in the README.

### Architecture Documentation

- `docs/PROJECT_BRAIN.md` (883 lines) is the most comprehensive architecture document. It covers the full project: tech stack, architecture diagram, request flow, folder structure, domain model, all API endpoints, auth model, env vars, run instructions, test instructions, deployment, tech debt, and open questions.
- `docs/AGENT_AUDIT.md` (448 lines) covers the agent layer in detail with per-agent analysis, state schema audit, and improvement options.
- `docs/FRONTEND_AUDIT.md` covers the frontend (produced today).
- `docs/ARCHITECTURE_REVIEW.md` is this document.

The "why" behind major design decisions is recoverable from these docs. A new developer is not starting from zero.

### The "hit by a bus" test

If a new developer joined tomorrow and had to add a feature (e.g., "add support for PG diploma applications"), the path would be:

1. Read `docs/PROJECT_BRAIN.md` and `docs/AGENT_AUDIT.md` — understands architecture. ✅
2. Read the domain model in `models/admission_application.py` — understands the schema. ✅
3. Read one existing router + service pair (e.g., `admission.py` + `admission_assistant_service.py`) — understands the pattern. ✅
4. **Where they'd get stuck**:
   - No test suite to validate their changes against.
   - No CI to catch import errors or type mismatches.
   - The `config/settings.py` vs `app/config.py` ambiguity (which to import?).
   - The LangGraph agent layer is non-obvious: they'd find `agents/` and assume it's the core orchestration, then discover it's mostly bypassed by `chat.py`'s direct RAG path. They'd waste time understanding a subsystem that doesn't actually route real traffic.
   - The migration/Alembic hybrid strategy could confuse them: do they write a migration? Run `create_all`? Both?

---

## Phase 9 — Scalability Check 🟡 Needs attention

### Statelessness

- **Backend is mostly stateless**: No in-memory session stores, no local file locks, JWT auth is self-contained (no server-side session store). Multiple instances behind a load balancer would work for request handling.
- **Rate limiter is NOT stateless**: `middleware/ratelimit.py:21` uses an in-memory `defaultdict(list)` per process. Behind a load balancer with N instances, each instance allows 200 requests per window. A user could send N×200 requests before hitting any limit. Additionally, the counter resets on every deployment.
- **File upload storage is local disk**: `settings.UPLOAD_DIR = "./storage/uploads"` (`config.py:48`). Behind a load balancer, an upload to instance A would not be visible to instance B unless shared storage (NFS/S3) is configured. The `USE_S3` flag exists but is `False` by default.

### Bottlenecks

1. **Synchronous file reads in async handlers**: `documents.py:63` does `await file.read()` — this is async file I/O, correct. But `uploadMultipart` in the frontend API client assumes the upload always succeeds; there's no retry logic for transient failures.

2. **Single-threaded OCR**: `ocr_service.py:102-106` uses `ThreadPoolExecutor` for parallel page processing, which is correct for CPU-bound OCR. But there's no queue or rate limiter — if 10 users trigger extraction simultaneously, the server spawns 10×N Python threads (where N = page count per document), which can exhaust the thread pool and starve other requests.

3. **No queue for agent requests**: Every chat message hits the LangGraph graph synchronously. There's no background task queue, no request deduplication, no per-user rate limiting on the agent endpoint. If 100 users send chat messages simultaneously, FastAPI's async handler pool handles them concurrently, but each one triggers DB queries, ChromaDB queries, and potentially Ollama calls. At ~200 concurrent users, the connection pool of 20+10 overflow (`database.py:18-19`) would be exhausted, causing 503-like failures as sessions wait for a connection.

4. **ChromaDB is single-process**: `vector_store.py` uses a local ChromaDB instance with `settings.CHROMA_PERSIST_DIR = "./chroma_data"`. ChromaDB's HTTP client mode is not used, meaning all vector queries run in-process. This works for a single-instance deployment but will not scale horizontally — each instance would need its own ChromaDB (with separate data) or ChromaDB must be deployed as a separate service.

5. **No caching**: Cacheable data (document checklists, task templates, knowledge base entries) is queried from the database on every request. There's no Redis cache layer used despite `REDIS_URL` being configured (`config.py:83`). The `redis` Python package is in `requirements.txt` but nothing in the codebase uses it.

### Realistic Breaking Point

This architecture, as-is, would support:
- **50-100 concurrent users**: Comfortably. Async I/O, proper connection pooling, fast regex-based classification.
- **200-500 concurrent users**: With degradation. Rate limiter becomes ineffective across instances, OCR thread pool contention causes timeouts, ChromaDB single-process becomes the bottleneck.
- **1000+ concurrent users**: Would require significant changes. Need: shared rate limiting (Redis), distributed vector search (ChromaDB HTTP server or Qdrant), async OCR queue (Celery + Redis/RabbitMQ), S3 shared file storage, and at least one round of SQL query optimization.

**For a college pilot (~200 students), this is fine.** For a university-wide deployment (~5000 students) or a SaaS multi-tenant offering, it would need the hardening described above.

---

## Final Verdict

| Phase | Verdict | Key Reason |
|-------|---------|------------|
| 1. Project Structure | 🟡 Needs attention | Clean 3-layer separation, but routers contain inline business logic and the agent layer sits outside the service hierarchy |
| 2. Configuration & Secrets | 🟢 Solid | Single Pydantic Settings file, documented `.env.example`, type-validated config. Only flaw: JWT expiry default is 41 days (production risk) |
| 3. Agent/Orchestration | 🔴 Fragile | LangGraph used for an `if/elif` chain, 24/42 state fields dead, every agent opens its own DB session, bypass paths prove the graph unnecessary |
| 4. Data Layer | 🟡 Needs attention | Schema is normalized with explicit FKs and migrations, but audit log table is dead, status enum entries are unused, no cross-field validation on extracted data |
| 5. API Design | 🟢 Solid | Consistent REST conventions, Pydantic validation on every endpoint, correct status codes, standard error format. Admin.py is too large (965 lines) |
| 6. Error Handling & Logging | 🟡 Needs attention | Global exception handler is correct, but infrastructure failures (ChromaDB, Ollama) fail silently with silent `pass`, no Sentry, no structured logging |
| 7. Testing & CI | 🔴 Fragile | 23 test files are debugging scripts, not a test suite. No CI pipeline. No safety net for changes |
| 8. Documentation & Handoff | 🟡 Needs attention | Comprehensive architecture docs exist, but README is outdated (claims frontend is "coming soon" when it's fully built) |
| 9. Scalability | 🟡 Needs attention | Backend is mostly stateless, but rate limiter is per-process, file storage is local disk, no queue for OCR/agent requests, ChromaDB runs in-process |

**Overall verdict: Workable-but-needs-attention — with two red-flag exceptions.**

The core business logic layer (routers → services → models) is genuinely well-structured and would survive feature additions. The API design is clean, the config management is production-grade, and the architecture documentation is thorough.

However, two things would prevent me from signing off on this for a team of more than 1 developer:

1. **The LangGraph layer is structural dead weight.** It adds complexity without adding value — linear DAG where a function call would do, 24 dead state fields, DB sessions opened independently in every agent. A new developer would spend their first week understanding a subsystem that could be deleted without affecting any end-user feature. Either remove LangGraph (recommended per `docs/AGENT_AUDIT.md`) or actually build the multi-turn loop that the state schema was designed for.

2. **Zero test coverage + no CI.** This is not a nitpick — it's a blocker for any team workflow. Without tests, you cannot refactor safely. Without CI, you cannot know if you broke anything until a user reports it. The 23 `test_*.py` files in the backend root are not a test suite — they are development artifacts. Building a real test suite (pytest + async fixtures + test DB) is the highest-ROI investment available.

**Can you keep building on this foundation?** Yes, for a demo or a single-college pilot with 1-2 developers who know the codebase. No, for a multi-developer team or production SaaS without addressing the testing and agent layer issues first.
