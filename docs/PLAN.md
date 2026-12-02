# Saarthi — Development Plan

<!-- This is the single decision document: WHAT we are building and HOW.
     Written while consolidating docs/analysis/. Every section is numbered because
     other docs cite it (PLAN §6.4). There are NO open questions: every gap from the
     analysis is settled by a numbered assumption in §3. -->

| | |
|---|---|
| **Product** | Saarthi — AI-assisted engineering-college admission and onboarding platform |
| **Stack** | Next.js 16.2.6 → FastAPI 0.115 / SQLModel 0.0.22 → PostgreSQL + ChromaDB + Ollama; Socket.IO; Razorpay |
| **Data / source of truth** | The running PostgreSQL database and the code in this repository. The legacy docs in `docs/source/` are frozen inputs; where they disagree with code, code wins (F-F57). Demo data comes from `backend/app/seed.py` plus the dev seed in §8.3. |
| **Open questions** | None blocking. Every gap is settled by an assumption in §3 (A-01…A-48; A-43…A-48 were added 2026-12-02 for Waves 7–8). |
| **Plan version** | v1.0 — 2026-10-22 |

### Document map

| File | Contents |
|---|---|
| `docs/PLAN.md` | This plan — the single decision document |
| `docs/plan/waves.md` | The backlog: every wave broken into stories with endpoints, tables, rule references and done-when |
| `docs/plan/api-catalogue.md` | Every API operation, grouped by router, with screen and permission |
| `docs/plan/schema-usage.md` | How each of the 42 screens maps onto the 22 tables; what we add; how gaps are handled |
| `docs/analysis/A…F` | The analysis pack, cited as **[A] [B] …** |
| `docs/source/MANIFEST.md` | The frozen source keys and what is missing |
| `TRACKER.md` | Where we are, what is next, what deviated |
| `CLAUDE.md` | Agent entry point — read this first |

---

## 1. What we are building

**Saarthi is an existing product, not a greenfield build.** It already has 5 roles, 42 frontend screens, 150 API operations and 22 database tables (`A-F5`, `A-F11`, `F-F6`). This programme makes it **safe, correct, fast and maintainable** without adding new product surface.

The product covers the full engineering-admission funnel: public signup → admission application → document upload and OCR → cross-verification → mentor review → admin verification → fee payment → orientation and onboarding. Five roles use it:

| Role | What they do | Landing |
|---|---|---|
| Student / applicant | Apply, upload documents, chat, complete tasks, pay, raise tickets | `/dashboard` |
| Mentor | Review assigned students' documents (recommendation only), notes, tickets, messages | `/mentor` |
| Department coordinator | Department applicants, interviews, reports | `/coordinator` |
| Admin | Applications, verification, analytics, knowledge base, mentors, tickets | `/admin` |
| System admin | Users, roles, permissions, audit, health, platform config | `/system-admin` |

### 1.1 In scope

1. **The docs-first system itself** — source manifest, six analysis files, this plan, wave backlog, API/schema catalogues, tracker and agent entry point.
2. **Critical security and correctness fixes** — Phase 0. The current code lets anyone self-register as `admin`/`system_admin`, lets a staff user promote themselves via `PATCH /users/me`, trusts a client-supplied payment amount, and accepts mock payment signatures by default (B-F2, B-F25, B-F26, D-F30–D-F32). These ship before any performance work.
3. **The existing performance programme** — `plan.md` phases 0–6, re-cut into Waves 1–5 with measurement gates (F-F53).
4. **Correctness and data-integrity work** — Wave 6: coordinator department scoping, approval preconditions, structured rejection errors, interview validation, task automation, known OCR defects.
5. **Hardening** — CI, Sentry/logs, load tests, multi-worker safety, full regression, fresh-clone bootstrap.

### 1.2 Not in this phase (and how each plugs in later)

| Not now | Why | Later |
|---|---|---|
| Multi-tenancy / institutions | No tenant column; separate proposal (`A-F12`) | Add `institution_id` + RLS in a dedicated programme |
| LMS, attendance, exams, placements | Out of product scope (`A-F1`) | Separate product area |
| MFA, device/session list, token revocation | High effort, not a current blocker (`B-G2`) | Add `token_version` + session table |
| httpOnly-cookie auth | Explicitly deferred (`PERF §7`; B-F10) | Frontend auth migration |
| Real token streaming | No LLM synthesis; the agent is deterministic (`D-F41`) | Remove the flag now; implement later only if generation is added |
| Perceptual/cross-user duplicate detection | Exact-hash dedup is live (`C-F13`) | Wire `duplicate_detector.py` after a false-positive policy exists |
| Document version history | Re-upload replaces today (`C-F14`) | Add `document_versions` when audit/legal requires it |
| Message edit/delete | Columns exist, no endpoints (`D-F22`) | Add when messaging becomes a record |
| Notification preferences/retention | Not modelled (`D-F27`) | Add preferences + retention job |
| Auto-verify high-confidence documents | Violates the two-step rule (`C-F23`) | Only with an explicit policy change |
| S3/object storage, Razorpay webhooks/reconciliation | Local disk + synchronous verify work today | Add media storage and a webhook ledger |
| Mobile app, offline mode | Web-only product | Separate client |

---

## 2. What the documents tell us

The full evidence is in `docs/analysis/A…F`. The findings that shape the plan:

