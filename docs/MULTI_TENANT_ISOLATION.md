# Multi-Tenant Data Isolation — Saarthi (FUTURE IMPLEMENTATION)

## Problem Statement

Saarthi will be distributed across multiple institutes. Each institute's student, mentor, and admin data must be strictly isolated — no student profile, document, or metadata from Institute A should ever be readable (accidentally or maliciously) by a user belonging to Institute B.

This document covers:
1. Why ID uniqueness alone does not solve isolation
2. Isolation architecture options, tradeoffs, and the recommended approach for Saarthi's current stage
3. Concrete implementation details for FastAPI + Postgres (adjust if a different DB is in use)
4. ID scheme design (business/display IDs vs. internal primary keys)
5. Auth/JWT scoping rules
6. Common failure modes and how to test for them

---

## 1. Why a Unique ID Format Doesn't Provide Isolation

A composite ID like `TCET-AIML-2027-0042` guarantees **uniqueness**, not **access control**. Uniqueness prevents collisions; it does nothing to stop a query, cache key, join, or export job from returning rows across tenant boundaries.

Concretely: if a backend query is written as `SELECT * FROM students WHERE id = :id` without an additional `institute_id` filter, an attacker (or a bug) supplying a valid ID from any institute will succeed — regardless of how "unique" or structured that ID looks. The ID format is a **naming convention**, not a **security boundary**.

Isolation must be enforced at the **data access layer**, ideally in a way that cannot be bypassed even if application code has a mistake.

---

## 2. Isolation Architecture Options

### 2.1 Row-Level Isolation (Shared DB, `institute_id` column)

Every tenant-scoped table carries an `institute_id` foreign key. Every query touching that table is filtered by it.

**Pros:**
- Simplest to operate — one database, one set of migrations, one connection pool.
- Cheapest to run at your current scale.
- Easy to add new institutes (just a new row in an `institutes` table).

**Cons:**
- Isolation is only as strong as your discipline in filtering every query. A single missed `WHERE institute_id = ?` is a data leak.
- Backup/restore for a single institute (e.g. if one institute wants to leave and take their data, or wants a data export) requires filtering, not just copying a schema/DB.

**Mitigation for the main con — Postgres Row-Level Security (RLS):**
Postgres can enforce the filter at the database engine level, so even a query that "forgets" the `WHERE` clause cannot return cross-tenant rows.

```sql
-- Enable RLS on the table
ALTER TABLE students ENABLE ROW LEVEL SECURITY;

-- Policy: rows are only visible if institute_id matches the current session setting
CREATE POLICY institute_isolation ON students
    USING (institute_id = current_setting('app.current_institute_id')::uuid);
```

At the start of every request, your FastAPI dependency sets the session variable from the verified JWT:

```sql
SET app.current_institute_id = '<institute_id from JWT>';
```

From this point, **any** query against `students` run on that connection — even a lazy `SELECT *` — is automatically filtered by Postgres itself. This converts "isolation enforced by every developer remembering to add a WHERE clause" into "isolation enforced by the database, impossible to bypass from application code."

This is the recommended approach for Saarthi right now.

### 2.2 Schema-per-Tenant (Shared DB, separate Postgres schemas)

Each institute gets its own Postgres schema (`tcet.students`, `vit.students`, etc.) within the same physical database.

**Pros:**
- Stronger isolation than row-level — cross-tenant queries aren't just filtered, they're not even in the same namespace.
- Per-institute backup/restore/export is trivial (`pg_dump --schema=tcet`).

**Cons:**
- Migrations must run once per schema — N institutes means N migration runs (though this is scriptable).
- Connection/schema-switching logic adds complexity to the ORM layer (e.g. SQLAlchemy `search_path` manipulation per request).
- Becomes unwieldy past roughly a few hundred tenants.

**When to consider:** if institutes start requesting contractual guarantees about data separation, or if you're onboarding a modest number of large institutes (dozens, not thousands) and want the extra safety margin without full physical separation.

### 2.3 Database-per-Tenant

Each institute gets a fully separate database (possibly separate DB server/instance).

**Pros:**
- Total physical isolation. A bug in one institute's query path cannot reach another institute's data, period.
- Clean story for compliance-heavy institutes.

