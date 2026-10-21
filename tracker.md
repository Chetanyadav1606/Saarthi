# Saarthi — Optimization Tracker

Companion to [`plan.md`](./plan.md). Update this file **in the same commit** as the code it describes.

**Started:** 2026-10-21
**Current phase:** Phase 0 — Baseline and preflight
**Current task:** P0.1 — resolve branch/working-tree state
**Branch of record:** `main` *(currently `working-ocr` — see Decision Log D-001)*

---

## Status legend

| Symbol | Meaning |
|---|---|
| `[ ]` | Not started |
| `[~]` | In progress |
| `[x]` | Done — committed, pushed, tests green |
| `[!]` | Blocked — see Blockers |
| `[-]` | Dropped / deferred — reason recorded |

A task is `[x]` only when all four are true: code merged, task tests pass, committed, pushed.

---

## Decision log

| ID | Date | Decision | Rationale | Owner |
|---|---|---|---|---|
| D-001 | 2026-10-21 | **Pending** — how to reconcile 113 pending entries on `working-ocr` with pushes to `main` (plan §3, options A/B/C) | Revert-on-failure is impossible on a dirty tree | — |
| D-002 | 2026-10-21 | Work on `main` directly, one commit per task | Matches the stated workflow | — |
| D-003 | — | — | — | — |

---

## Blockers

| ID | Blocked task | Description | Unblock condition |
|---|---|---|---|
| B-001 | P0.1 → everything | Uncommitted tree on `working-ocr` | Decision D-001 recorded and applied |

---

## Phase 0 — Baseline and preflight

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P0.1 | Resolve branch + working tree | `[ ]` | — | `git status --porcelain` output saved below |
| P0.2 | `scripts/perf_probe.py` | `[ ]` | — | sample output pasted |
| P0.3 | Dev SQL query counter | `[ ]` | — | log line showing `queries=N` |
| P0.4 | Capture baseline → `docs/PERF_BASELINE.md` | `[ ]` | — | file linked |
| P0.5 | `docs/PERF_LOG.md` template | `[ ]` | — | file linked |

**P0.1 preflight evidence**

```
$ git branch --show-current
working-ocr

$ git status --porcelain | Measure-Object -Line
113
```

<details>
<summary>Phase 0 gate</summary>

- [ ] Baseline reproduced twice within 10% variance
- [ ] Probe script committed and documented
- [ ] `docs/PERF_BASELINE.md` reviewed
- [ ] Gate tagged: `phase-0-complete`

</details>

---

## Phase 1 — Startup and per-request quick wins

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P1.1 | Lazy-init PaddleOCR | `[ ]` | — | import time before/after; OCR fixture run |
| P1.2 | Async/cached Ollama probe | `[ ]` | — | boot with Ollama down |
| P1.3 | `SQL_ECHO` off by default | `[ ]` | — | log excerpt |
| P1.4 | Commit only on mutations | `[ ]` | — | pytest + CRUD matrix |
| P1.5 | O(1) trailing-slash lookup | `[ ]` | — | both slash forms 200 |
| P1.6 | Fix `redis_client` import | `[ ]` | — | `/health` payload |
| P1.7 | Fix unbound `doc_count` | `[ ]` | — | simulated failure log |
| P1.8 | `health/live` + `health/ready` | `[ ]` | — | timings |
| P1.9 | Batch startup seeding | `[ ]` | — | query/embed counts |
| P1.10 | Cache Chroma collection handle | `[ ]` | — | query path trace |
| P1.11 | OpenAPI/route-build caching | `[-]` | — | Dropped — revisit only if P0.4 shows it matters |

**Phase result**

| Metric | Before | After | Target |
|---|---|---|---|
| Cold start, Ollama up | — | — | ≤ 5 s |
| Cold start, Ollama down | — | — | ≤ 8 s |
| Cold start import (Python) | — | — | — |
| DB queries per GET (idle) | — | — | ≤ 1 |

<details>
<summary>Phase 1 gate</summary>

- [ ] `uv run pytest test_admin_router.py test_sysadmin_router.py -v`
- [ ] `python test_agents.py -v`
- [ ] `python test_pymupdf_capability.py`
- [ ] `python -c "import app.main"`
- [ ] `cd frontend && npm run lint && npm run build`
- [ ] Role smoke: student, mentor, coordinator, admin, system_admin
- [ ] Probe suite re-run recorded above
- [ ] Tag `phase-1-complete`

