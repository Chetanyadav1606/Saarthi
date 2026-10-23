# A — Analysis: product scope, roles and screens

**Project:** Saarthi — AI-assisted engineering-college admission & onboarding platform
**Phase:** UNDERSTAND. This file feeds the development plan, so downstream agents can rely on it without re-reading the sources.
**Scope of this file:** product purpose, personas/roles, journeys, the 42-screen frontend inventory, role-to-screen access rules.
**Date of analysis:** 2026-10-22

---

## 0. Conventions, sources and coverage

### 0.1 Citation keys

| Key | Source |
|---|---|
| `FEAT §x` | `Saarthi_Features_By_Role.md` — role-by-role feature inventory |
| `README` | root `README.md` |
| `AGENTS` | root `AGENTS.md` |
| `ROLEMAP` | `frontend/lib/roles.js` — role dashboards, `ROLE_ROUTES` |
| `NAV` | `frontend/components/Sidebar.js` — `NAV_CONFIG` |
| `CODE path:line` | implementation, e.g. `CODE frontend/app/admin/page.js:1` |
| `ROUTES` | FastAPI OpenAPI, generated 2026-10-22 (131 paths / 150 operations) |

**derived** marks an inference, not a source fact.

### 0.2 Source coverage

| Source | Coverage |
|---|---|
| `FEAT` | Read in full (439 lines). All five role sections and the cross-cutting section read. |
| `README` | Read in full (155 lines). |
| `ROLEMAP` | Read in full (80 lines). |
| `NAV` | `NAV_CONFIG` and role colours read (lines 20–95). |
| `frontend/app/**/page.js` | Inventoried all **42** page files; page purpose taken from `FEAT` where documented. |
| `ROUTES` | Generated from the live FastAPI app; all 150 operations counted. |
| What does NOT exist | No formal PRD, no wireframes/Figma, no numbered acceptance criteria, no SLO document, no analytics/event spec, no accessibility audit. |

---

## 1. What the product is

**A-F1 — Product and audience.** Saarthi is an "AI-powered, multi-agent student onboarding system for engineering colleges" (`README:1-3`; `FEAT:1-9`). It covers the admission funnel from application and document verification through fee payment, orientation and student onboarding. The primary users are applicants/students and the staff who process them.

**A-F2 — Five roles, one flat role column plus RBAC links.** The database role enum is `student`, `admin`, `mentor`, `system_admin`, `department_coordinator` (`CODE backend/app/models/user.py:20-25`; `FEAT §1`). Users also have a many-to-many role/permission link used by `require_permission` (`CODE backend/app/models/role.py`; `CODE backend/app/services/auth/rbac_service.py`).

**A-F3 — Public self-registration is *documented* as limited, but the code does not enforce the limit.** `AGENTS:Auth rules` and `FEAT §1` say `POST /auth/register` allowlists `student`, `mentor`, `department_coordinator` and returns 403 otherwise. In the code, `EmailRegisterRequest.role` accepts any `UserRole` and `email_register` assigns it directly, including `admin` and `system_admin` (`CODE backend/app/schemas/user.py:50`; `CODE backend/app/routers/auth.py:82-90`; **B-F2**). The intended policy is student/mentor/coordinator; admin and system_admin must come from seed or a system-admin role change. This is a Phase 0 security fix, not a documentation change (PLAN A-02).

**A-F4 — Role landing pages and sidebars are hard-coded twice.** `ROLE_DASHBOARDS` maps each role to a landing page (`ROLEMAP:1-6`), and `NAV_CONFIG` independently declares the sidebar (`NAV:20-86`). Both must stay in sync with `ROLE_ROUTES` (`ROLEMAP:37-43`). The template's "one home per fact" rule is violated by this duplication; it is a standing regression risk (see A-G1/A-Q1).

