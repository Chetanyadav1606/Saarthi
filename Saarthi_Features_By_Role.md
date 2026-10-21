# Saarthi — Complete Features & Functions by User Role

> **Saarthi** is an AI-assisted engineering-college admission & onboarding platform.
> Backend: **FastAPI + SQLModel + PostgreSQL**, LangGraph agents (deterministic, no LLM in agents),
> RAG over **ChromaDB** with `nomic-embed-text` embeddings, three-tier OCR: PyMuPDF text layer (born-digital PDFs) → GLM-OCR (`glm-ocr:q8_0`) + Qwen 2.5 (`qwen2.5:1.5b`) primary → PaddleOCR fallback,
> Razorpay for fees, Socket.IO for realtime messaging.
> Frontend: **Next.js (App Router) + Tailwind + shadcn/ui**. All API calls go through `frontend/lib/api.js`
> (auto JWT + 401 refresh). Route protection: `AppShell` + `isRouteAuthorized()` + per-role
> `withXRoute` wrappers in `lib/protected-route.js`.

---

## 1. Roles at a Glance

| Role                   | Value in DB                | How created                                           | Landing page      | Sidebar label |
| ---------------------- | -------------------------- | ----------------------------------------------------- | ----------------- | ------------- |
| Student                | `student`                | Self signup (default)                                 | `/dashboard`    | Student       |
| Mentor (faculty)       | `mentor`                 | Self signup                                           | `/mentor`       | Mentor        |
| Department Coordinator | `department_coordinator` | Self signup                                           | `/coordinator`  | Coordinator   |
| Admin (admission ops)  | `admin`                  | Seed or sysadmin promotion                            | `/admin`        | Admin         |
| System Admin           | `system_admin`           | Seed only (`john@saarthi.dev`, `is_system_admin`) | `/system-admin` | System Admin  |

Seeded accounts: `admin@saarthi.dev / Admin@123` (admin), `student@saarthi.dev / Student@123`
(student), `john@saarthi.dev` (system_admin).

Public self-registration allowlist = **student, mentor, department_coordinator only**
(`POST /auth/register` returns 403 for `admin` / `system_admin`).

**Admission lifecycle (shared vocabulary):**
`AdmissionStatus` = `NOT_APPLIED → APPLIED → DOCUMENTS_UPLOADED → DOCUMENTS_VERIFIED → APPROVED → ENROLLED`
(`REJECTED` terminal). `OnboardingStage` = `pre_admission → documents → fee_payment → orientation → completed`.
Document states: `UPLOADED → PROCESSING → EXTRACTION_COMPLETED / FAILED → VERIFIED / REJECTED`.

---

## 2. Public / Unauthenticated

