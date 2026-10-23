# Saarthi — Performance baseline (P0-14)

Captured 2026-10-23 on `perf/optimization` at `6350387` + P0-14 working tree. Every later wave is compared against these numbers using the method in [`PERF_LOG.md`](PERF_LOG.md). Raw data: [`docs/perf/`](perf/).

## 0. Conditions

| | |
|---|---|
| Machine | Developer laptop, Windows 11 Pro, repo on OneDrive; Python 3.11 venv, Node via `npm start` |
| Backend | `uvicorn app.main:app --port 8000`, single worker, `SQL_QUERY_COUNT=true`, SQL echo **on** (current default; W1-03) |
| Dependencies | PostgreSQL local ✔ · Ollama ✔ (`nomic-embed-text`, `glm-ocr:q8_0`, `qwen2.5:1.5b`, `qwen3-vl:4b`) · Chroma embedded, 72 docs ✔ · **Redis not running** |
| Data | `python -m app.dev_seed` (seed 42): 3 personas + 4 extra mentors, 500 volume students → 439 applications, 5 000 user tasks, 1 561 documents, 170 tickets; plus ~32 pre-existing dev users. The persona mentor has 100 assigned students. |
| Probe | `scripts/perf_probe.py --suite all -n 20 -w 2 --suite-pause 61` (runs 4–5); `-n 10` for runs 1–3 |

## 1. Reproducibility — query counts exact; latency re-scoped (TRACKER §4)

The story asks for the baseline to be reproduced twice within 10%.

| Signal | Result |
|---|---|
| SQL queries per request | **Identical on all 22 endpoints across all 5 runs.** Deterministic. |
| HTTP status | 200 on all 22 endpoints in runs 1–5 once suites were paced (an unpaced `--suite all` hit the 200 req/60 s limiter and recorded 429s). |
| p50 latency, runs 2 vs 3 (`-n 10`) | 9 / 22 endpoints within ±10% |
| p50 latency, runs 4 vs 5 (`-n 20`) | 11 / 22 endpoints within ±10% |

Run 1 after a server start is consistently slower (cold caches) and is discarded. Beyond that, the spread is machine noise. Run 3's `lists` suite was 1.5–10× slower than run 2, and in run 5 two `dashboard` endpoints jumped 5–7× (`/tasks/my-tasks` 14.9 → 113.4 ms). The code and data didn't change between runs. Two attempts were made; per the project rule, they were not retried further. **Decision (2026-10-23):** the reproducibility gate is exact query counts, and latency is recorded as two warm runs with their spread. Treat latency as indicative and compare it with the `PERF_LOG.md` noise rule.

## 2. Cold start

Time from spawning `uvicorn` to the first `200` on `GET /api/v1/health` (the probe itself takes ≥3 s; see §3).

| Scenario | Runs (s) | Median | Target (W1) |
|---|---|---|---|
| Ollama down | 22.2 · 42.7 · 40.6 · 18.9 | 31.4 | ≤ 8 s |
| Ollama up | 18.1 · 20.6 · 24.8 · 21.1 | 20.9 | ≤ 5 s |
| `python -c "import app.main"` alone | 22.8 · 17.3 · 16.3 | 17.3 | — |

Almost all cold start is **module import** (PaddleOCR and the model stack load at import, W1-01). Startup also runs Alembic, a `create_all` table-existence sweep (≈20 `pg_class` lookups echoed to the log), and the Ollama model check.

## 3. Endpoint latency and query counts

Runs 4 / 5, 20 timed iterations each after 2 warm-ups. **Bold** rows are the `PLAN §8.4` budgets.

