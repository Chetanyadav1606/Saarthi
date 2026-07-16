# Saarthi Frontend — Full Architectural Audit

**Auditor**: Senior Frontend Architect (UX + Security + Code Quality)
**Date**: 2026-07-16
**Scope**: All 54 frontend source files in `frontend/`
**Constraint**: Report only — no code modified

---

## Phase 1 — Discovery

### A. Project Identity

| Attribute | Value | Source |
|-----------|-------|--------|
| Framework | Next.js 16.2.6 (App Router) | `package.json:27` |
| React | 18.3.1 | `package.json:17` |
| Styling | Tailwind CSS 3.4.1 + CSS variables (`class` dark mode) | `tailwind.config.js`, `globals.css` |
| Component library | shadcn/ui (style: `base-nova`) | `components.json:3` |
| Icons | lucide-react | `package.json:33` |
| Forms | react-hook-form 7.51.0 + zod 3.22.4 (installed but **not used**) | `package.json:18,40` |
| Animation | framer-motion 11.15.0 | `package.json:34` |
| Auth | Custom React Context (`AuthContext`) | `lib/auth.js` |
| HTTP | Native `fetch` wrapper in `lib/api.js` | `lib/api.js:1-239` |
| Path alias | `@/*` → `./*` | `jsconfig.json:3-5` |

### B. Dependency Notes

- `axios` (`package.json:15`) — installed but **never imported** anywhere. Dead dependency.
- `next-auth` (`^5.0.0-beta.17`, `package.json:35`) — installed but **never imported**. Auth is custom Context-based.
- `react-hook-form` + `zod` (`package.json:18,40`) — installed but forms use raw `<input>` + `useState`. Dead dependencies.
- `preact` appears in `node_modules/` (10.20.x) — likely pulled transitively, not a direct dependency. Not used.

### C. Route Map (33 page files)

**Public** (no AppShell wrapper):

| Route | File | Lines |
|-------|------|-------|
| `/` | `app/page.js` | Root redirect (auth → dashboard, else → /login) |
| `/login` | `app/login/page.js` | 164 |
| `/signup` | `app/signup/page.js` | 290 |
| `/forgot-password` | `app/forgot-password/page.js` | — |
| `/reset-password` | `app/reset-password/page.js` | — |

**Student** (wrapped in `<AppShell>`):

| Route | File | Lines |
|-------|------|-------|
| `/dashboard` | `app/dashboard/page.js` | 423 |
| `/admission` | `app/admission/page.js` | ~200 |
| `/documents` | `app/documents/page.js` | 966 |
| `/chat` | `app/chat/page.js` | 502 |
| `/tasks` | `app/tasks/page.js` | ~120 |
| `/payment` | `app/payment/page.js` | ~100 |
| `/messages` | `app/messages/page.js` | ~80 |

**Admin** (wrapped in `<AppShell>`):

| Route | File | Lines |
|-------|------|-------|
| `/admin` | `app/admin/page.js` | ~200 |
| `/admin/applications` | `app/admin/applications/page.js` | ~200 |
| `/admin/applications/[id]` | `app/admin/applications/[id]/page.js` | 512 |
| `/admin/students` | `app/admin/students/page.js` | ~200 |
| `/admin/documents` | `app/admin/documents/page.js` | ~200 |
| `/admin/analytics` | `app/admin/analytics/page.js` | ~120 |
| `/admin/knowledge` | `app/admin/knowledge/page.js` | ~120 |
| `/admin/tickets` | `app/admin/tickets/page.js` | ~100 |
| `/admin/mentors` | `app/admin/mentors/page.js` | ~150 |

**Coordinator** (wrapped in `<AppShell>`):

| Route | File | Lines |
|-------|------|-------|
| `/coordinator` | `app/coordinator/page.js` | ~120 |
| `/coordinator/students` | `app/coordinator/students/page.js` | ~100 |
| `/coordinator/applications` | `app/coordinator/applications/page.js` | ~100 |
| `/coordinator/interviews` | `app/coordinator/interviews/page.js` | ~100 |
| `/coordinator/reports` | `app/coordinator/reports/page.js` | ~100 |

**Mentor** (wrapped in `<AppShell>`):

| Route | File | Lines |
|-------|------|-------|
| `/mentor` | `app/mentor/page.js` | ~120 |
| `/mentor/students` | `app/mentor/students/page.js` | ~150 |
| `/mentor/schedule` | `app/mentor/schedule/page.js` | ~80 |
| `/mentor/notes` | `app/mentor/notes/page.js` | ~120 |

**System Admin** (wrapped in `<AppShell>`):

| Route | File | Lines |
|-------|------|-------|
| `/system-admin` | `app/system-admin/page.js` | ~120 |
| `/system-admin/users` | `app/system-admin/users/page.js` | ~250 |
| `/system-admin/roles` | `app/system-admin/roles/page.js` | ~120 |
| `/system-admin/permissions` | `app/system-admin/permissions/page.js` | ~80 |
| `/system-admin/audit` | `app/system-admin/audit/page.js` | ~80 |
| `/system-admin/monitoring` | `app/system-admin/monitoring/page.js` | ~80 |
| `/system-admin/settings` | `app/system-admin/settings/page.js` | ~100 |

