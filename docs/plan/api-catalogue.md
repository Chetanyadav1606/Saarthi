# Saarthi — API catalogue

Every API operation in the product, grouped by router. **148 router operations + 2 app-level operations = 150**, matching the OpenAPI snapshot in `docs/source/MANIFEST.md` (131 paths, 150 operations).

- Paths are relative to `/api/v1` unless marked otherwise.
- `Screen` uses the IDs from `docs/analysis/A_product_scope.md` (`SCR-01`…`SCR-42`).
- `Guard` is the effective check. `auth` = any valid access token; `admin` = `admin` or `system_admin`; `sysadmin` = `system_admin` (flag or role); `mentor`/`coordinator` are exact-role guards.
- `Notes` record behaviour that matters to the backlog, not a full contract. Status codes are the current/planned ones called out in the analysis.
- Endpoints marked **deprecated**, **debug** or **planned** are not part of the product contract or are scheduled to change.

### Conventions

- **Base path:** `/api/v1`; the only non-versioned routes are `/` and `/health` (plus `/docs`, `/openapi.json`).
- **Auth:** `Authorization: Bearer <access>`; access tokens last 60 minutes, refresh tokens 7 days. Refresh tokens are accepted only at `/auth/refresh`. Socket auth uses the same access token.
- **Errors:** `{"detail": "..."}` with 400/401/403/404/409/422/500. 422 carries FastAPI's validation array; 500 detail is exposed only in development.
- **Pagination:** `skip`/`limit` (or `page`/`page_size` for notifications) with a hard cap; responses are either `{items,total}` or a bare array — the Notes column says which where it matters. No unbounded list is a contract.
- **Idempotency:** `POST /payment/verify` is idempotent by order/payment id; `POST /documents/start-extraction` is idempotent per document while a job is active. Other POSTs are not idempotent.
- **Route order:** static subpaths are registered before `/{id}` (tickets/notifications already follow this).
- **Status:** when an operation lands, append `Built (W#-##)` to its Notes in the same commit.

---

## 1. Auth — `/auth` (8)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| POST | `/auth/google` | SCR-02 | public | Verifies Google ID token; `dev-token` only in development + explicit flag (P0-05) |
| POST | `/auth/register` | SCR-03 | public | Allowlist `student`/`mentor`/`department_coordinator`; 403 otherwise (P0-02) |
| POST | `/auth/login` | SCR-02 | public | Email + bcrypt; uniform 401; audit success/failure |
| POST | `/auth/forgot-password` | SCR-04 | public | Always generic; token hashed, single-use, 24 h |
| POST | `/auth/reset-password` | SCR-05 | public | Consumes token; does not revoke existing JWTs (A-07) |
| POST | `/auth/refresh` | SCR-02 | public | Requires `type == "refresh"`; single-flight on the client |
| GET | `/auth/me` | SCR-14 | auth | Current user profile |
| GET | `/auth/permissions` | SCR-14, SCR-38 | auth | Permission codes for the current user |

## 2. Users — `/users` (5)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| GET | `/users/` | SCR-30 | admin | **Deprecated** legacy list; unbounded, no pagination (A-31) |
| GET | `/users/me` | SCR-14 | auth | Alias of `/auth/me` |
| GET | `/users/{user_id}` | SCR-14, SCR-18, SCR-23, SCR-30 | auth | Self or staff; returns PII — see S11 |
| PATCH | `/users/me` | SCR-14 | auth | Self-service allowlist only; privileged fields rejected (P0-03) |
| PATCH | `/users/{user_id}` | SCR-30 | admin | Admin edit; `role` removed from body (P0-04) |

## 3. Admission — `/admission` (7)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| GET | `/admission/application` | SCR-06, SCR-07 | auth | Student's 1:1 application; staff use admin/mentor detail |
| PATCH | `/admission/application` | SCR-06, SCR-07 | auth | Partial update; no immutable submit yet (C-F5) |
| POST | `/admission/assistant/chat` | SCR-06 | auth | Copilot form-fill help |
| POST | `/admission/auto-fill` | SCR-07 | auth | Deterministic extraction → form mapping |
| POST | `/admission/apply-profile` | SCR-07 | auth | Fill-if-empty only; Aadhaar `XXXX-XXXX-<last4>` |
| POST | `/admission/verify` | SCR-07 | auth | Cross-verification for the current application |
| GET | `/admission/verify/{student_id}` | SCR-29 | auth | Staff read of a student's verification result |

