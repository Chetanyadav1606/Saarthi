# Source manifest — Saarthi

**Frozen on:** 2026-10-22 · **Repository state:** branch `working-ocr`, commit `64cec13`
**Mode:** A (source material exists) — the repository is the source pack.

| Key | File / surface | What it is | Frozen on | Agent-readable |
|---|---|---|---|---|
| `FEAT` | [`Saarthi_Features_By_Role.md`](../../Saarthi_Features_By_Role.md) | Role-by-role feature inventory: 5 roles, every screen, every endpoint, enums, two-step verification rule | 2026-10-22 | yes |
| `BRAIN` | [`docs/PROJECT_BRAIN.md`](../PROJECT_BRAIN.md) | Architecture, domain model, API surface, config, deployment, tech-debt snapshot. **Partly stale** — see analysis F. | 2026-10-22 | yes |
| `PIPE` | [`docs/DOCUMENT_VERIFICATION_PIPELINE_DESIGN.md`](../DOCUMENT_VERIFICATION_PIPELINE_DESIGN.md) | 9-stage document pipeline, three-tier OCR, document types, remaining gaps | 2026-10-22 | yes |
| `AUDIT` | [`docs/ARCHITECTURE_REVIEW.md`](../ARCHITECTURE_REVIEW.md) | Independent architecture due-diligence: strengths, risks, testing gaps | 2026-10-22 | yes |
| `PERF` | [`plan.md`](../../plan.md) | Forward performance programme, phases 0–6, targets, task acceptance criteria | 2026-10-22 | yes |
| `TRACKER-PERF` | [`TRACKER.md` §7](../../TRACKER.md) | Live performance tracker (superseded by root `TRACKER.md`, preserved as a source) | 2026-10-22 | yes |
| `TODO` | [`TODO.md`](../../TODO.md) | Gap analysis. **Partly stale** — several items are now implemented; see analysis F. | 2026-10-22 | yes |
| `AGENTS` | [`AGENTS.md`](../../AGENTS.md) | Current engineering rules: framework pins, document pipeline, RAG, Alembic, frontend conventions | 2026-10-22 | yes |
| `README` | [`README.md`](../../README.md) | Setup, stack, endpoint summary | 2026-10-22 | yes |
| `QUICKSTART` | [`docs/QUICKSTART.md`](../QUICKSTART.md) | Runnable dev commands, credentials, framework quirks | 2026-10-22 | yes |
| `SETUP` | [`docs/SETUP.md`](../SETUP.md) | Full install / deployment guide | 2026-10-22 | yes |
| `ROUTES` | FastAPI OpenAPI | Generated 2026-10-22: **131 paths / 150 operations** under `/api/v1` plus `/` and `/health` | 2026-10-22 | yes (generated) |
| `SCHEMA` | SQLModel metadata | Generated 2026-10-22: **22 tables** and their columns | 2026-10-22 | yes (generated) |
| `SEED` | [`backend/app/seed.py`](../../backend/app/seed.py) | Default tasks, seeded users, knowledge-base ingest | 2026-10-22 | yes |
| `TEST` | `backend/test_*.py`, `backend/tests/`, `frontend/tests/` | Test inventory: 2 FastAPI pytest suites, legacy agent/OCR scripts, 1 Playwright spec | 2026-10-22 | yes |
| `ROLEMAP` | [`frontend/lib/roles.js`](../../frontend/lib/roles.js) | Role dashboards, `ROLE_ROUTES`, frontend permission labels | 2026-10-22 | yes |
| `NAV` | [`frontend/components/Sidebar.js`](../../frontend/components/Sidebar.js) | Per-role sidebar menu (`NAV_CONFIG`) | 2026-10-22 | yes |
| `CODE` | `backend/app/**`, `frontend/**` | Implementation truth; cited as `CODE path:line` | 2026-10-22 | yes |
| `MULTI` | [`docs/MULTI_TENANT_ISOLATION.md`](../MULTI_TENANT_ISOLATION.md) | Proposed multi-tenant/RLS design — **context only, out of scope** | 2026-10-22 | yes |

## What does NOT exist

The following inputs are absent and are not silently invented. Each becomes an assumption in
`PLAN.md` §3 or a gap in the analysis:

- A formal PRD / client requirement spec with numbered acceptance criteria.
- Screen-level design files (Figma, wireframes) or a design system document.
- An SLO/error-budget document, capacity plan or cost model.
- A CI/CD pipeline definition (no `.github/workflows`, no `render.yaml`, `vercel.json`, `fly.toml`).
- A data-retention / DPDP / privacy policy.
- Production infrastructure credentials or a staging environment description.
- A test data generator; the seed script is the only fixture source.
- A `john@saarthi.dev` seed row, despite three documents claiming it exists.

## Regenerating the generated surfaces

`ROUTES` and `SCHEMA` were produced with the backend virtualenv:

```powershell
cd backend
$env:PYTHONPATH='.'
.\venv\Scripts\python.exe -c "from app.main import app; print(len(app.other_asgi_app.openapi()['paths']))"
.\venv\Scripts\python.exe -c "from sqlmodel import SQLModel; import app.models; print(len(SQLModel.metadata.tables))"
```

Re-run after a router or model change and update the row count in this manifest.
