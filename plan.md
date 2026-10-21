# Saarthi — Performance Optimization Plan

**Repo:** `Chetanyadav1606/Saarthi`
**Branch of record:** `main` (see Preflight — current branch is `working-ocr`)
**Created:** 2026-10-21
**Status:** Planning complete — execution not started

---

## 1. Purpose

Make Saarthi fast and predictable under real usage without changing product behaviour:

- **Cold start**: server boots in seconds, not "wait for PaddleOCR".
- **Request latency**: no endpoint needs 100+ SQL round trips; dashboards and lists are 1–3 queries.
- **Long jobs**: document OCR stops blocking HTTP requests.
- **Perceived speed**: the UI stops blanking the whole screen on every navigation.
- **Retrieval**: repeated chat questions are cached; failures are visible instead of swallowed.

Every claim in this plan is tied to a file/line I verified in the codebase. Targets are
estimates to be replaced by measured baselines in Phase 0.

---

## 2. Ground rules

These apply to **every** task, no exceptions.

1. **One task = one commit = one push.** Never mix two task IDs in a commit.
2. **Test before commit.** A task is not done until its verification commands pass.
3. **Never push red.** If a task fails after push, `git revert` it immediately, move the
   task to `Blocked` in `tracker.md`, and fix forward in a new commit.
4. **Commit message format:**
   `perf(<TASK-ID>): <what changed>`
   Example: `perf(P2.2): replace applications N+1 with join aggregate`
5. **Push target:** `origin/main`. Current branch is `working-ocr`; Preflight P0.1 must
   resolve this before any task commits.
6. **Scope discipline:** touch only files listed for the task. If a fix needs more, split
   the task and record the split in `tracker.md`.
7. **Update `tracker.md` in the same commit** as the code it describes.
8. **Ruff on changed files only.** The repo baseline is not clean; full-repo ruff is not a gate.
9. **No behaviour changes hidden inside perf commits.** If semantics change (e.g. 202
   instead of 200), it must be listed in the task and in the PR/commit body.
10. **OneDrive caveat:** after creating/renaming a frontend route file, touch it
    (`(Get-Item $f).LastWriteTime = Get-Date`) and hard-refresh before judging the result.

---

## 3. Preflight (blocking)

The working tree currently has **113 pending entries** (81 modified, 29 untracked, 3 deleted)
on branch `working-ocr`, which is not `main`. `plan.md`/`tracker.md` are being added on top.
Executing tasks on top of an uncommitted tree makes "revert on failure" impossible.

**P0.1 requires a human decision. Choose one:**

| Option | What happens | Trade-off |
|---|---|---|
| **A (recommended)** | Commit the current OCR work on `working-ocr`, open a PR, merge to `main`, then branch `perf/optimization` from `main` and merge per phase | Safest; keeps the perf work reviewable |
| **B** | Commit everything on `working-ocr`, merge to `main` locally, then work directly on `main` and push after every task | Matches "push to main after each task", no review step |
| **C** | Stash/commit current work elsewhere, branch from `main` as-is, and re-apply OCR work later | Cleanest history, but risks the in-flight work |

**Reproduction step before choosing:** `git status --porcelain` must be clean (except the
two planning docs) before P0.2 starts. Record the chosen option in `tracker.md` → Decision Log.

---

## 4. Testing strategy

### 4.1 Per task (every commit)

| Layer | Command | Required when |
|---|---|---|
| Backend lint | `cd backend; ruff check <changed files>` | any `.py` touched |
| Backend unit | `cd backend; uv run pytest test_admin_router.py test_sysadmin_router.py -v` | any backend change |
| Agent/sanitizer | `cd backend; python test_agents.py -v` | `app/agents/**`, chat/RAG touched |
| OCR capability | `cd backend; python test_pymupdf_capability.py` | OCR/extraction touched |
| Import smoke | `cd backend; python -c "import app.main"` | startup/import-graph touched |
| OpenAPI smoke | `cd backend; python -c "from app.main import app; print(len(app.openapi()['paths']))"` | routers/middleware touched |
| Frontend lint | `cd frontend; npm run lint` | any frontend change |
| Frontend build | `cd frontend; npm run build` | config, dependency, layout, or route change |
| E2E (targeted) | `cd frontend; npx playwright test <file>` | page flow touched |
| Perf probe | `cd backend; python scripts/perf_probe.py --suite <name>` | any latency/query task |