**Cons:**
- Heavy ops burden: connection pooling, migrations, monitoring, and backups all multiply per tenant.
- Cross-institute analytics/reporting becomes a distributed query problem.
- Overkill unless you have very few, very large institutes, or explicit contractual/compliance requirements for physical separation.

### Recommendation for Saarthi's Current Stage

**Row-level isolation with Postgres RLS.** It gives you database-enforced isolation (not just "we filtered every query, we promise") without the operational overhead of schema- or DB-per-tenant. You can migrate to schema-per-tenant later for specific institutes if a contract demands it — the row-level design doesn't lock you out of that path.

---

## 3. Implementation Details (FastAPI + Postgres)

### 3.1 Schema Changes

```sql
CREATE TABLE institutes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code TEXT UNIQUE NOT NULL,   -- e.g. 'TCET'
    name TEXT NOT NULL
);

-- Every tenant-scoped table gets this column
ALTER TABLE students ADD COLUMN institute_id UUID NOT NULL REFERENCES institutes(id);
ALTER TABLE documents ADD COLUMN institute_id UUID NOT NULL REFERENCES institutes(id);
ALTER TABLE mentors   ADD COLUMN institute_id UUID NOT NULL REFERENCES institutes(id);
-- ... repeat for every table holding institute-scoped data

CREATE INDEX idx_students_institute ON students(institute_id);
-- index institute_id on every tenant-scoped table — every query will filter on it
```

### 3.2 RLS Policy Setup

```sql
ALTER TABLE students ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE mentors ENABLE ROW LEVEL SECURITY;

CREATE POLICY institute_isolation ON students
    USING (institute_id = current_setting('app.current_institute_id')::uuid);

CREATE POLICY institute_isolation ON documents
    USING (institute_id = current_setting('app.current_institute_id')::uuid);

CREATE POLICY institute_isolation ON mentors
    USING (institute_id = current_setting('app.current_institute_id')::uuid);
```

**Important:** RLS policies do not apply to the table owner / superuser role by default. Make sure your application's DB connection uses a role that is *not* a superuser and has `ROW LEVEL SECURITY` enforced (`FORCE ROW LEVEL SECURITY` if the owner role is also used for the app connection).

```sql
ALTER TABLE students FORCE ROW LEVEL SECURITY;
```

### 3.3 FastAPI Dependency — Setting Tenant Context Per Request

```python
from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

async def get_current_institute_id(token_payload: dict = Depends(verify_jwt)) -> str:
    institute_id = token_payload.get("institute_id")
    if not institute_id:
        raise HTTPException(status_code=403, detail="No institute scope in token")
    return institute_id

async def get_scoped_db(
    institute_id: str = Depends(get_current_institute_id),
    db: AsyncSession = Depends(get_db_session),
) -> AsyncSession:
    # Set the session variable RLS policies check against
    await db.execute(text("SET app.current_institute_id = :iid"), {"iid": institute_id})
    return db
```

Every route that touches tenant data depends on `get_scoped_db` instead of the raw `get_db_session`. This means:
- A developer cannot forget to scope a query — the scoping happens once, centrally, before the route handler even runs.
- Even a route handler that writes `SELECT * FROM students` gets automatically filtered by Postgres.

### 3.4 What NOT to Do

- **Never accept `institute_id` from the client** (query param, request body, header set by the frontend) as the source of truth for scoping. It must come only from the verified JWT payload, set server-side at login. If the frontend sends `institute_id`, treat it as a display hint at most — never use it in a WHERE clause or RLS session variable.
- **Never share a single unscoped admin/service connection across tenant requests** in async code without resetting `app.current_institute_id` per request — with connection pooling, a stale session variable from a previous request's connection reuse could leak the wrong scope. Set it explicitly on every request via the dependency above; don't rely on it persisting correctly.
- **Never bypass the ORM/ scoped session for "quick" raw queries** (admin scripts, debug endpoints, data exports) without manually setting the same session variable or explicitly filtering by `institute_id`.

---

## 4. ID Scheme Design

Keep two separate concepts distinct:

**Internal primary key** — UUID or auto-increment integer, used for foreign keys, joins, and all internal logic. Never exposed in URLs where guessable sequential IDs would let one institute enumerate another's records.

