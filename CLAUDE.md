# Saarthi

Saarthi is an AI-assisted engineering-college admission and onboarding platform: five roles, 42 screens, 150 API operations and 22 tables. Next.js 16 → FastAPI/SQLModel → PostgreSQL + ChromaDB + Ollama, with Socket.IO and Razorpay. The running code and database are the source of truth; the legacy documents in `docs/source/` are frozen inputs.

- **Start every session by reading `TRACKER.md`.** It holds status, next steps and deviations from the plan. Update it before you finish.
- The plan: `docs/PLAN.md` (assumptions A-01…A-42 in §3). Backlog per wave: `docs/plan/waves.md`. Endpoints: `docs/plan/api-catalogue.md`. Data: `docs/plan/schema-usage.md`.
- Requirement detail: `docs/analysis/`. Original source material: `docs/source/`.
- Existing conventions: `AGENTS.md`. If this file and `AGENTS.md` disagree, `AGENTS.md` wins for code conventions; this file wins for programme process.

## Hard rules

1. **Code wins over prose.** Never edit `docs/source/`; record contradictions in `docs/analysis/`. The docs claim a registration allowlist and double-submit CSRF that do not exist (F-F57).
2. **Two-step document verification is frozen.** Mentor “accept” only records `verification_details.mentor_review` and leaves `status` untouched; a mentor reject sets `REJECTED`; **only the admin verify endpoint sets `VERIFIED`**.
3. **The document pipeline is frozen.** Tier order is Tier 0 text layer → Tier 1 GLM-OCR + Qwen → Tier 2 PaddleOCR. Engine labels are exact (`PyMuPDF text layer`, `GLM-OCR + Qwen 2.5`, `PaddleOCR + Qwen 2.5`). Flat→nested mapping is decided by **key casing**, never value type.
4. **Authorization is centralized.** Role changes go through the sysadmin service (`role` + `is_system_admin` + `UserRoleLink` + audit). `PATCH /users/me` never writes `role`, `admission_id`, `admission_status`, `stage`, `fee_quota`, `hostel_room_type` or `mentor_id`. Every new endpoint declares a guard and an ownership/department check.
5. **Money is server-authoritative.** Rupees in API/schema payloads; paise only at the Razorpay boundary. The server derives the fee; test-mode signatures are allowed only in development. Payment alone does not set `ENROLLED` in production.
6. **Every list is bounded and every hot path has a query budget.** No unbounded table scan, no N+1. Audit every staff mutation/export. Never weaken or delete a test to get green.
7. **One story = one commit = one push.** Commit format `<ID>: <imperative title>` (`P0-02`, `W2-01`, `H-01`). Do not mix two IDs or docs with code. A story is done only when its tests pass, it is committed, and `TRACKER.md` is updated in the same commit.

## Commands

```powershell
# Backend — first time
cd backend
python -m venv venv; .\venv\Scripts\Activate.ps1
pip install -r requirements.txt          # reportlab==4.2.5 is required
python -m app.seed                       # tables + 12 tasks + admin/student
ollama pull nomic-embed-text             # RAG will silently fail without this

# Backend — run
uvicorn app.main:app --reload --port 8000

# Backend — fast gates
uv run pytest test_admin_router.py test_sysadmin_router.py -v
python test_agents.py -v                 # agents/chat/RAG touched
python test_pymupdf_capability.py        # OCR/extraction touched
python -c "import app.main"              # startup/import graph
ruff check <changed files>               # repo baseline is not clean

# Frontend
cd frontend
npm install
npm run dev                              # http://localhost:3000
npm run lint
npm run build
npx playwright test                      # only one spec today; it is not a valid E2E

# Perf (after P0-13)
cd backend; python scripts/perf_probe.py --suite dashboard
```

| What | Where |
|---|---|
| Frontend | http://localhost:3000 |
| API / docs | http://localhost:8000/api/v1 · `/docs` |
| PostgreSQL | `postgres:root@localhost:5432/saarthi` |
| Admin / student | `admin@saarthi.dev` / `Admin@123` · `student@saarthi.dev` / `Student@123` |
| Mentor / coordinator / sysadmin | not seeded; use the dev seed (A-42) — `/sysadmin` cannot create the first sysadmin |

## Workflow (story loop and wave gate)

- Work one story at a time, in `docs/plan/waves.md` order. **Next up in `TRACKER.md` wins** if it disagrees with the backlog.
- Per story: build → test (unit, edge cases, integration, fast suite for everything built so far) → tick `TRACKER.md` → commit → push.
- **Wave gate:** when a wave's last story is ticked, run the full suite over Phase 0 and all earlier waves, check the wave Exit criteria, record the result in `TRACKER.md`, commit `Wave <n> complete`, tag `wave-<n>-complete`. No next wave until green.
- A test that fails twice: stop and report. Never weaken/delete it.
- A deviation from `docs/PLAN.md`: add a row to `TRACKER.md` §4 with date, plan, actual, why; fix `PLAN.md` §3 if an assumption was wrong.
- **Current state:** the docs scaffold is new (2026-10-22). The first uncompleted story is **P0-01**; P0-02 (registration allowlist) is the highest-severity code fix.

## Conventions

- **New endpoint** → add it to the router with an explicit guard (`require_admin`, `require_mentor`, `require_coordinator`, `require_system_admin`, `require_permission`), an ownership/department check, a bounded response and an API-catalogue row. Static subpaths before `/{id}`.
- **New screen/route** → add to `ROLE_ROUTES` + `NAV_CONFIG`, wrap with the exact-role guard, reuse `AppShell`/`components/ui`, include loading/empty/error/forbidden states. `@/*` maps to the repo root, not `app/`.
- **New table/field/migration** → model + Alembic revision with `IF NOT EXISTS` + `schema-usage.md` update. `create_all` is not a schema authority. Never edit migration history.
- **New background job** → use `document_jobs`/the worker contract, not `BackgroundTasks`; document the single-worker constraint until a broker exists.
- **Audit** → call `audit_service.log` for every staff mutation/export event listed in `PLAN §6.8`.
- **Money** → integer rupees in payloads; convert to paise in one Razorpay adapter; never trust a client amount.
- **Design tokens** → `frontend/app/globals.css` (`:root`/`.dark`); do not extend `design_tokens.css`.
- **Docs** → if an endpoint/table changes, update `api-catalogue.md`/`schema-usage.md` in the same commit. Source docs stay frozen.