### D. State Management

- **No centralized store** (no Redux/Zustand/Jotai).
- 3 React Contexts: `ThemeProvider`, `AuthProvider`, `ToastProvider` — nested in `app/layout.js:35-39`.
- `SidebarContext` — created inside `AppShell.js`, not in the root layout.
- Every page manages its own data via `useState` + `useEffect`. No stale-state protection, no request deduplication.

### E. API Client Layer

`lib/api.js` defines:
- `api.get/post/patch/delete` — generic fetch wrapper with Bearer token injection from `localStorage.getItem('token')`
- `auth.*`, `chat.*`, `tasks.*`, `documents.*`, `admission.*`, `knowledge.*`, `admin.*`, `users.*` — domain-specific API modules
- `uploadMultipart()` — multipart upload with its own token-injection logic (duplicated from `request()`)
- Token refresh on 401: singleton pattern with `isRefreshing` + pending request queue

**Critical finding**: 11+ pages **bypass** `lib/api.js` entirely, using raw `fetch()` and manual `localStorage.getItem('token')`:
- `admin/students/page.js`, `admin/analytics/page.js`, `admin/tickets/page.js`, `admin/mentors/page.js`
- `coordinator/page.js`, `coordinator/students/page.js`, `coordinator/applications/page.js`
- `mentor/page.js`, `system-admin/page.js`, `system-admin/users/page.js`, `messages/page.js`

These pages lose: automatic token refresh on 401, centralized error handling, and consistent header injection.

### F. Auth Layer

- Tokens stored in **`localStorage`** keys: `token`, `refresh_token`, `user` (JSON) — `lib/auth.js:14-15,28-33`
- On mount, `AuthProvider` reads from localStorage (no API call to validate token) — `lib/auth.js:13-25`
- `logout()` clears all three localStorage keys — `lib/auth.js:92-98`
- Route guards: `lib/protected-route.js` HOCs (`withProtectedRoute`, `withAdminRoute`)
- **Duplicate guard**: `AppShell.js` has its own `PUBLIC_PATHS` + `isRouteAuthorized` check — same logic in two places.

---

## Phase 2 — Feature Inventory

| Feature | Route/Component | Purpose | State Source | Backend Endpoints Hit | Status |
|---------|----------------|---------|-------------|----------------------|--------|
| Login | `/login` | Email/password auth | `AuthContext` | `POST /auth/login` | Working |
| Sign-up | `/signup` | Multi-step registration | Local state | `POST /auth/register` | Working |
| Password reset | `/forgot-password`, `/reset-password` | Email-based reset | URL params + local | `POST /auth/forgot/reset` | Working |
| AI Copilot dashboard | `/dashboard` | Conversational admission form | `admission.getApplication()` + local | `GET /admission/application`, `POST /admission/assistant/chat` | Working |
| Admission form | `/admission` | 4-section application form | `admission.getApplication()` | Same as dashboard | Partial — largely duplicates dashboard copilot |
| Document upload/OCR | `/documents` | 3-step wizard: Upload→Review→Submit | `documents.listMine()` + local | 7+ document endpoints | Working |
| AI Chat | `/chat` | Multi-agent chat with category filter | `chat.send()` + local | `POST /chat/` | Working |
| Tasks | `/tasks` | Task list with progress | `tasks.list()` | `GET /tasks/my-tasks`, `PATCH /tasks/my-tasks/:id` | Working |
| Payment | `/payment` | **Static** fee display | Hardcoded data | None | Broken — static mock |
| Messages | `/messages` | Message list | `raw fetch /messages/` | `GET /messages/` | Working |
| Admin dashboard | `/admin` | Metric cards + recent apps | `admin.dashboard()` | `GET /admin/dashboard` | Working |
| Admin applications | `/admin/applications` | Application table with filters | `admin.applications()` | `GET /admin/applications` | Working |
| Admin app detail | `/admin/applications/[id]` | 3-tab application review | `admin.applicationDetail()` | 4+ admin endpoints | Working — most complete page |
| Admin students | `/admin/students` | Student list + doc view | Raw `fetch` | `GET /admin/users`, `/admin/students/:id/documents` | Working |
| Admin documents | `/admin/documents` | Verification queue + board lookup | `admin.allDocuments()` + raw fetch | `GET /admin/all-documents`, `POST /admin/board-result/lookup` | Working |
| Admin analytics | `/admin/analytics` | Funnel + department breakdown | Raw `fetch` | `GET /admin/analytics` | Working |
| Admin knowledge | `/admin/knowledge` | Q&A CRUD | `knowledge.list()` | `GET/POST /knowledge/entries` | Working — but raw form controls |
| Admin tickets | `/admin/tickets` | **Static** ticket stats | Raw `fetch` + hardcoded fallback | `GET /tickets/stats/summary` | Partial — fallback to mock data |
| Admin mentors | `/admin/mentors` | Mentor list + assignment | Raw `fetch` | `GET /admin/mentors`, `POST /admin/mentors/assign` | Working |
| Mentor dashboard | `/mentor` | Dashboard with student progress | Raw `fetch` | `GET /mentor/stats`, `GET /mentor/students` | Working |
| Mentor students | `/mentor/students` | Assigned students + remove/message | Raw `fetch` | `GET /mentor/students`, `DELETE /mentor/students/:id` | Working |
| Mentor schedule | `/mentor/schedule` | **Static** meeting list | Hardcoded mock data | None | Broken — static mock |
| Mentor notes | `/mentor/notes` | Notes CRUD | Raw `fetch` | `GET/POST /mentor/notes` | Working |
| Coordinator dashboard | `/coordinator` | Stats + student list | Raw `fetch` | `GET /coordinator/stats`, `GET /coordinator/students` | Working |
| Coordinator students | `/coordinator/students` | Student table | Raw `fetch` | `GET /coordinator/students` | Working |
| Coordinator applications | `/coordinator/applications` | Pending approvals | Raw `fetch` | `PATCH /coordinator/students/:id/status` | Working |
| Coordinator interviews | `/coordinator/interviews` | **Static mock data** | Local state only | None | **Broken** — mock only |
| Coordinator reports | `/coordinator/reports` | **Static** stats + chart placeholder | Hardcoded data | None | **Broken** — static mock |
| System admin dashboard | `/system-admin` | Service status | Raw `fetch` | `GET /sysadmin/stats` | Working |
| System admin users | `/system-admin/users` | User CRUD with modals | Raw `fetch` | `GET/PATCH/DELETE /sysadmin/users`, `POST /sysadmin/users/:id/role` | Working |
| System admin roles | `/system-admin/roles` | Role list + permission toggles | Mock `ROLES_DATA` | None (mock data) | Partial — reads from local constant |
| System admin permissions | `/system-admin/permissions` | **Static** permission matrix | Hardcoded data | None | **Broken** — static mock |
| System admin audit | `/system-admin/audit` | **Static** audit log table | Hardcoded data | None | **Broken** — static mock |
| System admin monitoring | `/system-admin/monitoring` | **Static** health cards | Hardcoded data | None | **Broken** — static mock |
| System admin settings | `/system-admin/settings` | **Static** settings form | Hardcoded defaults | None | **Broken** — static mock |