## 4. Documents — `/documents` (15)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| POST | `/documents/upload` | SCR-07, SCR-08 | auth | SHA-256 dedup → 409; quality gate; replaces same type (C-F13/C-F14) |
| POST | `/documents/start-extraction` | SCR-08 | auth | Loops pending docs today; becomes 202 + job id (W3-03) |
| PATCH | `/documents/{doc_id}/change-type` | SCR-08 | auth | Ownership checked |
| PATCH | `/documents/{doc_id}/fields` | SCR-08 | auth | Manual field correction; ownership checked |
| POST | `/documents/generate-profile` | SCR-08 | auth | Merges extractions into the admission profile |
| GET | `/documents/my-documents` | SCR-08 | auth | Student's documents; pagination audit W2-09 |
| GET | `/documents/checklist` | SCR-08 | auth | Category checklist (9–15 docs) |
| GET | `/documents/pending` | SCR-31 | admin | Verification queue; bounded |
| PATCH | `/documents/{doc_id}/verify` | SCR-31 | admin | **Only path that sets `VERIFIED`** |
| GET | `/documents/diag-engines` | SCR-41 | auth | OCR engine diagnostics |
| GET | `/documents/{doc_id}` | SCR-08, SCR-31 | auth | Ownership/admin check |
| GET | `/documents/{doc_id}/file` | SCR-08, SCR-31 | auth | Owner or admin/system admin only; staff use their own routes (P0-08); no path exposure |
| DELETE | `/documents/clear` | SCR-08 | auth | Clears current user's docs; audit in P0-12 |
| DELETE | `/documents/{doc_id}` | SCR-08 | auth | Ownership checked; hard delete |
| POST | `/documents/{doc_id}/process-ocr` | SCR-08, SCR-31 | auth | Synchronous today; stays debug-only after W3 |

## 5. Merge — `/merge` (1)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| POST | `/merge` | SCR-08 | auth | Stateless: accepts per-doc extraction JSONs, returns unified profile |

## 6. Tasks — `/tasks` (11)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| POST | `/tasks/templates` | SCR-27, SCR-33 | admin | Create onboarding template |
| GET | `/tasks/templates` | SCR-10, SCR-27 | auth | Templates are readable by all roles |
| GET | `/tasks/templates/{task_id}` | SCR-10 | auth | Single template |
| PATCH | `/tasks/templates/{task_id}` | SCR-27 | admin | Update template |
| DELETE | `/tasks/templates/{task_id}` | SCR-27 | admin | Delete template; assignments remain |
| GET | `/tasks/my-tasks` | SCR-10 | auth | **Mutates** task state via auto-update today (W6-06 makes read-only) |
| GET | `/tasks/my-progress` | SCR-10 | auth | Progress %; same side effect |
| PATCH | `/tasks/my-tasks/{user_task_id}` | SCR-10 | auth | Owner check; manual status |
| GET | `/tasks/user/{user_id}/tasks` | SCR-30 | admin | Admin view of a student's tasks |
| GET | `/tasks/user/{user_id}/progress` | SCR-30 | admin | Admin progress view |
| POST | `/tasks/user/{user_id}/assign-all` | SCR-30 | admin | Assign all mandatory templates |

## 7. Tickets — `/tickets` (8)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| POST | `/tickets/` | SCR-12 | auth | Creates ticket; notifies admins (D-F9) |
| GET | `/tickets/my-tickets` | SCR-12 | auth | Own tickets; paginated |
| GET | `/tickets/` | SCR-34 | admin, mentor | All tickets; staff filters; registered before `/{id}` |
| GET | `/tickets/assigned-to-me` | SCR-21, SCR-34 | admin, mentor | Assigned queue; registered before `/{id}` |
| GET | `/tickets/stats/summary` | SCR-34 | admin | Loads all tickets today → `GROUP BY` in W2 |
| GET | `/tickets/{ticket_id}` | SCR-12, SCR-21, SCR-34 | auth | Owner or staff |
| PATCH | `/tickets/{ticket_id}` | SCR-12, SCR-21, SCR-34 | auth | Owner (open) or staff; status/priority/assignee |
| DELETE | `/tickets/{ticket_id}` | SCR-34 | admin | Hard delete today (D-F13); soft delete later |

