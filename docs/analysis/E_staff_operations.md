# E — Analysis: staff operations (mentor, coordinator, admin, system admin)

**Project:** Saarthi — AI-assisted engineering-college admission & onboarding platform
**Phase:** UNDERSTAND. This file feeds the development plan, so downstream agents can rely on it without re-reading the sources.
**Scope of this file:** mentor, department-coordinator, admin and system-admin workflows; the query patterns behind their dashboards and lists; audit coverage; exports and analytics.
**Date of analysis:** 2026-10-22

---

## 0. Conventions, sources and coverage

### 0.1 Citation keys

| Key | Source |
|---|---|
| `CODE path:line` | implementation truth |
| `FEAT §4`–`§7` | role feature inventory |
| `AGENTS` | engineering rules |
| `PERF §5`, `P2.x` | performance targets and tasks |
| `ROUTES` | OpenAPI, 2026-10-22 |
| `SCHEMA` | 22-table SQLModel metadata |
| `AUDIT` | architecture review (partly stale) |

**derived** marks an inference, not a source fact.

### 0.2 Source coverage

| Source | Coverage |
|---|---|
| `backend/app/routers/mentor.py` | Read in full (12 endpoints) |
| `backend/app/routers/coordinator.py` | Read in full (7 endpoints) |
| `backend/app/routers/admin.py` | Read dashboard, applications, users, documents, analytics, export, auto-allot (26 endpoints) |
| `backend/app/routers/sysadmin.py` | Read in full (9 endpoints) |
| `backend/app/routers/roles.py` | Read role/permission CRUD |
| `backend/app/middleware/auth.py`, `audit.py` | Read guards and audit middleware |
| `backend/app/services/core/audit_service.py` | Read write/read paths |
| `backend/app/services/ticket_allocation.py` | Read balancing algorithm |
| `frontend/lib/roles.js`, `components/Sidebar.js` | Read role routes/nav |
| What does NOT exist | No department column/tenant scope, no staff activity feed, no approval workflow engine, no SLA timer, no analytics warehouse, no role-change approval, no export audit |

---

## 1. Mentor operations

**E-F1 — Mentor data is scoped by `mentor_id`.** Every student read goes through `_get_assigned_student`, which requires `role == STUDENT` and `mentor_id == mentor.id` (`CODE backend/app/routers/mentor.py:25-32`). This is the cleanest ownership check in the codebase and should be the template for staff endpoints.

**E-F2 — The mentor dashboard is one query plus Python aggregation.** It loads all assigned students and counts statuses in memory (`CODE backend/app/routers/mentor.py:35-57`). Fine at 30 students; it returns no pagination and no at-risk list, only counts.

**E-F3 — `mentor/stats` is N+1.** For every assigned student it issues a separate `UserTask` query (`CODE backend/app/routers/mentor.py:333-383`). At 50 students that is 52 queries; `PERF` P2.4 targets ≤3. This endpoint feeds the at-risk banner, so the cost is on the landing page.

**E-F4 — Mentor notes are unpaginated.** `GET /mentor/notes` returns every note the mentor has written, joined to the student (`CODE backend/app/routers/mentor.py:280-305`). `PERF` P2.9 names it; the cap is still missing. The notes page therefore degrades linearly with usage.

**E-F5 — Mentor document review respects the two-step rule.** Accept writes `verification_details.mentor_review` and leaves `status` alone; reject sets `REJECTED`; only admin verify sets `VERIFIED` (`CODE backend/app/routers/mentor.py:139-235`; `AGENTS:Two-step verification`; `C-F16`). The audit rows `document.mentor_reviewed` / `document.rejected` are written in the same transaction (`CODE backend/app/routers/mentor.py:178-205`).

**E-F6 — Mentor review does not require an extraction result.** The endpoint accepts any document owned by the student and only validates the requested status is `VERIFIED` or `REJECTED` (`CODE backend/app/routers/mentor.py:155-160`). A mentor can recommend a document that is still `UPLOADED` or `FAILED`. The UI may prevent it; the API does not (E-G1).