**Business/display ID** — human-readable, e.g. `TCET-AIML-2027-0042` (institute code – branch code – admission year – sequence number). Used for:
- Document filenames
- Roll number generation
- Admin-facing UI display
- Certificates/reports

The business ID is generated *from* the institute/branch already resolved via the authenticated scope — it is a derived, cosmetic value, not a lookup key for access control. Two students at different institutes could theoretically have colliding business IDs in a database bug scenario; that would be a display glitch, not a security breach, because access control never depends on this field.

```python
def generate_display_id(institute_code: str, branch_code: str, year: int, seq: int) -> str:
    return f"{institute_code}-{branch_code}-{year}-{seq:04d}"
```

---

## 5. JWT / Auth Scoping Rules

- JWT payload must include `institute_id` (and `role`, and optionally `branch_id`) set at login time, derived from the user's actual institute record in the DB — never from client input.
- Every protected route depends on a scoped DB session (Section 3.3) so scoping is structural, not something each endpoint author has to remember.
- If Saarthi ever supports a user with access to multiple institutes (e.g. a system admin overseeing several colleges), do **not** widen the RLS policy to "match any of the user's institutes" implicitly — instead, require the client to specify *which* institute context they're currently operating in (e.g. via an explicit "switch institute" action that re-issues a scoped token or session), so every single request is still pinned to exactly one institute_id.

---

## 6. Failure Modes to Test For

Build these into your test suite before going multi-institute in production:

1. **Cross-tenant read via direct ID guess** — authenticate as an Institute A user, attempt to `GET /students/{id}` using a known Institute B student's internal ID. Expect 403/404, not data.
2. **Cross-tenant read via missing WHERE clause** — write a raw query intentionally omitting `institute_id` filtering against the scoped session; confirm RLS still blocks it (this tests that RLS is actually active and not silently bypassed by a superuser connection).
3. **Stale session variable across pooled connections** — under load/concurrency, confirm that two near-simultaneous requests from different institutes never see each other's data (tests that `SET app.current_institute_id` is correctly scoped per request/connection, not leaking across a pooled connection reused too early).
4. **Client-supplied institute_id override attempt** — send a request with a forged `institute_id` in the body/query params different from the JWT's actual claim; confirm it's ignored and the JWT value is used.
5. **Search/autocomplete/export endpoints** — these are often written later, in a hurry, and are the most common place isolation gets forgotten (e.g. a global search across all students, an admin CSV export). Explicitly test each of these separately, not just CRUD endpoints.

---

## 7. Institute Assignment at Registration

Everything in Sections 1–6 assumes `institute_id` is already correctly attached to a user. This section covers how it gets attached in the first place — arguably the more critical problem, since a correctly-isolated profile that was assigned to the *wrong* institute is still a data integrity failure, RLS or not.

### 7.1 Why an Open Dropdown Is the Wrong Default

If registration includes "select your institute" as a free choice among all onboarded institutes, two failure modes appear:

- **Accidental mis-selection** — a student picks the wrong college from a long list (especially likely with similarly named institutes), and now their profile, documents, and mentor assignment are all scoped to the wrong tenant. Fixing this after the fact means migrating a profile and all its associated rows across the tenant boundary — exactly the kind of cross-tenant operation your isolation layer is designed to make hard.
- **Adversarial selection** — nothing server-side stops a student from deliberately registering under a different institute than the one they actually attend. RLS prevents them from *reading* another institute's existing data, but it does not prevent them from *writing* a fraudulent profile into another institute's tenant, triggering that institute's mentor notification pipeline, consuming their admin's review queue, etc.

The fix is to make `institute_id` **derived, not selected** — resolved server-side from something the student didn't choose freely.

### 7.2 Pattern: Institute-Scoped Invite Tokens

**Step 1 — Institute onboarding (done once, by Saarthi ops or a system admin, not by students):**

