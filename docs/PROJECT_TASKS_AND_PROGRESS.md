# Saarthi — Project Tasks & Progress

## Team

| Person | Role | Focus Area |
|--------|------|------------|
| **Vishank** | Backend Agents & Graph | AI orchestration, LangGraph agents, state management, intent classification |
| **Shubham** | Backend Services & Data | OCR pipeline, RAG, cross-verification, vector store, quality services |
| **Chetan** | Frontend & Deployment | UI pages, API integration, Docker, security middleware, payment |

---

## Legend

- `[ ]` Not started
- `[~]` In progress
- `[x]` Completed
- **🔴 Critical** — Blocks startup or core flow
- **🟠 High** — Degrades functionality
- **🟡 Medium** — Quality/robustness
- **⚪ Feature** — New feature to build

---

## Phase 0: Critical Bug Fixes

### Vishank — Agents & Graph

| # | Task | Priority | Status |
|---|------|----------|--------|
| 0.1 | Fix `user_id` → `student_id` in `admission_agent.py:121` | 🔴 | `[x]` |
| 0.2 | Fix `user_id` → `student_id` in `task_agent.py:161` | 🔴 | `[x]` |
| 0.3 | Fix `user_id` → `student_id` in `escalation_agent.py:24` | 🔴 | `[x]` |
| 0.4 | Fix `user_id` → `student_id` in `document_verification_agent.py:205` | 🔴 | `[x]` |
| 0.5 | ~~Add `session.add(ticket)` + `session.commit()` in escalation agent~~ — Already exists at lines 56-57, no fix needed | 🔴 | `[x]` |
| 0.6 | Audit AgentState initialization in `graph.py:run_agent()` — ensure all TypedDict fields present | 🔴 | `[x]` |
| 0.7 | Move `admission_agent.py` ORM access inside session scope (detached user fix) | 🟠 | `[x]` |

### Shubham — Services & Data

| # | Task | Priority | Status |
|---|------|----------|--------|
| 0.8 | Replace silent `except: pass` with `logger.exception()` in `rag_service.py:347,201` | 🔴 | `[ ]` |
| 0.9 | Replace hardcoded column index `r[8]` with ORM attribute access in `rag_service.py:138` | 🔴 | `[ ]` |
| 0.10 | Add `session.commit()` to `audit_service.py:log()` | 🟠 | `[ ]` |
| 0.11 | Update deprecated `/api/embeddings` → `/api/embed` in `vector_store.py:62` | 🟠 | `[ ]` |
| 0.12 | Make `vector_store.get_collection_stats()` properly async | 🟠 | `[ ]` |
| 0.13 | **Fix extraction output format mismatch** — VLM returns fields at JSON top-level instead of inside `fields:{}`; regex path returns `{value, confidence}` wrappers instead of plain values. Both break downstream (validation, DB storage, frontend rendering → "Something went wrong"). Root cause: conflicting prompt instructions in `extraction_schemas.py:build_vlm_prompt_block()` (OUTPUT SCHEMA says wrap in `fields`, Expected JSON structure shows top-level fields) + `document_extractor.extract()` returns wrapper objects but `_flat_to_nested` expects plain values | 🔴 | `[ ]` |

### Chetan — Frontend & Deployment

| # | Task | Priority | Status |
|---|------|----------|--------|
| 0.13 | Fix JWT expiry default: change `60000` → `60` minutes in `config.py:40` | 🔴 | `[ ]` |
| 0.14 | Add Ollama model auto-download script + wire into docker-compose | 🟠 | `[ ]` |
| 0.15 | Fix DB credentials mismatch between `config.py` (postgres:postgres) and docker-compose (saarthi_user:saarthi_password) | 🔴 | `[ ]` |
| 0.16 | Add `CHROMA_PERSIST_DIR` validation on startup (absolute path for Docker) | 🟡 | `[ ]` |
| 0.17 | Wire rate limiting middleware in `main.py` | 🟡 | `[ ]` |

---

## Phase 1: Image Quality Gate + Document Type Check

### Vishank — No tasks in this phase

### Shubham — Services & Data