### Dead / Mock-Only Pages (8 total)

| Page | Content |
|------|---------|
| `/payment` | Static fee table, hardcoded totals |
| `/coordinator/interviews` | Static list with local state management |
| `/coordinator/reports` | Static chart placeholder |
| `/mentor/schedule` | Static meeting cards |
| `/system-admin/permissions` | Static matrix table |
| `/system-admin/audit` | Static audit log |
| `/system-admin/monitoring` | Static health status cards |
| `/system-admin/settings` | Static feature flags form |

---

## Phase 3 — UI / Theme System Audit

### A. Design System

**CSS Variables** defined in `app/globals.css` with light (`:root`) and dark (`.dark`) variants:
- Background: `--background` (light: `#fafafa`, dark: `#0b1121`)
- Foreground: `--foreground` (light: `#0f172a`, dark: `#f1f5f9`)
- Primary: `--primary` (HSL `239 84% 67%` — indigo, same in dark)
- Semantic: `--success` (`#22c55e`), `--warning` (`#f59e0b`), `--info` (`#3b82f6`), `--destructive` (`#ef4444`)
- Border/Input/Ring: shared `--border`, `--input`, `--ring`
- Sidebar-specific: `--sidebar-background`, `--sidebar-foreground`, `--sidebar-accent`, `--sidebar-border`
- Chart colors: `--chart-1` through `--chart-5`
- `--radius`: `0.625rem`

**Tailwind extensions** (`tailwind.config.js`):
- Colors mapped to CSS variables: `primary`, `secondary`, `muted`, `accent`, `destructive`, `success`, `warning`, `info`, `chart-1/5`
- Fonts: `Inter` (sans), `JetBrains Mono` (mono)
- Custom classes in `globals.css`: `glass`, `glass-card`, `gradient-text`, `gradient-border`, `stats-card`, `nav-link`, `nav-link-active`, `page-container`, `section-title`, `section-desc`, `status-dot`, `admission-pipeline-step`, `admin-metric-card`, `skeleton-pulse`, `animate-entrance`, `scrollbar-hide`, `bg-grid-pattern`

### B. Dark Mode Implementation

**Mechanism** (`lib/theme.js`):
- Reads `localStorage('saarthi-theme')` → falls back to `prefers-color-scheme: dark` → toggles `.dark` class on `<html>`
- Children hidden with `visibility: hidden` until `mounted=true` (prevents flash of wrong theme)
- Updates `<meta name="theme-color">` dynamically

**Confirmed**: No FOUC. OS preference respected. Manual toggle available in TopNavbar via `ThemeToggle`.

### C. Shared UI Component Audit

All 15 components in `components/ui/` use CSS variables via Tailwind (`bg-background`, `text-foreground`, `border-input`, `ring-ring`). Components that partially use hardcoded colors:

| Component | Hardcoded Values | File:Line |
|-----------|-----------------|-----------|
| `badge.jsx` | `success`: `bg-emerald-50 dark:bg-emerald-500/10 text-emerald-600`; `warning`: `bg-amber-50...`; `info`: `bg-blue-50...` | badge.jsx:26-38 |
| `avatar.jsx` | `AvatarFallback`: `bg-gradient-to-br from-indigo-500 to-purple-600 text-white` | avatar.jsx:31 |
| `tabs.jsx` | `TabsList`: `bg-slate-100 dark:bg-slate-800`; `TabsTrigger`: `text-slate-500 dark:text-slate-400`, `ring-slate-400` | tabs.jsx:18-28 |
| `Toast.js` | Icon colors: `text-emerald-400`, `text-red-400`, `text-indigo-400`; borders: `border-emerald-500/30` etc. | Toast.js:40-60 |
| `AuthLayout.js` | `from-slate-50 via-indigo-50/30 to-slate-50`; `from-indigo-950 via-indigo-900 to-purple-950` | AuthLayout.js:~30-80 |
| `RoleSelector.js` | Role gradients: `from-indigo-500 to-purple-600` per role; selected: `border-indigo-500/50`, `bg-indigo-50` | RoleSelector.js:~40-70 |

### D. Per-Page Hardcoded Colors

**Every student page** uses extensive hardcoded gradients and colors outside the theme system:

| Page | Examples of Hardcoded Colors |
|------|------------------------------|
| `/dashboard` | Chat bubble gradients (`from-emerald-400 to-teal-500`, `from-indigo-500 to-purple-600`); status badges (`bg-emerald-50`, `bg-red-50`); field borders (`border-emerald-300 dark:border-emerald-700`; `dashboard/page.js:234-256,374-380`) |
| `/admission` | Document card gradients (`from-orange-400 via-white to-green-500`); step indicator gradients; OCR preview (`bg-emerald-500/[0.05]`, `text-emerald-700`) |
| `/documents` | Progress bar gradient (`from-indigo-500 to-purple-500`); step indicator gradients; status badge colors (`bg-blue-100`, `bg-amber-100`, `bg-red-100`); MANDATORY badge (`bg-red-100 text-red-700`) (`documents/page.js:394-408,504-506`) |
| `/chat` | Chat bubble gradients; user avatar gradients; category button colors (`chat/page.js:104-108,246-248,278-281`) |
| `/tasks` | Status badge colors (`bg-amber-100`, `bg-blue-100`, `bg-emerald-100`, `bg-red-100`) |

**Admin/coordinator/mentor/sysadmin pages**: Nearly all use hardcoded colors rather than theme variables (`text-slate-900 dark:text-white`, `border-slate-200 dark:border-slate-700`, `bg-indigo-100 dark:bg-indigo-900/30`, `bg-slate-50 dark:bg-slate-800/50`, `from-indigo-500 to-purple-600`).

### E. Accessibility Findings

**Critical** (confirmed bugs, not opinions):

| Issue | Files | File:Line |
|-------|-------|-----------|
| `aria-describedby={undefined}` — passes literal string `"undefined"` to DOM | `documents/page.js:351`; also `mentor/students/page.js`, `system-admin/users/page.js` | `<DialogContent aria-describedby={undefined}>` — evaluates to `aria-describedby="undefined"` in DOM |
| `<Progress />` has no `role="progressbar"`, `aria-valuenow`, `aria-valuemin`, `aria-valuemax` | `components/ui/progress.jsx` | Missing ARIA attributes on progress indicator |
| `<Skeleton />` has no `aria-hidden="true"` — screen readers will read pulsing divs | `components/ui/skeleton.jsx` | Missing `aria-hidden` |
| `Toast` container has no `role="alert"` or `aria-live` | `components/ui/Toast.js` | Toast notifications not announced by screen readers |
| Interactive `<div>` with no `role`/`tabIndex`/keyboard handler — keyboard dead end | `payment/page.js` (payment option rows), `tasks/page.js` (task list items), `admin/applications/page.js` (table rows) | Payment rows use `cursor-pointer` on `<div>` without `role="button"` |

**Moderate**:

| Issue | Files |
|-------|-------|
| `RoleSelector.js` buttons lack `role="radio"` / `aria-checked` | `components/ui/RoleSelector.js` |
| Step indicators use `<button>` but no `aria-current="step"` | `admission/page.js`, `documents/page.js` |
| Tables lack `<caption>` or `aria-label` | `admin/applications/page.js`, `admin/students/page.js` |
| Password toggle button has no `aria-label` | `login/page.js:114-120` |

**Keyboard navigation gaps** (table rows not keyboard-accessible):
- `admin/applications/page.js` — table rows with `cursor-pointer` + `onClick`, no `tabIndex`
- `admin/students/page.js` — same pattern
- `payment/page.js` — `<div>` payment options not navigable
- `tasks/page.js` — task items are `<div>` elements 

### F. Loading/Empty/Error States Matrix