| # | Finding | How we handle it |
|---|---|---|
| F1 | **The source docs describe intent, not reality.** `AGENTS` claims a registration allowlist and double-submit CSRF; neither is true. `BRAIN`/`AUDIT`/`TODO` are 1–3 months stale (F-F57). | Code, `ROUTES` and `SCHEMA` are authoritative. Never edit `docs/source/`; record contradictions in analysis and assumptions. |
| F2 | **Three privilege-escalation paths are live:** public registration accepts any role; `PATCH /users/me` lets staff become `system_admin` and anyone set `admission_status`; admin PATCH changes roles without the flag/RBAC/audit (B-F2, B-F25, B-F26). | Phase 0-02…0-04: allowlists, explicit self-service fields, one audited role service. |
| F3 | **Payment integrity is broken by default:** client sets the order amount, verification enrolls regardless, mock signatures are accepted, test keys are committed (D-F30–D-F32). | Phase 0-06: server-side fee amount, fail-closed test mode, idempotency, key rotation. |
| F4 | **Two-step verification works and must not regress:** mentor accept records `verification_details.mentor_review` and leaves status; only admin verify sets `VERIFIED` (C-F16, E-F5). | Keep the rule; add regression tests; remove coordinator/admin shortcuts that set `VERIFIED`. |
| F5 | **The surface is broad:** 42 screens, 150 operations, 22 tables, 18 routers (A-F5, A-F11, F-F5/F-F6). | Catalogues are exhaustive; screen IDs are the traceability key. |
| F6 | **OCR is synchronous inside the request**, in three tiers, with exact engine labels (C-F6–C-F12). | Wave 3 adds `document_jobs` + 202; tier order and labels are frozen. |
| F7 | **Query offenders are measured:** admin dashboard 16 queries, applications 1+2N, all-documents 1+N, mentor stats 1+N+1 (E-F19–E-F21, E-F3; `PERF §5`). | Wave 2 rewrites to ≤3/≤4/≤3/≤3 and adds a query-count regression test. |
| F8 | **Coordinator has no department model**; every coordinator sees all students, and the dashboard uses one `AsyncSession` concurrently (E-F11, E-F12). | Wave 6-01 adds `users.department` + scoping; Wave 2 fixes the concurrency bug as part of the dashboard rewrite. |
| F9 | **Health/startup are fragile:** missing `redis_client`, unbound `doc_count`, one probe for liveness and readiness, blocking seed on boot (F-F37–F-F39). | Phase 0-10 + Wave 1: split live/ready, fix symbols, make startup work lazy/bounded. |
| F10 | **Quality gates are aspirational:** 33 scripts, 2 pytest suites, 5 benchmarks, 1 invalid Playwright spec, no CI (F-F28–F-F32). | Phase 0-13/0-14 build the probe; Hardening adds CI and a real E2E suite. |
| F11 | **RAG failures are silent and “streaming” is one chunk** (D-F41, D-F43). | Wave 5: structured failure + health, relevance floor, remove the fake stream flag. |
| F12 | **Seed and role smoke are incomplete:** no mentor/coordinator/sysadmin, no volume data (F-F23, F-F26). | Dev-only seed command in Wave 0/1; never production data. |

---

## 3. Working assumptions (taken from the documents)

Every open question from `docs/analysis/` resolves here. Each assumption is a setting or a single code path, so it can change later without rework.