> `scripts/perf_probe.py` does not exist yet — **P0.2 creates it** (and the
> `perf_probe` step is not executable before then). Until P0.2 lands, use the manual
> `Invoke-WebRequest` / browser waterfall equivalent and note that in the tracker.

### 4.2 Per phase (phase gate)

1. Full backend suite: `uv run pytest test_admin_router.py test_sysadmin_router.py -v`
2. Legacy scripts: `python test_agents.py -v` + `python test_pymupdf_capability.py`
3. Backend import + route count smoke (above)
4. `cd frontend; npm run lint && npm run build`
5. `cd frontend; npx playwright test`
6. Manual role smoke: login as `student`, `mentor`, `admin`, `department_coordinator`,
   `system_admin` — land on dashboard, open one list, open one detail, one write action
7. Re-run the Phase 0 probe suite; fill the "Phase result" table in `tracker.md`
8. Tag: `git tag phase-<N>-complete && git push origin main --tags`

If any gate item fails, the phase is **not** complete; fix in a new task, do not tag.

### 4.3 Final (whole app)

- Full Playwright suite, all projects
- Backend suites + both legacy scripts
- Fresh-clone bootstrap check (`README` steps) against a clean database
- Role × page matrix (Appendix A)
- Load test thresholds (P6.3)
- 24h soak on a staging box if available (P6.5, optional but recommended)

---

## 5. Baseline targets

Fill the "Current" column on day one of Phase 0. "Target" is the pass condition for the phase.

| Metric | Current (to measure) | Target | Verified by |
|---|---|---|---|
| Backend cold start (Ollama up) | ? | ≤ 5 s | P1.0 gate |
| Backend cold start (Ollama down) | ? | ≤ 8 s, no 5 s stall | P1.2 |
| `GET /admin/dashboard` SQL queries | 16 | ≤ 3 | P2.0 gate |
| `GET /admin/dashboard` p95 | ? | ≤ 150 ms local | P2.6 |
| `GET /admin/applications` SQL queries | 101 @ 50 rows | ≤ 4 | P2.2 |
| `GET /admin/all-documents` SQL queries | 501 @ 500 rows | ≤ 3 | P2.3 |
| `GET /mentor/stats` SQL queries | 1 + N + 1 | ≤ 3 | P2.4 |
| `POST /documents/extract` response time | seconds–minutes | ≤ 500 ms (202) | P3.3 |
| Chat answer, repeated question | full embed+retrieve | ≤ 50 ms cached | P5.1 |
| First meaningful paint, `/admin` | full-screen spinner | shell ≤ 1 s, skeleton → data | P4.2 |
| First-load JS, heaviest route | ? | −25% | P4.4 |
| Rate limiter correctness with 2 workers | per-process (wrong) | shared state | P2.7 |

---

## 6. Phases and tasks

Effort: **S** ≤ 2 h · **M** ≈ half day · **L** ≈ 1–2 days.
Risk: **L** low (isolated) · **M** medium (shared code) · **H** high (architecture/contract).

---

### Phase 0 — Baseline and preflight

**Goal:** a clean, revert-safe repo and a repeatable measurement harness. No product changes.

| ID | Task | Files | Effort | Risk | Acceptance |
|---|---|---|---|---|---|
| P0.1 | Resolve branch/working-tree state per §3; record decision | — | S | L | `git status` clean; branch decided; Decision Log updated |
| P0.2 | Create `backend/scripts/perf_probe.py`: auth via seeded users, time N iterations, report p50/p95/min/max per endpoint; `--suite` presets (`dashboard`, `lists`, `chat`, `docs`) | `backend/scripts/perf_probe.py` (new) | M | L | Script runs against local API, prints a markdown table |
| P0.3 | Add dev-only SQL query counter (SQLAlchemy `before_cursor_execute` listener) behind `SQL_QUERY_COUNT=1`; expose per-request count in the log line | `app/database.py`, `app/middleware/logging.py`, `app/config.py` | M | L | Query count appears in access log; disabled by default |
| P0.4 | Capture baseline: cold start, endpoint p50/p95, query counts at 10/50/500 rows, `npm run build` route sizes, Lighthouse on `/admin` + `/dashboard`, browser waterfall | `docs/PERF_BASELINE.md` (new) | M | L | Baseline document committed with raw numbers |
| P0.5 | Add `docs/PERF_LOG.md` template for per-phase before/after | `docs/PERF_LOG.md` (new) | S | L | File exists and is linked from the tracker |