</details>

---

## Phase 2 — Database queries and caching

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P2.1 | Admin dashboard → 1 aggregate query | `[ ]` | — | query count 16 → ? ; JSON diff |
| P2.2 | `list_applications` N+1 | `[ ]` | — | 101 → ? |
| P2.3 | `admin_list_all_documents` N+1 | `[ ]` | — | 501 → ? |
| P2.4 | `mentor_stats` N+1 | `[ ]` | — | 1+N+1 → ? |
| P2.5 | `cache_service.py` | `[ ]` | — | unit tests; Redis-down fallback |
| P2.6 | Cache stats endpoints + invalidation | `[ ]` | — | p95; mutation invalidation test |
| P2.7 | Redis rate limiter | `[ ]` | — | 2-worker test; 429 shape |
| P2.8 | `pg_trgm` / index audit | `[ ]` | — | `EXPLAIN` output |
| P2.9 | Pagination audit | `[ ]` | — | endpoint list with limits |
| P2.10 | Query-budget regression test | `[ ]` | — | test output |

**Phase result**

| Endpoint | Queries before | Queries after | p95 before | p95 after |
|---|---|---|---|---|
| `/admin/dashboard` | 16 | — | — | — |
| `/admin/applications?limit=50` | 101 | — | — | — |
| `/admin/all-documents?limit=500` | 501 | — | — | — |
| `/mentor/stats` | 1+N+1 | — | — | — |

<details>
<summary>Phase 2 gate</summary>

- [ ] All query targets met (plan §5)
- [ ] Cache invalidation verified for every mutation that touches cached stats
- [ ] Frontend dashboards and lists render correct numbers
- [ ] Backend suites + `npm run build` green
- [ ] Probe suite re-run recorded above
- [ ] Tag `phase-2-complete`

</details>

---

## Phase 3 — Asynchronous document pipeline

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P3.1 | Streaming upload + threaded PIL checks | `[ ]` | — | memory profile on 25 MB file |
| P3.2 | Job model + worker + migration | `[ ]` | — | worker lifecycle tests |
| P3.3 | `/documents/extract` → 202 + worker | `[ ]` | — | response time; terminal state |
| P3.4 | Progress fields + Socket.IO events | `[ ]` | — | event log + DB state |
| P3.5 | Crash recovery + retry/backoff | `[ ]` | — | kill/restart test |
| P3.6 | Documents page progress UI | `[ ]` | — | 5-file manual test |
| P3.7 | Sync debug endpoint behind flag | `[ ]` | — | extraction tests green |
| P3.8 | 10×5-doc load test | `[ ]` | — | queue depth, p95, memory |

**Phase result**

| Metric | Before | After | Target |
|---|---|---|---|
| `POST /documents/extract` response | — | — | ≤ 500 ms |
| 5-doc upload wall clock | — | — | page stays interactive |
| Worker time-to-complete p95 | — | — | record |
| `ocr_engine` values correct | — | — | 3 documented strings |

<details>
<summary>Phase 3 gate</summary>

- [ ] Upload → extract → mentor review → admin verify, end to end
- [ ] Two-step verification unchanged (mentor accept does not set `VERIFIED`)
- [ ] Tier order unchanged (Tier 0 → 1 → 2)
- [ ] `python test_pymupdf_capability.py` green
- [ ] Playwright documents flow green
- [ ] Tag `phase-3-complete`

</details>

---

## Phase 4 — Frontend data layer and bundle

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P4.1 | SWR/TanStack Query in `lib/api.js` | `[ ]` | — | duplicate-request count |
| P4.2 | `loading.js` + skeletons, remove full-screen gate | `[ ]` | — | first paint timing |
| P4.3 | Replace framer-motion in shell/nav/cards | `[ ]` | — | screenshot diff; bundle delta |
| P4.4 | `optimizePackageImports` + image config | `[ ]` | — | route size table |
| P4.5 | Pilot RSC on `/admin` + `/dashboard` | `[ ]` | — | TTFB/first paint |
| P4.6 | Remove dead CSS modules | `[ ]` | — | `grep import.*module.css` |
| P4.7 | Bundle budget check | `[ ]` | — | before/after table |