| Page                       | What it does                                                                                                                                                                                                                                         |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/` landing              | Marketing entry, links to login/signup                                                                                                                                                                                                               |
| `/login`                 | Email+password sign-in (validates 8–16 chars, uppercase, number, special symbol), error banner, "Forgot password?" link, success toast → role dashboard. Google/Apple buttons exist but disabled                                                  |
| `/signup`                | 2-step: (1) role picker (Student / Coordinator / Mentor cards), (2) Full Name, Email, Password with live strength meter (8–16 chars, Uppercase, Number, Special char), Confirm Password, Terms checkbox. Validates match + terms → toast →`/login` |
| `/forgot-password`       | Enter email → "Check your email" success card (generic message even if email unknown)                                                                                                                                                               |
| `/reset-password?token=` | New + confirm password (8–16 chars, Uppercase, Number, Special char) with live strength meter → toast →`/login`. Handles missing/invalid token                                                                                                       |

Backend (`/api/v1/auth`): `POST /register`, `POST /login`, `POST /google` (OAuth ID-token login),
`POST /forgot-password` (emails time-boxed reset link), `POST /reset-password`,
`POST /refresh` (rotates access token), `GET /me`, `GET /permissions`. Enforces unified 8–16 character password policy with character-class validation across registration, login, and reset.
JWT default expiry ~42 days; refresh tokens stored client-side; RBAC rows seeded on first register.

---

## 3. Student (`student`)

**Sidebar:** Dashboard, Admission Progress, Documents, AI Assistant, My Tasks, Payments,
Support Tickets, Messages (unread badge).
**RBAC permissions:** `admission.apply`, `admission.view`, `documents.upload`, `users.view`,
`tasks.view`, `tickets.create`, `tickets.view`, `fees.view`, `knowledge.view`.

### 3.1 Dashboard (`/dashboard`) — Admission Copilot chat

* Conversational application builder: chat with the AI assistant to fill the admission profile
  field-by-field, with quick-suggestion chips (name, program, CET percentile, city…).
* Live progress ring + `completed / 17 fields` counter + per-field segmented bar.
* Live Application Form panel: 17 read-only tiles (Full Name, Email, Phone, DOB, Program/Branch,
  Previous School, 10th Board/%, 12th Board/%, Address, City, State, Postal Code, Country,
  Guardian Name/Phone) color-coded filled / current / pending.
* Submit Application enabled only at 17/17 → routes to `/admission?step=3`.

### 3.2 Admission Progress (`/admission`) — 3-step OCR admission

* **Step 1 Upload:** 5 document cards — Aadhaar (mandatory), SSC Leaving Certificate,
  HSC Leaving Certificate (at least one LC), SSC Result, HSC Result. Per card: status badge
  (Missing/Processing/Ready), dropzone upload, OCR-parsed preview (name/gender/DOB, school/board/seat-no,
  marks/year), Change / Delete / Retry, Reset All, guidelines panel. "Auto-Fill My Application"
  unlocks when Aadhaar + one LC + both marksheets are Ready.
* **Step 2 Review & Verify:** success banner with extracted-field count; 4-section editable form
  (Personal incl. gender/category selects; Address; Academic incl. 10th/12th board/seat/year/%;
  Guardian + extracurriculars + SOP) with per-field **source badges**
  (From Aadhaar / SSC LC / HSC LC / SSC Result / HSC Result / Manual / Via AI) and Required flags;
  optional AI Copilot sidebar (chat + missing-fields checklist); Validate & Submit Draft.
* **Step 3 Submit:** success card + summary (name, mobile, DOB, program, school, 12th stream),
  Go to Dashboard / Review Again.
* Backend: `GET/PATCH /admission/application`, `POST /admission/auto-fill`,
  `POST /admission/apply-profile` (fills step-3 profile **fill-if-empty only**, Aadhaar masked
  `XXXX-XXXX-<last4>`), `POST /admission/assistant/chat`, `POST /admission/verify`,
  `GET /admission/verify/{student_id}`.

### 3.3 AI Assistant (`/chat`) — RAG Q&A

* Ask about eligibility, documents, fees, CET CAP rounds, hostel, scholarships, placements.
* Category pills (All/Admission/Fees/Documents/Academic/Hostel/Exams/Placement), suggested-question
  cards, markdown answers with **Sources** badges, typing indicator, clear-chat, `?q=` deep link.
* Right context panel: profile (name/status/email), Quick Actions (Start Application, Upload
  Documents, View Tasks, Check Payments), Document Status checklist with completion %,
  chat stats. Retrieval-only (stored answers verbatim + canned fallback on miss).
* Backend: `POST /chat/` (+ `/direct`), `POST /chat/search`, `GET /chat/health`;
  seed content = 30 FAQs + 45 admission entries; categories incl. `lms`, `exam`, `general`.

### 3.4 My Tasks (`/tasks`) — onboarding checklist

* Stat cards (Completed / Pending / Overall Progress %), progress bar, overdue banner,
  per-task rows with status pill (`pending / in_progress / completed / overdue`) + **Mark Done**.
* 12 default tasks auto-assigned at registration: Upload 10th Marksheet, Upload 12th Marksheet,
  Upload Entrance Exam Scorecard, Upload Aadhaar Card, Upload Passport-Size Photo,
  Upload Caste Certificate, Pay Admission Fee, Pay Hostel Fee, Fill Academic Preference Form,
  Attend Orientation Session, Setup College Email & LMS Account, Collect Student ID Card
  (categories: document / fee / academic / orientation / general; mandatory flags + deadlines).
* Backend: `GET /tasks/my-tasks`, `GET /tasks/my-progress`, `PATCH /tasks/my-tasks/{id}`.

### 3.5 Documents (`/documents`) — document pipeline

* Same 3-step flow as admission with deeper control: 5 doc types, per-doc status badge
  (`uploaded / processing / extraction_completed / failed / verified / rejected`), low-confidence
  badge, OCR engine label, failure/rejection reasons, extracted-field tags, OCR key-values.
* Actions: Upload PDF, View, Delete, Re-upload, **Change Type** (low-confidence recovery),
  Reset All (confirm), Start Extraction, Review & Verify gate, editable fields with confidence %
  chips, conflict resolver (pick winning source value), Save, Generate/Regenerate unified profile,
  Profile Completeness % + missing fields, Save-to-Application, JSON viewer with Copy/Download.
* Document types: Aadhaar, School LC, College LC, SSC Result, HSC Result.
* Backend: `POST /documents/upload`, `GET /documents/my-documents|/pending|/checklist|/{id}|/{id}/file|/diag-engines`,
  `POST /documents/{id}/process-ocr|/start-extraction|/generate-profile`,
  `PATCH /documents/{id}/change-type|/fields|/verify`, `DELETE /documents/{id}|/clear`;
  stateless `POST /merge` unifies per-doc extraction JSONs.

### 3.6 Payments (`/payment`) — fees via Razorpay

* Fee Structure Breakdown (2026–2027 line items + total), Payment Summary (Balance Pending,
  Total Fee, Paid, gateway mode, due date), **Pay Full Balance** (Razorpay checkout, test fallback),
  installment buttons, Payment History with per-payment **E-Receipt download**, methods grid
  (UPI/QR, NetBanking, Cards, Wallets; 256-bit SSL; RBI/NPCI note), enrollment celebration banner
  with Official Receipt when `ENROLLED`/fully paid.
* Fee types: `admission_full`, `admission_installment_1/2`, `hostel_fee`, `exam_fee`;
  payment states `created → attempted → captured/success` (`pending/failed/refunded` possible);
  fee profile on user drives amounts (`fee_quota` merit/management, `hostel_room_type`
  single/double/triple).
* Backend: `GET /payments/fees|/payments|/receipts/{id}|/receipts/{id}/pdf`,
  `POST /payments/pay`, plus Razorpay `POST /payment/create-order|/verify`,
  `GET /payment/summary|/receipt/{id}` (HTML).

### 3.7 Support Tickets (`/tickets`)

* Count cards (Open / In Progress / Resolved-Closed); My Tickets table (Subject+preview,
  Department, Mentor or Unassigned, Priority `low/medium/high/urgent`, Status
  `open/assigned/in_progress/resolved/closed`, relative Created time).
* Actions: **Raise Ticket** dialog (subject, description, priority, department), Edit, Message
  assigned mentor, Revoke (confirm delete).
* Backend: `POST /tickets/`, `GET /tickets/my-tickets|/{id}`, `PATCH /tickets/{id}`,
  `DELETE /tickets/{id}`.

### 3.8 Messages (`/messages`) — realtime 1:1 chat

* Conversation list (search, avatar, last-message preview, time-ago, unread badge) + chat pane
  (bubbles, timestamps, typing over Socket.IO `/ws` rooms `user:{id}`) + New Conversation modal
  (role-filtered contacts; student sees mentor/admin contacts).
* Backend: `GET /messages/conversations|/conversations/{id}|/contacts|/unread-count`,
  `POST /messages/`, `POST /messages/mentor/batch` (mentor broadcast),
  `PATCH /messages/conversations/{id}/read`.

### 3.9 Also available to students

* Notifications bell/dropdown + `GET /notifications`, unread count, mark read / read-all;
  `users.me()` profile refresh; `GET /auth/me`, `GET /roles/my`.

---

## 4. Mentor — faculty (`mentor`)

**Sidebar:** Dashboard, Assigned Students, Mentor Notes, Active Tickets, Messages.
**RBAC permissions:** `users.view`, `tasks.view`, `tickets.view`, `knowledge.view`,
`mentor.view_assigned`, `mentor.add_notes`, `mentor.schedule`.

### 4.1 Dashboard (`/mentor`)

* Welcome header + 4 clickable stat cards (Assigned Students, Enrolled, Avg. Progress, Meetings),
  at-risk banner, top-5 students list, Tools shortcuts (Notes, Track Progress), Mentorship Tips card.

### 4.2 Assigned Students (`/mentor/students`)

* Header count + **Message All** (broadcast with delivery confirmation), search box (+ `?status=` filter),
  2-column student cards (avatar, name, email, status badge, department).
* Per student: View detail, **Remove** student, direct Message dialog (E2E notice).
* Backend: `GET /mentor/dashboard|/stats`, `GET /mentor/students|/students/{id}`,
  `DELETE /mentor/students/{id}` (+ remove), `GET /mentor/students/{id}/application|/documents|/notes`,
  `GET /mentor/students/{id}/documents/{doc_id}/file`.

### 4.3 Student Detail (`/mentor/students/[id]`) — 3 tabs

* Header: avatar, name, email, admission-status + pipeline-% badges, Message Student.
* **Overview:** profile card (phone/email/stage/status), application summary, document summary sidebar.
* **Documents:** per-doc cards (status, OCR %, rejection reason), expandable extracted data,
  Preview/Download, **Accept (recommend approval) / Reject** — two-step rule: mentor Accept only
  records `verification_details.mentor_review` (status untouched; only admin verify sets `VERIFIED`);
  mentor Reject sets `REJECTED`. Reject dialog requires reason + fix guidance + resubmission toggle.
* **Admission Form:** read-only Personal/Academic/Address sections + progress sidebar.
* Backend: `PATCH /mentor/students/{id}/documents/{doc_id}/verify`.

### 4.4 Mentor Notes (`/mentor/notes`)

* Notes feed (student name/email, content, date) + Add Note dialog (student dropdown + textarea).
* Backend: `GET /mentor/notes`, `POST /mentor/students/{id}/notes`, `GET /mentor/students/{id}/notes`.

### 4.5 Active Tickets (`/mentor/tickets`)

* Summary cards + filter pills (All/Active/In Progress/Resolved); table
  (Subject, Student, Department, Priority, Status, Created).
* Row actions: Message Student, **Mark In Progress**, **Mark as Resolved**.
* Backend: `GET /tickets/assigned-to-me`, `GET /tickets/stats/summary`, `PATCH /tickets/{id}`.

---

## 5. Department Coordinator (`department_coordinator`)

**Sidebar:** Dashboard, Department Students, Applications, Interviews, Reports.
**RBAC permissions:** `admission.view`, `admission.list_all`, `documents.view_all`, `users.view`,
`tasks.view`, `tickets.view`, `tickets.manage`, `knowledge.view`, `knowledge.manage`,
`reports.generate`.
**Guardrails (frontend+backend):** `withCoordinatorRoute` wrapper; shared `coordinator` API client;
case-insensitive status handling (`approved`→`APPROVED`, `pending`→`DOCUMENTS_UPLOADED` queue);
interview statuses restricted to `scheduled/pending/completed/cancelled`.

### 5.1 Dashboard (`/coordinator`)

* Department badge + 4 clickable metrics (Total Applicants, Pending Review, Approved, Enrolled),
  pending-review alert banner with Review Now, Conversion Rate card, Applicants table (top 8:
  Applicant, Email, Status, Stage, Review), Department Overview (enrollment/seats/processing time),
  Quick Actions (Reports, Students, Interviews, Communication). Error state with Retry.

### 5.2 Department Students (`/coordinator/students`)

* Read-only table (Name/Email/Status/Stage) with `?status=` server filter
  (e.g. `?status=APPROVED`, `?status=ENROLLED`); skeletons + error/empty states.

### 5.3 Pending Approvals (`/coordinator/applications`)

* Lists only the review queue (`APPLIED`, `DOCUMENTS_UPLOADED`): Name/Email/Status +
  inline **Approve** (`APPROVED`) / **Reject** (`REJECTED`) with per-row spinner and error banner.

### 5.4 Interview Management (`/coordinator/interviews`)

* Summary cards (Total Scheduled, **Today** = current date, Completed, Pending Review).
* **Schedule Interview** form (student dropdown, date `YYYY-MM-DD`, time, program, panel → POST).
* All Interviews table (Student, Program, Date, Time, Panel, Status) with Complete/Cancel
  actions on `scheduled` rows.

### 5.5 Reports (`/coordinator/reports`)

* 4 stat cards (same as dashboard) + Admission Trends placeholder + **Export CSV**
  (client-generated `coordinator-report-<date>.csv`).

### Coordinator backend (`/api/v1/coordinator`, `require_coordinator`)

`GET /dashboard` (4 counts), `GET /students?status&skip&limit`, `GET /students/{id}`,
`PATCH /students/{id}/status`, `GET /interviews` (joined with student names),
`POST /interviews`, `PATCH /interviews/{id}/status`.

---

## 6. Admin — admission operations (`admin`)

**Sidebar:** Dashboard, Applications, Student Management, Verification Queue (live count badge),
Analytics, Knowledge Base, Support Tickets, Mentor Management, Messages.
**RBAC permissions:** `admission.view/list_all/approve`, `documents.verify/view_all`,
`users.view/manage/assign_mentor`, `tasks.view/manage/assign`, `tickets.view/manage`,
`fees.view/manage`, `knowledge.view/manage`, `reports.generate`, `announcements.send`.

### 6.1 Dashboard (`/admin`)

* Metric cards (Total Students, Pending Documents, Active Tickets, Completion Rate),
  clickable Admission Pipeline (Applied / Docs Uploaded / Verified / Approved / Enrolled),
  Verification Queue card (Review Documents), Quick Actions (Students, Mentors, Applications,
  Knowledge), Recent Activity feed, AI Verification summary
  (processed / auto-verified / flagged / avg confidence).
* Backend: `GET /admin/dashboard`, `GET /admin/dashboard/refresh`, `GET /admin/system`,
  `GET /admin/verification-queue-count`, `GET /admin/analytics`.

### 6.2 Applications (`/admin/applications`, `/admin/applications/[id]`)

* List: total badge, status filter pills with counts (all 7 statuses), name/email search,
  responsive cards + desktop table (Student, Program, Status+dot, Progress %, Docs count, Review).
* Detail: identity header + **Approve / Reject / Request Re-upload**;
  **AI Recommendation banner** (`APPROVE / REVIEW_MANUALLY / REJECT` + confidence gauge);
  tabs Overview (Personal/Academic/Address + Quick Summary + Missing Documents),
  Documents (status icons, OCR %, rejection reasons), AI Verification (Overall/Completeness/Doc-Confidence
  gauges + field-by-field checks).
* Backend: `GET /admin/applications|/applications/{user_id}`,
  `POST /admin/applications/{user_id}/approve|/reject|/request-reupload|/resolve-discrepancy`.

### 6.3 Student Management (`/admin/students`)

* Searchable table (Name, Email, Status, Stage, Mentor, Documents, Fee Profile);
  Documents dialog (per-doc metadata, View/Download, rejection reason, OCR %);
  **Fee Profile dialog** (Admission Quota Merit/Management, Hostel Room Single/Double/Triple).
* Backend: `GET /admin/users|/users/{id}`, `PATCH /admin/users/{id}`,
  `GET /admin/users/{id}/documents|/admin/students/{id}/documents`,
  `GET /admin/students/document-summary`, `POST /admin/users/{id}/assign-mentor`,
  `DELETE /admin/users/{id}`.

### 6.4 Verification Queue (`/admin/documents`)

* Stats (Pending / Verified / Rejected); 3 tabs:
  **Students** (searchable table → per-student doc list → review card with AI/OCR confidences,
  rejection-remarks box, Approve & Verify / Reject, View/Download),
  **Pending Queue** (awaiting-review list + panel),
  **Board Result Lookup** (Seat Number + Mother's Name → Matched/Partial/Not Found with board data).
* Two-step rule: only admin verify sets `VERIFIED`.
* Backend: `GET /admin/all-documents|/documents/{id}/file|/documents/{id}/download`,
  `POST /admin/board-result/lookup`, `PATCH /documents/{id}/verify`, `GET /admin/export` (CSV).

### 6.5 Knowledge Base (`/admin/knowledge`)

* Add FAQ form (Question, Answer, Category: admission/fee/hostel/academic/lms/exam/placement/general),
  entries table with Active/Inactive status, **Ingest Default FAQs**.
* Backend: full CRUD `GET|POST /knowledge/entries`, `GET|PATCH|DELETE /knowledge/entries/{id}`,
  `PATCH /entries/{id}/toggle`, `POST /knowledge/ingest-defaults`, `GET /knowledge/stats`.

### 6.6 Analytics (`/admin/analytics`)

* Admission Funnel (counts + % + bars across 5 stages), By-Department breakdown,
  **Export CSV**, Refresh.
* Backend: `GET /admin/analytics`.

### 6.7 Mentor Management (`/admin/mentors`)

* Mentor cards (name/email/department, student counts) + Assign dialog
  (single-student vs bulk-unassigned mode, student + mentor dropdowns), unassigned count.
* Backend: `GET /admin/mentors`, `POST /admin/users/{user_id}/assign-mentor`.

### 6.8 Support Tickets (`/admin/tickets`)

* Summary cards + table (ID like `TKT-xxxx`, Subject, Department, Assigned Mentor, Priority, Status);
  **Auto-Allot** unassigned tickets to mentors; row actions Mark Resolved, Message Mentor/Student, Delete.
* Backend: `GET /tickets/|/stats/summary`, `PATCH /tickets/{id}`, `DELETE /tickets/{id}`,
  `POST /admin/tickets/auto-allot`.

---

## 7. System Admin (`system_admin`, `is_system_admin`)

**Sidebar:** System Overview, Users, Roles & Permissions, Audit Logs, System Health, Platform Settings.
**RBAC permissions:** everything admin has plus `system.admin`, `system.settings`, `system.audit`,
`system.backup` (full_access bypasses all permission checks).

### 7.1 System Overview (`/system-admin`)

* Restricted badge + Refresh; 4 metric cards (Total Users, System Roles + permission count,
  Database status, Environment); **Infrastructure Health** tiles
  (API Gateway, PostgreSQL, ChromaDB vector store, JWT auth, Redis cache, Ollama AI pipeline);
  Role Distribution card (counts + SYS badges); Security Status card
  (auth active, JWT expiry, max upload MB, verification/RAG flags); 6-button Platform Management grid.
* Backend: `GET /sysadmin/dashboard`, `GET /health` (DB/redis/ollama), `GET /sysadmin/config`.

### 7.2 User Management (`/system-admin/users`)

* Search (name/email); table (Name, Email, Role badge, Active/Inactive, Created, Actions).
* **Edit User** modal (name, phone; email read-only), **Change Role** modal
  (student/admin/mentor/system_admin/department_coordinator + current-role badge),
  **Delete User** modal (blocked for system_admin accounts with explicit warning).
* Only surface where `admin`/`system_admin` accounts can be created (via role change).
* Backend: `GET /sysadmin/users`, `PATCH /sysadmin/users/{id}`,
  `POST /sysadmin/users/{id}/role`, `DELETE /sysadmin/users/{id}`.

### 7.3 Roles & Permissions (`/system-admin/roles`)

* 5 role cards (icon, user count, description, permission count, SYS badge) with select;
  selected-role permission pills; **Permission Matrix** table (rows: Dashboard, Admissions, Documents,
  Users, Tasks, Communication, Knowledge, Tickets, System × 5 role columns, ✓/✗;
  `full_access` counts as all).
* Backend: `GET /sysadmin/roles`, `POST /sysadmin/roles/seed`, plus
  `GET /roles/`, `GET /roles/permissions`, `GET /roles/my|/roles/users/{id}`,
  `POST /roles/seed|/roles/users/{id}/assign`.
* 30 permission codes seeded (`admission.*`, `documents.*`, `users.*` incl. `assign_mentor`,
  `tasks.*`, `tickets.*`, `fees.*`, `knowledge.*`, `mentor.*`, `system.*`, `reports.generate`,
  `announcements.send`) — see `ROLE_PERMISSIONS_MAP` in `rbac_service.py`.

### 7.4 Audit Logs (`/system-admin/audit`)

* Searchable table (User, Action, Resource, Details, Time, success/fail badge);
  covers login success/failure, register, document verify/review, role changes, user deletes.
* Backend: `GET /sysadmin/audit` → `{logs, total}`.

### 7.5 System Monitoring (`/system-admin/monitoring`)

* Service Status rows (API Server, PostgreSQL, ChromaDB + doc count, Ollama) with uptime %;
  Quick Diagnostics display rows (Clear Redis Cache, Re-index Knowledge Base, DB Backup, Health Check);
  manual refresh.
* Backend: `GET /health`, `GET /chat/health` (vector status + agent graph).

### 7.6 Platform Settings (`/system-admin/settings`)

* Read-only cards: General Config (platform name, version, environment, max upload MB, JWT expiry),
  Feature Flags (Admin Dashboard, Document Auto-Verification, RAG Search & AI, Escalation Agent,
  ChromaDB). Disabled save ("Read-Only via ENV").
* Backend: `GET /sysadmin/config`.

---

## 8. Cross-Cutting Systems (all roles benefit)

| System                               | Details                                                                                                                                                                                                                                                                |
| ------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Auth & sessions                      | Email/password (min 8) + Google OAuth; JWT access + refresh; 401 auto-refresh in`lib/api.js`; rate limiting (200 req/60s); double-submit CSRF cookies; global 500 handler (details only in development)                                                              |
| RBAC                                 | `Role / Permission / RolePermission / UserRoleLink` tables; `require_admin / require_mentor / require_coordinator / require_system_admin / require_role / require_permission` guards; coordinator `admission*` bypass; admin broad-access + sysadmin full bypass |
| AI agents (LangGraph, deterministic) | 8 nodes: supervisor, greeting, faq, task, admission, admission_verification, escalation, document (`AgentState` 54 fields; `state.py` + `graph.py` initializer must match)                                                                                       |
| RAG                                  | `nomic-embed-text` ONLY (other Ollama models fail embeddings); dual store Postgres `KnowledgeEntry.chroma_id` + ChromaDB `saarthi_knowledge_base`; startup auto-seed + rebuild; cold first-embed ~11s                                                            |
| Realtime                             | Socket.IO`/ws` token auth, `user:{id}` rooms; unread badges poll every 15s                                                                                                                                                                                         |
| Notifications                        | `GET /notifications`, unread count, mark read/read-all; `POST /notifications/announce` (admin, RBAC)                                                                                                                                                               |
| Audit                                | `audit_logs` table; login/register/verify/role-change/delete events; sysadmin viewer                                                                                                                                                                                 |
| Users API                            | `GET /users/                                                                                                                                                                                                                                                           |
| Health                               | `GET /health` (DB, redis, ollama), `GET /chat/health` (vector + graph)                                                                                                                                                                                             |

