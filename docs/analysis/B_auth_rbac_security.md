# B — Analysis: authentication, RBAC and security

**Project:** Saarthi — AI-assisted engineering-college admission & onboarding platform
**Phase:** UNDERSTAND. This file feeds the development plan, so downstream agents can rely on it without re-reading the sources.
**Scope of this file:** registration/login/refresh/reset/OAuth, JWT handling, role and permission guards, CSRF/rate limiting, audit logging, file authorization, security-relevant configuration.
**Date of analysis:** 2026-10-22

---

## 0. Conventions, sources and coverage

### 0.1 Citation keys

| Key | Source |
|---|---|
| `CODE path:line` | implementation truth |
| `AGENTS` | root `AGENTS.md` — current rules |
| `FEAT §1`, `FEAT §8` | role and cross-cutting sections |
| `BRAIN §7` | auth/security snapshot (partly stale) |
| `ROUTES` | OpenAPI, 2026-10-22 |
| `AUDIT §5` | `docs/ARCHITECTURE_REVIEW.md` API/security review |

**derived** marks an inference, not a source fact.

### 0.2 Source coverage

| Source | Coverage |
|---|---|
| `backend/app/routers/auth.py` | Read in full (283 lines) |
| `backend/app/services/auth/auth_service.py` | Read in full |
| `backend/app/services/auth/rbac_service.py` | Read in full |
| `backend/app/services/auth/password_reset_service.py` | Read in full |
| `backend/app/middleware/auth.py` | Read in full |
| `backend/app/middleware/csrf.py` | Read in full |
| `backend/app/middleware/ratelimit.py` | Read in full |
| `backend/app/middleware/audit.py` | Read in full |
| `backend/app/services/core/email_service.py` | Read in full |
| `backend/app/schemas/user.py` | Password policy + register/login schemas read |
| What does NOT exist | No MFA, no session/device list, no token revocation list, no account-lockout policy, no secret-rotation runbook, no penetration-test report |

---

## 1. Registration and login

**B-F1 — Password policy is enforced at the schema layer.** 8–16 characters, at least one uppercase letter, one digit and one special character (`CODE backend/app/schemas/user.py:13-23`). The same validator is attached to register, login and reset, so a legacy password that violates the policy cannot log in (`CODE backend/app/schemas/user.py:34-71`). This is a deliberate tightening but has a migration edge case for old accounts.

**B-F2 — CRITICAL: public registration does not enforce the documented role allowlist.** `EmailRegisterRequest.role` accepts any `UserRole` (`CODE backend/app/schemas/user.py:50`), and `email_register` assigns it directly, including `is_system_admin=(role == UserRole.SYSTEM_ADMIN)` (`CODE backend/app/routers/auth.py:82-90`). `AGENTS:Auth rules` and `FEAT §1` both claim `{student, mentor, department_coordinator}` only and a 403 otherwise. **No such check exists.** An unauthenticated caller can register as `admin` or `system_admin`. This is the highest-severity finding in the codebase (`derived`: exploitable privilege escalation; confirm with a test before fixing).

**B-F3 — Login is email + password, bcrypt-hashed.** `hash_password`/`verify_password` use bcrypt (`CODE backend/app/services/auth/auth_service.py:54-61`). Unknown email and bad password return the same 401 `"Invalid email or password"` (`CODE backend/app/routers/auth.py:129-150`), and both failures are audited.

**B-F4 — Google OAuth exists, with a development backdoor.** `POST /auth/google` verifies a Google ID token and creates/loads a user (`CODE backend/app/routers/auth.py:46-66`). In `APP_ENV=development`, the literal token `"dev-token"` is accepted and maps to `student@example.com` (`CODE backend/app/services/auth/auth_service.py:80-90`). The frontend Google/Apple buttons are disabled (`FEAT §2`), so this path is currently API-only.

**B-F5 — Registration seeds RBAC and assigns onboarding tasks for students.** On register: `seed_default_roles`, `seed_permissions`, `seed_role_permissions`, `assign_role_to_user`, and `assign_all_tasks_to_user` for students (`CODE backend/app/routers/auth.py:94-102`). `assign_role_to_user` only updates the flat `user.role` for `student`/`admin`/`mentor` (`CODE backend/app/services/auth/rbac_service.py:157-170`), so `department_coordinator` and `system_admin` links can exist without the flat column changing — a dual-source-of-truth risk (B-G1).

**B-F6 — Password reset tokens are single-use, hashed and expiring.** Raw token is `secrets.token_urlsafe(32)`, stored as `sha256(JWT_SECRET:raw)`, prior open tokens invalidated, expiry `PASSWORD_RESET_TOKEN_HOURS` (default 24) (`CODE backend/app/services/auth/password_reset_service.py:17-78`). Reset consumes the token and re-hashes the password (`CODE backend/app/routers/auth.py:194-210`). `forgot-password` always returns a generic message whether the email exists or not (`CODE backend/app/routers/auth.py:170-191`).