| ID | Topic | Assumption | Basis |
|---|---|---|---|
| A-01 | Programme mode | Existing product in maintenance + optimization mode. This programme adds no new end-user features beyond the fixes listed; docs describe reality, not aspiration. | `A-F1`; user instruction |
| A-02 | Registration and self-service allowlist | Public `POST /auth/register` accepts only `student`, `mentor`, `department_coordinator`; anything else is 403. `PATCH /users/me` accepts only `full_name`, `phone`, `avatar_url` (added to the self-service schema). `role`, `admission_id`, `admission_status`, `stage`, `fee_quota`, `hostel_room_type`, `mentor_id` are never self-service. | B-F2, B-F25, B-Q1, B-Q7; `AGENTS:Auth rules` |
| A-03 | Token type | `get_current_user` and the socket handshake require `type == "access"`; `/auth/refresh` requires `type == "refresh"`. A refresh token is rejected as an access token. | B-F9, B-Q2 |
| A-04 | Google dev backdoor | The literal `dev-token` is accepted only when `APP_ENV == "development"` **and** `GOOGLE_DEV_TOKEN_ENABLED=true`; it is documented in `.env.example` and startup logs. | B-F4, B-Q3 |
| A-05 | CSRF contract | The API uses Bearer tokens and keeps the Origin/Referer check. In production, a state-changing request with **both** headers absent is rejected. Do not claim double-submit cookies. | B-F18, B-Q4 |
| A-06 | Role authority and synchronization | `user.role` is the guard authority. Every role change goes through one sysadmin-only service that also sets `is_system_admin`, syncs `UserRoleLink`, writes an audit row, and rejects self-demotion of the last system admin. `/admin/users/{id}` and `/users/{id}` cannot change `role`. | B-F5, B-F15, B-F26, B-Q5, B-Q8 |
| A-07 | Token revocation | Deferred. Password reset does not invalidate existing JWTs; record the risk. Add `token_version` when session management lands. | B-G2, B-Q6 |
| A-08 | Admission state authority | `AdmissionStatus` is authoritative; `OnboardingStage` is derived from it by one mapping function. Both columns stay for compatibility, but only that function writes the stage. | C-F1, C-G1, C-Q1 |
| A-09 | Student document subset | The `/admission` 5-document flow is the guided MVP. The category checklist (9–15 docs) is shown as “required by category”, not enforced on the guided path. | C-F19, C-F20, C-Q2 |
| A-10 | Async extraction contract | `POST /documents/start-extraction` validates, enqueues and returns **202** `{job_id, document_ids}`. `POST /documents/{id}/process-ocr` remains synchronous behind a debug flag. | C-F12, C-F28, C-Q3; `PERF` P3.3 |
| A-11 | Known extraction defects | The four defects (LC `reasonForLeaving`, Aadhaar address, SSC subject header, Tier-0 tables) are deferred to Wave 6, after performance gates. | C-F24–C-F27, C-Q4 |
| A-12 | Re-upload semantics | Re-upload replaces the previous document and file; no version history this phase. The replacement writes an audit row and invalidates the old extraction. | C-F14, C-G4, C-Q5 |
| A-13 | Duplicate detection | Exact SHA-256 dedup stays. Perceptual/cross-user dedup is not wired; `duplicate_detector.py` is either used in Wave 6 or deleted. | C-F13, C-Q6 |
| A-14 | Route authority | `ROLE_ROUTES` in `frontend/lib/roles.js` is the single source for route access. `AppShell`, `NAV_CONFIG` and per-page wrappers must agree with it; add a test. | A-F10, A-G1, A-Q1 |
| A-15 | Staff previews | No cross-role previews. A wrapper only admits its own role; staff inspect student data through staff detail pages, not by opening student routes. | A-F10, A-Q2 |
| A-16 | Permissions page | `/system-admin/permissions` stays a separate read-only matrix page and is added to `ROLE_ROUTES`. | A-Q3 |
| A-17 | Mentor schedule | `/mentor/schedule` is a labelled placeholder this phase. It is added to `ROLE_ROUTES`; no new backend endpoint. `meetings_scheduled` stays 0 until a meetings model exists. | A-Q4, E-F10 |
| A-18 | Review vs approve split | Mentors recommend document outcomes; coordinators screen applications; **admins are the only final approvers and the only actors who set `VERIFIED`**. Coordinators may not set `VERIFIED`/`ENROLLED`. | A-Q5, C-F16, E-F13 |
| A-19 | Payment surface of record | Razorpay `/api/v1/payment/*` + `FeePayment` is the product of record. `/api/v1/payments/*` + `Payment` is legacy/mock, not used by the student UI, and is removed after its mock UI/tests are retired. | D-F29, D-Q1 |
| A-20 | Money and order integrity | Money is **rupees** in API/schema payloads; paise only at the Razorpay SDK boundary. The server derives the amount from the fee catalogue; `create-order` rejects mismatches; `verify` checks order ownership, amount, status and signature, is idempotent, and a test-mode bypass is allowed only in development. | D-F30–D-F34, D-Q2 |
| A-21 | Message edit/delete | Out of scope. The `edited_at`/`deleted_at` columns remain unused. | D-F22, D-Q3 |
| A-22 | Notification preferences | Out of scope. Document the omission; no mute/digest/retention UI. | D-F27, D-Q4 |
| A-23 | Enrollment authority | In production, payment alone cannot set `ENROLLED`: documents must be `VERIFIED` and an admin must have approved. The demo shortcut exists only when `APP_ENV=development` and `PAYMENT_DEMO_MODE=true`. | D-F38, D-Q5 |
| A-24 | Streaming | No real token streaming this phase. Remove the `stream` flag and the fake SSE path from the API/UI contract; keep a single JSON response. | D-F41, D-Q6 |
| A-25 | RAG relevance floor | Use a configurable minimum score, default **0.25**. Below it, return a clear “I could not find this in the knowledge base” response, not a low-score citation. | D-F44, D-Q7 |
| A-26 | `/chat/direct` | Debug-only, excluded from the product contract and the frontend. It stays behind the same auth and is labelled in code; it is not a supported integration point. | D-F48, D-Q8 |
| A-27 | Approval preconditions | Admin approve/reject requires an application row and (for approve) all required documents `VERIFIED`. Re-upload marks selected documents `REJECTED` with a reason. Every action is audited. | E-F23, E-F24, E-Q5 |
| A-28 | Coordinator department scope | Add nullable `users.department`. Every coordinator query filters by the caller's department; null department means “unassigned” and is visible only to admins. Backfill from `admission_applications.program_choice` where possible. | E-F11, E-F17, E-Q2 |
| A-29 | Coordinator dashboard query | Replace `asyncio.gather` over one `AsyncSession` with one grouped query. Concurrent use of a session is forbidden. | E-F12, E-Q3 |
| A-30 | Coordinator reports, analytics and interviews | Add a read-only coordinator report endpoint (or derive from the scoped dashboard). Document the funnel denominator. Interview create/update notifies the student. | E-F15, E-F16, E-Q4, E-Q6, E-Q9 |
| A-31 | Legacy user routes and deletion | Deprecate `GET /users/` (unpaginated); `/admin/users` is the list. Deletion guards check both `role == SYSTEM_ADMIN` and `is_system_admin`. | E-F32, E-F36, E-Q7, E-Q8 |
| A-32 | Mentor task visibility | Mentors get a read-only task list on the assigned-student detail. Mentor notes are paginated. | E-F4, E-F9, E-Q1 |
| A-33 | “Pending verification” definition | Pending = `UPLOADED`, `PROCESSING`, `EXTRACTION_COMPLETED` and `FAILED`. The dashboard badge and the verification queue use the same predicate. | E-F22, E-G4 |
| A-34 | Deployment target | Docker/Kubernetes assets are the supported path; no cloud-provider-specific work this phase. Local Windows remains the dev target. **Superseded for Wave 8 by A-43 (2026-12-02).** | F-F4, F-F43, F-Q1 |
| A-35 | CI/CD | Add a minimal GitHub Actions gate in Hardening: backend lint + two pytest suites + import/OpenAPI smoke, frontend lint + build. No deployment automation. **Extended by W7-01 (full suite in CI) and W8-10 (deployment automation).** | F-F32, F-Q2 |
| A-36 | Migration discipline | Forward-only, one revision per change group, `IF NOT EXISTS` DDL, never edit history. Verify `alembic_version` has one row before/after. `create_all` is not a schema authority. | F-F21, F-F22, F-Q3; `AGENTS:Alembic` |
| A-37 | Merge-blocking tests | The two pytest suites, backend import + OpenAPI smoke, frontend lint/build, and the new security regression suite block merge. Query budgets and E2E are added in Hardening. | F-F28–F-F32, F-Q4 |
| A-38 | Observability | Sentry is env-gated (`SENTRY_DSN`); logs become JSON with token/password scrubbing. No full APM/metrics stack this phase. | F-F40–F-F42, F-Q5 |
| A-39 | Fail-closed configuration | Startup rejects the default JWT secret and a non-development `RAZORPAY_TEST_MODE=true`; access-token expiry defaults to 60 minutes; CORS origins must be explicit outside development. | B-F8, B-F23, F-F44–F-F47, F-Q6 |
| A-40 | PII and retention | No deletion pipeline this phase. Document retention; mask Aadhaar in extracted/OCR payloads where feasible; rotate/remove the committed Razorpay test keys. | B-F24, F-F45, F-F52, F-Q7 |
| A-41 | Performance gates | `PERF §5` targets are the gate, measured by `backend/scripts/perf_probe.py`: 16→≤3, 101→≤4, 501→≤3, 1+N+1→≤3, OCR 202≤500 ms, cached chat≤50 ms. | F-F53–F-F55, F-Q8 |
| A-42 | Dev seed for roles and volume | Add a dev-only seed command for mentor/coordinator/sysadmin accounts and a volume fixture (students/documents/tickets). Never run outside development. | F-F23, F-F26, F-Q9 |
| A-43 | AWS deployment (Wave 8) | Production runs on AWS: EC2 containers (API, worker, frontend) behind an ALB, with RDS PostgreSQL, ElastiCache Redis, S3, Secrets Manager and CloudWatch. **Not Lambda.** Region `ap-south-1` unless D-008 says otherwise. Local Windows stays the dev target. | Owner, 2026-12-02; `docs/DEPLOYMENT_AWS.md` §2 |
| A-44 | LLM provider | All model calls go through one provider layer (`ollama` \| `bedrock` \| `stub`). Production uses Amazon Bedrock through the Anthropic SDK with IAM-role credentials; CI uses `stub`; offline dev may use `ollama`. Model IDs are settings. | Owner, 2026-12-02; W8-01 |
| A-45 | Document extraction on Bedrock | Tier 0 (PyMuPDF text layer) is unchanged. Tier 1 = one Claude vision/PDF call with a structured-output schema for the expected type; Tier 2 = PaddleOCR + regex. Labels `Claude (Bedrock)` and `PaddleOCR + regex`. Takes effect only after D-005 is approved and the W8-02 eval gate passes; hard rule 3 is amended in the same commit. Flat→nested mapping stays by key casing. | D-005; W8-02/W8-03 |
| A-46 | Generative, grounded chat | The FAQ path generates answers only from retrieved knowledge entries, cites source IDs and streams over SSE. When nothing passes the relevance floor it returns the "not found" reply without generating. Routing stays deterministic. Supersedes ADR-08/ADR-09 once D-011 is approved. | D-011; W8-04 |
| A-47 | Vector store | pgvector on RDS replaces embedded ChromaDB; embeddings come from Bedrock Titan Text Embeddings V2. | D-007; W8-05 |
| A-48 | File storage | Uploaded documents live in a private S3 bucket (SSE-KMS). File routes keep their ownership/assignment checks and return short-lived presigned URLs. `local` storage stays for dev. | W8-06 |

