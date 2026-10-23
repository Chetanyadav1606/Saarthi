# Saarthi — Quantitative Test Plan

> Goal: measure the platform's true ability to perform — throughput, latency, accuracy,
> reliability, and security — with numbers, not impressions.
> Stack under test: FastAPI + PostgreSQL + ChromaDB + Ollama (`nomic-embed-text` for embeddings,
> `qwen3.5:4b` for chat, `qwen3-vl:4b` for vision OCR fallback) + PaddleOCR (CPU-only, `paddlepaddle==2.6.2`) +
> Next.js (App Router, v16.2.6) + Socket.IO (`python-socketio` ASGI wrapper) + Razorpay.
> Run all tests against a **staging clone** (seeded DB + warm Ollama), never production.

---

## 0. Test environment & prerequisites

- [ ] Staging env mirrors prod config (`APP_ENV=staging`, `DATABASE_URL`, `.env` model names).
- [ ] DB seeded via `python -m app.seed` (seeded accounts: `admin@saarthi.dev / Admin@123`, `student@saarthi.dev / Student@123`, `john@saarthi.dev` system admin).
- [ ] Unified password policy configured for all synthetic load users: **8–16 characters**, at least 1 uppercase letter (`[A-Z]`), 1 numeric digit (`[0-9]`), and 1 special symbol (`[^A-Za-z0-9]`).
- [ ] Ollama warmed: pull `nomic-embed-text`, run one embed (cold first-embed ≈ 11s). Verify `EMBEDDING_MODEL_NAME=nomic-embed-text` (generative models silently fail in `/api/embeddings`).
- [ ] Knowledge base ingested (`POST /knowledge/ingest-defaults`: 30 FAQs + 45 admission entries).
- [ ] Baseline dataset sizes recorded: `users`, `documents`, `tickets`, `audit_logs`, Chroma count (PostgreSQL `KnowledgeEntry.chroma_id` pointer count MUST equal Chroma vector count).
- [ ] Tools installed: k6 (or Locust), Playwright (`npx playwright test`), Lighthouse CI, PostgreSQL `EXPLAIN ANALYZE` access.

---

## 1. API load & scalability

### 1.1 Baseline load test
- **Method:** k6/Locust, 50 concurrent virtual users (VUs), 10-min steady state, seeded authed JWT tokens for all 5 roles (`student`, `mentor`, `department_coordinator`, `admin`, `system_admin`).
- **Endpoints (priority):** 
  - Auth: `POST /api/v1/auth/login` (valid 8–16 char compliant passwords)
  - Dashboards: `GET /api/v1/coordinator/dashboard`, `GET /api/v1/admin/applications`, `GET /api/v1/admin/users`, `GET /api/v1/sysadmin/dashboard`
  - Extraction & Profile: `POST /api/v1/documents/upload`, `POST /api/v1/documents/start-extraction`, `POST /api/v1/merge`, `POST /api/v1/admission/apply-profile`
  - Payments & Chat: `POST /api/v1/payments/pay`, `POST /api/v1/chat/`, `GET /api/v1/messages/conversations`, `GET /api/v1/sysadmin/audit`
- **Metrics:** p50/p95/p99 latency, throughput (RPS), error rate.
- **Pass criteria:** p95 < 500ms for CRUD reads; p95 < 2s for chat/RAG; error rate < 0.1%.

### 1.2 Bcrypt & CPU saturation test (auth ceiling)
- **Method:** Ramp concurrent `POST /auth/login` requests from 10 to 100 VUs to isolate CPU cost of bcrypt hashing (`auth_service.verify_password`).
- **Metrics:** FastAPI/Uvicorn CPU utilization %, thread-pool queue depth, p95 login latency.
- **Pass criteria:** CPU < 85% at 40 concurrent logins; async event loop remains responsive (health check `GET /api/v1/health` p95 < 100ms during login burst).