| Suite | Method | Endpoint | Status | SQL | p50 ms (r4 / r5) | p95 ms (r4 / r5) | Δp50 |
|---|---|---|---|---|---|---|---|
| dashboard | GET | **`/api/v1/admin/dashboard`** | 200 | **17** | 20.0 / 18.1 | 34.6 / 20.8 | -9.5% |
| dashboard | GET | `/api/v1/admin/analytics` | 200 | 7 | 13.1 / 11.0 | 24.6 / 24.2 | -16.4% |
| dashboard | GET | **`/api/v1/mentor/stats`** (100 students) | 200 | **103** | 75.6 / 80.6 | 111.6 / 123.6 | +6.6% |
| dashboard | GET | `/api/v1/coordinator/dashboard` | 200 | 5 | 9.0 / 8.6 | 18.0 / 12.2 | -4.2% |
| dashboard | GET | `/api/v1/sysadmin/dashboard` | 200 | 5 | 10.6 / 11.5 | 18.3 / 17.4 | +8.6% |
| dashboard | GET | `/api/v1/tasks/my-tasks` | 200 | 7 | 14.9 / 113.4 | 23.4 / 473.8 | +661.7% |
| dashboard | GET | `/api/v1/notifications` | 200 | 3 | 7.8 / 46.6 | 23.1 / 127.5 | +501.2% |
| lists | GET | `/api/v1/admin/users?limit=50` | 200 | 2 | 7.6 / 7.0 | 8.8 / 8.2 | -7.7% |
| lists | GET | **`/api/v1/admin/applications?limit=50`** | 200 | **102** | 86.5 / 73.7 | 104.9 / 105.1 | -14.8% |
| lists | GET | **`/api/v1/admin/all-documents?limit=500`** | 200 | **477** | 376.9 / 295.0 | 561.9 / 393.5 | -21.7% |
| lists | GET | `/api/v1/documents/my-documents` | 200 | 2 | 6.9 / 6.7 | 9.5 / 8.5 | -2.9% |
| lists | GET | `/api/v1/tickets/my-tickets` | 200 | 3 | 8.0 / 6.7 | 9.1 / 10.4 | -15.5% |
| lists | GET | `/api/v1/tickets/` | 200 | 3 | 18.4 / 18.6 | 22.3 / 34.5 | +1.0% |
| lists | GET | **`/api/v1/messages/conversations`** | 200 | **18** | 20.5 / 20.7 | 24.7 / 41.5 | +0.8% |
| chat | GET | `/api/v1/chat/health` | 200 | 0 | 448.4 / 436.4 | 520.9 / 454.1 | -2.7% |
| chat | POST | `/api/v1/chat` (same question ×22) | 200 | 9 | 20.2 / 15.1 | 23.7 / 17.8 | -25.5% |
| docs | GET | `/api/v1/documents/my-documents` | 200 | 2 | 8.5 / 5.2 | 25.0 / 6.3 | -39.0% |
| docs | GET | `/api/v1/documents/checklist` | 200 | 2 | 7.1 / 5.2 | 8.1 / 7.1 | -26.6% |
| docs | GET | `/api/v1/knowledge/entries` | 200 | 2 | 10.8 / 7.6 | 15.6 / 12.2 | -29.6% |
| docs | GET | `/api/v1/knowledge/stats` | 200 | 2 | 234.7 / 181.6 | 389.6 / 229.3 | -22.6% |
| health | GET | `/api/v1/health` | 200 | 1 | 3011.2 / 3000.7 | 3030.0 / 3011.2 | -0.4% |
| health | GET | `/api/v1/chat/health` | 200 | 0 | 479.9 / 454.3 | 853.9 / 476.1 | -5.3% |

The measured counts differ from `PLAN §8.4`'s estimates. Wave 2 targets stay as written.

| Budget | PLAN said | Measured | Target |
|---|---|---|---|
| Admin dashboard | 16 | **17** | ≤ 3 |
| Applications, limit 50 | 101 | **102** | ≤ 4 |
| All documents, limit 500 | 501 | **477** (identity map dedups repeat students) | ≤ 3 |
| Mentor stats | 1+N+1 | **103** at N=100 | ≤ 3 |
| Messages conversations | ~2N+1 | **18** (student with few conversations) | ≤ 4 |

### Query count vs page size ([`perf/baseline-scaling.json`](perf/baseline-scaling.json))

| Endpoint | 10 | 50 | 200 / 500 | Shape |
|---|---|---|---|---|
| `/admin/applications?limit=` | 22 | 102 | 402 (200 is the cap) | 2N + 2 |
| `/admin/all-documents?limit=` | 11 | 49 | 477 (500) | ≈ N + 1 |
| `/mentor/stats` | — | — | 103 at 100 students | N + 3 |

### Observations for later waves

