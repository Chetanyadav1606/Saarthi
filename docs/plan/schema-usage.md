# Saarthi — Screen-to-schema usage

How each screen maps onto the **22 tables**, which data is read vs written, and what is missing. Screen IDs come from `docs/analysis/A_product_scope.md` (`A-F5`); table names come from the SQLModel metadata (`F-F6`).

**Shorthand:** `users` = `users`; `roles`/`perms`/`role_perms`/`user_roles` = the RBAC group; `app` = `admission_applications`; `docs` = `documents`; `tasks` = `onboarding_tasks` + `user_tasks`; `tickets` = `support_tickets`; `notes` = `mentor_notes`; `ints` = `interviews`; `chat` = `conversations`; `msg*` = `message_conversations` + `conversation_participants` + `messages`; `notif` = `notifications`; `pay` = `payments`; `fee` = `fee_payments`; `kb` = `knowledge_entries`; `audit` = `audit_logs`.

---

## 1. Screen map

| ID | Route | Reads | Writes | Notes |
|---|---|---|---|---|
| SCR-01 | `/` | — | — | Static marketing/landing |
| SCR-02 | `/login` | `users`, `user_roles`, `audit` | `audit` (login success/failure) | Google path also touches `users` |
| SCR-03 | `/signup` | `roles`, `tasks` | `users`, `user_roles`, `user_tasks`, `audit` | Role allowlist pending P0-02; tasks assigned for students |
| SCR-04 | `/forgot-password` | `users` | `password_reset_tokens` | Always generic; email optional in dev |
| SCR-05 | `/reset-password` | `password_reset_tokens`, `users` | `users`, `password_reset_tokens` | Token single-use; no JWT revocation (A-07) |
| SCR-06 | `/dashboard` | `app`, `docs`, `tasks`, `chat`, `notif` | `app`, `chat` | Copilot + 17-field panel; chat persists turns |
| SCR-07 | `/admission` | `app`, `docs`, `users` | `app`, `docs` | Upload, OCR, review, auto-fill, submit (no immutable submit) |
| SCR-08 | `/documents` | `docs`, `app`, `users` | `docs`, `app` | **Merged into `/admission` (W9-03).** Upload/extract/merge/profile; dedup 409; replace same type |
| SCR-09 | `/chat` | `kb` (+Chroma), `chat`, `docs` (context) | `chat` | Retrieval-only; no LLM synthesis; sources shown |
| SCR-10 | `/tasks` | `tasks`, `docs`, `fee` | `user_tasks` | Auto-update side effect; 12 templates, 10 mandatory |
| SCR-11 | `/payment` | `fee`, `users` | `fee`, `notif` | Razorpay surface; legacy `pay` unused by UI |
| SCR-12 | `/tickets` | `tickets`, `users`, `notif` | `tickets`, `notif` | Student owns; hard delete only admin |
| SCR-13 | `/messages` | `msg*`, `users`, `notif` | `msg*`, `notif` | Realtime; socket room authorization pending P0-07 |
| SCR-14 | `/profile` | `users`, `user_roles` | `users` | Self-service allowlist pending P0-03 |
| SCR-15 | `/settings` | `users` | `users` (password via reset flow) | **Merged into `/profile` (W9-03).** No dedicated settings table |
| SCR-16 | `/mentor` | `users`, `docs`, `tasks`, `tickets`, `notes`, `ints` | — | Stats N+1; `meetings_scheduled` hard-coded 0 |
| SCR-17 | `/mentor/students` | `users`, `docs`, `tasks`, `msg*` | `msg*` | Assigned only; batch message |
| SCR-18 | `/mentor/students/[id]` | `users`, `app`, `docs`, `tasks`, `notes`, `ints`, `audit` | `docs` (recommendation), `notes`, `audit` | Two-step rule; no task read path today (A-32) |
| SCR-19 | `/mentor/notes` | `notes`, `users` | `notes` | Unpaginated today |
| SCR-20 | `/mentor/schedule` | `ints`, `users` | — | **Removed (W9-03):** placeholder with no data. Placeholder; no schedule endpoint (A-17) |
| SCR-21 | `/mentor/tickets` | `tickets`, `users`, `notif` | `tickets`, `notif` | Assigned queue |
| SCR-22 | `/coordinator` | `users`, `app`, `docs`, `ints` | — | No department scope; concurrent session bug |
| SCR-23 | `/coordinator/students` | `users`, `app`, `docs` | — | All students today; scope in W6-01 |
| SCR-24 | `/coordinator/applications` | `users`, `app`, `docs`, `audit` | `app` (status), `audit` | **Merged into `/coordinator/students` (W9-03).** Can set `VERIFIED`/`ENROLLED` today → P0-08 |
| SCR-25 | `/coordinator/interviews` | `ints`, `users`, `notif` | `ints`, `notif` | String date/time; no conflict check |
| SCR-26 | `/coordinator/reports` | `users`, `app`, `docs`, `fee` | — | **Merged into `/coordinator` (W9-03).** Derived from the department-scoped dashboard; no separate endpoint (A-30) |
| SCR-27 | `/admin` | `users`, `app`, `docs`, `tasks`, `tickets`, `chat`, `kb` | — | 16 queries; pending predicate wrong (A-33) |
| SCR-28 | `/admin/applications` | `users`, `app`, `docs` | — | 1+2N; `ILIKE` search |
| SCR-29 | `/admin/applications/[id]` | `users`, `app`, `docs`, `tasks`, `audit`, `notif` | `app`, `docs`, `notif`, `audit` | Approve/reject/re-upload/discrepancy |
| SCR-30 | `/admin/students` | `users`, `app`, `docs`, `fee`, `tasks`, `audit` | `users`, `docs`, `audit` | **Merged into `/admin/applications` (W9-03).** Full profile; export |
| SCR-31 | `/admin/documents` | `docs`, `users`, `audit` | `docs`, `audit`, `notif` | Verification queue; only admin `VERIFIED` |
| SCR-32 | `/admin/analytics` | `users`, `app`, `docs`, `fee`, `tickets` | — | **Merged into `/admin` (W9-03).** Funnel + CSV; denominator undocumented |
| SCR-33 | `/admin/knowledge` | `kb` (+Chroma), `audit` | `kb`, `audit` | Dual-write; no reconciliation |
| SCR-34 | `/admin/tickets` | `tickets`, `users`, `notif`, `audit` | `tickets`, `notif`, `audit` | Auto-allot; hard delete |
| SCR-35 | `/admin/mentors` | `users`, `docs`, `tasks`, `notif` | `users`, `notif` | Assign mentor changes `users.mentor_id` |
| SCR-36 | `/system-admin` | `users`, `audit`, `docs` | — | Platform counts + health (no table for health) |
| SCR-37 | `/system-admin/users` | `users`, `roles`, `user_roles`, `perms`, `audit`, `notif` | `users`, `user_roles`, `audit` | Canonical role path |
| SCR-38 | `/system-admin/roles` | `roles`, `perms`, `role_perms`, `user_roles`, `audit` | `roles`, `role_perms`, `user_roles`, `audit` | 29 permissions, not 30 |
| SCR-39 | `/system-admin/permissions` | `perms`, `role_perms` | — | **Merged into `/system-admin/roles` (W9-03).** Read-only; add to `ROLE_ROUTES` (A-16) |
| SCR-40 | `/system-admin/audit` | `audit`, `users` | — | `{logs,total}`; partial coverage |
| SCR-41 | `/system-admin/monitoring` | — | — | **Merged into `/system-admin` (W9-03).** Health endpoints only; no metrics table |
| SCR-42 | `/system-admin/settings` | — | — | Read-only env/config; no settings table |