**Phase gate:** baseline numbers reproduced twice within 10% variance; probe script committed.

---

### Phase 1 — Startup and per-request quick wins

**Goal:** remove work that happens on every boot/request regardless of traffic. Low risk, high certainty.

| ID | Task | Files | Effort | Risk | Acceptance |
|---|---|---|---|---|---|
| P1.1 | Lazy-init PaddleOCR on first real OCR use instead of module import (`OCRService.__init__` → `_ensure_engine()`); avoid touching it for Tier-0/Tier-1 paths | `app/services/ocr/ocr_service.py` | M | M | `python -c "import app.main"` no longer initialises Paddle; OCR still works on a scanned fixture |
| P1.2 | Make the Ollama model probe async, cached, short-timeout; do not block import when Ollama is down | `app/services/knowledge/vector_store.py` | S | L | Boot with Ollama stopped ≤ 8 s; warning logged once |
| P1.3 | Replace `echo=(APP_ENV=="development")` with explicit `SQL_ECHO` (default false) | `app/database.py`, `app/config.py`, `.env.example` | S | L | No SQL in default dev logs; `SQL_ECHO=1` still works |
| P1.4 | Audit `get_session` auto-commit; commit only for mutating methods (or move commits into endpoints that need them) | `app/database.py`, touched routers | M | H | All pytest suites green; manual create/update/delete per role tested |
| P1.5 | Replace the per-request route-regex scan in `normalize_trailing_slash` with a startup-built `frozenset` of normalised paths | `app/main.py` | S | L | `/api/v1/health` and `/api/v1/health/` both 200; no 307 |
| P1.6 | Fix `from app.database import redis_client` (symbol does not exist); add a lazy, optional client and honest health status | `app/database.py`, `app/main.py`, `app/config.py` | S | L | `/api/v1/health` reports `connected` / `not_configured` / `error` correctly |
| P1.7 | Fix unbound `doc_count` in the startup lifespan when the vector-store check throws | `app/main.py` | S | L | Simulated Chroma failure does not raise `NameError` |
| P1.8 | Split health: cheap `/api/v1/health/live`, dependency-checking `/api/v1/health/ready`; keep Ollama probe out of liveness | `app/main.py` | S | L | Liveness < 20 ms; readiness bounded by timeouts |
| P1.9 | Batch startup seeding: one `SELECT` for existing questions, one batched embed call, chunked Chroma adds | `app/services/knowledge/knowledge_service.py`, `vector_store.py` | M | M | Seeding 75 FAQs uses ≤ 5 SQL queries and ≤ 3 embed calls (empty DB) |
| P1.10 | Cache the Chroma collection handle instead of `get_or_create_collection()` per operation | `app/services/knowledge/vector_store.py` | S | M | Query path performs no collection creation; KB CRUD tests pass |
| P1.11 | Cache the route/`openapi` model build? **No** — skip unless P0.4 shows it matters | — | — | — | Dropped unless measured |

**Phase gate:** cold start target met; all backend suites + one full frontend build; query
counts unchanged or better; `/health` correct.

---

### Phase 2 — Database queries and caching

**Goal:** kill N+1s and stop recomputing aggregates on every page load.