## 8. Messages — `/messages` (7)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| GET | `/messages/conversations` | SCR-13 | auth | List + last message + unread; N+1 fixed in W2-11 |
| GET | `/messages/conversations/{conversation_id}` | SCR-13 | auth | Participant check; 403/404 |
| POST | `/messages` (router root) | SCR-13 | auth | Send 1:1; commit before socket emit |
| POST | `/messages/mentor/batch` | SCR-17 | mentor | Assigned-student batch; per-recipient delivery |
| PATCH | `/messages/conversations/{conversation_id}/read` | SCR-13 | auth | Participant check; updates `last_read_message_id` |
| GET | `/messages/unread-count` | SCR-13 | auth | Badge count |
| GET | `/messages/contacts` | SCR-13 | auth | Contact list; pagination W2-09 |

## 9. Notifications — `/notifications` (5)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| GET | `/notifications` | SCR-13, SCR-27 | auth | `page`, `page_size` ≤100, `unread` filter |
| GET | `/notifications/unread-count` | SCR-13 | auth | Badge |
| POST | `/notifications/{notification_id}/read` | SCR-13 | auth | Owner check |
| POST | `/notifications/read-all` | SCR-13 | auth | Marks all own unread |
| POST | `/notifications/announce` | SCR-27 | permission `announcements.send` | Fan-out one row per recipient; W6-07 batches |

## 10. Payment — `/payment` (4) — product of record

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| GET | `/payment/summary` | SCR-11 | auth | Fee breakdown + history; rupees |
| POST | `/payment/create-order` | SCR-11 | auth | Server derives amount from catalogue; rejects client mismatch (P0-06) |
| POST | `/payment/verify` | SCR-11 | auth | Ownership + amount + signature + idempotency; demo bypass only in dev |
| GET | `/payment/receipt/{identifier}` | SCR-11 | auth | Printable HTML receipt; owner/admin |

## 11. Payments (legacy) — `/payments` (5) — deprecated

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| GET | `/payments/fees` | SCR-11 | auth | Mock fee status in **paise**; legacy A-19 |
| POST | `/payments/pay` | SCR-11 | auth | Always succeeds; 409 duplicate; enrolls directly |
| GET | `/payments/payments` | SCR-11 | auth | Mock history |
| GET | `/payments/receipts/{payment_id}` | SCR-11 | auth | Mock receipt |
| GET | `/payments/receipts/{payment_id}/pdf` | SCR-11 | auth | ReportLab PDF; removed with the surface |

## 12. Chat — `/chat` (4)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| POST | `/chat` | SCR-06, SCR-09 | auth | LangGraph supervisor; deterministic; one response |
| POST | `/chat/direct` | — | auth | **Debug only**; bypasses the graph (A-26) |
| POST | `/chat/search` | SCR-09 | auth | Knowledge search with sources |
| GET | `/chat/health` | SCR-41 | public | Bounded Ollama/vector/graph probes; returns `healthy` or `degraded`, never 500 |

## 13. Knowledge — `/knowledge` (8)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| POST | `/knowledge/ingest-defaults` | SCR-33 | admin | 75 defaults; batched in W1-07 |
| POST | `/knowledge/entries` | SCR-33 | admin | Dual-write PG + Chroma |
| GET | `/knowledge/entries` | SCR-33 | auth | Paginated list; includes inactive for staff |
| GET | `/knowledge/entries/{entry_id}` | SCR-33 | auth | Single entry |
| PATCH | `/knowledge/entries/{entry_id}` | SCR-33 | admin | Dual-write; cache invalidation |
| DELETE | `/knowledge/entries/{entry_id}` | SCR-33 | admin | Dual-delete |
| PATCH | `/knowledge/entries/{entry_id}/toggle` | SCR-33 | admin | Active flag; search behaviour changes |
| GET | `/knowledge/stats` | SCR-33 | admin | PG/Chroma counts; mismatch is visible |