---

## 2. What we add (one migration per group)

| Object | Change | Why | Wave |
|---|---|---|---|
| `document_jobs` | new table: `id`, `document_id`, `user_id`, `status`, `stage`, `progress`, `attempts`, `lease_until`, `error`, `created_at`, `started_at`, `finished_at` | Async extraction, progress and retry | W3-02 |
| `document_jobs(status, created_at)` | index | Worker claim | W3-02 |
| `document_jobs(document_id)` | index | Per-document status | W3-02 |
| `users.department` | nullable text column | Coordinator scoping (A-28) | W6-01 |
| `users.department` | index | Coordinator filters | W6-01 |
| `fee_payments.idempotency_key` | nullable unique column | Payment replay protection | P0-06 |
| `pg_trgm` GIN on `users.full_name`, `users.email` | index | Admin search | W2-08 |
| `audit_logs(created_at)`, `(actor_id, created_at)` | indexes | Audit page/export | W2-08 |
| `users.screening_status`, `users.screened_by` (FK users, `ON DELETE SET NULL`), `users.screened_at` (migration `0017`) | new nullable columns | Coordinator approve/reject is a screening recommendation, not an admission status; enrollment requires admin approval (A-18/A-23) | W7-02 |
| `payments.status` (migration `0016`) | data fix: legacy lowercase values (`success`, `failed`) upper-cased to the enum names; default `'SUCCESS'`. Acts only when the column is the VARCHAR from `0012` | Rows from before `0012` failed to load (`LookupError`), so `GET /payments/payments` returned 500 | W7-01 |