| # | Task | Priority | Status |
|---|------|----------|--------|
| 1.1 | Create `services/image_quality.py` — blur (Laplacian variance), min resolution, contrast checks | 🟠 | `[ ]` |
| 1.2 | Create `services/duplicate_detector.py` — perceptual hash (pHash) comparison across user's documents | 🟠 | `[ ]` |
| 1.3 | Add quality gate call in `routers/documents.py:upload_document()` — reject before any processing | 🟠 | `[ ]` |
| 1.4 | Add document type confidence gate — if classification conf < 0.50, reject with "this looks like X, not Y" | 🟠 | `[ ]` |
| 1.5 | Add `verification_details: JSONB` field to `models/document.py` for per-check results | 🟠 | `[ ]` |
| 1.6 | Add quality fields to Document model (`image_quality_score`, `quality_issues`, `duplicate_of`) | 🟠 | `[ ]` |

### Chetan — Frontend & Deployment

| # | Task | Priority | Status |
|---|------|----------|--------|
| 1.7 | Show quality rejection reason in document upload UI (e.g. "Image too blurry — please re-scan") | 🟡 | `[ ]` |
| 1.8 | Show document type confidence badge in document cards | 🟡 | `[ ]` |

---

## Phase 2: OCR Pipeline (Single Engine — PaddleOCR)

**Rationale:** Tesseract dropped (PaddleOCR is strictly better on Indian documents). Cloud/local VLM dropped (no GPU infra, low ROI for structured certs). PaddleOCR is the only OCR engine. When it fails (conf < 0.5), route to admin manual review — no fallback engine needed.

### Vishank — No tasks in this phase

### Shubham — Services & Data

| # | Task | Priority | Status |
|---|------|----------|--------|
| 2.1 | Add `paddlepaddle-cpu`, `paddleocr`, `imagehash` to `requirements.txt` | 🟠 | `[ ]` |
| 2.2 | Replace `ocr_service.py` — remove Tesseract, use PaddleOCR as the sole OCR engine | 🟠 | `[ ]` |
| 2.3 | Add admin routing when OCR confidence < 0.5 — skip Tier 3, flag for manual review | 🟠 | `[ ]` |
| 2.4 | Add benchmark logging: track time + confidence per document for analytics | 🟡 | `[ ]` |
| 2.5 | Implement true streaming in `rag_service.query_stream()` — token-by-token via Ollama generate | 🟠 | `[ ]` |
| 2.6 | Batch embedding generation in `ollama_service.py` using `asyncio.gather` | 🟡 | `[ ]` |

### Chetan — No tasks in this phase

---

## Phase 3: Structured Interview + Admission Agent

### Vishank — Agents & Graph

| # | Task | Priority | Status |
|---|------|----------|--------|
| 3.1 | Create agent routing for "admission_verification" intent in `supervisor.py` | 🟠 | `[x]` |
| 3.2 | Create `services/admission_questions.py` — 36 predefined questions across 7 categories (personal, contact, category, academic, semester, achievement, guardian) | ⚪ | `[x]` |
| 3.3 | Enhance `admission_agent.py` — structured interview mode that walks through questions sequentially | ⚪ | `[x]` |
| 3.4 | Add state fields for interview progress in `agents/state.py` (`interview_active`, `interview_category_index`, `interview_question_index`, `interview_answers`, `interview_category_order`, `interview_completed_categories`) | ⚪ | `[x]` |
| 3.5 | Add multi-turn support in LangGraph — conditional edges from `admission_verification` back to `supervisor` for follow-ups, END when complete | ⚪ | `[x]` |

### Shubham — Services & Data

| # | Task | Priority | Status |
|---|------|----------|--------|
| 3.6 | Add `field_verification_status: JSONB` to `models/admission_application.py` | ⚪ | `[ ]` |
| 3.7 | Add per-field source tracking (`verified_via_doc`, `student_provided`, `discrepancy`) | ⚪ | `[ ]` |

### Chetan — Frontend & Deployment

| # | Task | Priority | Status |
|---|------|----------|--------|
| 3.8 | Build structured interview UI in dashboard/admission page — chat-like Q&A with progress indicator | ⚪ | `[ ]` |
| 3.9 | Show field-level verification badges (verified via Aadhaar / student-provided / mismatch) | ⚪ | `[ ]` |

---

## Phase 4: Cross-Verification + Auto-Fill

### Vishank — Agents & Graph

| # | Task | Priority | Status |
|---|------|----------|--------|
| 4.1 | Wire cross-verifier into `admission_agent.py` — after answers collected, trigger cross-check | ⚪ | `[ ]` |
| 4.2 | Wire auto-fill trigger — when verification score > 0.85, auto-populate admission application fields | ⚪ | `[ ]` |