## 14. Mentor — `/mentor` (12)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| GET | `/mentor/dashboard` | SCR-16 | mentor | Assigned counts; one query + Python |
| GET | `/mentor/students` | SCR-17 | mentor | Assigned students; search/filter |
| GET | `/mentor/students/{student_id}` | SCR-18 | mentor | Assignment check (`mentor_id`) |
| DELETE | `/mentor/students/{student_id}` | SCR-18 | mentor | Clears `mentor_id`; no audit today (P0-12) |
| GET | `/mentor/students/{student_id}/documents` | SCR-18 | mentor | Assignment check |
| GET | `/mentor/students/{student_id}/documents/{doc_id}/file` | SCR-18 | mentor | Assignment + document ownership |
| PATCH | `/mentor/students/{student_id}/documents/{doc_id}/verify` | SCR-18 | mentor | **Accept records recommendation only; reject sets `REJECTED`** |
| GET | `/mentor/students/{student_id}/application` | SCR-18 | mentor | Assigned student's application |
| POST | `/mentor/students/{student_id}/notes` | SCR-19 | mentor | Assignment check |
| GET | `/mentor/notes` | SCR-19 | mentor | Unpaginated today (W2-09) |
| GET | `/mentor/students/{student_id}/notes` | SCR-18, SCR-19 | mentor | Assignment check |
| GET | `/mentor/stats` | SCR-16 | mentor | N+1 today → ≤3 in W2-04 |

## 15. Coordinator — `/coordinator` (7)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| GET | `/coordinator/dashboard` | SCR-22 | coordinator | All students today; no department scope (W6-01); concurrent session use (W6-01) |
| GET | `/coordinator/students` | SCR-23 | coordinator | Status filter only; no department filter yet |
| GET | `/coordinator/students/{student_id}` | SCR-23, SCR-24 | coordinator | Any student today; scoped in W6-01 |
| PATCH | `/coordinator/students/{student_id}/status` | SCR-24 | coordinator | Blocks `DOCUMENTS_VERIFIED`/`ENROLLED` with 403 (P0-08). **W7-02:** `APPROVED`/`REJECTED` write `users.screening_status`/`screened_by`/`screened_at` only, never `admission_status`; audit `coordinator.screening_recorded`; response adds `screening_status` and `admission_status` |
| GET | `/coordinator/interviews` | SCR-25 | coordinator | All interviews |
| POST | `/coordinator/interviews` | SCR-25 | coordinator | String date/time; no conflict check; no notification (W6-04) |
| PATCH | `/coordinator/interviews/{interview_id}/status` | SCR-25 | coordinator | `scheduled/pending/completed/cancelled` |

## 16. Admin — `/admin` (26)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| GET | `/admin/dashboard` | SCR-27 | admin | 16 queries → ≤3 (W2-01) |
| GET | `/admin/dashboard/refresh` | SCR-27 | admin | Bypasses cache; same aggregate |
| GET | `/admin/export` | SCR-32 | admin | Full-student CSV; unbounded; audit in P0-12 |
| GET | `/admin/applications` | SCR-28 | admin | 1+2N → ≤4 (W2-02); `ILIKE` search indexed W2-08; rows include `screening_status` (W7-02) |
| GET | `/admin/applications/{user_id}` | SCR-29 | admin | Application + documents + student; student block includes `screening_status`, `screened_at` (W7-02) |
| POST | `/admin/applications/{user_id}/approve` | SCR-29 | admin | Preconditions + audit (P0-12/W6-02); document gate shared with enrollment via `enrollment_rules.document_gate` (W7-02) |
| POST | `/admin/applications/{user_id}/reject` | SCR-29 | admin | Reason + audit |
| POST | `/admin/applications/{user_id}/request-reupload` | SCR-29 | admin | Per-document rejection in W6-03 |
| POST | `/admin/applications/{user_id}/resolve-discrepancy` | SCR-29 | admin | Field allowlist + audit (W6-02) |
| GET | `/admin/users` | SCR-30 | admin | Paginated list |
| GET | `/admin/users/{user_id}` | SCR-30 | admin | Full profile |
| PATCH | `/admin/users/{user_id}` | SCR-30 | admin | Cannot change `role` after P0-04 |
| POST | `/admin/users/{user_id}/assign-mentor` | SCR-35 | admin | Validates mentor role; notification |
| GET | `/admin/users/{user_id}/documents` | SCR-30, SCR-31 | admin | Returns a **bare array** (AGENTS) |
| GET | `/admin/documents/{doc_id}/file` | SCR-31 | admin | Admin file view |
| GET | `/admin/mentors` | SCR-35 | admin | Mentor list + student count |
| POST | `/admin/tickets/auto-allot` | SCR-34 | admin | Load-balanced, single transaction |
| DELETE | `/admin/users/{user_id}` | SCR-30 | admin | Blocks system admin; audit |
| GET | `/admin/system` | SCR-36 | admin | System summary |
| GET | `/admin/analytics` | SCR-32 | admin | Funnel; cache W2-06 |
| GET | `/admin/students/{user_id}/documents` | SCR-30 | admin | Student document set |
| GET | `/admin/students/document-summary` | SCR-31 | admin | Counts by status; pending predicate A-33 |
| GET | `/admin/verification-queue-count` | SCR-27, SCR-31 | admin | Same predicate as `document-summary` |
| POST | `/admin/board-result/lookup` | SCR-31 | admin | Board-result lookup |
| GET | `/admin/documents/{doc_id}/download` | SCR-31 | admin | Attachment download |
| GET | `/admin/all-documents` | SCR-31 | admin | 1+N → ≤3 (W2-03) |