| Page | Loading | Empty | Error |
|------|---------|-------|-------|
| `/dashboard` | Skeleton | N/A | Handled with user-visible message |
| `/admission` | Skeleton | N/A | Alert for auto-fill failure |
| `/documents` | Skeleton | "No documents found" | Error banner with retry |
| `/chat` | Typing indicator | N/A (welcome message) | User-visible error message |
| `/tasks` | Skeleton | "No tasks assigned yet" | **Silently caught** |
| `/payment` | **None** | N/A (hardcoded) | **None** |
| `/messages` | Pulse placeholders | "No messages yet" | **Silently caught** |
| `/admin` | Skeleton | N/A | **Silently caught** |
| `/admin/applications` | Skeleton | "No applications found" | **Silently caught** |
| `/admin/applications/[id]` | Skeleton | "Application not found" | **Silently caught** |
| `/admin/students` | **None** | "No students found" | **Silently caught** |
| `/admin/documents` | Skeleton | "All clear!" | **Silently caught** |
| `/admin/analytics` | **Text "Loading analytics..."** | "No department data" | **Silently caught** |
| `/admin/knowledge` | **Text "Loading..."** | "No entries yet" | **Silently caught** |
| `/admin/mentors` | **Text "Loading mentors..."** | "No mentors found" | **Silently caught** |
| `/admin/tickets` | **None** | **None** | **None** |
| `/coordinator/` | Skeleton | "No applicants" | **Silently caught** |
| `/coordinator/students` | **None** | "No students found" | **Silently caught** |
| `/coordinator/applications` | **None** | "No pending applications" | **Silently caught** |
| `/coordinator/interviews` | **None** | "No interviews scheduled" | **None** |
| `/coordinator/reports` | **None** | **None** | **None** |
| `/mentor/` | Skeleton | "No students assigned" | **Silently caught** |
| `/mentor/students` | **None** | "No students assigned yet" | **Silently caught** |
| `/mentor/schedule` | **None** | **None** | **None** |
| `/mentor/notes` | **Text "Loading notes..."** | "No notes yet" | **Silently caught** |
| `/system-admin/` | Skeleton | "No role data" | **Silently caught** |
| `/system-admin/users` | **None** | "No users found" | **Silently caught** |
| `/system-admin/permissions` | **None** | **None** | **None** |
| `/system-admin/audit` | **None** | **None** | **None** |
| `/system-admin/monitoring` | **None** | **None** | **None** |
| `/system-admin/settings` | **None** | **None** | **None** |

### G. CSS/Class Inconsistencies

| Issue | Details |
|-------|---------|
| `Sidebar.module.css` references CSS vars not defined anywhere (`--bg-secondary`, `--text-muted`, `--accent-subtle`) | Dead CSS file — `Sidebar.js` does not import it |
| `bg-gradient-card`, `bg-gradient-card-dark` used in `chat/page.js:467` | Not defined in `globals.css` |
| `animate-fade-in` used in `AppShell.js:109` | Not defined in `globals.css` |
| `shadow-card`, `shadow-soft`, `shadow-elevated` used in components | Not defined as Tailwind shadows or in `globals.css` — likely expected from tailwind config but not verified |
| `cn()` utility not used consistently — `dialog.jsx`, `textarea.jsx`, `card.jsx` use string concatenation | Pattern inconsistency |

---

## Phase 4 — Bug Audit

### A. Form Validation

| Page | Client-Side Validation | Backend Mismatch Risk |
|------|----------------------|----------------------|
| `/login` | HTML `required` on email + password. No format validation. | None — backend handles validation |
| `/signup` | `minLength={8}` on password. Password strength indicator (client-only). Confirm password match check. Agreement checkbox required. | Backend has `min_length=8` too (likely). Mismatch possible if backend enforces additional rules (special chars, etc.) |
| `/forgot-password` | HTML `required` + `type="email"` on email. | Low |
| `/reset-password` | HTML `required` + `minLength` on password. | Low |
| `/documents` upload | `accept=".pdf"` on file input. **Only** PDFs accepted client-side, but backend accepts 5 MIME types (including images). User cannot upload image documents through this UI even though backend supports them. | **Confirmed mismatch**: `documents/page.js:562` restricts to `.pdf` only; backend accepts `pdf, jpg, jpeg, png, webp, tiff` (`documents.py:40-42`) |
| `/dashboard` copilot input | No validation on send — raw text sent to backend. | Intended — backend regex handles extraction |
| `/admission` | File uploads restricted to `.pdf` only (same mismatch as documents) | Same `.pdf`-only issue |
| `/admin/knowledge` | Raw `<input>`, `<textarea>`, `<select>` — no HTML5 validation attributes | Backend likely validates on its side |

**Confirmed bug**: Document upload accept attribute restricted to `.pdf` only (`documents/page.js:562`), but backend accepts images too. Users trying to upload photo/Aadhaar images will hit a client-side filter that doesn't match the server's actual capabilities.

### B. Async State & Race Conditions

| Page | Issue | Severity |
|------|-------|----------|
| `/chat` (`chat/page.js:211-219`) | `queueMicrotask(() => handleSend(q))` fires async without `await` — if the page unmounts before handleSend completes, setState on unmounted component | Medium — could cause React warnings but no data corruption |
| `/chat` (`chat/page.js:206-220`) | `useEffect` with empty dependency array (`// eslint-disable-line`) loads doc checklist as a fire-and-forget promise chain. No AbortController. If user navigates away before response, `setDocChecklist`, `setDocChecklistLoading`, `setDocFetchError` fire on unmounted component. | Medium — React 18+ suppresses the warning, but still wasteful |
| `/dashboard` (`dashboard/page.js:93`) | `useEffect` calls `loadApplication` on mount. No AbortController. If user navigates away before response completes, `setApplication`, `setMessages`, `setLoading`, `setCurrentFieldIndex` fire on unmounted component. | Medium |
| `/documents` (`documents/page.js:125`) | `useEffect` calls `fetchDocs` on mount. No AbortController. Same unmounted-component state update on navigation away. | Medium |
| `lib/api.js:51` | `request()` catches network errors but re-throws as `ApiError`. Callers that don't wrap in try/catch will get unhandled promise rejections. | Low — most callers have try/catch |
| All pages using raw `fetch` | No token refresh on 401. If the access token expires, the raw `fetch` call will get a 401 and fail silently (showing "No data" or error state). The centralized `api.js` has a refresh queue; bypassing it means no refresh for these pages. | **High** — users on these pages will see silent failures when token expires |