### Shubham — Services & Data

| # | Task | Priority | Status |
|---|------|----------|--------|
| 4.3 | Create `services/cross_verifier.py` — fuzzy matching (Levenshtein) of student answers vs OCR-extracted fields | ⚪ | `[ ]` |
| 4.4 | Implement cross-document consistency checks (same name across SSC, HSC, Aadhaar; DOB consistency) | ⚪ | `[ ]` |
| 4.5 | Implement weighted verification score algorithm | ⚪ | `[ ]` |
| 4.6 | Create `POST /admission/verify` endpoint that triggers cross-verification of all fields vs all docs | ⚪ | `[ ]` |
| 4.7 | Add auto-verify logic in `routers/documents.py` — after extraction, if score ≥ 0.85 → auto VERIFIED | ⚪ | `[ ]` |

### Chetan — Frontend & Deployment

| # | Task | Priority | Status |
|---|------|----------|--------|
| 4.8 | Build admin verification queue page — show NEEDS_REVIEW documents with specific discrepancy details | ⚪ | `[ ]` |
| 4.9 | Add per-discrepancy actions in admin UI (approve field, reject field, request re-upload) | ⚪ | `[ ]` |
| 4.10 | Implement real-time notification on document verification status change | 🟡 | `[ ]` |

---

## Phase 5: Explainability + UX Polish

### Chetan — Frontend & Deployment

| # | Task | Priority | Status |
|---|------|----------|--------|
| 5.1 | Add rejection reason enum to document model + show specific reason in UI (not generic "rejected") | 🟡 | `[ ]` |
| 5.2 | Build explainable document status cards — show per-check results (quality ✓, type ✓, OCR ✓, verification ✓) | 🟡 | `[ ]` |
| 5.3 | Implement payment page with real gateway integration (Razorpay/PhonePe) | 🟠 | `[ ]` |
| 5.4 | Payment success/failure handling + receipt download | 🟠 | `[ ]` |
| 5.7 | Build out 8 incomplete pages with real backend wiring: `/payment`, `/coordinator/interviews`, `/coordinator/reports`, `/mentor/schedule`, `/system-admin/permissions`, `/system-admin/audit`, `/system-admin/monitoring`, `/system-admin/settings` | ⚪ | `[ ]` |

### Vishank — Agents & Graph

| # | Task | Priority | Status |
|---|------|----------|--------|
| 5.5 | Update agent response templates to give specific rejection reasons ("Your SSC marksheet was rejected because the image is too blurry") | 🟡 | `[x]` |

### Shubham — Services & Data

| # | Task | Priority | Status |
|---|------|----------|--------|
| 5.6 | Add `rejection_reason_enum` to `models/document.py` (BLURRY, WRONG_TYPE, LOW_RESOLUTION, DUPLICATE, DATA_MISMATCH, UNREADABLE) | 🟡 | `[ ]` |

---

## Phase 6: Security & Production Hardening

### Vishank — Agents & Graph

| # | Task | Priority | Status |
|---|------|----------|--------|
| 6.1 | Add input sanitization on user messages before agent processing | 🟡 | `[x]` |

### Shubham — Services & Data

| # | Task | Priority | Status |
|---|------|----------|--------|
| 6.2 | Fix all `datetime.utcnow()` → `datetime.now(timezone.utc)` across codebase | 🟡 | `[ ]` |
| 6.3 | Add pagination to admin `list_applications` endpoint | 🟡 | `[ ]` |

### Chetan — Frontend & Deployment