**E-F7 — Removing a student is silent.** `DELETE /mentor/students/{id}` clears `mentor_id` and returns a message; there is no notification to the student, no audit row, and no admin visibility (`CODE backend/app/routers/mentor.py:85-99`). This is a small but real accountability gap.

**E-F8 — Mentor messages are broadcast through a dedicated service.** `POST /messages/mentor/batch` sends to all or a subset of assigned students and validates assignment (`CODE backend/app/routers/messages.py:113-165`; `CODE backend/app/services/conversation/mentor_message_service.py`). It is the only batch-message path; admins have no equivalent.

**E-F9 — Mentor has no direct task read path.** A mentor sees progress percentages on the dashboard but cannot open a student's task list; the only task endpoints for another user are admin-only (`CODE backend/app/routers/tasks.py:160-190`). This limits what a mentor can act on (E-Q1).

**E-F10 — `/mentor/schedule` has no backend.** The page and sidebar item exist; `ROUTES` has no schedule endpoint (`A-F10`; `ROUTES`). The page is a placeholder or client-only view. `meetings_scheduled` in `mentor/stats` is hard-coded to `0` (`CODE backend/app/routers/mentor.py:380`).

---

## 2. Department-coordinator operations

**E-F11 — CRITICAL PRODUCT GAP: "department" is not modelled.** `User` has no department/branch column; `AdmissionApplication` has `program_choice` (`SCHEMA`; `CODE backend/app/models/admission_application.py:33`). Every coordinator endpoint queries **all students**, and the dashboard counts all students (`CODE backend/app/routers/coordinator.py:60-117`). A coordinator from one department sees every department's applicants. This is a data-isolation gap, not a cosmetic one (E-G2; E-Q2).

**E-F12 — The coordinator dashboard uses one `AsyncSession` concurrently.** `asyncio.gather` runs four `session.execute` calls on the same `AsyncSession` (`CODE backend/app/routers/coordinator.py:60-85`). SQLAlchemy's `AsyncSession` is not safe for concurrent operations; this can raise "concurrent operations are not permitted" or serialize unpredictably. It is also unnecessary: one `GROUP BY` query returns all four counts (E-Q3).

**E-F13 — A coordinator can set any admission status, including `VERIFIED`/`ENROLLED`.** `PATCH /coordinator/students/{id}/status` accepts the full `AdmissionStatus` enum and writes it directly (`CODE backend/app/routers/coordinator.py:131-146`). This bypasses the admin document-verification gate and the two-step rule (`C-F16`). The alias `PENDING → DOCUMENTS_UPLOADED` is a helpful guardrail, but it does not constrain the target state (E-G3).

**E-F14 — Coordinator status changes are unaudited.** There is no `audit_service.log` call in `update_student_status` (`CODE backend/app/routers/coordinator.py:131-146`). A reviewer cannot tell who approved or rejected an application. The same is true for admin approve/reject (E-F17).

**E-F15 — Interviews are scheduled with string dates and no conflict checks.** `Interview.date`/`time` are `str` (`SCHEMA`), validated only for non-empty (`CODE backend/app/routers/coordinator.py:36-57`), and `POST /coordinator/interviews` does not check for a duplicate slot, panel clash, or student double-booking (`CODE backend/app/routers/coordinator.py:166-188`). Status transitions are limited to `scheduled/pending/completed/cancelled` by a `Literal` (`CODE backend/app/routers/coordinator.py:45-53`).

**E-F16 — Interview creation does not notify the student.** No `Notification` row or email is written (`CODE backend/app/routers/coordinator.py:166-188`). The student only sees it if the UI polls or the coordinator tells them out-of-band.

**E-F17 — Coordinator read scope is all students, not a department.** `GET /coordinator/students` filters by status only; `GET /coordinator/students/{id}` fetches any student (`CODE backend/app/routers/coordinator.py:87-129`). This is the same gap as E-F11.