- **`/health` costs ≥3 s on every call.** The Redis probe hits the 3 s `HEALTH_PROBE_TIMEOUT_SECONDS` instead of failing fast when Redis is absent, so overall status is `degraded` even with every other dependency healthy (W1-06).
- `/chat/health` costs ~450 ms per call with no DB work (Ollama + Chroma round-trips; W5).
- `/knowledge/stats` costs ~180–230 ms for 2 queries, so the time goes on the Chroma call, not SQL (W1-08).
- A repeated chat question costs ~15–20 ms because the agent is deterministic. The W5 "cached ≤50 ms" target is already met; W5-01 should measure a *new* question.
- Through the Next proxy, `GET /admin/dashboard` takes 103–216 ms in the browser versus ~18 ms direct (§5). It runs concurrently with 4 other calls in a single worker.

## 4. Frontend first-load JS ([`perf/baseline-route-js.json`](perf/baseline-route-js.json))

Next 16 + Turbopack no longer prints route sizes, so the sizes are computed from the `<script>` chunks in each prerendered `.next/server/app/**/*.html` (raw / gzip-9). Covers 40 static routes; the 2 dynamic routes (`/admin/applications/[id]`, `/mentor/students/[id]`) are not prerendered and are not included.

| Route | Chunks | Raw KB | Gzip KB |
|---|---|---|---|
| `/tickets` (heaviest) | 15 | 962.0 | 294.4 |
| `/system-admin/users` | 15 | 954.4 | 292.8 |
| `/admin/mentors` | 15 | 950.8 | 292.0 |
| `/mentor/notes` | 15 | 949.1 | 291.7 |
| `/documents` | 15 | 931.0 | 282.4 |
| `/admin` | 13 | 870.0 | 263.9 |
| `/dashboard` | 13 | 874.4 | 265.8 |
| `/login` | 12 | 824.9 | 252.0 |
| `/forgot-password` (lightest) | 12 | 821.9 | 251.1 |

All routes fall within 821–962 KB raw. The shared framework/shell is ~820 KB, so route code adds ≤140 KB. The W4 target of −25% therefore means cutting the shared shell (framer-motion, icon packs), not individual pages.

## 5. Lighthouse and waterfall

**Lighthouse 13.5.0**, default mobile emulation and simulated throttling. The run used a real logged-in session: a Chrome profile with a JWT from `/auth/login` and `--disable-storage-reset`. The final URL stayed on the target page, with no redirect to `/login`.

| Page | Run | Perf | FCP | LCP | TBT | CLS | SI |
|---|---|---|---|---|---|---|---|
| `/admin` (admin) | 1 | 99 | 0.7 s | 1.6 s | 100 ms | 0 | 1.1 s |
| `/admin` (admin) | 2 | 100 | 0.7 s | 1.0 s | 30 ms | 0 | 0.9 s |
| `/dashboard` (student) | 1 | 100 | 0.7 s | 1.6 s | 50 ms | 0 | 1.0 s |
| `/dashboard` (student) | 2 | 99 | 0.7 s | 1.1 s | 100 ms | 0 | 1.2 s |

The W4 Lighthouse target (≥90) is already met locally. Wave 4's measurable goals are therefore JS weight (§4) and data-ready time (below), not the Lighthouse score.

**Browser waterfall.** Playwright with installed Chrome, same real-login method, 3 cold contexts each ([`perf/baseline-waterfall-*.json`](perf/)).

| Page | TTFB | FCP | DCL | Load | Last API response | Network idle | JS files | API calls |
|---|---|---|---|---|---|---|---|---|
| `/admin` | 4–44 ms | 208–344 ms | 181–285 ms | 285–445 ms | 495–673 ms | 1.16–1.58 s | 28 | 5 |
| `/dashboard` | 4–68 ms | 244–320 ms | 216–275 ms | 297–337 ms | 415–615 ms | 1.03–1.36 s | 26 | 4 |

API calls start only after hydration (271–415 ms) and all fire in parallel: `/admin` calls `admin/dashboard`, `messages/unread-count`, `admin/verification-queue-count`, `notifications/unread-count` and `notifications?page=1`. `/dashboard` calls `admission/application`, `messages/unread-count`, `notifications/unread-count` and `notifications?page=1`. The unread-count/notification trio appears on every page through the shell.

## 6. Not captured

| Item | Why | Where it lands |
|---|---|---|
| `POST /documents/start-extraction` latency | Needs a real upload + OCR fixture; volume documents are metadata-only | W3-08 / W3 gate |
| Cold start with Redis up | Redis not installed locally | W1-10 |
| Dynamic-route JS size | Not prerendered | W4-07 |