| # | Task | Priority | Status |
|---|------|----------|--------|
| 6.4 | Migrate JWT storage from `localStorage` to httpOnly cookies | 🟠 | `[ ]` |
| 6.5 | Implement Redis-backed rate limiter (replace in-memory) | 🟡 | `[ ]` |
| 6.6 | Add CSRF protection | 🟡 | `[ ]` |
| 6.7 | Replace in-memory rate limiter with Redis-backed shared limiter | 🟡 | `[ ]` |
| 6.8 | Add HTTPS + security headers in Nginx config | 🟡 | `[ ]` |
| 6.9 | Convert 11+ raw-`fetch` pages to centralized `api.js` client (admin/*, coordinator/*, mentor/*, system-admin/*) | 🟠 | `[ ]` |
| 6.10 | Add loading states (Skeleton/Spinner) to 15+ pages lacking them — most admin/coordinator/mentor/sysadmin pages | 🟡 | `[ ]` |
| 6.11 | Add user-visible error banners to 8+ pages with silent `console.error` catch (admin/coordinator pages) | 🟡 | `[ ]` |
| 6.12 | Add top-level `<ErrorBoundary>` component wrapping each role dashboard section | 🟠 | `[ ]` |
| 6.13 | Fix `aria-describedby={undefined}` rendering literal `"undefined"` string in dialog components (3 files: `documents/page.js`, `mentor/students/page.js`, `system-admin/users/page.js`) | 🟠 | `[ ]` |
| 6.14 | Fix document upload `accept` attribute — change `.pdf`-only to match backend MIME types (`.pdf,.jpg,.jpeg,.png,.webp,.tiff`) | 🟠 | `[ ]` |

---

## Phase 7: Testing & CI/CD

### All Team Members

| # | Task | Priority | Assigned To | Status |
|---|------|----------|-------------|--------|
| 7.1 | Write unit tests for `image_quality.py` | 🟡 | Shubham | `[ ]` |
| 7.2 | Write unit tests for `cross_verifier.py` | 🟡 | Shubham | `[ ]` |
| 7.3 | Write integration tests for complete document pipeline (upload → quality → OCR → verify) | 🟡 | Vishank | `[ ]` |
| 7.4 | Write agent integration tests (mock state → agent → check output) | 🟡 | Vishank | `[x]` |
| 7.5 | Write frontend component tests for document cards, verification UI | 🟡 | Chetan | `[ ]` |
| 7.6 | Set up GitHub Actions CI (lint → test → build) | 🟡 | Chetan | `[ ]` |
| 7.7 | Add pre-commit hooks (ruff, eslint) | 🟡 | Chetan | `[ ]` |
| 7.8 | Set up pytest infrastructure: `conftest.py`, test DB config, async fixtures, CI workspace | 🟠 | Vishank | `[ ]` |
| 7.9 | Add basic health/smoke tests for all 14 router endpoints | 🟠 | Shubham | `[ ]` |
| 7.10 | Add integration test for complete document pipeline (upload → OCR → extract → verify) via test API | 🟠 | Shubham | `[ ]` |

---

## Effort Summary by Person

| Person | Phase 0 | Phase 1 | Phase 2 | Phase 3 | Phase 4 | Phase 5 | Phase 6 | Phase 7 | Total |
|--------|---------|---------|---------|---------|---------|---------|---------|---------|-------|
| **Vishank** | 7 tasks | — | — | 5 tasks | 2 tasks | 1 task | 1 task | 2 tasks | **18** |
| **Shubham** | 5 tasks | 6 tasks | 6 tasks | 2 tasks | 5 tasks | 1 task | 2 tasks | 2 tasks | **29** |
| **Chetan** | 5 tasks | 2 tasks | — | 2 tasks | 3 tasks | 3 tasks | 5 tasks | 3 tasks | **23** |

---

## Milestone Timeline

| Milestone | Phases | Estimated Effort | Target |
|-----------|--------|------------------|--------|
| **M1: App boots without errors** | Phase 0 | 1 day | Day 1 |
| **M2: Bad docs rejected before OCR** | Phase 1 | 1 day | Day 2 |
| **M3: PaddleOCR + true streaming** | Phase 2 | 1.5 days | Day 3-4 |
| **M4: Agent conducts structured interview** | Phase 3 | 2 days | Day 5-6 |
| **M5: Auto-verify + auto-fill working** | Phase 4 | 2 days | Day 7-8 |
| **M6: Explainable UI + payment gateway** | Phase 5 | 1.5 days | Day 9-10 |
| **M7: Security hardening** | Phase 6 | 1 day | Day 11 |
| **M8: Tests + CI** | Phase 7 | 1.5 days | Day 12-13 |
| **Total** | **All** | **~11.5 days** | **Day 13** |

---

---

## Phase 9: Production Security Hardening (Post-Audit Fixes)

**Origin:** Security audit of `backend/` on Day 6 of development. These are not active exploits but must be fixed before student data goes live in production.

### Vishank — Agents & Graph

| # | Task | Priority | Status |
|---|------|----------|--------|
| 9.1 | Remove `is_system_admin` column from `User` model and `auth.py:128` bypass — it's redundant with `require_system_admin()` and creates an unchecked privilege escalation path if the DB flag is set incorrectly | 🟠 | `[ ]` |
| 9.2 | Ensure `PostHog`/`Sentry` integration in `graph.py:run_agent()` for tracing agent runs end-to-end | 🟡 | `[ ]` |

### Shubham — Services & Data

| # | Task | Priority | Status |
|---|------|----------|--------|
| 9.3 | Add file content validation in `routers/documents.py:upload_document()` — use `python-magic` to verify MIME type matches extension, not just the `content-type` header | 🟠 | `[ ]` |
| 9.4 | Replace relative `UPLOAD_DIR`: `"./storage/uploads"` → absolute path fetched from env var `UPLOAD_DIR_ABS` with fallback to config default | 🟡 | `[ ]` |
| 9.5 | Wire Sentry SDK in `main.py` (import + `sentry_sdk.init()`) — `SENTRY_DSN` already in `config.py:101` but never used | 🟡 | `[ ]` |
| 9.6 | Connect `Redis URL` from `config.py:83` — currently unused. Needed for distributed rate limiting (6.5/6.7) and session cache | 🟡 | `[ ]` |

### Chetan — Frontend & Deployment

| # | Task | Priority | Status |
|---|------|----------|--------|
| 9.7 | **Change `JWT_SECRET_KEY` default** in `config.py:38` — dev placeholder `"change-this-in-production-use-a-strong-random-key"` must be set via env var in prod deployment. Add startup warning if default is still used. | 🔴 | `[ ]` |
| 9.8 | **Drop `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`** from `60000` (42 days) to `60` (1 hour) — aligns with access/refresh token pattern | 🟠 | `[ ]` |
| 9.9 | Prune CORS origins in `main.py:109-118` — remove `http://192.168.0.104:300*` LAN IPs before production deploy | 🟡 | `[ ]` |
| 9.10 | Add production Nginx/Caddy config with HTTPS termination, security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Strict-Transport-Security`) | 🟠 | `[ ]` |
| 9.11 | Add startup check: fail fast if `JWT_SECRET_KEY` equals the dev default | 🟠 | `[ ]` |
| 9.12 | Add CORS origin validation — reject requests with `Origin` headers not in whitelist (defense-in-depth beyond browser enforcement) | 🟡 | `[ ]` |

---

## Phase 8: Future Integration — DigiLocker (Blocked)

**Status:** 🔒 **BLOCKED — Requires Institutional Partnership Registration**

This phase requires the college to register as a DigiLocker Requester at `partners.digilocker.gov.in`. Without partner API credentials (`client_id`, `client_secret`), no code in this phase can be tested against live DigiLocker. The code can be written and stored behind a feature flag, ready to flip when credentials are obtained.

### Prerequisite: Institutional Partnership Registration

| Step | What | Who Does It | Time |
|------|------|-------------|------|
| Register at `partners.digilocker.gov.in` | Create Requester account as educational institution | College admin | 1 day |
| Submit institutional documents | Affiliation letter, signed MOU, college registration proof | College admin | ~2 weeks approval |
| Receive API credentials | Client ID + Client Secret + API endpoint | DigiLocker team | After approval |
| Whitelist redirect URIs | Our frontend callback URL for OAuth | College admin + DigiLocker | After approval |

**Until the college completes this, no DigiLocker integration can go live.**

### Vishank — Backend Service

| # | Task | Priority | Status |
|---|------|----------|--------|
| 8.1 | Create `services/digilocker_service.py` — OAuth flow, token exchange, document fetch, digital signature verification | 🟠 | `[ ]` |
| 8.2 | Create `routers/digilocker.py` — `/api/v1/digilocker/*` endpoints (authorize, callback, fetch-document) | 🟠 | `[ ]` |
| 8.3 | Register digilocker router in `main.py` behind `ENABLE_DIGILOCKER` feature flag | 🟠 | `[ ]` |

### Shubham — Services & Data

| # | Task | Priority | Status |
|---|------|----------|--------|
| 8.4 | Add `digilocker_verified: bool` field to `models/document.py` | 🟠 | `[ ]` |
| 8.5 | Integrate DigiLocker-fetched docs into `cross_verifier.py` — treat as highest-confidence source (weight 1.0) | 🟠 | `[ ]` |
| 8.6 | Add `pycryptodome`, `xmltodict` to `requirements.txt` | 🟠 | `[ ]` |

### Chetan — Frontend & Deployment

| # | Task | Priority | Status |
|---|------|----------|--------|
| 8.7 | Add "Fetch from DigiLocker" button on document upload page per document type | 🟠 | `[ ]` |
| 8.8 | Create OAuth callback page at `frontend/app/digilocker/callback/page.js` | 🟠 | `[ ]` |
| 8.9 | Add `DIGILOCKER_CLIENT_ID`, `DIGILOCKER_CLIENT_SECRET`, `DIGILOCKER_REDIRECT_URI` to `config.py` | 🟠 | `[ ]` |

---

## Phase 10: Architecture Audit Remediation

**Origin:** `ARCHITECTURE_REVIEW.md` + `FRONTEND_AUDIT.md` — full-stack audits conducted 2026-07-16. These address structural issues that don't fit into earlier phases.

### Vishank — Agents & Graph

| # | Task | Priority | Status |
|---|------|----------|--------|
| 10.1 | Wire Sentry/PostHog tracing into `graph.py:run_agent()` for end-to-end agent run observability | 🟡 | `[ ]` |

### Shubham — Services & Data

| # | Task | Priority | Status |
|---|------|----------|--------|
| 10.2 | Wire `audit_service.py` into document pipeline — `AuditLog` model exists but no code ever writes to it | 🟠 | `[ ]` |
| 10.3 | Add cross-field validation to `document_extractor.py` — sanity checks across fields (e.g. 95% in 10th + 45% in 12th from same student should flag review) | 🟡 | `[ ]` |
| 10.4 | Wire Sentry SDK `init()` in `main.py` — `SENTRY_DSN` is configured and `sentry-sdk` is in requirements but never initialized | 🟡 | `[ ]` |

### Chetan — Frontend & Deployment

| # | Task | Priority | Status |
|---|------|----------|--------|
| 10.5 | Replace hardcoded colors across all pages with theme CSS variables (`bg-card`, `text-foreground`, `border-border`, etc.) — ~90% of pages bypass theme system | 🟡 | `[ ]` |
| 10.6 | Remove unused dependencies: `axios`, `next-auth`, `react-hook-form`, `zod` from `package.json` | 🟢 | `[ ]` |
| 10.7 | Remove dead `Sidebar.module.css` (references undefined CSS vars, not imported by any component) | 🟢 | `[ ]` |
| 10.8 | Consolidate duplicate route guard logic — both `lib/protected-route.js` and `AppShell.js` have independent auth checks | 🟢 | `[ ]` |

---

## Phase 11: Frontend Accessibility & Code Quality

**Origin:** `FRONTEND_AUDIT.md` — findings regarding ARIA attributes, keyboard accessibility, and code quality consistency.

### Chetan — Frontend & Deployment

| # | Task | Priority | Status |
|---|------|----------|--------|
| 11.1 | Add `role="progressbar"`, `aria-valuenow`, `aria-valuemin`, `aria-valuemax` to `<Progress />` | 🟡 | `[ ]` |
| 11.2 | Add `aria-hidden="true"` to `<Skeleton />` | 🟡 | `[ ]` |
| 11.3 | Add `role="alert"` and `aria-live="polite"` to `Toast` container | 🟡 | `[ ]` |
| 11.4 | Fix keyboard accessibility (add `role="button"`, `tabIndex`) for interactive `<div>` elements | 🟡 | `[ ]` |
| 11.5 | Replace string concatenation with `cn()` utility in `dialog.jsx`, `textarea.jsx`, `card.jsx` | 🟢 | `[ ]` |
| 11.6 | Fix empty dependency array in `chat/page.js` `useEffect` that loads doc checklist | 🟢 | `[ ]` |
| 11.7 | Add `role="radio"` / `aria-checked` to `RoleSelector.js` | 🟢 | `[ ]` |
| 11.8 | Replace local `Input` with shared `<Input>` in `admin/students/page.js` | 🟢 | `[ ]` |
| 11.9 | Use shared UI components in `admin/knowledge/page.js` instead of raw HTML elements | 🟢 | `[ ]` |
| 11.10 | Sanitize server-side API error details on the client (don't leak backend stack traces) | 🟢 | `[ ]` |

---

## Phase 12: Backend Scalability & Architecture Gaps

**Origin:** `ARCHITECTURE_REVIEW.md` — backend architectural limitations for scale and test infrastructure.

### Vishank — Agents & Graph

| # | Task | Priority | Status |
|---|------|----------|--------|
| 12.1 | Share DB session between agents instead of opening independent sessions | 🟠 | `[ ]` |
| 12.2 | Add queue for agent requests to prevent DB connection pool exhaustion under load | 🟠 | `[ ]` |
| 12.3 | Add test suite infrastructure (pytest, conftest, async fixtures, test DB) | 🟠 | `[ ]` |

### Shubham — Services & Data

| # | Task | Priority | Status |
|---|------|----------|--------|
| 12.4 | Fix missing Admin API router (endpoints for the admin dashboard features) | 🟠 | `[ ]` |
| 12.5 | Add queue/rate-limiting for the single-threaded OCR pipeline | 🟠 | `[ ]` |
| 12.6 | Migrate ChromaDB to HTTP client mode for horizontal scalability | 🟠 | `[ ]` |
| 12.7 | Implement caching (Redis) for static DB queries (document checklists, templates) | 🟡 | `[ ]` |

---

## Effort Summary by Person

| Person | Ph 0 | Ph 1 | Ph 2 | Ph 3 | Ph 4 | Ph 5 | Ph 6 | Ph 7 | Ph 8 | Ph 9 | Ph 10 | Ph 11 | Ph 12 | Total |
|--------|------|------|------|------|------|------|------|------|------|------|-------|-------|-------|-------|
| **Vishank** | 7 | — | — | 5 | 2 | 1 | 1 | 3 | 3 | 2 | 1 | — | 3 | **28** |
| **Shubham** | 5 | 6 | 6 | 2 | 5 | 1 | 2 | 3 | 3 | 4 | 3 | — | 4 | **44** |
| **Chetan** | 5 | 2 | — | 2 | 3 | 4 | 11 | 3 | 3 | 6 | 4 | 10 | — | **53** |

---

## Milestone Timeline

| Milestone | Phases | Estimated Effort | Target |
|-----------|--------|------------------|--------|
| **M1: App boots without errors** | Phase 0 | 1 day | Day 1 |
| **M2: Bad docs rejected before OCR** | Phase 1 | 1 day | Day 2 |
| **M3: PaddleOCR + true streaming** | Phase 2 | 1.5 days | Day 3-4 |
| **M4: Agent conducts structured interview** | Phase 3 | 2 days | Day 5-6 |
| **M5: Auto-verify + auto-fill working** | Phase 4 | 2 days | Day 7-8 |
| **M6: Explainable UI + payment gateway** | Phase 5 | 1.5 days | Day 9-10 |
| **M7: Security hardening** | Phase 6 | 1 day | Day 11 |
| **M8: Tests + CI** | Phase 7 | 1.5 days | Day 12-13 |
| **M9: DigiLocker integration (blocked)** | Phase 8 | 2 days (code) + approval | Day 14+ |
| **M10: Production security hardening** | Phase 9 | 1 day | Day 15 |
| **M11: Architecture audit remediation** | Phase 10 | 1 day | Day 16 |
| **M12: Frontend polish & accessibility** | Phase 11 | 1.5 days | Day 17-18 |
| **M13: Backend scalability** | Phase 12 | 2 days | Day 19-20 |
| **Total** | **All** | **~19 days** | **Day 20** |

---

## Notes

- Tasks within each phase are ordered by dependency — complete top to bottom
- Vishank and Shubham can work in parallel on Phases 0-2 (no cross-dependencies)
- Chetan's Phase 3+4 work depends on Vishank's agent changes and Shubham's cross-verifier
- Phase 8 (DigiLocker) is fully blocked on institutional partnership registration — code can be written but not tested against live API
- Phase 9 contains post-audit fixes from the Day 6 security audit. Fix 9.1 (remove `is_system_admin` bypass) is the highest priority — it closes a privilege escalation gap if the DB flag is set incorrectly
- Phase 10 is derived from the full-stack architecture audit (`ARCHITECTURE_REVIEW.md` + `FRONTEND_AUDIT.md`). These are cleanup/observability tasks — they don't block earlier phases
- Any task marked 🔴 should be prioritized before touching anything else
- If a task takes longer than estimated, flag it in daily standup — don't block dependent tasks