**B-F7 — Email is optional in development.** With `SMTP_HOST` empty, `send_email` logs the message and returns `True` (`CODE backend/app/services/core/email_service.py:43-60`). Password reset therefore "works" in dev only if the operator reads the log; there is no UI fallback.

---

## 2. Tokens and sessions

**B-F8 — JWT is HS256 with a very long default access expiry.** `JWT_ACCESS_TOKEN_EXPIRE_MINUTES = 60000` (~41.7 days) in `CODE backend/app/config.py:40`; refresh is 7 days (`JWT_REFRESH_TOKEN_EXPIRE_DAYS`). `AGENTS` and `QUICKSTART` both flag this as a production problem. The `.env.example` value is 60, but code defaults win when the env var is absent (`BRAIN §12.1`).

**B-F9 — Token-type confusion: a refresh token is accepted as an access token.** `decode_access_token` verifies signature and expiry only (`CODE backend/app/services/auth/auth_service.py:64-75`). It does not require `type == "access"`. `get_current_user` trusts `sub` (`CODE backend/app/middleware/auth.py:16-45`), so a stolen refresh token can call any authenticated endpoint for 7 days, not just `/auth/refresh`. `/auth/refresh` does correctly require `type == "refresh"` (`CODE backend/app/routers/auth.py:228-232`). Fix: reject `type != "access"` in `get_current_user`.

**B-F10 — Tokens live in `localStorage`.** `frontend/lib/api.js` reads `localStorage.getItem('token')` and sends `Authorization: Bearer` (`CODE frontend/lib/api.js:14-50`). An XSS can exfiltrate both tokens. `BRAIN §12.17` records this; `PERF §7` explicitly defers an httpOnly-cookie migration. It is a known, accepted risk for this phase.

**B-F11 — Refresh is single-flight on the client.** Concurrent 401s share one `refreshPromise`; a failed refresh clears storage and redirects to `/login` (`CODE frontend/lib/api.js:11-82`). This is correct and should be preserved when the data layer changes (Wave 4).

---

## 3. Authorization

**B-F12 — Guards are role-based first, permission-based second.** `require_admin` allows `admin` + `system_admin`; `require_mentor` allows only `mentor`; `require_coordinator` allows only `department_coordinator`; `require_system_admin` allows the flag or the role (`CODE backend/app/middleware/auth.py:50-114`). `require_permission` bypasses all checks for system admins, all checks for admins, and all `admission*` checks for coordinators (`CODE backend/app/middleware/auth.py:132-156`). **The admin bypass makes per-role permission rows advisory for admins**; the enum guard is the real gate.

**B-F13 — The RBAC seed defines 29 permissions, not 30.** Count the `PERMISSION_DEFINITIONS` rows in `CODE backend/app/services/auth/rbac_service.py:9-38`: 29. `FEAT §7.3` says "30 permission codes seeded". The code is authoritative; the document is stale.

**B-F14 — Five roles, one system role.** `Role.is_system` is true only for `system_admin` (`CODE backend/app/services/auth/rbac_service.py:96-110`). System admins bypass permission checks; admins bypass them too; coordinators bypass `admission*`. This makes the permission matrix in `SCR-38` a presentation of intent, not the enforcement point.

**B-F15 — The sysadmin/roles role-change paths are system-admin-only and audited — but they are not the only role-change paths.** `POST /sysadmin/users/{id}/role` and `POST /roles/users/{id}/assign` require `require_system_admin`; granting `system_admin` is explicitly blocked in the roles router unless the caller is already sysadmin (which the guard enforces) (`CODE backend/app/routers/roles.py:74-95`). Both write an `AuditLog` row. **The admin and self-service profile paths bypass this (B-F25/B-F26).**

**B-F16 — Deleting a system admin is blocked.** `DELETE /admin/users/{id}` returns 403 `"Cannot delete system admin accounts"` (`CODE backend/app/routers/admin.py:882-893`); `DELETE /sysadmin/users/{id}` has the same guard (`CODE backend/app/routers/sysadmin.py:217-232`). This matches `FEAT §7.2`.

**B-F17 — File endpoints enforce ownership, but the checks are per-router.** Student document file/preview checks `document.user_id == current_user.id` or admin (`CODE backend/app/routers/documents.py:956-977`); mentor file access is limited to assigned students (`CODE backend/app/routers/mentor.py:104-132`); admin file/download is admin-only (`CODE backend/app/routers/admin.py:720-740`, `1264-1280`). There is no shared policy helper, so a new file endpoint can easily omit the check.