```sql
CREATE TABLE institutes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL
);

CREATE TABLE registration_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    token TEXT UNIQUE NOT NULL,          -- e.g. random 32-char string, or the human-readable slug shown in the URL
    institute_id UUID NOT NULL REFERENCES institutes(id),
    branch_id UUID REFERENCES branches(id),   -- nullable: null = any branch at this institute, set = locked to one branch/batch
    max_uses INTEGER,                    -- nullable: null = unlimited, or cap it for a specific batch
    uses_count INTEGER NOT NULL DEFAULT 0,
    expires_at TIMESTAMPTZ,              -- nullable: e.g. expire after admission season closes
    revoked_at TIMESTAMPTZ,              -- set when an admin manually kills this token
    created_by UUID NOT NULL,            -- which admin/system-admin generated it
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_registration_tokens_token ON registration_tokens(token);
```

A system admin generates a token per institute (and optionally per branch/batch — e.g. TCET might want a separate link for AIML 2027 vs. Comp 2027 if they want registration analytics split that way). The institute distributes the resulting URL through their own channels (college portal, orientation email, WhatsApp group — outside Saarthi's control, which is fine, because the token is the trust anchor, not the distribution channel).

**Step 2 — Student clicks the link:**

```
https://saarthi.app/register?invite=a8f3e19c7b2d4e5f
```

**Step 3 — Backend resolves the token before showing any form:**

```python
@router.get("/register")
async def start_registration(invite: str, db: AsyncSession = Depends(get_db_session)):
    token_row = await db.scalar(
        select(RegistrationToken).where(RegistrationToken.token == invite)
    )
    if not token_row:
        raise HTTPException(404, "Invalid or unknown invite link")
    if token_row.revoked_at is not None:
        raise HTTPException(410, "This registration link has been revoked")
    if token_row.expires_at and token_row.expires_at < datetime.utcnow():
        raise HTTPException(410, "This registration link has expired")
    if token_row.max_uses is not None and token_row.uses_count >= token_row.max_uses:
        raise HTTPException(410, "This registration link has reached its usage limit")

    institute = await db.get(Institute, token_row.institute_id)
    return {
        "institute_name": institute.name,     # shown to student for confirmation, read-only
        "institute_id": institute.id,          # NOT a form field — carried server-side through the flow
        "branch_id": token_row.branch_id,      # pre-filled/locked if the token is branch-specific
        "registration_session_token": create_short_lived_session(token_row),  # ties the rest of the flow to this resolved context
    }
```

Critically: the frontend form displays "You are registering for **TCET**" as a read-only confirmation, not an editable field. The actual `institute_id` used for account creation travels through a short-lived server-side session (or a signed token embedded in subsequent requests) — it is never re-submitted by the client as free text or a selectable value.

**Step 4 — Account creation consumes the token:**

```python
@router.post("/register/complete")
async def complete_registration(
    payload: StudentRegistrationPayload,
    session_token: str,  # from step 3, proves which invite token this flow is bound to
    db: AsyncSession = Depends(get_db_session),
):
    reg_context = resolve_registration_session(session_token)  # decodes institute_id, branch_id, registration_tokens.id
    token_row = await db.get(RegistrationToken, reg_context.registration_token_id)

    # Re-validate at completion time too — token could have been revoked mid-flow
    if token_row.revoked_at or (token_row.expires_at and token_row.expires_at < datetime.utcnow()):
        raise HTTPException(410, "This registration link is no longer valid")
    if token_row.max_uses is not None and token_row.uses_count >= token_row.max_uses:
        raise HTTPException(410, "This registration link has reached its usage limit")

    student = Student(
        institute_id=reg_context.institute_id,   # from the token, never from payload
        branch_id=reg_context.branch_id or payload.branch_id,  # only student-selectable if token didn't lock it
        **payload.dict(exclude={"institute_id", "branch_id"}),  # explicitly strip any client-sent institute_id
    )
    db.add(student)
    token_row.uses_count += 1
    await db.commit()

    jwt = issue_jwt(student_id=student.id, institute_id=student.institute_id, role="student")
    return {"access_token": jwt}
```

The `exclude={"institute_id", "branch_id"}` line matters: even if the client payload schema technically has an `institute_id` field (e.g. left over from an earlier version of the API, or a malicious client crafting a raw request), it is explicitly discarded rather than trusted.

### 7.3 Subdomain-Based Alternative

Instead of (or in addition to) a token query param, each institute gets a subdomain:

```
https://tcet.saarthi.app/register
https://vit.saarthi.app/register
```

The backend resolves `institute_id` from the `Host` header at the reverse-proxy or middleware level, before the request even reaches route handlers:

```python
@app.middleware("http")
async def resolve_institute_from_subdomain(request: Request, call_next):
    host = request.headers.get("host", "")
    subdomain = host.split(".")[0]  # "tcet" from "tcet.saarthi.app"
    institute = await lookup_institute_by_subdomain(subdomain)
    if institute is None:
        return JSONResponse({"detail": "Unknown institute portal"}, status_code=404)
    request.state.institute_id = institute.id
    return await call_next(request)
```

**Tradeoff vs. tokens:** subdomains bind institute context to the *origin* itself, which is harder to accidentally misuse (a student can't easily paste a link meant for a different context and have it "just work" in the wrong place — the browser origin itself is different). But it requires wildcard DNS + TLS cert setup (`*.saarthi.app`) and per-institute subdomain provisioning, which is more infrastructure to stand up before you can onboard institute #1. Token-based invite links need zero extra infra and can launch immediately — a reasonable path is **tokens now, subdomains later** if the product grows toward a more "branded portal per institute" positioning.

### 7.4 Self-Serve Fallback (Only If You Need Open Signup at Scale)

If Saarthi eventually wants students to be able to find and register for their institute without a pre-distributed link (e.g. an open marketplace of onboarded institutes rather than one-by-one manual onboarding), a search/select UI becomes necessary. In that case, the selection itself is *not* trusted as final — it must be corroborated:

**a) Email domain verification** — if the institute enforces a consistent student email domain (e.g. `@tcet.ac.in`), send an OTP or magic link to the address the student entered, and only finalize `institute_id` after that address is confirmed to belong to the claimed domain. This is a meaningful signal but not universal — plenty of colleges don't issue or enforce institutional email addresses for students.

**b) Document cross-check against the uploaded admission proof** — this connects directly to the document pipeline already planned for Saarthi (PaddleOCR extraction → cross-document field comparison, inserted after extraction and before the review step). Extend that same cross-check to institute identity: OCR-extract the institute name/letterhead from the admission letter or ID card the student uploads, normalize it, and compare against the self-selected `institute_id`. On mismatch, the profile is created in a `pending_verification` state — not immediately activated or granted a scoped JWT — and routed to that institute's admin queue for manual approval before it's treated as a live, trusted profile.