**E-F18 — Coordinator reports are computed client-side or from the all-students list.** There is no `/coordinator/reports` endpoint in `ROUTES`; the page must derive stats from `/coordinator/students` or `/coordinator/dashboard` (`ROUTES`; `FEAT §5.5`). This is a missing API, not necessarily a broken page (E-Q4).

---

## 3. Admin operations

**E-F19 — The admin dashboard is 16 sequential queries.** Each count is its own round trip (`CODE backend/app/routers/admin.py:37-176`; `PERF §5`, P2.1). `PERF` targets ≤3 via a single aggregate. The response shape is stable and used by the dashboard, so the rewrite must keep it byte-identical.

**E-F20 — `GET /admin/applications` is 1 + 2N.** For each student row it fetches the application and a document count (`CODE backend/app/routers/admin.py:223-283`). At `limit=50` that is 101 queries (`PERF §5`, P2.2). It also uses `ILIKE '%term%'` on name/email with no trigram index (`CODE backend/app/routers/admin.py:238-245`; `PERF` P2.8).

**E-F21 — `GET /admin/all-documents` is 1 + N.** It calls `session.get(User, doc.user_id)` per document (`CODE backend/app/routers/admin.py:1291-1329`). At `limit=500` that is 501 queries (`PERF §5`, P2.3). A join is the fix.

**E-F22 — The dashboard's "pending verification" count undercounts.** It counts only `Document.status == "uploaded"` (`CODE backend/app/routers/admin.py:104-111`), excluding `PROCESSING`, `EXTRACTION_COMPLETED` and `FAILED` documents that also need attention. The verification queue UI uses a different endpoint/status filter, so the dashboard badge and the queue can disagree (E-G4).

**E-F23 — Admin approve/reject has no precondition and no audit.** `POST /admin/applications/{id}/approve` and `/reject` set `APPROVED`/`REJECTED` without requiring uploaded/verified documents, and write no `AuditLog` (`CODE backend/app/routers/admin.py:389-451`). An admin can approve a `NOT_APPLIED` student. This is the same class of gap as E-F13 (E-G3).

**E-F24 — `request-reupload` changes the user status but not document statuses.** It sets the student to `DOCUMENTS_UPLOADED` and sends a generic notification; it does not mark which document failed or set any document to `REJECTED` (`CODE backend/app/routers/admin.py:453-483`). The student sees "re-upload requested" without a per-document reason (E-Q5).

**E-F25 — `resolve-discrepancy` accepts an arbitrary field name.** `payload["field"]` is passed to `setattr` on the application with no allowlist (`CODE backend/app/routers/admin.py:485-522`). A caller can attempt to overwrite any model attribute, including `user_id`/timestamps, and the endpoint does not audit the change. This is a validation/authorization gap (E-G5).

**E-F26 — Admin user updates can change roles without RBAC synchronization.** `PATCH /admin/users/{id}` and `PATCH /users/{id}` accept `UserUpdate`, which includes `role` and `admission_status`, and write them directly (`CODE backend/app/routers/admin.py:639-657`; `CODE backend/app/routers/users.py:100-125`; `CODE backend/app/schemas/user.py:121-131`). They do not update `UserRoleLink` or `is_system_admin`, unlike `/sysadmin/users/{id}/role` (`CODE backend/app/routers/sysadmin.py:77-110`). This is a second, unaudited role-change path (E-G6). **Also see B-F25/B-F26: `/users/me` lets a non-student set `role=system_admin`.**

**E-F27 — Admin export is unbounded and unaudited.** `GET /admin/export` streams every student's ID, name, email, phone, status and stage as CSV (`CODE backend/app/routers/admin.py:188-217`). There is no row limit, no date filter, no audit row, and no PII masking. It is an admin-only endpoint, but an export of the full applicant database is a high-value action (E-G7).