### 1.3 Stress test (find the ceiling)
- **Method:** Ramp VUs across all routers until 5xx/timeouts appear; record max sustainable RPS.
- **Metrics:** Breaking-point RPS, which layer fails first (PostgreSQL pool exhaustion, Ollama HTTP timeouts, Chroma connection drop, Uvicorn worker starve).
- **Outcome:** Calibrate `RateLimitMiddleware` (baseline 200 req/60s) and autoscale replica rules from the breaking threshold.

### 1.4 Spike test (result-day / merit-list burst)
- **Method:** 10x baseline burst for 5 min (simulates admission offer announcement / result rush), then sudden drop.
- **Metrics:** Recovery time to p95 baseline, 5xx count during spike, zero data loss (PostgreSQL row counts before/after).
- **Pass criteria:** Recovery < 2 min; zero lost writes or dropped transactions.

### 1.5 Endurance / soak test
- **Method:** 50% of max sustainable load for 4–8 hours (continuous auth, chat queries, periodic polling, active Socket.IO connections).
- **Metrics:** Memory leak detection (RSS growth), DB connection pool leakage, JWT refresh rotation stability, Chroma/PostgreSQL parity at end.
- **Pass criteria:** Flat memory curve; zero DB pool timeouts; zero orphaned Chroma entries.

### 1.6 Concurrency correctness & two-step verification
- **Method:** Parallel conflicting writes executed simultaneously (repeat × 50):
  - **Payment Idempotency:** Double-pay same semester fee (guarded by `uq_payment_user_fee_semester`).
  - **Two-Step Verification:** Concurrent mentor review (`mentor_review` written to `verification_details` without changing status) vs admin verify (`VERIFIED` status). Ensure mentor review never overrides or clobbers admin verification.
  - **Application Updates:** Concurrent `POST /admission/apply-profile` fill-if-empty updates vs manual applicant edits (manual edits must never be overwritten).
  - **Mentor Assignment:** Concurrent mentor allocation to the same student ticket.
- **Metrics:** Duplicate-payment count (= 0), lost-update count (= 0), invalid status transitions (= 0).
- **Pass criteria:** 0 duplicate charges; 0 lost updates; exact state consistency across all 50 iterations.

---

## 2. AI / RAG & OCR quality

### 2.1 Retrieval quality (golden set)
- **Method:** Execute a standardized benchmark of 50 curated Q&A pairs covering admission criteria, fee breakdowns, document requirements, hostel rules, reservation policies, and placement records.
- **Endpoints:** `POST /api/v1/chat/search` and `POST /api/v1/chat/`.
- **Metrics:** Hit-rate@1, Hit-rate@3, Mean Reciprocal Rank (MRR), end-to-end answer correctness (human-graded pass/fail).
- **Pass criteria:** Hit-rate@3 ≥ 90%; answer correctness ≥ 85%. Automated test re-runs after any knowledge ingest or FAQ update.

### 2.2 Embedding & ingest performance
- **Method:** Measure cold vs warm embed times using `nomic-embed-text`; time full ingest of 75 seed entries (`app/data/default_faqs.py` + `admission_knowledge.py`).
- **Metrics:** Cold-embed latency (baseline ≈ 11s), warm p95 embed latency, total ingest duration, Chroma client timeout count.
- **Pass criteria:** Warm p95 < 2s; zero silent ingest failures; PostgreSQL `KnowledgeEntry` count == Chroma count.

### 2.3 PaddleOCR throughput & concurrency limits
- **Method:** Benchmark CPU-only PaddleOCR (`paddlepaddle==2.6.2`, `paddleocr==2.8.1`) on 20–30 sample documents (Aadhaar, Leaving Certificates, 10th/12th Marksheets) under clean scans, mobile photos, skewed orientation, and low-light.
- **Concurrency Test:** Run 1, 2, 4, and 8 concurrent document extraction requests (`POST /documents/start-extraction`).
- **Metrics:** 
  - Extraction accuracy: Field-level precision/recall per document type.
  - Resource usage: Peak RAM per worker (target < 500MB), CPU load %.
  - Extraction throughput: Documents processed per minute on CPU.