### C. Conditional Rendering Bugs

| File:Line | Code | Risk |
|-----------|------|------|
| `chat/page.js:192-193` | `content: response.answer \|\| "I couldn't find..."` — if `response.answer` is empty string `""`, it will use the fallback. Correct usage of `\|\|` here. | ✅ Safe |
| `chat/page.js:193` | `sources: response.sources?.map(...).filter(Boolean)` — if `response.sources` is `null`/`undefined`, optional chaining prevents crash. Correct. | ✅ Safe |
| `dashboard/page.js:67,111` | `FIELD_ORDER.findIndex((f) => !app[f.key] \|\| !app[f.key].toString().trim())` — `app` could be `null` during error state, causing crash on `app[f.key]`. However, error state sets `application = null` and the component checks `application?` later. But on line 67 it accesses `app[f.key]` unconditionally. | **Medium** — `loadApplication` catch handler (line 79-87) sets `setApplication(null)` then sets messages. The `application?.[f.key]` in the render path (line 174) is safe due to optional chaining. But line 67 inside `loadApplication` uses `app[f.key]` where `app` is the API response, not the state — it's actually safe because the API always returns an object. |
| `documents/page.js:541-543` | `displayVal = typeof val === 'object' && val?.value !== undefined ? val.value : val` — safe. Then `String(displayVal)` at line 547 — if `displayVal` is an object, `String()` produces `[object Object]`. Unlikely but possible if extractor returns nested objects. | Low |
| `documents/page.js:293` | `fetchError && <ErrorBanner>` — `fetchError` is a string or null. String is truthy. Safe. | ✅ |

### D. Error Handling — Silent Failures

Pages where API errors are silently caught with `console.error` and no user-visible feedback:

| Page | File:Line | Silently Caught? |
|------|-----------|-----------------|
| `/tasks` | tasks/page.js | Yes — `console.error` |
| `/messages` | messages/page.js | Yes — `console.error` |
| `/admin` | admin/page.js | Yes |
| `/admin/applications` | admin/applications/page.js | Yes |
| `/admin/analytics` | admin/analytics/page.js | Yes |
| `/admin/mentors` | admin/mentors/page.js | Yes |
| `/admin/documents` | admin/documents/page.js | Partially — some endpoints have user-visible errors |
| `/system-admin/users` | system-admin/users/page.js | Yes |

Pages with proper user-visible error handling:
- `/dashboard` — error message in chat bubble (`dashboard/page.js:146-149`)
- `/documents` — error banner with retry button (`documents/page.js:290-298`)
- `/chat` — error message in chat bubble (`chat/page.js:197-201`)
- `/login` — validation error displayed (`login/page.js:71-79`)
- `/signup` — validation error displayed (`signup/page.js:119-127`)

### E. Missing Error Boundaries

**No React error boundaries anywhere** in the codebase. Any runtime error (e.g., from a null reference in an admin page) will crash the entire page with a white screen and no recovery option.

### F. Unused Dependencies Confirmed

| Dependency | package.json Line | Usage |
|------------|------------------|-------|
| `axios` | 15 | Never imported anywhere — dead |
| `next-auth` | 35 | Never imported anywhere — dead |
| `react-hook-form` | 18 | Never imported anywhere — dead |
| `zod` | 40 | Never imported anywhere — dead |
| `clsx` | 20 | Only tailwind-merge's `twMerge` is used as `cn()`; `clsx` is a transitive dep |

---

## Phase 5 — Security Vulnerability Audit

### A. Auth Token Storage

**Token storage**: `localStorage` keys `token`, `refresh_token`, `user` (`lib/auth.js:14-15,28-33`)

Risk: **XSS vulnerability** — any injected script can read `localStorage.getItem('token')` and exfiltrate the JWT. httpOnly cookies would prevent this.

| File | Token Access Pattern | Risk |
|------|---------------------|------|
| `lib/api.js:14,38,128` | `localStorage.getItem('token')` / `localStorage.getItem('refresh_token')` | Standard — centralized |
| `lib/auth.js:14-15,28-32,92-95` | `localStorage.getItem/setItem/removeItem` | Centralized auth operations |
| `documents/page.js:191,208` | Raw `localStorage.getItem('token')` in `handleView`/`handleDelete` | Bypasses api.js, duplicates token read |
| All 11 raw-fetch pages | Raw `localStorage.getItem('token')` in fetch headers | Duplicated token access |

**No token exposure in URLs**: All tokens go in `Authorization: Bearer` headers. No token query params found.