---

## 4. Architecture

### 4.1 Principles

1. **Code is truth.** Source docs are frozen; contradictions are evidence, not instructions (F-F57).
2. **Security before speed.** Phase 0 ships before any optimization.
3. **Preserve the domain rules.** Three-tier OCR order, engine labels, two-step verification, fill-if-empty, exact-hash dedup and the deterministic agent graph are frozen.
4. **Small, revert-safe changes.** One story = one commit = one test gate (`PERF §2`).
5. **Measure before and after.** No performance claim without `perf_probe.py` numbers.
6. **One home per fact.** Role routes, money units, pending-status predicates and status transitions each have one implementation.
7. **Degrade honestly.** Health, RAG failures, payment mode and missing config must be visible, not silent.
8. **No new product surface.** Fix, don't expand.

### 4.2 Component diagram

```mermaid
flowchart LR
  B[Browser / Next.js 16] -->|HTTPS REST| A[FastAPI app]
  B <-->|Socket.IO /ws| S[Socket.IO server]
  A --> P[(PostgreSQL 16)]
  A --> C[(ChromaDB)]
  A --> O[Ollama\nnomic-embed-text + OCR models]
  A --> R[Razorpay test/live]
  A --> F[Local upload storage]
  S --> P
  A --> L[Audit logs / app logs]
  W[In-process document worker] --> P
  W --> O
  W --> F
```

### 4.3 Components

| Component | Responsibility | Notes |
|---|---|---|
| Next.js app | 42 routes, role shell, API client, Socket.IO client | App Router; `@/*` maps to repo root |
| FastAPI app | 18 routers, JWT auth, RBAC, middleware | Wrapped by Socket.IO in `main.py` |
| LangGraph agents | Supervisor + 7 deterministic nodes | No generative LLM; embeddings/OCR only |
| Document pipeline | Tier 0 text layer → Tier 1 GLM-OCR+Qwen → Tier 2 PaddleOCR | Synchronous today; async in Wave 3 |
| Document worker | Claims `document_jobs`, runs pipeline, emits progress | In-process, single-worker constraint until a broker |
| PostgreSQL | 22 tables: users, admission, docs, tasks, tickets, messages, payments, audit, KB | SQLModel + Alembic |
| ChromaDB | `saarthi_knowledge_base`, 75 seeded entries | Must stay in sync with `knowledge_entries` |
| Ollama | `nomic-embed-text` embeddings; `glm-ocr:q8_0`, `qwen2.5:1.5b`, `qwen3-vl:4b` | Chat model is not used for responses |
| Razorpay | Order creation + signature verification | `/payment` surface only (A-19) |
| Socket.IO | Per-user and per-role rooms; live notifications/messages | Room membership must be authorized |

### 4.4 Key flows

**Sign-in and authorization**

```mermaid
sequenceDiagram
  participant U as User
  participant F as Next.js
  participant A as FastAPI
  participant D as PostgreSQL
  U->>F: email + password
  F->>A: POST /auth/login
  A->>D: load user, verify bcrypt
  A-->>F: access (60 min) + refresh (7 d)
  F->>A: Authorization: Bearer <access>
  A->>A: decode, require type=access
  A->>D: load user, role guard + permission
  A-->>F: data or 401/403
  F->>A: POST /auth/refresh (on 401, single-flight)
```

**Document upload → extraction → two-step verification**

```mermaid
sequenceDiagram
  participant S as Student
  participant A as API
  participant J as Job worker
  participant O as OCR tiers
  participant M as Mentor
  participant AD as Admin
  S->>A: POST /documents/upload (hash, dedup, quality)
  A-->>S: 201 document UPLOADED
  S->>A: POST /documents/start-extraction
  A-->>S: 202 job_id
  A->>J: enqueue job
  J->>O: Tier 0 → 1 → 2
  O-->>J: fields, confidence, engine
  J->>A: EXTRACTION_COMPLETED / FAILED + socket progress
  M->>A: mentor accept/reject
  Note over A: accept records mentor_review only; reject sets REJECTED
  AD->>A: admin verify
  Note over A: only this path sets VERIFIED
```

**Fee payment (product of record)**

```mermaid
sequenceDiagram
  participant S as Student
  participant A as API
  participant R as Razorpay
  S->>A: POST /payment/create-order {fee_type}
  A->>A: amount = server fee catalogue
  A->>R: create order (paise)
  R-->>A: order_id
  A-->>S: order + public key
  S->>R: checkout
  R-->>S: payment_id + signature
  S->>A: POST /payment/verify
  A->>A: check ownership, amount, status, signature
  A->>A: idempotent capture + audit
  A-->>S: receipt (enrollment only if policy allows)
```