**E-F28 — Admin analytics is six sequential counts plus one group-by.** It is not N+1, but it recomputes the funnel on every load (`CODE backend/app/routers/admin.py:935-1002`). `PERF` P2.6 proposes caching; the funnel denominators also mix statuses (`total_applicants = applied + approved + enrolled`, excluding rejected), which makes percentages non-obvious (E-Q6).

**E-F29 — Admin auto-allot is a single transaction with correct load balancing.** It loads mentors, unassigned tickets and current counts, calls `balance_assignments`, then creates one notification per mentor (`CODE backend/app/routers/admin.py:766-880`; `CODE backend/app/services/ticket_allocation.py`). The algorithm is deterministic (lowest count, tie by mentor ID) and the commit precedes emits. This is a good pattern to preserve.

**E-F30 — Admin document verification is the only path that sets `VERIFIED`.** `POST /documents/{id}/verify` (and the admin alias) writes `verified_by`, `verified_at`, `verification_details`, audit and notification (`CODE backend/app/routers/documents.py:819-854`; `AGENTS`). This is the second half of the two-step rule and must not be duplicated in coordinator/admin status endpoints.

**E-F31 — Admin ticket deletion is hard delete.** `DELETE /admin` uses the shared tickets router; no soft delete (`CODE backend/app/routers/tickets.py:315-340`; `D-F13`). Support evidence is lost.

**E-F32 — Admin list users is unpaginated in the legacy `/users` router.** `GET /users/` returns every user with no `limit` (`CODE backend/app/routers/users.py:20-35`), while `/admin/users` has pagination (`CODE backend/app/routers/admin.py:609-625`). The frontend should use the paginated path; the legacy route is a foot-gun (E-Q7).

**E-F33 — Admin mentor list computes student counts in a second query.** It fetches mentors then one grouped count (`CODE backend/app/routers/admin.py:743-763`). This is the right shape (2 queries), and a good contrast to the N+1 endpoints.

---

## 4. System-admin operations

**E-F34 — Sysadmin role change is the only fully synchronized role path.** It updates `user.role`, `is_system_admin`, calls `assign_role_to_user`, writes an audit row, and commits (`CODE backend/app/routers/sysadmin.py:77-110`). This should be the single role-change implementation; E-F26 shows two bypasses.

**E-F35 — Sysadmin update-user bypasses the role sync.** `PATCH /sysadmin/users/{id}` accepts `UserUpdate` and writes fields directly, including `role`, without touching `is_system_admin` or RBAC links (`CODE backend/app/routers/sysadmin.py:242-260`). A sysadmin can therefore create an inconsistent role state; the next guard check may disagree with the permission matrix (E-G6).

**E-F36 — Deleting a system admin is blocked in both admin and sysadmin routers.** `403 "Cannot delete system admin accounts"` (`CODE backend/app/routers/admin.py:882-895`; `CODE backend/app/routers/sysadmin.py:217-240`). The check uses `role == SYSTEM_ADMIN`, not the `is_system_admin` flag; a user with the flag but a different role could be deleted (derived edge case; E-Q8).

**E-F37 — Audit coverage is event-specific, not comprehensive.** `audit_service.log` is called for login success/failure, register, document verify/review, role change and user delete (`CODE backend/app/routers/auth.py:103-156`; `documents.py:842`; `mentor.py:178-205`; `sysadmin.py:102-232`; `roles.py:95`). It is **not** called for admin application approve/reject/re-upload/resolve, coordinator status changes, mentor-student removal, payment capture, knowledge CRUD or exports (E-G7). `AdminAuditMiddleware` only writes application logs; it does not insert `AuditLog` rows (`CODE backend/app/middleware/audit.py`).

**E-F38 — Audit read is paginated and system-admin-only.** `GET /sysadmin/audit?skip=&limit=` returns `{logs,total}` and maps `success` to `status` (`CODE backend/app/routers/sysadmin.py:157-190`). This is the right contract for the audit page (SCR-40).

**E-F39 — System config is sanitized.** `GET /sysadmin/config` returns app/features/limits but no secrets (`CODE backend/app/routers/sysadmin.py:191-215`). It does expose the JWT expiry, which is useful operationally.