```python
class StudentProfileStatus(str, Enum):
    PENDING_VERIFICATION = "pending_verification"  # self-selected institute, not yet corroborated
    ACTIVE = "active"                                # verified via token, subdomain, or admin approval
    REJECTED = "rejected"                            # admin rejected the mismatch
```

A student in `pending_verification` should not be issued a fully-scoped JWT that grants normal access — at minimum, restrict what they can do (e.g. view their own submitted data only, no mentor interaction) until an admin confirms the institute match.

### 7.5 Recommended Path for Saarthi Now

Given Saarthi is onboarding institutes one at a time rather than running an open marketplace: **invite-token-based registration (Section 7.2)**, with the document cross-check (7.4b) reused as a *defense-in-depth* second check even for token-based signups — i.e., even though the token already determines `institute_id` reliably, still compare the OCR'd institute name from the uploaded admission letter against the token's `institute_id` and flag mismatches for manual review. This catches the edge case of a student using an invite link that was shared with them by mistake (e.g. forwarded by a friend at a different college), which a token alone doesn't fully rule out.

---

## Summary

| Layer | Mechanism |
|---|---|
| Database | Postgres RLS policy on every tenant-scoped table, `FORCE ROW LEVEL SECURITY` |
| Application | FastAPI dependency sets `app.current_institute_id` from verified JWT on every request |
| Auth | `institute_id` claim set server-side at login, never trusted from client input |
| IDs | Internal UUID primary key (access control) kept separate from human-readable display ID (institute-branch-year-seq, cosmetic only) |
| Registration | Institute-scoped invite tokens resolve `institute_id` server-side; client never selects or submits it directly |
| Registration (defense-in-depth) | OCR'd institute name from uploaded admission document cross-checked against token-resolved `institute_id`; mismatch → `pending_verification`, routed to admin review |
| Testing | Explicit cross-tenant leak tests, especially on search/export/admin endpoints, plus registration-flow tests for token reuse, expiry, and mismatch handling |
