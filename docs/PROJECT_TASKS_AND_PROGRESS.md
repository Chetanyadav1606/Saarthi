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

## Effort Summary by Person

| Person | Ph 0 | Ph 1 | Ph 2 | Ph 3 | Ph 4 | Ph 5 | Ph 6 | Ph 7 | Ph 8 | Total |
|--------|------|------|------|------|------|------|------|------|------|-------|
| **Vishank** | 7 | — | — | 5 | 2 | 1 | 1 | 2 | 3 | **21** |
| **Shubham** | 5 | 6 | 6 | 2 | 5 | 1 | 2 | 2 | 3 | **32** |
| **Chetan** | 5 | 2 | — | 2 | 3 | 3 | 5 | 3 | 3 | **26** |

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
| **Total** | **All** | **~13.5 days** | **Day 14+** |

---

## Notes

- Tasks within each phase are ordered by dependency — complete top to bottom
- Vishank and Shubham can work in parallel on Phases 0-2 (no cross-dependencies)
- Chetan's Phase 3+4 work depends on Vishank's agent changes and Shubham's cross-verifier
- Phase 8 (DigiLocker) is fully blocked on institutional partnership registration — code can be written but not tested against live API
- Any task marked 🔴 should be prioritized before touching anything else
- If a task takes longer than estimated, flag it in daily standup — don't block dependent tasks