## 17. Roles — `/roles` (6)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| GET | `/roles/` | SCR-38 | admin | Role cards |
| GET | `/roles/permissions` | SCR-38, SCR-39 | admin | Permission catalogue (29, not 30 — B-F13) |
| GET | `/roles/my` | SCR-14, SCR-38 | auth | Current role links + permissions |
| POST | `/roles/seed` | SCR-38 | sysadmin | Idempotent RBAC seed |
| POST | `/roles/users/{user_id}/assign` | SCR-37 | sysadmin | Audited; syncs flag/link (P0-04) |
| GET | `/roles/users/{user_id}` | SCR-37 | admin | Read a user's roles |

## 18. System admin — `/sysadmin` (9)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| GET | `/sysadmin/dashboard` | SCR-36 | sysadmin | Platform counts |
| GET | `/sysadmin/users` | SCR-37 | sysadmin | Search/paginate |
| POST | `/sysadmin/users/{user_id}/role` | SCR-37 | sysadmin | **Canonical role-change service** (P0-04) |
| GET | `/sysadmin/roles` | SCR-38 | sysadmin | Roles + counts |
| POST | `/sysadmin/roles/seed` | SCR-38 | sysadmin | Idempotent seed |
| GET | `/sysadmin/audit` | SCR-40 | sysadmin | `{logs,total}`; paginated |
| GET | `/sysadmin/config` | SCR-42 | sysadmin | Sanitized config; no secrets |
| DELETE | `/sysadmin/users/{user_id}` | SCR-37 | sysadmin | Blocks system admin; audit |
| PATCH | `/sysadmin/users/{user_id}` | SCR-37 | sysadmin | Cannot change `role` outside the service (P0-04) |

## 19. App-level (2)

| Method | Path | Screen | Guard | Notes |
|---|---|---|---|---|
| GET | `/` | SCR-01 | public | Service welcome |
| GET | `/api/v1/health` | SCR-36, SCR-41 | public | Concurrent bounded DB/Redis/Ollama/Chroma probes; `degraded` instead of 500; kept as alias after split |

---

## 20. Planned and changed endpoints

| Method | Path | Status | Wave | Notes |
|---|---|---|---|---|
| GET | `/api/v1/health/live` | planned | W1-06 | Cheap liveness, <20 ms |
| GET | `/api/v1/health/ready` | planned | W1-06 | Bounded DB/Redis/Ollama/Chroma probes |
| GET | `/mentor/students/{student_id}/tasks` | planned | W6-06 | Read-only task list for assigned student (A-32) |
| POST | `/documents/start-extraction` | changed | W3-03 | Returns **202** `{job_id, document_ids}` instead of running synchronously |
| GET | `/documents/{doc_id}` | changed | W3-04 | Adds job `stage`/`progress` to the response |
| POST | `/payment/create-order` | changed | P0-06 | Body no longer trusts `amount`; server derives it |
| POST | `/payment/verify` | changed | P0-06 | Requires order ownership/amount; idempotent |
| PATCH | `/users/me` | changed | P0-03 | Only `full_name`, `phone`, `avatar_url` |
| POST | `/auth/register` | changed | P0-02 | 403 outside the three allowed roles |
| GET | `/payments/*` | deprecated | W6-05 | Legacy mock surface; removed after client cleanup |
| GET | `/users/` | deprecated | A-31 | Unbounded legacy list; use `/admin/users` |
| POST | `/chat/direct` | debug | A-26 | Not in the product contract |
| GET | `/chat` (`stream:true`) | removed | W5-06 | No fake SSE; one JSON response |

**Count check:** 8 + 5 + 7 + 15 + 1 + 11 + 8 + 7 + 5 + 4 + 5 + 4 + 8 + 12 + 7 + 26 + 6 + 9 + 2 = **150**. If a code change adds/removes an operation, update this table and the count in the same commit (`TRACKER.md` §5).