---

## 4. CSRF, rate limiting and error handling

**B-F18 — CSRF is an Origin/Referer check, not double-submit cookies.** `CSRFMiddleware` skips `GET/HEAD/OPTIONS/TRACE`, skips `/docs`, `/redoc`, `/openapi.json` and all `/api/v1/auth/*`, then accepts if `Origin` is allowlisted or `Referer` starts with an allowed origin. **If both headers are absent, it accepts the request** (`CODE backend/app/middleware/csrf.py:19-48`). `AGENTS:Middlewares` describes it as "double-submit cookies" — that is inaccurate. Bearer-token auth reduces classic CSRF exposure, but the documented control is not the implemented one.

**B-F19 — Rate limiting is per-process and in-memory.** `TTLCache(maxsize=10000, ttl=window)` keyed by client IP, 200 requests / 60 s, skipped for `/`, `/api/v1/health`, `/docs` (`CODE backend/app/middleware/ratelimit.py:14-60`; registration in `CODE backend/app/main.py:199`). It resets on restart and is not shared across workers (`PERF §5`, P2.7). `X-Forwarded-For` is trusted unconditionally, so a client can spoof its IP unless a trusted proxy strips it.

**B-F20 — Global exception handling is honest in development, opaque in production.** `main.py` logs the traceback and returns 500 with detail only when `APP_ENV=development` (`CODE backend/app/main.py:161-180`; `AGENTS:Global exception handler`). Validation errors return FastAPI's 422 shape; `StarletteHTTPException` is normalized (`CODE backend/app/main.py:122-160`).

**B-F21 — CORS and CSRF allowlists are hard-coded to localhost + the configured frontend.** `CORS_ORIGINS` defaults to `localhost:3000`, `localhost:8000`, `127.0.0.1:3000` (`CODE backend/app/config.py:25-29`); CSRF adds `FRONTEND_URL` and `BACKEND_URL` (`CODE backend/app/main.py:200-204`). A production deploy must set both; there is no startup assertion that it did.

---

## 5. Audit and secrets

**B-F22 — Audit logging is implemented for the high-value events, not all mutations.** `audit_service.log` is called on register, login success/failure, document verify, mentor review, role change and user delete (`CODE backend/app/routers/auth.py:103`, `130`, `142`, `156`; `documents.py:842`; `mentor.py:182`, `205`; `sysadmin.py:102`, `232`; `roles.py:95`). `AdminAuditMiddleware` only writes application logs; it does **not** insert an `AuditLog` row (`CODE backend/app/middleware/audit.py:14-46`). `BRAIN §12.4` says audit is unused; that is stale.

**B-F23 — Secrets have unsafe defaults.** `JWT_SECRET_KEY` defaults to `"change-this-in-production-use-a-strong-random-key"`; Google, Razorpay, SMTP and Sentry credentials default to empty (`CODE backend/app/config.py:31-130`). There is no startup check that rejects the default JWT secret outside development. `AGENTS` warns; nothing enforces it.

**B-F24 — Aadhaar is masked in the application, not encrypted at rest.** `apply-profile` stores `XXXX-XXXX-<last4>` (`AGENTS:Profile → application`); the raw OCR text and `extracted_fields` may still contain the full number in `documents.ocr_text`/`extracted_fields` (`CODE backend/app/models/document.py:60-70`). No column-level encryption or retention job exists.

**B-F25 — CRITICAL: `PATCH /users/me` lets a staff user promote themselves to `system_admin` and lets any user set privileged admission fields.** The route accepts the full `UserUpdate` and only strips `role` when `current_user.role == "student"` (`CODE backend/app/routers/users.py:67-87`; `CODE backend/app/schemas/user.py:121-131`). A mentor, coordinator or admin can send `{"role": "system_admin"}`. `require_system_admin` accepts `role == SYSTEM_ADMIN` even when `is_system_admin` is false (`CODE backend/app/middleware/auth.py:72-77`), so this is full privilege escalation. Independently, any authenticated user — including a student — can set `admission_id`, `admission_status` (for example `ENROLLED`), `stage`, `fee_quota`, `hostel_room_type`, or `mentor_id` on their own profile, with no audit row. The student branch only protects `role`; it does not protect the other privileged fields.

**B-F26 — CRITICAL: admin user PATCH can promote an admin to `system_admin` without the flag, RBAC link or audit.** `PATCH /admin/users/{id}` and `PATCH /users/{id}` iterate over every supplied `UserUpdate` field, including `role` and `admission_status` (`CODE backend/app/routers/admin.py:639-657`; `CODE backend/app/routers/users.py:90-115`). Unlike `/sysadmin/users/{id}/role` (B-F15), they do **not** update `is_system_admin`, do **not** call `assign_role_to_user`, and do **not** write an `AuditLog`. Because the guard accepts the role value alone, any admin can become a system admin. This is a second, unaudited escalation path independent of B-F2 and B-F25.