**Building an empty database (W7-01).** Run `python -m app.db_bootstrap`. The early revisions (`0001`–`0010`) assume tables that `create_all` made, so plain `alembic upgrade head` cannot build an empty DB. The bootstrap therefore runs `create_all`, stamps `20260805_0010`, then upgrades to head. Revisions `0011`+ are idempotent and add the `pg_trgm` extension plus the composite/trigram indexes that only migrations define. On an existing DB the bootstrap is a plain `alembic upgrade head`. **Every new revision must stay idempotent (`IF NOT EXISTS`, type-guarded data fixes), because on a fresh DB it runs on top of `create_all`.** Known divergence: on a bootstrapped DB, `document_jobs` timestamps are `timestamp without time zone` (the model) rather than `timestamptz` (migration `0014`), because `create_all` creates the table before `0014` runs.

**Not added in this phase:** document version history, per-field provenance, immutable application snapshots, notification preferences, institutions/tenants, a separate department table, and `documents.progress`/`stage` (the job table owns progress). These are explicit gaps in §4, not accidental omissions.

All DDL is forward-only, `IF NOT EXISTS`, and lands with the matching SQLModel change and a `schema-usage.md` row (`A-36`).

## 3. Table groups and owners

| Group | Tables | Primary writer | Primary reader |
|---|---|---|---|
| Identity / access | `users`, `password_reset_tokens` | Auth/admin/sysadmin | All |
| RBAC | `roles`, `permissions`, `role_permissions`, `user_roles` | Sysadmin seed + role service | Guards, role/permission pages |
| Admission | `admission_applications` | Student (fill), admin/coordinator (status) | Student, mentor, coordinator, admin |
| Documents | `documents` | Student upload; pipeline; mentor/admin review | All staff + student |
| Onboarding | `onboarding_tasks`, `user_tasks` | Seed/admin; student status | Student, mentor, admin |
| Support | `support_tickets`, `mentor_notes`, `interviews` | Student/staff | Staff + student |
| AI chat | `conversations` | Chat endpoint | Student (own) |
| Messaging | `message_conversations`, `conversation_participants`, `messages` | Message service | Participants |
| Notifications | `notifications` | Services/admin | Recipients |
| Payments (live) | `fee_payments` | Payment service | Student/admin |
| Payments (legacy) | `payments` | Mock pay endpoint | Student (legacy) |
| Knowledge / audit | `knowledge_entries`, `audit_logs` | Admin/services | Chat, admin, sysadmin |

---

## 4. Data gaps and how the code handles them

| Gap | Today | Handling |
|---|---|---|
| No department/tenant | Coordinator queries all students (`E-F11`) | Add nullable `users.department`; filter coordinator queries; null = unassigned/admin-only (W6-01) |
| No job/progress model | OCR runs in the request (`C-F12`) | Add `document_jobs` + `stage`/`progress`; keep `documents.status` authoritative (W3) |
| No document version history | Re-upload deletes the old row/file (`C-F14`) | Replace + audit; version table deferred (A-12) |
| No structured rejection | `verification_errors` exists but is never written (`C-F17`) | Write per-field/per-doc errors in W6-03 |
| No fee configuration table | Amounts are code constants (`D-F37`) | One catalogue, server-derived amount; DB table later (A-20) |
| No immutable application | Student can PATCH after “submit” (`C-F5`) | Defer; document the residual risk (C-G2) |
| No field provenance | `extracted_fields` is one JSON blob (`C-G5`) | Defer; merge service keeps source doc IDs in its response |
| No interview calendar | `date`/`time` are strings (`E-F15`) | Validate format + conflict, notify; calendar table later (W6-04) |
| No message edit/delete | Columns unused (`D-F22`) | Out of scope (A-21) |
| No notification prefs | Every type delivered (`D-F27`) | Out of scope (A-22) |
| No retention | Everything kept (`F-F52`) | Document policy; masking + audit now, deletion job later (A-40) |
| No institution scope | Single institution (`A-F12`) | Out of scope; no `institution_id` assumptions |
| Mixed money units | `payments` paise vs `fee_payments` rupees (`D-F33`) | Rupees in payloads; paise only at gateway (A-20) |
| No audit on staff mutations | Partial coverage (`E-F37`) | Add calls for approve/reject/re-upload/status/remove/capture/export/KB (P0-12) |
| No reconciliation | PG/Chroma counts can drift (`D-F47`) | Show mismatch; re-embed command; scheduled reconcile later |