- **Pass criteria:** Field precision ≥ 95% on clean scans; extraction concurrency limit established (e.g. semaphore queue cap at 2–4 workers) to prevent CPU starvation.

### 2.4 Auto-verification & fallback quality
- **Method:** Run verification-agent decision pipeline against ≥ 100 ground-truth labeled documents.
- **Metrics:** Precision, recall, **false-accept rate** (auto-verified but contains invalid/tampered data), manual review escalation rate.
- **Pass criteria:** False-accept rate = 0% (safety-critical for admissions); manual review escalation rate < 30%.

---

## 3. Database & storage

| # | Test | Method / Target | Metrics | Pass Criteria |
|---|---|---|---|---|
| 3.1 | **Hot Query `EXPLAIN ANALYZE`** | Benchmark `GET /coordinator/dashboard`, `GET /admin/applications` with status filters, and verification queue at 10k, 100k, and 1M `users` rows | Execution time, sequential scans vs index scans | No sequential scans on hot paths; query execution < 100ms at 100k rows |
| 3.2 | **Audit Log Index Scalability** | Query `GET /sysadmin/audit` with pagination and date filters at 100k, 500k, and 1M `audit_logs` rows | Response latency, index scan on `(created_at, action, user_id)` | p95 < 200ms; zero table scans |
| 3.3 | **ChromaDB Scaling Curve** | Query vector retrieval latency with 75 entries vs 5,000 and 10,000 entries | Search latency (ms) | Degradation curve quantified; alert threshold set |
| 3.4 | **Alembic Migration & Rollback** | Execute `alembic upgrade head` and downgrade step on staging clone | Migration execution time, orphan revision check | Execution < 5 min; clean rollback with zero orphaned version rows |
| 3.5 | **Dual-Store Parity** | Verify PostgreSQL `KnowledgeEntry.chroma_id` vs Chroma collection item count after soak and bulk ingest | Orphan count (`chroma_id` pointing to missing vector or vice-versa) | 0 orphaned records |

---

## 4. Frontend & realtime

| # | Test | Method / Target | Metrics | Pass Criteria |
|---|---|---|---|---|
| 4.1 | **Core Web Vitals per Role** | Run Lighthouse CI on Dashboards for all 5 roles (`student`, `mentor`, `coordinator`, `admin`, `system-admin`) | LCP, INP, CLS | LCP < 2.5s, INP < 200ms, CLS < 0.1 |
| 4.2 | **Admin Data Tables (500+ rows)** | Load and filter student directory, application review list, and audit viewer | DOM render time, client filtering interaction latency | Interaction < 1s; pagination active |
| 4.3 | **Playwright E2E Full Journey** | Automated user flow: Registration (compliant password) → Login → Document Upload → OCR Extraction → Profile Merge → Apply → Verification (Mentor Review + Admin Verify) → Fee Payment | Step execution durations, flake rate over 20 consecutive runs | 0 flakes; total completion time within baseline + 20% |
| 4.4 | **Socket.IO Realtime Scalability** | 500 concurrent WebSocket connections authenticated via JWT into `user:{id}` rooms; trigger broadcast notification surge | Event delivery p95 latency, reconnection rate after temporary network drop | p95 latency < 1s; 100% reconnection success |
| 4.5 | **Unread-Badge Polling Storm** | Simulate 1,000 active browser tabs polling `/api/v1/messages/unread-count` every 15s (~67 RPS) | Additional background RPS impact on core API latency | Core CRUD p95 degrades by < 10%; exponential backoff triggers if tab is inactive |

---

## 5. Security & resilience (quantitative)