| Role | DB value | Landing | Sidebar items (`NAV_CONFIG`) |
|---|---|---|---|
| Student | `student` | `/dashboard` | Dashboard, Admission Progress, Documents, AI Assistant, My Tasks, Payments, Support Tickets, Messages |
| Mentor | `mentor` | `/mentor` | Dashboard, Assigned Students, Meetings, Mentor Notes, Active Tickets, Messages |
| Department coordinator | `department_coordinator` | `/coordinator` | Dashboard, Department Students, Applications, Interviews, Reports |
| Admin | `admin` | `/admin` | Dashboard, Applications, Student Management, Verification Queue, Analytics, Knowledge Base, Support Tickets, Mentor Management, Messages |
| System admin | `system_admin` | `/system-admin` | System Overview, Users, Roles, Permissions, Audit Logs, System Health, Platform Settings |

**A-F5 — The product has 42 frontend screens.** Every page is a Next.js App Router `page.js` under `frontend/app/`. The screen IDs below are assigned here once and used by `PLAN.md`, `waves.md`, `api-catalogue.md` and `schema-usage.md`.

| Screen ID | Route | Primary role | Purpose (source) |
|---|---|---|---|
| SCR-01 | `/` | public | Landing/marketing entry (`FEAT §2`) |
| SCR-02 | `/login` | public | Email/password sign-in; Google/Apple buttons present but disabled (`FEAT §2`) |
| SCR-03 | `/signup` | public | Two-step role picker + account form (`FEAT §2`) |
| SCR-04 | `/forgot-password` | public | Request reset link; generic success message (`FEAT §2`) |
| SCR-05 | `/reset-password` | public | Set a new password from a token (`FEAT §2`) |
| SCR-06 | `/dashboard` | student | Admission Copilot chat + 17-field live application panel (`FEAT §3.1`) |
| SCR-07 | `/admission` | student | Three-step upload → review → submit admission flow (`FEAT §3.2`) |
| SCR-08 | `/documents` | student | Document pipeline: upload, OCR, review, merge, verify gate (`FEAT §3.5`) |
| SCR-09 | `/chat` | student | RAG Q&A with sources, category pills, context panel (`FEAT §3.3`) |
| SCR-10 | `/tasks` | student | Onboarding checklist, progress, mark done (`FEAT §3.4`) |
| SCR-11 | `/payment` | student | Fee breakdown, Razorpay checkout, receipts (`FEAT §3.6`) |
| SCR-12 | `/tickets` | student | Raise/edit/revoke support tickets (`FEAT §3.7`) |
| SCR-13 | `/messages` | all | Realtime 1:1 conversations (`FEAT §3.8`) |
| SCR-14 | `/profile` | all | Profile view/edit (`ROLEMAP:38-42`) |
| SCR-15 | `/settings` | all | Account settings (`ROLEMAP:38-42`) |
| SCR-16 | `/mentor` | mentor | Mentor dashboard: stats, at-risk banner, top students (`FEAT §4.1`) |
| SCR-17 | `/mentor/students` | mentor | Assigned student cards, search, message all (`FEAT §4.2`) |
| SCR-18 | `/mentor/students/[id]` | mentor | Student detail: overview, documents, admission form (`FEAT §4.3`) |
| SCR-19 | `/mentor/notes` | mentor | Notes feed + add note (`FEAT §4.4`) |
| SCR-20 | `/mentor/schedule` | mentor | Meetings page (in `NAV_CONFIG`, absent from `ROLE_ROUTES` — A-G1) |
| SCR-21 | `/mentor/tickets` | mentor | Assigned ticket queue, mark in progress/resolved (`FEAT §4.5`) |
| SCR-22 | `/coordinator` | coordinator | Department dashboard, pending review, conversion (`FEAT §5.1`) |
| SCR-23 | `/coordinator/students` | coordinator | Read-only department student table (`FEAT §5.2`) |
| SCR-24 | `/coordinator/applications` | coordinator | Pending approvals with inline approve/reject (`FEAT §5.3`) |
| SCR-25 | `/coordinator/interviews` | coordinator | Schedule/complete/cancel interviews (`FEAT §5.4`) |
| SCR-26 | `/coordinator/reports` | coordinator | Stat cards + CSV export (`FEAT §5.5`) |
| SCR-27 | `/admin` | admin | Admin dashboard, pipeline, verification queue (`FEAT §6.1`) |
| SCR-28 | `/admin/applications` | admin | Application list with filters/search (`FEAT §6.2`) |
| SCR-29 | `/admin/applications/[id]` | admin | Application detail, approve/reject/re-upload, AI recommendation (`FEAT §6.2`) |
| SCR-30 | `/admin/students` | admin | Student management, documents, fee profile (`FEAT §6.3`) |
| SCR-31 | `/admin/documents` | admin | Verification queue: students, pending, board lookup (`FEAT §6.4`) |
| SCR-32 | `/admin/analytics` | admin | Admission funnel, department breakdown, CSV (`FEAT §6.6`) |
| SCR-33 | `/admin/knowledge` | admin | Knowledge-base CRUD + ingest defaults (`FEAT §6.5`) |
| SCR-34 | `/admin/tickets` | admin | All tickets, auto-allot, resolve/delete (`FEAT §6.8`) |
| SCR-35 | `/admin/mentors` | admin | Mentor cards + assign students (`FEAT §6.7`) |
| SCR-36 | `/system-admin` | sysadmin | System overview, infrastructure health (`FEAT §7.1`) |
| SCR-37 | `/system-admin/users` | sysadmin | User search/edit/role change/delete (`FEAT §7.2`) |
| SCR-38 | `/system-admin/roles` | sysadmin | Role cards + permission matrix (`FEAT §7.3`) |
| SCR-39 | `/system-admin/permissions` | sysadmin | Dedicated permissions page (exists; absent from `ROLE_ROUTES` — A-G1) |
| SCR-40 | `/system-admin/audit` | sysadmin | Audit log viewer (`FEAT §7.4`) |
| SCR-41 | `/system-admin/monitoring` | sysadmin | Service status + diagnostics (`FEAT §7.5`) |
| SCR-42 | `/system-admin/settings` | sysadmin | Read-only platform config/flags (`FEAT §7.6`) |