**Phase result**

| Route | First-load JS before | After | FMP before | After |
|---|---|---|---|---|
| `/admin` | — | — | — | — |
| `/dashboard` | — | — | — | — |
| `/documents` | — | — | — | — |

<details>
<summary>Phase 4 gate</summary>

- [ ] `npm run lint`
- [ ] `npm run build`
- [ ] `npx playwright test` (full)
- [ ] Lighthouse ≥ 90 performance on both pilots (local, throttled)
- [ ] No dead-CSS imports remain
- [ ] Tag `phase-4-complete`

</details>

---

## Phase 5 — RAG and chat

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P5.1 | Redis query cache + KB invalidation | `[ ]` | — | cold vs cached p50 |
| P5.2 | Replace `except: pass` with logging + metrics | `[ ]` | — | forced-failure log |
| P5.3 | Slim `_fetch_document_context` | `[ ]` | — | query count + output diff |
| P5.4 | Batch embeddings | `[ ]` | — | HTTP call count |
| P5.5 | Background embedding warm-up | `[ ]` | — | first-query latency |
| P5.6 | Real streaming or remove flag | `[ ]` | — | UI behaviour |
| P5.7 | Chat benchmark | `[ ]` | — | numbers table |

**Phase result**

| Scenario | p50 | p95 | Notes |
|---|---|---|---|
| Cold embed | — | — | — |
| Warm, uncached | — | — | — |
| Warm, cached | — | — | target ≤ 50 ms |
| Fallback rate | — | — | % of queries |

<details>
<summary>Phase 5 gate</summary>

- [ ] `python test_agents.py -v`
- [ ] Agent routing matrix spot-check (greeting/faq/task/admission/document/escalation)
- [ ] KB create/update/delete invalidates cache
- [ ] Chat page works for student and admin
- [ ] Tag `phase-5-complete`

</details>

---

## Phase 6 — Production hardening and full regression

| ID | Task | Status | Commit | Tests / evidence |
|---|---|---|---|---|
| P6.1 | Multi-worker mode + process-local state audit | `[ ]` | — | 2-worker smoke |
| P6.2 | Sentry + structured logs | `[ ]` | — | staging test event |
| P6.3 | k6/Locust scenarios + thresholds | `[ ]` | — | run summary |
| P6.4 | Security pass on changed surfaces | `[ ]` | — | checklist below |
| P6.5 | Full app regression | `[ ]` | — | matrix below |
| P6.6 | Fresh-clone bootstrap | `[ ]` | — | clean-machine log |
| P6.7 | Final report + docs update | `[ ]` | — | `docs/PERF_LOG.md` |

**P6.4 security checklist**

- [ ] CSRF: origin rules unchanged or stricter
- [ ] Rate limits: shared across workers; 429 payload unchanged
- [ ] Auth: no user/permission data cached without invalidation
- [ ] File serving: student access check intact on every download path
- [ ] New job endpoints: owner check (a user cannot read another user's job)
- [ ] No secrets in logs (Sentry scrub verified)

<details>
<summary>Phase 6 / final gate</summary>

- [ ] Every §5 target met or waived with a written reason
- [ ] Backend suites green
- [ ] `python test_agents.py -v` green
- [ ] `python test_pymupdf_capability.py` green
- [ ] Full Playwright green
- [ ] Role × page matrix complete (Appendix A)
- [ ] Load test thresholds met
- [ ] `AGENTS.md` / `README` / `docs/PERF_LOG.md` updated
- [ ] Tag `optimization-complete`

</details>

---

## Appendix A — Role × page regression matrix

Mark each cell `PASS` / `FAIL` / `N/A` with the date.

| Role | Dashboard | List | Detail | Write |
|---|---|---|---|---|
| student | — | — | — | — |
| mentor | — | — | — | — |
| department_coordinator | — | — | — | — |
| admin | — | — | — | — |
| system_admin | — | — | — | — |

---

## Commit log (one row per task)

| Task | Commit | Message | Pushed | Date |
|---|---|---|---|---|
| — | — | — | — | — |

---

## Session log

| Date | What happened | Next |
|---|---|---|
| 2026-10-21 | Plan and tracker created. No code changed. | P0.1 — choose branch strategy (D-001) |