---

## 9. Appendix — Full API Endpoint Reference (by router, with guard)

| Router (prefix)                      | Endpoints                                                                                                                                                                               | Who uses it                          |
| ------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------ |
| auth`/auth`                        | POST register/login/google/refresh/forgot-password/reset-password; GET me/permissions                                                                                                   | Public + all                         |
| admission`/admission`              | GET/PATCH application; POST auto-fill/apply-profile/assistant/chat/verify; GET verify/{student_id}                                                                                      | Student (+mentor read, admin verify) |
| documents`/documents`              | POST upload/start-extraction/generate-profile/{id}/process-ocr; GET my-documents/pending/checklist/{id}/{id}/file/diag-engines; PATCH {id}/change-type/fields/verify; DELETE {id}/clear | Student (+staff verify)              |
| merge`/merge`                      | POST (stateless profile merge)                                                                                                                                                          | Admission flow                       |
| tasks`/tasks`                      | GET my-tasks/my-progress/templates…; PATCH my-tasks/{id}/templates/{id}; POST templates/user/{id}/assign-all; DELETE templates/{id}                                                    | Student (+admin manage)              |
| tickets`/tickets`                  | POST /; GET /my-tickets/assigned-to-me/stats/summary/{id}; PATCH {id}; DELETE {id}                                                                                                      | All (scope varies)                   |
| messages`/messages`                | GET conversations/{id}/contacts/unread-count; POST / + /mentor/batch; PATCH conversations/{id}/read                                                                                     | All                                  |
| notifications`/notifications`      | GET / + /unread-count; POST read-all/announce/{id}/read                                                                                                                                 | All (+admin announce)                |
| payments`/payments` + `/payment` | GET fees/payments/receipts/{id}(/pdf)/summary/receipt/{id}; POST pay/create-order/verify                                                                                                | Student                              |
| chat`/chat`                        | POST / + /direct + /search; GET health                                                                                                                                                  | All (RAG)                            |
| knowledge`/knowledge`              | CRUD /entries(+/{id}/toggle); POST ingest-defaults; GET stats                                                                                                                           | All read; admin+coordinator manage   |
| mentor`/mentor`                    | GET dashboard/stats/students…/notes; POST notes; DELETE students/{id}; PATCH doc verify                                                                                                | Mentor                               |
| coordinator`/coordinator`          | GET dashboard/students/interviews…; POST interviews; PATCH student/interview status                                                                                                    | Coordinator                          |
| admin`/admin`                      | GET dashboard/applications/users/documents/analytics/…; POST approve/reject/reupload/resolve/auto-allot/assign-mentor/board-lookup; PATCH users; DELETE users                          | Admin                                |
| roles`/roles`                      | GET /my/permissions/users/{id}; POST seed/assign                                                                                                                                        | Staff                                |
| sysadmin`/sysadmin`                | GET dashboard/users/roles/audit/config; POST role/seed; PATCH users; DELETE users                                                                                                       | System admin                         |
| users`/users`                      | GET /{id}/me; PATCH /me/{id}                                                                                                                                                            | All (self) / staff                   |

**Enums for slides:** Ticket `open/assigned/in_progress/resolved/closed`, priority `low/medium/high/urgent`;
Task `pending/in_progress/completed/overdue`, categories `document/fee/academic/orientation/general`;
Payment `created/attempted/captured/success(+pending/failed/refunded)`;
Interview `scheduled/pending/completed/cancelled`.