**E-F40 — System health is a single endpoint that probes everything.** `GET /api/v1/health` checks DB, Redis (via a missing `redis_client` import), Ollama and Chroma on every call (`CODE backend/app/main.py:260-297`; `AGENTS`). It has no liveness/readiness split, so a slow Ollama makes the platform look down. `PERF` P1.6/P1.8 target this (F-F7).

---

## 5. Findings summary

| # | Finding | Why it matters |
|---|---|---|
| E-F1–E-F5 | Mentor scoping is correct; stats N+1; notes unbounded | Good ownership model; two query fixes |
| E-F6 | Mentor can review unprocessed docs | Add a status precondition |
| E-F7 | Student removal is silent | Audit/notification gap |
| E-F11 | **No department model; coordinator sees all students** | Cross-department data exposure |
| E-F12 | Concurrent use of one `AsyncSession` | Can fail at runtime |
| E-F13/E-F14 | Coordinator can set `VERIFIED`/`ENROLLED`; no audit | Bypasses two-step rule |
| E-F15/E-F16 | Interviews are strings; no conflict check or notification | Operational errors |
| E-F19–E-F21 | Admin dashboard 16 queries; applications 1+2N; all-documents 1+N | `PERF` P2.1–P2.3 |
| E-F22 | Dashboard pending count undercounts | Badge ≠ queue |
| E-F23/E-F25 | Approve/reject no precondition; discrepancy field unvalidated | Workflow integrity |
| E-F26/E-F35 | Role changes bypass RBAC sync; `/users/me` self-escalation | Privilege escalation |
| E-F27 | Full-student CSV export, no audit | PII risk |
| E-F34/E-F38 | Sysadmin role path + audit read are solid | Keep as reference |
| E-F37 | Audit misses most staff mutations | Compliance gap |

---

## 6. Gaps — what the sources do NOT provide

- **E-G1 — No document-state precondition table.** Which statuses can a mentor/admin act on?
- **E-G2 — No department/branch ownership model.** Coordinator scope cannot be enforced.
- **E-G3 — No approval state machine or precondition list.** Any actor with the guard can jump to any status.
- **E-G4 — No single definition of "pending verification".**
- **E-G5 — No field allowlist for discrepancy resolution.**
- **E-G6 — No single role-change service.** Three paths write `role` differently.
- **E-G7 — No audit policy for staff mutations and exports.**
- **E-G8 — No interview calendar/conflict model.**
- **E-G9 — No staff activity feed or assignment history.**

## 7. Open questions

| ID | Question | Resolution |
|---|---|---|
| E-Q1 | Should mentors see a student's task list? | Yes, read-only on the assigned-student detail (PLAN A-32) |
| E-Q2 | How is a coordinator scoped to a department? | Add `department` to `User` (or a `department_id` FK) and filter every coordinator query (PLAN A-28) |
| E-Q3 | Should the coordinator dashboard use one query? | Yes; replace `asyncio.gather` with a single `GROUP BY` (PLAN A-29) |
| E-Q4 | Is `/coordinator/reports` backed by a real endpoint? | Add a read-only report endpoint or derive from `/coordinator/dashboard` (PLAN A-30) |
| E-Q5 | Should re-upload mark specific documents? | Yes: set `REJECTED` + reason on selected docs, then notify (PLAN A-27) |
| E-Q6 | What is the analytics denominator? | Total applicants = all students with any application row; document the formula (PLAN A-30) |
| E-Q7 | Is `/users/` legacy? | Yes; deprecate it and keep `/admin/users` (PLAN A-31) |
| E-Q8 | Should delete check the `is_system_admin` flag too? | Yes; both role and flag (PLAN A-31) |
| E-Q9 | Should interviews notify students? | Yes; create a notification on schedule/status change (PLAN A-30) |

These become assumptions A-27…A-33 in `PLAN.md` §3.