**A-F6 — The student journey is the product's spine.** Signup → `/dashboard` (Copilot fills the 17-field application) → `/admission` (upload Aadhaar + one leaving certificate + both marksheets, OCR, review, auto-fill) → `/documents` (deeper pipeline control, merge, generate profile) → `/tasks` (12 seeded onboarding tasks) → `/payment` (Razorpay) → `/tickets` + `/messages` for support (`FEAT §3`; `SEED:27-136`).

**A-F7 — Staff journeys are review queues around the same documents.** Mentor: assigned students → documents → Accept/Reject, with Accept only recording `verification_details.mentor_review` and leaving status untouched (`FEAT §4.3`; `AGENTS:Two-step verification`). Coordinator: department dashboard → pending applications → approve/reject → interviews → reports (`FEAT §5`). Admin: dashboard → applications → approve/reject/re-upload → verification queue → board lookup; only admin verify sets `VERIFIED` (`FEAT §6`; `AGENTS`). System admin: users, roles, audit, health, config (`FEAT §7`).

**A-F8 — Admin dashboard is the operational control room.** It aggregates student counts, document status, tickets, completion rate, pipeline stages, recent activity and AI-verification summary (`FEAT §6.1`). It is also the largest query-count offender: 16 SQL queries per load (`PERF §5`, P2.1).

**A-F9 — Frontend routes are guarded twice.** `AppShell` checks `isRouteAuthorized(user.role, pathname)` and redirects to the role dashboard (`CODE frontend/components/AppShell.js:27-43`); individual pages also use `withStudentRoute`/`withMentorRoute`/`withAdminRoute`/`withCoordinatorRoute`/`withSystemAdminRoute` (`CODE frontend/lib/protected-route.js`). The two guard layers disagree (A-F10).

**A-F10 — Route/page drift is real and user-visible.** `ROLE_ROUTES.mentor` omits `/mentor/schedule` and `ROLE_ROUTES.system_admin` omits `/system-admin/permissions`, while `NAV_CONFIG` links both. `AppShell` therefore redirects those sidebar clicks to the role dashboard. Separately, `withStudentRoute`/`withMentorRoute`/`withCoordinatorRoute` allow staff to preview those areas, but `AppShell` blocks the same routes because staff `ROLE_ROUTES` do not include them (`ROLEMAP:37-43`; `NAV:20-86`; `CODE frontend/lib/protected-route.js:64-170`). This is a functional bug, not a documentation issue.