| ID | Task | Files | Effort | Risk | Acceptance |
|---|---|---|---|---|---|
| P2.1 | Rewrite `/admin/dashboard` as one aggregate query (`GROUP BY` role/status, `FILTER (WHERE …)` counts) | `app/routers/admin.py` | M | M | Response JSON byte-identical; query count 16 → ≤ 3 |
| P2.2 | Fix `list_applications` N+1: join `AdmissionApplication` + document-count subquery in the list query | `app/routers/admin.py` | M | M | 101 → ≤ 4 queries at limit=50; same fields/order |
| P2.3 | Fix `admin_list_all_documents` N+1: join student columns instead of `session.get` per doc | `app/routers/admin.py` | S | L | 501 → ≤ 3 at limit=500; same payload |
| P2.4 | Fix `mentor_stats` N+1: single grouped task aggregate for all assigned students | `app/routers/mentor.py` | S | L | 1+N+1 → ≤ 3; same numbers for a seeded mentor |
| P2.5 | Add `app/services/core/cache_service.py`: async Redis `get_or_set`, JSON serialise, namespace + TTL, graceful no-op when Redis is absent | new file, `app/config.py` | M | L | Unit tests with fakeredis or a stubbed client; app works with Redis down |
| P2.6 | Cache admin dashboard (30 s), mentor/coordinator stats (30 s), knowledge stats (5 min); invalidate on the mutations that change them | routers + cache service | M | M | p95 target met; stale window documented in code comments |
| P2.7 | Redis-backed sliding-window rate limiter (sorted set or counter+TTL); keep in-memory fallback when Redis is down | `app/middleware/ratelimit.py` | M | M | Two-worker test: shared limit enforced; 429 shape unchanged |
| P2.8 | Index audit: `pg_trgm` GIN for `users.full_name`/`email` `ILIKE`; verify composite indexes actually used | new alembic revision | M | L | `EXPLAIN` shows index scan for the search query; migration is re-runnable (`IF NOT EXISTS`) |
| P2.9 | Pagination audit: enforce `limit` on `documents/my-documents`, `mentor/notes`, `messages/contacts`, any remaining full-table list | routers | M | M | No endpoint returns an unbounded table scan; frontend still renders |
| P2.10 | Query-count regression test: assert dashboard ≤ 3, applications ≤ 4, all-documents ≤ 3, mentor stats ≤ 3 | `backend/tests/test_query_budget.py` (new) | M | L | Test fails if a future change reintroduces an N+1 |

**Phase gate:** all query targets hit; cache correctness verified after a mutation;
frontend list pages and dashboards still render.

---

### Phase 3 — Asynchronous document pipeline

**Goal:** uploads return immediately; OCR runs off the request path with visible progress.

> Respect the three-tier pipeline (Tier 0 text layer → Tier 1 GLM-OCR → Tier 2 PaddleOCR)
> and the engine tagging in `document.ocr_engine`. Do not change tier order or gating.

| ID | Task | Files | Effort | Risk | Acceptance |
|---|---|---|---|---|---|
| P3.1 | Stream uploads to disk in chunks with incremental SHA-256; move PIL quality checks to `asyncio.to_thread` | `app/routers/documents.py` | M | L | Peak memory flat for a 25 MB upload; duplicate detection still works |
| P3.2 | Add a job abstraction: `DocumentJob` table/columns + in-process worker started in `lifespan`; pluggable broker interface for Celery later | new service + model + migration | L | H | Enqueue/claim/complete/fail covered by tests; worker starts and stops cleanly |
| P3.3 | Change `POST /documents/extract` to validate, enqueue, and return **202** `{job_id, document_ids}`; run the pipeline in the worker | `app/routers/documents.py`, worker | L | H | Response ≤ 500 ms; documents reach `EXTRACTION_COMPLETED`/`FAILED` |
| P3.4 | Add `progress`/`stage` to the document model; emit Socket.IO events to `user:{id}` on each transition | model, migration, worker, `app/socket/manager.py` | M | M | Frontend receives stage updates; DB matches |
| P3.5 | Crash recovery: on startup, re-queue `PROCESSING` docs older than N minutes; add retry with backoff and a max-attempt counter | worker, `app/main.py` | M | M | Kill mid-job → restart → doc completes; no double-processing |
| P3.6 | Frontend: documents page shows per-file progress, keeps the list responsive, offers retry on failure | `frontend/app/documents/page.js`, components | L | M | Upload 5 files → page stays interactive, statuses update without reload |
| P3.7 | Contract compatibility: keep a synchronous debug endpoint behind a flag for fixtures/tests | `app/routers/documents.py` | S | L | `test_pymupdf_capability.py` and extraction tests still pass |
| P3.8 | Load test: 10 concurrent 5-doc uploads — record queue depth, p95 time-to-complete, memory | `backend/scripts/load_docs.py` (new) | M | M | No request > 1 s; worker throughput recorded in PERF_LOG |