---

## 5. Indexes

**Existing (migration `0011`):**

- `documents(user_id, status)`
- `fee_payments(user_id, status)`
- `user_tasks(user_id, status)`
- `documents.file_hash` (exact dedup)
- `documents.perceptual_hash` (unused)

**Planned:**

| Index | Table | Purpose | Wave |
|---|---|---|---|
| `users.department` | `users` | Coordinator filters | W6-01 |
| `pg_trgm` GIN on `users.full_name`, `users.email` | `users` | Admin `ILIKE` search | W2-08 |
| `audit_logs(created_at)` | `audit_logs` | Audit page/export | W2-08 |
| `audit_logs(actor_id, created_at)` | `audit_logs` | Actor history | W2-08 |
| `document_jobs(status, created_at)` | `document_jobs` | Worker claim | W3-02 |
| `document_jobs(document_id)` | `document_jobs` | Per-doc status | W3-02 |
| `fee_payments` idempotency unique | `fee_payments` | Replay protection | P0-06 |

All new DDL uses `IF NOT EXISTS` and a matching Alembic revision (`A-36`).

---

## 6. Seed and test data

| Data | Today | Needed for the programme |
|---|---|---|
| Users | `admin@saarthi.dev`, `student@saarthi.dev` | Add dev-only mentor, coordinator, sysadmin |
| Passwords | `Admin@123`, `Student@123` | Dev only; never production |
| Onboarding templates | 12 (10 mandatory) | Keep; tests assert counts |
| User tasks | Assigned to the seeded student | Re-assign idempotently by email |
| Knowledge | 75 (30 FAQs + 45 admission) | Keep; Chroma must match |
| Documents | None seeded; 5 made-up scans from `tests/quantitative/sample_docs.py` | Add born-digital fixture for Tier 0 |
| Tickets/interviews/messages | None | Volume fixture for query budgets |
| Departments | Not modelled | Assign seeded coordinator a department after W6-01 |
| Fee data | Constants in `fee_catalog` | Seed no payments; tests create their own |

**Volume fixture (dev only):** 500 students, 2–5 documents each, 1–3 tasks, 0–2 tickets, 0–1 interview, 10 conversations. It exists to make `perf_probe.py` meaningful and is never run in production (A-42).

---

## 7. Read/write hot paths

| Path | Tables | Shape | Budget |
|---|---|---|---|
| Admin dashboard | `users`, `docs`, `tasks`, `tickets`, `chat`, `kb` | 16 counts → one aggregate | ≤3 queries |
| Admin applications list | `users`, `app`, `docs` | 1+2N → join + subquery | ≤4 at 50 rows |
| Admin all documents | `docs`, `users` | 1+N → join | ≤3 at 500 rows |
| Mentor stats | `users`, `tasks` | 1+N+1 → one grouped aggregate | ≤3 |
| Messages list | `msg*` | ~2N+1 → prefetch participants/unread | ≤4 |
| Chat query | `kb` + Chroma, `conversations` | embed + retrieve; cache 1 h | ≤50 ms cached |
| Document pipeline | `docs`, `document_jobs` | 202 enqueue; worker updates | request ≤500 ms |
| Payment verify | `fee_payments`, `users`, `user_tasks`, `notif` | one transaction + audit | idempotent |

---

## 8. Retention and ownership notes

- `documents.file_path` points to local disk; deleting the row must delete the file (and vice versa) in one service path.
- Aadhaar is masked in `admission_applications`; OCR text/`extracted_fields` may retain it (A-40).
- `audit_logs` and `notifications` grow without a retention job; document the policy before production.
- No table has an institution/tenant column; do not add tenant filters piecemeal (A-F12).
- `payments` (legacy) should not receive new rows after W6-05; keep historical rows for receipt display until the table is retired.