**A-F11 — The API surface is large.** 131 paths / 150 operations (`ROUTES`), 17 routers plus a second payment router (`CODE backend/app/main.py:229-246`). The product is broad: auth, users, tasks, documents, tickets, chat, knowledge, admission, admin, roles, mentor, coordinator, sysadmin, messages, merge, notifications, payments, payment, health.

**A-F12 — The product is single-institution today.** Roles and data have no tenant/institution column. Multi-tenancy is a separate proposal (`MULTI`) and explicitly out of scope for this phase (`PERF §7`).

---

## 2. Findings summary

| # | Finding | Why it matters for the build |
|---|---|---|
| A-F1 | Product = admission + onboarding platform for engineering colleges | Scope boundary: no LMS, no academic records system |
| A-F2 | 5 roles, flat enum + RBAC links | Every new endpoint must declare a role/permission guard |
| A-F3 | Documented signup allowlist is **not enforced**; any role can self-register | Critical privilege escalation; fix in Phase 0 (B-F2) |
| A-F4 | Role landing/sidebar/routes duplicated in 3 files | A route change must update `ROLEMAP`, `NAV`, `protected-route` and this inventory |
| A-F5 | 42 screens with stable IDs | Screen IDs are the traceability keys for API/schema maps |
| A-F6 | Student journey is the core value path | E2E tests must cover it end to end |
| A-F7 | Staff flows are review queues around documents | Two-step verification is a hard rule; do not regress |
| A-F8 | Admin dashboard is query-heavy | Performance wave 2 target |
| A-F9/A-F10 | Two guard layers disagree; 2 sidebar links 404-redirect | Fix in Phase 0; otherwise users see "Forbidden" on valid menu items |
| A-F11 | 150 operations, 2 payment routers | API catalogue must be complete; duplicate payment surface needs a decision |
| A-F12 | Single institution | Multi-tenancy is out of scope; no tenant column assumptions |

---

## 3. Gaps — what the sources do NOT provide

- **A-G1 — Route/page synchronization gap.** `/mentor/schedule` and `/system-admin/permissions` have pages and sidebar links but no `ROLE_ROUTES` entry; staff preview wrappers allow routes that `AppShell` denies. No source defines which layer is authoritative.
- **A-G2 — No numbered product requirements or acceptance criteria.** `FEAT` describes screens and endpoints but has no `AC-*` IDs. The plan/backlog must derive done-when statements from screen behaviour.
- **A-G3 — No analytics/event specification.** Dashboard "recent activity", funnel percentages and "AI verification summary" are described but no event taxonomy or source query is documented.
- **A-G4 — No accessibility or responsive breakpoint spec.** The UI is Tailwind/shadcn; target viewports, keyboard rules and contrast targets are not written down.
- **A-G5 — No content/copy source of truth.** Copy is hard-coded in pages; the template's "text in content/config" rule is not met today.
- **A-G6 — No role-based navigation test.** Only one Playwright spec exists (`frontend/tests/onboarding.spec.js`); no test asserts each role's menu/routes.

## 4. Open questions

| ID | Question | Why it blocks |
|---|---|---|
| A-Q1 | Which file is authoritative for route access: `ROLEMAP`, `NAV`, or the per-page wrapper? | Determines the Phase 0 fix and the convention for new pages |
| A-Q2 | Are staff previews of student/mentor/coordinator areas intentional? | If yes, `AppShell` must allow them; if no, wrappers must stop allowing them |
| A-Q3 | Is `/system-admin/permissions` meant to be a separate page or a section of `/system-admin/roles`? | Determines whether to add the route or remove the menu item |
| A-Q4 | Is `/mentor/schedule` a real meetings feature or a placeholder? | The page exists but no `schedule` router/endpoint is in `ROUTES` |
| A-Q5 | Which single role owns "review" vs "approve/reject" for applications? | Coordinator and admin both have approve/reject paths; the intended split is not documented |

These are resolved as assumptions **A-14…A-18** in `PLAN.md` §3.