### 4.5 Environments

| Environment | Frontend | Backend | Database | Payments | Purpose |
|---|---|---|---|---|---|
| Local dev (Windows) | `localhost:3000` | `localhost:8000` | local PostgreSQL `saarthi` | Razorpay test mode + mock | Feature work, probes |
| CI | build only | pytest + import/OpenAPI | ephemeral PostgreSQL service | test mode, no network | Merge gate |
| Staging (optional) | Docker | Docker | Docker PostgreSQL | Razorpay test | Load/regression |
| Production | Docker/K8s + nginx | Docker/K8s | managed PostgreSQL | Razorpay live, test mode **off** | Real admissions |

### 4.6 Cost — size for this phase

This phase requires no new cloud services: one application host (or the existing K8s cluster), one PostgreSQL instance, local disk for uploads, and an Ollama host with enough RAM/CPU for `nomic-embed-text` and the OCR models. Chroma runs embedded. The main variable cost is model compute, not infrastructure. A production cost model is out of scope (A-34).

### 4.7 Architecture decisions

| ADR | Decision | Why not the alternative |
|---|---|---|
| ADR-01 | Keep the existing Next.js + FastAPI + SQLModel stack and pinned versions | Rewriting adds risk without solving any listed finding; pins are load-bearing (F-F3) |
| ADR-02 | Fix the three auth escalation paths in Phase 0, before performance | A faster insecure app is worse than a slower secure one (F2) |
| ADR-03 | Keep Razorpay `/payment`; deprecate `/payments` | The UI already uses Razorpay; two live payment systems double the audit surface (A-19) |
| ADR-04 | Server-authoritative fee amounts; paise only at the gateway | Client-set amounts and mixed units are the root cause of D-F30/D-F33 |
| ADR-05 | In-process `document_jobs` worker first, broker later | A broker adds deployment complexity before the job contract exists; document the single-worker constraint (PERF P6.1) |
| ADR-06 | Add `users.department` rather than a department table this phase | One nullable column unblocks scoping; a full org model is a later programme (A-28) |
| ADR-07 | Keep `user.role` as guard authority and sync RBAC links | Changing the guard source would touch every router; sync gives consistency with minimal blast radius (A-06) |
| ADR-08 | Keep the deterministic LangGraph; no generative chat | Product choice, fast and testable; RAG only retrieves stored answers (D-F39/D-F42). **Proposed to be superseded in Wave 8 by A-46 (routing stays deterministic; answers become grounded generation). Pending D-011.** |
| ADR-09 | Remove fake streaming instead of implementing tokens | No token source exists; honest JSON is cheaper and clearer (A-24). **Proposed to be superseded in Wave 8 by A-46: Bedrock provides a real token stream. Pending D-011.** |
| ADR-10 | Docs live in-repo and cite code; source pack is frozen | Prevents doc drift from silently rewriting history (F-F57) |

---

## 5. Tech stack and repository

### 5.1 Stack

| Layer | Technology | Version / constraint |
|---|---|---|
| Frontend | Next.js (App Router), React, Tailwind, shadcn/Radix | Next 16.2.6, React 18.3 |
| Frontend data | `fetch` wrapper + optional SWR | `lib/api.js` is the only API entry |
| Realtime client | socket.io-client | 4.8 |
| Backend | FastAPI, Starlette, Uvicorn | 0.115 / 0.38 / 0.32 |
| ORM / validation | SQLModel, SQLAlchemy, Pydantic | 0.0.22 / 2.0.22 / 2.8.2 |
| DB / migrations | PostgreSQL, Alembic, asyncpg | 14 revisions |
| Agents | LangGraph, langchain-core | 0.2.76 / 0.3.30 |
| Vector store | ChromaDB | >=1.5,<2 |
| Embeddings / OCR | Ollama, GLM-OCR, Qwen 2.5, PaddleOCR | `nomic-embed-text`, `glm-ocr:q8_0`, `qwen2.5:1.5b`, Paddle 2.6.2 |
| Files | PyMuPDF, pdf2image, Pillow | PyMuPDF 1.28 |
| Payments | Razorpay REST via httpx | test/live keys from env |
| PDF receipts | ReportLab | 4.2.5 (legacy mock only) |

### 5.2 Repository tree (abridged)

```text
Saarthi/
├── AGENTS.md                  # engineering rules (one source of conventions)
├── CLAUDE.md                  # agent entry point (this docs system)
├── TRACKER.md                 # live state + legacy PERF detail
├── plan.md                    # legacy PERF programme (frozen input)
├── docs/
│   ├── PLAN.md
│   ├── analysis/A…F
│   ├── plan/{waves,api-catalogue,schema-usage}.md
│   └── source/{README,MANIFEST}.md
├── backend/
│   ├── app/{routers,models,schemas,services,middleware,agents,socket}/
│   ├── alembic/versions/      # 14 revisions
│   ├── deployment/{docker,kubernetes,nginx}/
│   ├── scripts/               # perf_probe (new)
│   ├── tests/quantitative/    # 5 benchmark modules
│   └── test_*.py              # 33 standalone scripts
└── frontend/
    ├── app/**/page.js         # 42 screens
    ├── components/            # AppShell, Sidebar, ui/
    ├── lib/{api,auth,roles,protected-route}.js
    └── tests/onboarding.spec.js
```

---

## 6. Backend design

### 6.1 Modules

| Area | Router(s) | Operations | Notes |
|---|---|---|---|
| Auth | `auth` | 8 | register/login/refresh/logout/forgot/reset/google/me |
| Users | `users` | 5 | `/me`, admin list/get/update; legacy list deprecated |
| Tasks | `tasks` | 11 | templates + per-user assignments |
| Documents | `documents` | 15 | upload, extract, OCR, verify, files, cross-check |
| Admission | `admission` | 7 | application, auto-fill, apply-profile, verify |
| Merge | `merge` | 1 | stateless extraction merge |
| Tickets | `tickets` | 8 | student/staff queues, stats, auto-allot |
| Messages | `messages` | 7 | conversations, send, batch, read, contacts |
| Notifications | `notifications` | 5 | list, unread, read, read-all, announce |
| Payments (live) | `payment` | 4 | summary, create-order, verify, receipt |
| Payments (legacy) | `payments` | 5 | fees, pay, history, receipt, PDF |
| Chat | `chat` | 4 | chat, direct (debug), search, health |
| Knowledge | `knowledge` | 8 | CRUD, search, stats, ingest |
| Mentor | `mentor` | 12 | students, docs, notes, tickets, stats |
| Coordinator | `coordinator` | 7 | dashboard, students, status, interviews |
| Admin | `admin` | 26 | dashboard, applications, users, docs, analytics, export |
| Roles | `roles` | 6 | roles, permissions, assignments |
| System admin | `sysadmin` | 9 | users, role, audit, config, health |