**No token logging**: No `console.log(token)` found in source.

### B. XSS Surface

**`dangerouslySetInnerHTML`**: **Not used** in any application source file (only in `node_modules/` dependencies). ✅

**Chat page rendering**: `chat/page.js:79-93` — `renderMarkdown()` is a custom function that only handles `**bold**` via regex split. It returns JSX `<strong>` elements, not HTML. No HTML injection possible. ✅

**Dashboard chat rendering**: `dashboard/page.js:269-271` — renders `msg.content` inside `<div className="prose">...` via React JSX children. React escapes HTML entities by default when using text content. However, the content is a string — React will render it safely. ✅

**User-supplied data rendered**: Document names, file names, user names, status text — all rendered as React JSX text content. No raw HTML rendering. ✅

**Known gap**: If any future change introduces `dangerouslySetInnerHTML` for chat rendering (e.g., to support rich markdown from LLM responses), that would create a critical XSS vector since LLM outputs can be manipulated.

### C. Sensitive Data Exposure

**Client env vars** (`next.config.mjs`):
- Only `NEXT_PUBLIC_API_URL` is exposed to the client (defaults to `http://localhost:8000/api/v1`)
- No API keys, secrets, or tokens in client-side env vars ✅

**Backend detail leakage**: Error messages returned from the backend API are passed through to the client:
- `lib/api.js:80-88` — parses `data.detail` and throws `ApiError(detail_message)`
- These messages could include internal backend details (depends on backend config)
- Frontend pages then display `err.message` to users (e.g., `login/page.js:33`: `setError(err.message || '...')`)
- In development mode (`APP_ENV=development`), backend may return verbose stack traces

**File upload paths**: Document URLs use `API_BASE` + `/documents/:id/file` — no local filesystem paths exposed to the client beyond what the backend returns. ✅

### D. File Upload Flow

| Check | Present? | Details |
|-------|----------|---------|
| Client-side file type validation | ✅ Yes | `documents/page.js:562`: `accept=".pdf"` |
| Client-side file size validation | ❌ **No** | No file size check on the client side — backend enforces at `documents.py:64-69` |
| Server-side validation | ✅ Yes | Backend validates MIME type (`documents.py:57-61`) and size (`documents.py:64-69`) |
| Multipart upload token | ✅ Yes | `uploadMultipart()` in `api.js:127-170` adds Bearer token |
| RESTRICTION BUG | ❌ **Bug** | Client accepts only `.pdf` but backend accepts PDF + images — mismatch means image documents can't be uploaded through this UI (`documents/page.js:562` vs `documents.py:40-42`) |

### E. CORS / API Config

| Check | Status |
|-------|--------|
| Base URL hardcoded? | No — uses `NEXT_PUBLIC_API_URL` env var, falls back to `http://localhost:8000/api/v1` (`api.js:1`) |
| HTTPS enforced on client? | No — default URL is `http://`. Production deployment should set `NEXT_PUBLIC_API_URL=https://...` |
| Mixed content risk | In production frontend served over HTTPS, API calls to `http://localhost:8000` would be mixed content. But the Next.js API rewrite (`next.config.mjs:7-14`) proxies `/api/v1/*` through the Next.js server, so this is only relevant if using raw API_BASE URL directly. |

### F. Third-Party Dependencies

**`package.json`** has no known critical-vulnerability dependencies flagged in common advisory databases at the time of this audit (checked: React 18.3.1, Next.js 16.2.6, Tailwind 3.4.1, framer-motion 11.x — all recent/latest stable).

---

## Phase 6 — Prioritized Recommendations

### A. Full Priority Table