| # | Test | Target / Method | Metrics | Pass Criteria |
|---|---|---|---|---|
| 5.1 | **Rate-Limiting Proof** | Send > 200 requests within 60 seconds from a single IP to trigger `RateLimitMiddleware` | HTTP 429 response rate on request #201+ | 100% of excess requests return 429 |
| 5.2 | **RBAC Matrix Enforcement** | Exhaustive matrix test: 5 roles × 17 routers across all unauthorized endpoints | HTTP 403 Forbidden rate | 100% of unauthorized requests return 403; zero role escalation leaks |
| 5.3 | **Password Policy Schema Fast-Fail** | Submit passwords violating length (<8 or >16), missing uppercase, missing numbers, or missing special symbols to `/auth/register`, `/auth/login`, and `/auth/reset-password` | HTTP 422 Unprocessable Entity rate; backend CPU usage | 100% rejected at Pydantic layer (HTTP 422) before hitting DB or invoking bcrypt |
| 5.4 | **Token & CSRF Rejection** | Test expired JWT, forged signature, refresh token reuse, and missing double-submit CSRF cookie | HTTP 401 / 403 rejection rate | 100% rejected |
| 5.5 | **Payment Signature Tampering** | Replay payment webhooks, submit forged Razorpay HMAC signatures, and reuse order IDs | Verification rejection rate | 0 forged payments accepted |
| 5.6 | **Audit Log Completeness** | Execute all monitored actions (`user.login`, `user.login_failed`, `user.register`, `document.verify`, `document.review`, `user.role_change`, `user.delete`) and query `/api/v1/sysadmin/audit` | Captured log event percentage | 100% of covered security actions recorded in `audit_logs` |
| 5.7 | **Ollama / Chroma Outage Resilience** | Terminate Ollama or Chroma service during active user queries | Chat API status code and response payload | 0 HTTP 500 errors; graceful fallback responses returned via `rag_service` fallback handler |

---

## 6. Execution order (highest signal per effort first)

1. **Phase 1: Baseline Load & Core Hardening (Days 1–2)**
   - §1.1 Baseline load test (k6, 50 VUs)
   - §5.2 RBAC 403 matrix & §5.3 Password policy schema validation
   - §5.1 Rate limiter verification
2. **Phase 2: AI & OCR Precision Verification (Days 3–4)**
   - §2.1 RAG golden-set benchmark (50 Q&As)
   - §2.3 PaddleOCR accuracy and CPU concurrency cap calibration
   - §2.4 Auto-verification false-accept evaluation
3. **Phase 3: Stress, Spike & Soak (Days 5–6)**
   - §1.2 Bcrypt CPU saturation test
   - §1.3 & §1.4 Stress & Spike burst testing
   - §1.5 Concurrency correctness (two-step verification & duplicate fees)
   - §1.4 8-hour soak test for memory/pool leakage
4. **Phase 4: Frontend, Realtime & Database Optimization (Days 7–8)**
   - §4.1 Lighthouse Core Web Vitals & §4.3 Playwright E2E full journey
   - §4.4 Socket.IO connection burst & §4.5 Polling storm mitigation
   - §3.1 Database query optimization (`EXPLAIN ANALYZE`) & §3.2 Audit log scaling

---

## 7. Reporting template (per test run)

```
Date:            YYYY-MM-DD
Env:             staging (Commit SHA: _______, Seed DB size: _______, Ollama warmed: Yes/No)
Test:            §<section> <test_name>
Tool / Config:   k6 / Locust / Playwright (VUs=____, Duration=____, Script: ________)
Key Metrics:     p50=_____ms | p95=_____ms | p99=_____ms | RPS=_____ | Error Rate=_____%
AI/OCR Metrics:  Hit-Rate@3=_____% | Field Precision=_____% | False-Accept Rate=_____%
Pass / Fail:     PASS / FAIL (vs section criteria)
Identified Gaps: [Bottlenecks, memory leaks, pool timeouts, or unexpected 5xx]
Action Items:    [Link to PR or tracking issue]
```