### 6.2 API conventions

- Base path `/api/v1`; JSON everywhere except file/PDF/HTML receipt responses.
- Auth: `Authorization: Bearer <access>`; refresh only at `/auth/refresh`.
- Errors: `{"detail": "..."}`; 401/403/404/409/422/500 as appropriate. 500 detail only in development (B-F20).
- Lists: `skip`/`limit` with a cap; response either `{items,total}` or an array — documented per endpoint in the API catalogue.
- Mutations: return the changed resource or a small result object; never 200 with an empty body.
- Idempotency: payment verify and document job enqueue accept an idempotency key/order id.
- Timestamps: UTC ISO-8601. IDs: UUID strings.
- Route order: static subpaths before `/{id}` (tickets already complies).

### 6.3 Authentication and authorization

- Password policy 8–16 with upper/digit/special, enforced at schema level (B-F1).
- Access token 60 minutes (A-39); refresh 7 days; `type` checked on every path (A-03).
- `require_admin`, `require_mentor`, `require_coordinator`, `require_system_admin`, `require_permission` stay, but:
  - registration allowlist (A-02);
  - self-service allowlist (A-02);
  - one role-change service (A-06);
  - coordinator department filter (A-28);
  - no permission bypass that lets an admin grant system admin outside the service.
- System admin is the only role that can change roles; `is_system_admin` and `UserRoleLink` are updated in the same transaction.

### 6.4 State machines

| Entity | States | Allowed transitions | Owner |
|---|---|---|---|
| Admission | `NOT_APPLIED → APPLIED → DOCUMENTS_UPLOADED → DOCUMENTS_VERIFIED → APPROVED → ENROLLED`; `REJECTED` terminal | Only forward; reject from any pre-enrolled state | Admin (final), coordinator (screen only) |
| Document | `UPLOADED → PROCESSING → EXTRACTION_COMPLETED/FAILED → VERIFIED/REJECTED` | Re-upload replaces and resets to `UPLOADED`; mentor reject → `REJECTED`; admin verify → `VERIFIED` | Pipeline/mentor/admin |
| Onboarding stage | `pre_admission → documents → fee_payment → orientation → completed` | Derived from admission status by one function | System |
| Task | `PENDING → IN_PROGRESS → COMPLETED`; `OVERDUE` is a status set by the job | Manual completion or rule; overdue sweep in Wave 6 | Student/job |
| Ticket | `open → assigned → in_progress → resolved → closed` | Any staff transition; student can close own open ticket | Staff/student |
| Payment | `CREATED → ATTEMPTED → CAPTURED/SUCCESS`; `PENDING`/`FAILED`; `REFUNDED` terminal | Verify only once; idempotent replay | Gateway/service |
| Job | `queued → running → succeeded/failed` | Retry with backoff; max attempts | Worker |

### 6.5 Business rules (hard rules)

1. **Two-step verification** — mentor accept writes `verification_details.mentor_review` and does not change `status`; only admin verify sets `VERIFIED` (C-F16).
2. **Fill-if-empty** — `apply-profile` never overwrites a non-empty application field; Aadhaar is masked `XXXX-XXXX-<last4>` (C-F3).
3. **Exact dedup** — same SHA-256 for the same user returns 409; re-upload of the same type replaces (C-F13/C-F14).
4. **Tier order** — Tier 0 → Tier 1 → Tier 2; engine labels exact (C-F6–C-F9).
5. **Casing decides flat→nested** — never value type (C-F10).
6. **Money** — rupees in payloads, paise at Razorpay; amount from server catalogue (A-20).
7. **Enrollment** — documents verified + admin approved; demo shortcut only in development (A-23).
8. **Coordinator scope** — every query filters by department (A-28).
9. **Role changes** — one audited service; no self-service (A-06).
10. **Audit** — every staff mutation and export writes an `AuditLog` row (E-F37).

### 6.6 Numbers, naming and files

- Money: integer rupees in API/DB payloads; `FeePayment.amount` documented as rupees; Razorpay conversion in one adapter.
- Naming: routers plural, schemas `XRead/XCreate/XUpdate`, services verb-first, enums `UPPER_SNAKE`.
- Files: local `UPLOAD_DIR`, 10 MB cap, extension + MIME check; reject `doc/docx` until a converter exists (F-F50).
- Upload names: UUID on disk, original name preserved in DB; path never exposed to the client.
- Cache keys: `saarthi:{domain}:{id}:{version}`; TTL documented at the call site.

### 6.7 Jobs

- `document_jobs` is the contract: `id`, `document_id`, `user_id`, `status`, `stage`, `progress`, `attempts`, `lease_until`, `error`, `created_at`, `started_at`, `finished_at`.
- In-process worker started in `lifespan`; claims with `FOR UPDATE SKIP LOCKED`; heartbeat/lease; retries with backoff; max 3 attempts.
- Crash recovery re-queues `running` jobs older than the lease on startup.
- Single-worker constraint documented until a broker replaces it (PERF P6.1).

### 6.8 Audit events

`auth.login.success`, `auth.login.failure`, `auth.register`, `auth.password_reset`, `document.uploaded`, `document.replaced`, `document.extracted`, `document.mentor_reviewed`, `document.verified`, `document.rejected`, `application.submitted`, `application.approved`, `application.rejected`, `application.reupload_requested`, `application.discrepancy_resolved`, `interview.created`, `interview.updated`, `payment.order_created`, `payment.captured`, `payment.failed`, `role.changed`, `user.deleted`, `export.generated`, `knowledge.created/updated/deleted`, `settings.changed`.

---

## 7. Frontend design

### 7.1 Shell and routes