**Phase gate:** end-to-end upload → extract → verify works for student/mentor/admin;
`ocr_engine` values still match the documented strings.

---

### Phase 4 — Frontend data layer and bundle

**Goal:** stop blanking the screen on navigation and cut shipped JS.

| ID | Task | Files | Effort | Risk | Acceptance |
|---|---|---|---|---|---|
| P4.1 | Adopt SWR (or TanStack Query) behind `lib/api.js`; define cache keys per resource; dedupe in-flight requests | `frontend/lib/api.js`, `frontend/package.json` | M | M | Two components requesting the same key issue one network call |
| P4.2 | Add route-level `loading.js` + section skeletons; remove the full-screen `AppShell` gate for authenticated routes | `frontend/app/**/loading.js`, `components/AppShell.js` | M | M | Shell paints immediately; no "Loading Saarthi..." on internal navigation |
| P4.3 | Replace `framer-motion` in shell/sidebar/topnav/metric cards with CSS transitions; keep it only where it adds value | 26 import sites (survey first) | L | M | No visual regressions in Playwright screenshots; bundle delta recorded |
| P4.4 | `next.config.mjs`: `optimizePackageImports` for `lucide-react`/Radix; explicit image config; verify `compress` | `frontend/next.config.mjs` | S | L | First-load JS −25% on the heaviest route |
| P4.5 | Pilot server-rendering on `/admin` and `/dashboard` (RSC + route handler for initial data), keep client for interactivity | those routes + a data helper | L | H | TTFB/first paint improved; auth still correct via cookies or a documented compromise |
| P4.6 | Remove the 4 dead CSS modules per `frontend/AGENTS.md` after confirming zero imports | `components/Sidebar.module.css`, `app/*/page.module.css` | S | L | `grep` for `import.*module.css` returns nothing; build clean |
| P4.7 | Bundle budget check: record per-route sizes; fail the phase if the heaviest route grows | `docs/PERF_LOG.md` | S | L | Before/after table committed |

**Phase gate:** lint + build + full Playwright green; Lighthouse ≥ 90 performance on the
two pilot pages (local, throttled); no dead-CSS imports.

---

### Phase 5 — RAG and chat

**Goal:** repeated questions are cheap; retrieval failures are visible; no fake streaming.

| ID | Task | Files | Effort | Risk | Acceptance |
|---|---|---|---|---|---|
| P5.1 | Cache `rag_service.query` in Redis: normalised question + category key, TTL 1 h; bypass for doc-context calls | `app/services/knowledge/rag_service.py` | M | M | Second identical query ≤ 50 ms; cache invalidated on KB create/update/delete |
| P5.2 | Replace `except Exception: pass` with structured logging, a counter, and a surfaced status in `/chat/health` | `rag_service.py`, `chat.py` | S | L | Forced Chroma failure is logged and reflected in health, not silent |
| P5.3 | Slim `_fetch_document_context`: select only `document_type`; delete the unused user query and positional column access | `rag_service.py` | S | L | Same output; one query; no `r[8]` indexing |
| P5.4 | Batch embeddings: one `/api/embed` request per list instead of per text | `ollama_service.py` | S | L | 10 texts → 1 HTTP call; vectors identical |
| P5.5 | Warm the embedding model in a background startup task (non-blocking, retried) | `app/main.py`, `vector_store.py` | S | L | First user query is warm; boot time unchanged |
| P5.6 | Implement token streaming, or remove the `stream` flag and the misleading SSE path | `chat.py`, `frontend/lib/api.js`, chat page | M | M | Either real chunks arrive progressively, or the flag is gone from API + UI |
| P5.7 | Chat benchmark: cold vs warm vs cached p50/p95, plus fallback rate | `perf_probe.py --suite chat` | S | L | Numbers recorded; cached path meets target |

**Phase gate:** agent suites + `test_agents.py` green; chat flows for student and admin;
KB CRUD invalidates the cache.

---

### Phase 6 — Production hardening and full regression

**Goal:** prove the app is faster *and* still correct; make production config safe.