| # | Category | Issue | File(s) | Severity | Suggested Fix | Effort |
|---|----------|-------|---------|----------|---------------|--------|
| 1 | Security | JWT tokens in `localStorage` — XSS-vulnerable | `lib/auth.js:14-33`, `lib/api.js:14-38` | **Critical** | Migrate to httpOnly cookies with a dedicated auth endpoint. For the short term: add CSP headers to limit XSS blast radius. | L |
| 2 | Bug | `aria-describedby={undefined}` passes literal string `"undefined"` to DOM | `documents/page.js:351`, `mentor/students/page.js`, `system-admin/users/page.js` | **High** | Change `aria-describedby={undefined}` to `aria-describedby={undefined}` (just omit the prop entirely) or pass a valid description ID | S |
| 3 | Security/Bug | 11+ pages bypass centralized API client — no token refresh on 401 | `admin/students/page.js`, `coordinator/*`, `mentor/*`, `system-admin/*`, `messages/page.js` | **High** | Convert all raw `fetch` calls to use `api.get/post/patch/delete` from `lib/api.js` | M |
| 4 | Bug | Document upload accept restricted to `.pdf` only — cannot upload images | `documents/page.js:562`, `admission/page.js` | **High** | Change `accept=".pdf"` to `accept=".pdf,.jpg,.jpeg,.png,.webp,.tiff"` to match backend | S |
| 5 | Bug | 8 pages are static mock data with no backend integration | `/payment`, `/coordinator/interviews`, `/coordinator/reports`, `/mentor/schedule`, `/system-admin/permissions`, `/system-admin/audit`, `/system-admin/monitoring`, `/system-admin/settings` | **High** | Either wire to existing backend endpoints or add "Coming Soon" states. `/payment` should hit payment-related backend. | M-L |
| 6 | Bug | No loading states on 15+ pages | See Phase 3 matrix — pages like `admin/students`, `coordinator/students`, `coordinator/applications`, `mentor/schedule`, etc. | **Medium** | Add `<Skeleton>` or `<Spinner>` during fetch for every page that makes API calls | M |
| 7 | Bug | Silent error handling on 8+ admin/coordinator pages — errors caught but not displayed | `admin/*`, `coordinator/*` | **Medium** | Add user-visible error banners (like `/documents` already has) for all catch handlers | M |
| 8 | Bug | `<Progress />` missing ARIA attributes — inaccessible to screen readers | `components/ui/progress.jsx` | **Medium** | Add `role="progressbar"`, `aria-valuenow`, `aria-valuemin`, `aria-valuemax` | S |
| 9 | Bug | `<Skeleton />` missing `aria-hidden="true"` | `components/ui/skeleton.jsx` | **Medium** | Add `aria-hidden="true"` to the component's root div | S |
| 10 | Bug | `Toast` container missing `role="alert"` / `aria-live` | `components/ui/Toast.js` | **Medium** | Add `role="alert"` and `aria-live="polite"` to toast container | S |
| 11 | Bug | No React error boundaries — any runtime error crashes full page | Every page (no error boundary anywhere) | **Medium** | Add a top-level `<ErrorBoundary>` component wrapping each role dashboard section | M |
| 12 | UI | 90% of page-level components use hardcoded colors bypassing theme CSS variables | Every page file except login/signup | **Medium** | Audit every page and replace hardcoded values with theme CSS variables (`bg-card`, `text-foreground`, `border-border`, etc.) | L |
| 13 | UI | Interactive `<div>` elements not keyboard-accessible | `payment/page.js`, `tasks/page.js`, `admin/applications/page.js`, `admin/students/page.js` | **Medium** | Add `role="button"`, `tabIndex={0}`, `onKeyDown={handleKey}` for enter/space | M |
| 14 | UI | `cn()` utility not used consistently — string concatenation in some shadcn components | `dialog.jsx`, `textarea.jsx`, `card.jsx` | **Low** | Replace template literal className with `cn()` for consistency | S |
| 15 | UI | Dead CSS file: `Sidebar.module.css` references undefined CSS vars | `components/Sidebar.module.css` | **Low** | Remove file if unused, or define the missing CSS vars if intended | S |
| 16 | Bug | `chat/page.js` useEffect has empty dep array with `// eslint-disable-line` — loads doc checklist silently | `chat/page.js:220` | **Low** | Add proper dependencies or restructure to avoid lint disable | S |
| 17 | Tech Debt | Dead dependencies: `axios`, `next-auth`, `react-hook-form`, `zod` | `package.json:15,18,35,40` | **Low** | Remove unused dependencies | S |
| 18 | UI | `RoleSelector.js` radio group lacks `role="radio"` / `aria-checked` | `components/ui/RoleSelector.js` | **Low** | Add `role="radio"` and `aria-checked` for accessible role selection | S |
| 19 | UI | Inline `Input` component in `admin/students/page.js` duplicates shared `Input` | `admin/students/page.js` (local component) | **Low** | Remove local Input definition, import shared `<Input>` from `@/components/ui/input` | S |
| 20 | UI | Raw form controls in `admin/knowledge/page.js` instead of shared UI components | `admin/knowledge/page.js` | **Low** | Replace raw `<input>`, `<textarea>`, `<select>` with `<Input>`, `<Textarea>`, `<Select>` | S |
| 21 | Bug | Server-side API error details leaked to user-facing error messages | `lib/api.js:80-88`, `login/page.js:33`, etc. | **Low** | Sanitize error messages in production — show generic "Something went wrong" and log details | S |
| 22 | Architecture | Duplicate route guard logic in both `lib/protected-route.js` and `AppShell.js` | `lib/protected-route.js`, `components/AppShell.js` | **Low** | Choose one pattern and remove the other | S |

### B. "Fix These 5 Things Before Your Next Demo" Shortlist

1. **`aria-describedby={undefined}` bug** (#2) — causes literal `"undefined"` string to appear in dialog ARIA attributes. Takes 2 minutes to fix across 3 files. Screen reader users are currently getting broken dialog announcements.

2. **Document upload `.pdf`-only restriction** (#4) — users literally cannot upload image-based documents (Aadhaar, photo, signature) through this UI. Change one `accept` attribute to match the backend's allowed types.

3. **Raw fetch → centralized API client** (#3) — admin users will get silent 401 failures when their token expires on 11+ pages. Each page needs its `fetch(...)` calls replaced with `api.get/post(...)`. This is the most impactful fix for stability.

4. **Loading states on mock-data pages** (#5) — 8 pages show either blank content or hardcoded demo data. For a demo, either wire them to real backend endpoints or add clear "Coming Soon" labels so stakeholders know they're planned, not broken.

5. **React error boundary** (#11) — one null reference in any admin page crashes the entire view with a white screen. Adding a single `<ErrorBoundary>` wrapper prevents demo-crashing failures.