- `AppShell` is the single auth/RBAC gate; public paths are `/`, `/login`, `/signup`, `/forgot-password`, `/reset-password`.
- `ROLE_ROUTES` is authoritative (A-14); `NAV_CONFIG` renders from the same map; wrappers are role-exact (A-15).
- 42 screens are listed in `A-F5`; every screen has an ID used by the API/schema catalogues.
- `/mentor/schedule` and `/system-admin/permissions` are added to `ROLE_ROUTES`; the schedule is a labelled placeholder (A-16/A-17).

### 7.2 Data layer

- All calls go through `lib/api.js` (`api`, `admin`, `mentor`, `sysadmin`, `rbac`, `knowledge`, `documents`, `tickets`, `messages`, `payment`, `payments`).
- Never raw `fetch` + `localStorage` in pages; the 401 single-flight refresh is the only interceptor.
- Wave 4 adds SWR behind the same client; cache keys per resource; dedupe in-flight requests.
- Socket code is the only exception for the raw token.

### 7.3 Shared components

`AppShell`, `Sidebar`, `TopNavbar`, `ProtectedRoute` wrappers, `ForbiddenPage`, UI primitives in `components/ui/`, table/list/empty/error/skeleton patterns. No duplicate component trees.

### 7.4 Performance budgets

| Metric | Budget |
|---|---|
| AppShell first paint (authenticated) | ≤1 s local; no full-screen blank |
| Heaviest route first-load JS | −25% from baseline |
| Dashboard data | skeleton immediately, data ≤2 s local |
| Document upload UI | stays interactive; progress per file |
| Lighthouse performance (pilot pages) | ≥90 local, throttled |
| API list endpoints | paginated; no unbounded table |

### 7.5 Accessibility, content and errors

- Keyboard reachable dialogs/menus; focus trap; visible focus rings; labels on all inputs.
- Target viewports: 360, 768, 1280, 1440; no horizontal scroll in tables (use responsive cards).
- Copy lives in page-level constants/config; no hard-coded strings in three places.
- Every data page has loading, empty, error and forbidden states; errors show a retry, not a blank screen.
- Role matrix test asserts each role's menu and blocked routes (A-14).

---

## 8. Data plan

### 8.1 Existing model

22 tables in nine groups (`F-F6`): identity/RBAC (6), admission/documents (2), onboarding (2), support/staff (3), AI chat (1), human messaging (3), notifications (1), payments (2), knowledge/audit (2). The catalogues in `docs/plan/schema-usage.md` map every screen onto these tables.

### 8.2 Additions

| Change | Type | Purpose | Wave |
|---|---|---|---|
| `document_jobs` | new table | Async extraction, progress, retries | W3-02 |
| `document_jobs` indexes `(status, created_at)`, `(document_id)` | index | Claim + lookup | W3-02 |
| `users.department` | nullable column | Coordinator scoping (A-28) | W6-01 |
| `users.department` index | index | Coordinator filters | W6-01 |
| `fee_payments` idempotency key | unique column | Replay protection | P0-06 |
| `pg_trgm` GIN on `users.full_name`, `users.email` | index | Admin search (P2.8) | W2-08 |
| `audit_logs(created_at)`, `(actor_id, created_at)` | index | Audit page/export | W2-08 |

All migrations are forward-only, `IF NOT EXISTS`, and accompanied by a matching model change (A-36).

### 8.3 Seed and test personas

| Persona | Credentials | Purpose |
|---|---|---|
| Admin | `admin@saarthi.dev` / `Admin@123` | Existing seed |
| Student | `student@saarthi.dev` / `Student@123` | Existing seed, 12 tasks |
| Mentor | dev-seed only | Assigned students, review flow |
| Coordinator | dev-seed only | Department scoping |
| System admin | dev-seed only | Roles/audit/health |
| Volume fixture | dev-only command | 500 students, 2–5 docs each, tickets, tasks |

The dev seed is idempotent by email and never runs when `APP_ENV != development` (A-42). Tests use their own transaction/DB; no destructive test against the dev database (F-F33).

### 8.4 Query budgets

| Endpoint | Current | Target | Verified by |
|---|---|---|---|
| `GET /admin/dashboard` | 16 | ≤3 | `perf_probe.py --suite dashboard` |
| `GET /admin/applications?limit=50` | 101 | ≤4 | `--suite lists` |
| `GET /admin/all-documents?limit=500` | 501 | ≤3 | `--suite lists` |
| `GET /mentor/stats` | 1+N+1 | ≤3 | `--suite dashboard` |
| `GET /messages/conversations` | ~2N+1 | ≤4 | `--suite lists` (new) |
| `POST /documents/start-extraction` | seconds–minutes | 202 ≤500 ms | `--suite docs` |
| Chat repeated question | full embed | ≤50 ms cached | `--suite chat` |

### 8.5 Retention

Documents, OCR text, extracted fields, chat transcripts, notifications and audit logs are retained indefinitely today (F-F52). This phase documents the policy and masks Aadhaar where feasible; a deletion/retention job is a later programme (A-40).

---

## 9. Security

| # | Risk | Control | Gate |
|---|---|---|---|
| S1 | Public registration as admin/system admin | Allowlist in schema + router; test 403 for each forbidden role | P0-02 |
| S2 | `PATCH /users/me` privilege escalation | Explicit self-service allowlist; privileged fields admin/sysadmin only; test each field | P0-03 |
| S3 | Admin PATCH role escalation | Role removed from `UserUpdate`; one sysadmin service with flag + RBAC + audit | P0-04 |
| S4 | Refresh token used as access token | `type == "access"` check in HTTP + socket | P0-05 |
| S5 | Mock payment enrolls without money | Server amount, signature check, fail-closed test mode, idempotency, enrollment policy | P0-06 |
| S6 | Cross-user socket room join | Membership check on `join_conversation`; socket CORS from config | P0-07 |
| S7 | Coordinator sees all departments | `users.department` + filter on every coordinator query | W6-01 |
| S8 | CSRF contract is a no-op when headers absent | Reject state-changing requests without Origin/Referer in production | P0-11 |
| S9 | Rate limit is per-process and IP-spoofable | Redis-backed limiter; trusted-proxy config | W2-07 |
| S10 | File access checks are duplicated | Shared document policy helper; tests per role | P0-08 |
| S11 | PII in OCR payloads | Mask Aadhaar; retention documented; export audited | P0-12 / A-40 |
| S12 | Unsafe defaults | Startup assertions for JWT secret/expiry, Razorpay test mode, CORS | P0-11 |
| S13 | Committed Razorpay test keys | Remove from `.env.example` and code; rotate | P0-06 |
| S14 | Audit gaps on staff mutations | Audit service calls for every event in §6.8 | P0-12 |