| ID | Task | Files | Effort | Risk | Acceptance |
|---|---|---|---|---|---|
| P6.1 | Run with multiple workers; remove/replace any remaining process-local state (rate limit, caches); document the in-process job worker as requiring a single worker until a broker is added | `backend/deployment/*`, docs | M | M | 2-worker smoke passes; limits enforced across workers; single-worker constraint written down |
| P6.2 | Wire Sentry (`SENTRY_DSN`, env-gated) + structured JSON logs; scrub tokens/passwords | `app/main.py`, `logging` config | M | L | Sentry disabled locally; one test event captured in staging |
| P6.3 | k6 (or Locust) scenarios: dashboard, lists, upload, chat; define p95 thresholds in the script | `backend/scripts/load/` (new) | M | M | Script runs; thresholds documented next to targets |
| P6.4 | Security pass over changed surfaces: CSRF origin rules, rate limits, auth cache absence, file serving authorization | middleware + routers | M | M | Checklist in tracker signed off; no new bypass |
| P6.5 | Full app regression: Playwright all projects + backend suites + legacy scripts + role × page matrix | — | L | L | All green; matrix committed |
| P6.6 | Fresh-clone bootstrap: follow `README`/`QUICKSTART` on a clean DB + venv; fix drift | docs + scripts | M | M | A new machine reaches a working app without tribal knowledge |
| P6.7 | Final report: before/after for every target in §5; update `AGENTS.md`, `README`, and `docs/PERF_LOG.md` | docs | M | L | Report committed; stale claims removed |

**Phase gate (final):** every §5 target met or explicitly waived with a reason; full
regression green; tag `optimization-complete`.

---

## 7. Out of scope

- Multi-tenancy work (`docs/MULTI_TENANT_ISOLATION.md`).
- Replacing Chroma with another vector DB.
- New product features or UI redesign.
- Upgrading pinned dependencies (protobuf/Paddle/pydantic pins are load-bearing).
- Migrating auth off `localStorage` (security work; revisit after P4.5).

---

## 8. Risks and mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| The 113-file pending tree conflicts with perf work | High | P0.1 blocks everything until resolved |
| Removing the per-request commit breaks a write path that relied on it | Medium | P1.4 audits every `await session.commit()`; full CRUD matrix per role |
| Async OCR changes the client contract | Medium | P3.3 ships 202 + job status; P3.7 keeps a sync debug path |
| Redis is not available in dev | Medium | P2.5 cache service degrades to no-op; limiter falls back to memory |
| Caching serves stale dashboards after a mutation | Medium | P2.6 explicit invalidation list + TTL; test each mutation |
| `optimizePackageImports` breaks a Radix import | Low | Build + Playwright gate on the same commit |
| Multi-worker mode exposes other process-local state | Medium | P6.1 includes a grep audit for module-level mutable state |
| OneDrive file-watcher flakiness masks a real failure | Medium | Touch/restart rule in §2, item 10 |

---

## Appendix A — Final regression matrix

For each role, verify login → dashboard → one list → one detail → one write → logout.

| Role | Dashboard | List | Detail | Write | Notes |
|---|---|---|---|---|---|
| student | `/dashboard` | `/documents`, `/tasks` | document preview | upload | |
| mentor | `/mentor` | `/mentor/students`, `/mentor/tickets` | student detail | note + review | two-step verification must not regress |
| department_coordinator | `/coordinator` | `/coordinator/students` | student detail | status update | |
| admin | `/admin` | `/admin/applications`, `/admin/documents` | application detail | verify/reject | only admin sets `VERIFIED` |
| system_admin | `/system-admin` | `/system-admin/users` | user detail | role change | audit row written |

## Appendix B — Command cheat sheet

```powershell
# Backend
cd backend
ruff check app/routers/admin.py app/services/knowledge/vector_store.py
uv run pytest test_admin_router.py test_sysadmin_router.py -v
python test_agents.py -v
python test_pymupdf_capability.py
python -c "import app.main; print('import ok')"
python scripts/perf_probe.py --suite dashboard --iterations 20

# Frontend
cd frontend
npm run lint
npm run build
npx playwright test
npx playwright test tests/<spec>.spec.js

# Git (one task)
git add <files> plan.md tracker.md   # tracker only if status changed
git commit -m "perf(P1.1): lazy-init PaddleOCR on first use"
git push origin main
```