---

## 6. Findings summary

| # | Finding | Why it matters |
|---|---|---|
| B-F1 | Password policy 8–16 + classes enforced on register/login/reset | Any policy change needs a migration plan for existing hashes |
| B-F2 | **Public register accepts `admin`/`system_admin`** | Critical privilege escalation; fix before any deployment |
| B-F3 | Uniform 401 on bad login, bcrypt hashes | Good; keep the response shape |
| B-F4 | Google OAuth + `dev-token` backdoor in development | Ensure `APP_ENV` is never `development` in prod |
| B-F5 | Dual role source (flat enum + RBAC links) | Role changes must update both or guards disagree |
| B-F6/B-F7 | Reset token is hashed, single-use, 24 h; email optional | Dev reset requires reading logs |
| B-F8 | Access JWT default ~42 days | Set 60 min in production; add startup assertion |
| B-F9 | Refresh token accepted as access token | Token-type check missing |
| B-F10 | Tokens in `localStorage` | XSS impact; deferred cookie migration |
| B-F12/B-F13 | Admin bypass; 29 permissions not 30 | Permission matrix is advisory for admins |
| B-F17 | File ownership checks duplicated per router | New file endpoints can omit them |
| B-F18 | CSRF is Origin/Referer, absent headers pass | Documentation/implementation mismatch |
| B-F19 | In-memory rate limit, spoofable `X-Forwarded-For` | Not multi-worker safe |
| B-F22 | Audit covers high-value events; middleware doesn't write DB | Compliance gap for other admin mutations |
| B-F23 | Default JWT secret; empty provider secrets | Production misconfiguration risk |
| B-F24 | Aadhaar masked in application only | PII remains in OCR JSON |
| B-F25 | **`PATCH /users/me`: staff self-promote to `system_admin`; anyone can set `admission_status`/fee fields** | Critical privilege escalation + self-enrollment |
| B-F26 | **Admin PATCH changes `role` without flag, RBAC sync or audit** | Any admin can become system admin |

---

## 7. Gaps — what the sources do NOT provide

- **B-G1 — Role synchronization contract.** No rule says which source wins when `user.role` and `UserRoleLink` disagree. `assign_role_to_user` already treats them differently for coordinator/sysadmin.
- **B-G2 — No token revocation/session invalidation.** Password reset does not invalidate existing JWTs; a stolen access token remains valid until expiry.
- **B-G3 — No account lockout or login throttling beyond the global IP limiter.** Credential stuffing is only slowed by the 200/60 s per-IP limit.
- **B-G4 — No CSRF contract for browser clients.** The current middleware is a no-op when Origin/Referer are absent; no double-submit cookie is issued.
- **B-G5 — No production secret checklist.** No startup assertion, no documented rotation procedure.
- **B-G6 — No PII retention/encryption policy.** Aadhaar, phone, address and OCR text have no retention or encryption requirement written down.

## 8. Open questions

| ID | Question | Resolution |
|---|---|---|
| B-Q1 | Is public registration of admin/sysadmin intentional for a demo? | No — treat as a bug; fix in Phase 0 (PLAN A-02) |
| B-Q2 | Should refresh tokens be rejected by `get_current_user`? | Yes — add `type == "access"` check (PLAN A-03) |
| B-Q3 | Is the `dev-token` Google path allowed outside local development? | No — gate on `APP_ENV == "development"` and document it (PLAN A-04) |
| B-Q4 | Is CSRF meant to be double-submit cookies as `AGENTS` says? | No — document the Origin/Referer implementation; keep Bearer auth (PLAN A-05) |
| B-Q5 | Which role source is authoritative, `user.role` or RBAC links? | `user.role` for guards; links for permission display; sync on change (PLAN A-06) |
| B-Q6 | Should password reset invalidate existing JWTs? | Defer; add a `token_version` column when auth hardening lands (PLAN A-07) |
| B-Q7 | Is `PATCH /users/me` allowed to write privileged fields? | No — explicit self-service allowlist; `role`/`admission_status`/fee fields are admin/sysadmin only (PLAN A-02) |
| B-Q8 | Is `PATCH /admin/users/{id}` allowed to change roles? | No — route all role changes through the audited sysadmin service with flag + RBAC sync (PLAN A-06) |

These become assumptions A-02…A-07 in `PLAN.md` §3; B-Q7/B-Q8 extend A-02 and A-06.