**Security gate:** Phase 0 cannot close until S1–S6, S8, S10, S12–S14 have regression tests and a manual role matrix passes. This gate runs before any Wave 1 optimization.

---

## 10. Testing and quality gates

| Level | Scope | Gate |
|---|---|---|
| Unit | Password policy, allowlists, money conversion, status transitions, permission matrix, RAG threshold | Pass |
| Integration | Auth, documents/two-step, admission fill-if-empty, tasks, tickets, messages, payments (test mode), admin/coordinator scope | Pass |
| **Security suite** | Registration roles, self-service fields, role paths, token type, socket rooms, payment amount/signature | **Blocks merge** |
| Query budget | Dashboard ≤3, applications ≤4, all-documents ≤3, mentor stats ≤3, messages ≤4 | **Blocks merge after W2** |
| E2E | Student admission happy path + key negatives; mentor review; admin verify; coordinator scope; payment test mode | Pass |
| Performance | `PERF §5` budgets via `perf_probe.py` | Budgets met |
| **Wave gate** | Full suite over Phase 0 + all earlier waves on full seed; wave exit criteria checked | **Blocks the next wave** |

Per story: unit + edge cases + integration; the fast suite (pytest + import/OpenAPI smoke) for everything already built. The legacy `test_agents.py` and `test_pymupdf_capability.py` run when their surfaces change (`PERF §4.1`).

**Known test gaps to close:** no isolated test DB, no valid Playwright flow, no CI, no query-budget test (F-F28–F-F35). Hardening H-01/H-05 close them.

---

## 11. Delivery plan

### 11.1 Team and timeline

One senior full-stack developer with AI-agent assistance. Estimates: **S ≤2 h**, **M ≈ half day**, **L ≈ 1–2 days** (`PERF §6`). Calendar: Phase 0 first (security), then Waves 1–5, then Wave 6 and Hardening. No wave starts before the previous gate passes.

```mermaid
gantt
  title Saarthi delivery
  dateFormat  YYYY-MM-DD
  axisFormat  %b %d
  section Foundations
  Phase 0 security/correctness :p0, 2026-10-23, 10d
  section Performance
  Wave 1 boot/quick wins       :w1, after p0, 5d
  Wave 2 query budgets         :w2, after w1, 7d
  Wave 3 async documents       :w3, after w2, 10d
  Wave 4 frontend speed        :w4, after w3, 7d
  Wave 5 RAG/chat              :w5, after w4, 5d
  section Correctness
  Wave 6 integrity             :w6, after w5, 10d
  Hardening                    :h, after w6, 7d
  section Programme 2
  Wave 7 workflow integrity    :w7, after h, 12d
  Wave 8 AWS and Bedrock       :w8, after w7, 15d
```

### 11.2 Waves and exit criteria

| Wave | Goal | Exit criteria |
|---|---|---|
| **Phase 0** — Security & correctness | Close the escalation, payment, socket, routing and audit holes; establish the probe | Security suite green; role matrix; `perf_probe.py` committed; baseline captured |
| **Wave 1** — Boot and per-request | Lazy Paddle/Ollama, SQL echo off, health split, seeded startup, session commit audit | Cold start ≤5 s up / ≤8 s down; no SQL echo; health live <20 ms; suites green |
| **Wave 2** — Query budgets | Admin/mentor/message aggregates, caching, Redis limiter, indexes, pagination | Query budgets met; 2-worker rate-limit test; cache invalidation verified |
| **Wave 3** — Async documents | `document_jobs`, 202, progress, recovery, UI progress | Upload returns ≤500 ms; docs reach terminal state; crash recovery; tier labels unchanged |
| **Wave 4** — Frontend speed | SWR, loading skeletons, motion/CSS, bundle budget | Shell ≤1 s; JS −25%; no dead CSS; Lighthouse ≥90 |
| **Wave 5** — RAG and chat | Cache, surfaced failures, batch embeddings, warm-up, remove fake stream | Repeated query ≤50 ms; failure visible in health; chat flows green |
| **Wave 6** — Correctness | Coordinator scope, approval preconditions, structured errors, interviews, fee consolidation, task job, OCR defects | Department isolation test; approval state machine; OCR fixtures improved; no regressions |
| **Hardening** — Production | CI, Sentry/logs, load tests, security pass, full regression, fresh clone, multi-worker | CI green; staging event; load thresholds; fresh-clone log; final report |
| **Wave 7** — Workflow integrity | Full suite in CI, enrollment authority, document mutability, transition service, submit, payment lock/webhook, worker reliability, tier gating, chat safety, interview, RAG robustness, E2E | CI runs every suite + E2E; admin approval + all docs verified required to enroll; no status write outside the service; webhook verified |
| **Wave 8** — AWS + Bedrock | Provider layer, Bedrock extraction/chat/embeddings, pgvector, S3, multi-instance, containers, IaC, CD, prod config, DR, load/cost | Staging + prod from CI; extraction eval gate met; grounded streaming chat; 2-instance smoke; restore drill; costs measured |

### 11.3 Commit convention

`<ID>: <imperative title>` — e.g. `P0-02: restrict public registration to allowed roles`, `W2-01: collapse admin dashboard into one aggregate`.

One story = one commit = one push. Never mix two IDs. If a story fails after push, revert it immediately (`PERF §2`).

### 11.4 Definition of Done (every story)

- The story's tests exist and pass (unit + edge + integration where applicable).
- Security suite and query-budget suite (once live) are green.
- The API catalogue/schema usage is updated if an endpoint/table changed.
- The change is audited if it mutates staff-visible state.
- No new N+1, no unbounded list, no hard-coded secret/amount.
- `TRACKER.md` is updated in the same commit.

### 11.5 Deviations

Any deviation from this plan is recorded in `TRACKER.md` §4 with date, what the plan said, what we did, and why. If an assumption is wrong, fix §3 here in the same commit.
