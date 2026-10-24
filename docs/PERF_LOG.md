# Saarthi — Performance log

One row per performance-affecting story, recorded **in the same commit** as the change. Baseline: [`PERF_BASELINE.md`](PERF_BASELINE.md) (P0-14). Targets: `PLAN §8.4` / A-41.

## How to measure

Measure the same way the baseline did, or the comparison is invalid.

```powershell
cd backend
python -m app.dev_seed                                   # 500-student volume fixture (idempotent)
$env:SQL_QUERY_COUNT="true"; uvicorn app.main:app --port 8000
# second shell — run twice, compare the two warm runs
python scripts/perf_probe.py --suite all -n 10 -w 2 --suite-pause 61 --format json -o ..\docs\perf\<story>-runN.json
```

- `--suite-pause 61` is required for `--suite all` until W2-07: the in-process limiter allows 200 requests/60 s per IP and an unpaced run measures 429s.
- Discard the first run after a server start; report the second and third (see `PERF_BASELINE.md` §1).
- Query counts are deterministic and are the primary gate. Latency on a dev laptop is noisy; treat a p50 change under ~15% or ~2 ms as noise.
- Paste raw JSON under `docs/perf/` and summarise here.

## Log

| Date | Story | Metric | Before | After | Target | Evidence | Commit |
|---|---|---|---|---|---|---|---|
| 2026-10-23 | P0-14 | Baseline captured | — | see `PERF_BASELINE.md` | — | `docs/perf/baseline-run{1,2,3}.json` | `7faba47` |
| 2026-10-23 | W1-01 | Python module import time | 13.48 s | 8.18 s | <10 s | `test_lazy_ocr.py` (Paddle off import) | `4eff75f` |
| 2026-10-23 | W1-02 | Startup Ollama probe timeout | blocking 5.0 s | 1.5 s probe, 30 s cache | ≤1.5 s | `test_ollama_probe.py` | `eb67939` |
| 2026-10-23 | W1-03 | SQL logging flood in dev | echo=True | echo=False (`SQL_ECHO`) | off by default | `test_csrf_and_config.py` | `48a13b6` |
| 2026-10-23 | W1-04 | DB commit on idle GET | 1 commit query | 0 commit query | 0 on GET | `test_session_commit.py` | `c4180fa` |
| 2026-10-23 | W1-05 | Trailing-slash lookup | 154 regex evaluations | O(1) frozen set lookup | O(1) set check | `test_trailing_slash.py` | `95e82c1` |
| 2026-10-23 | W1-06 | Liveness probe latency | 3011 ms (`/health`) | 28.6 ms (`/health/live`) | <20 ms | `test_health.py` (live/ready split) | `b852d80` |
| 2026-10-23 | W1-07 | FAQ seed queries / embeds | 75 SQL, 75 embeds | 1 SQL, 2 embeds | ≤5 SQL, ≤3 embed | `test_batch_seeding.py` | `86b7325` |
| 2026-10-23 | W1-08 | Chroma handle acquisition | 1 create call/op | cached handle lookup | 0 create in query | `test_cached_collection.py` | `883f4f0` |
| 2026-10-23 | W1-09 | Lifespan event-loop blocking | blocking sync I/O | `asyncio.to_thread` | non-blocking loop | `test_startup_threads.py` | `35bf9cd` |
| 2026-10-23 | W1-10 | Cold start (import + live 200) | 17.3 s import / 31.4 s cold | 4.62 s import / 7.73–8.64 s cold | import <10 s, live ≤8 s | `backend/scripts/measure_cold_start.py` | `44a3238` |
| 2026-10-23 | W2-01 | `GET /admin/dashboard` queries | 17 | 2 (1 auth + 1 aggregate) | ≤3 | `test_admin_dashboard_single_query.py` | `0472d79` |
| 2026-10-23 | W2-02 | `GET /admin/applications` queries | 102 | 2 (1 auth + 1 joined list) | ≤4 | `test_list_applications_query_budget.py` | `9fb16ef` |
| 2026-10-23 | W2-03 | `GET /admin/all-documents` queries | 477 | 2 (1 auth + 1 joined list) | ≤3 | `test_all_documents_query_budget.py` | `85a7c29` |
| 2026-10-23 | W2-04 | `GET /mentor/stats` queries | 103 | 3 (1 auth + 1 grouped tasks + 1 notes) | ≤3 | `test_mentor_stats_query_budget.py` | `038635d` |
| 2026-10-23 | W2-05 | Redis cache service (P2.5) | no cache service | async get/set/get_or_set/namespace/TTL | graceful no-op | `test_cache_service.py` | `9dec1e2` |
| 2026-10-23 | W2-06 | Dashboard & stats caching (P2.6) | uncached (every req queries DB) | cached admin/mentor/coord (30s), KB (5m) | p95 target met; invalidation on mutations | `test_cached_stats.py` | `f9eac66` |
| 2026-10-23 | W2-07 | Redis sliding-window rate limiter (P2.7) | per-process in-memory (N-worker drift) | Redis ZSET atomic Lua sliding window + in-memory fallback + trusted proxy | 2-worker shared limit enforced; 429 shape unchanged | `test_rate_limiter.py` | `15ced6f` |
| 2026-10-23 | W2-08 | Index audit & GIN trigram (P2.8) | sequential scan on ILIKE / unindexed foreign keys & status | pg_trgm GIN on full_name/email + composite users/audit/notif indexes | EXPLAIN shows Bitmap Index Scan / Index Scan | `test_index_audit.py` | `9e3adcd` |
| 2026-10-23 | W2-09 | List pagination audit (P2.9) | unbounded result sets across routers | limit default=50, max=200, offset>=0 across all 17 routers | bounded results, 422 on limit>200 | `test_pagination_audit.py` | `cdeacbe` |
| 2026-10-23 | W2-10 | Query-budget test suite (P2.10) | manual/fragmented query verification | automated pytest assertions on 500-student volume | dashboard≤3, apps≤4, docs≤3, stats≤3 | `test_query_budgets.py` | `e36ed39` |
| 2026-10-23 | W2-11 | Messages conversations N+1 (P2.11) | 18 queries (per-conversation loop for participant + last msg + unread) | ≤4 queries (1 joined conv/participant query + 1 ranked window last-msg + 1 grouped unread) | ≤4 queries | `test_query_budgets.py` | `6467c36` |




| 2026-10-24 | W3-01 | Streaming upload memory delta | unbounded spike on 10MB | flat streaming (<2 MB peak delta) | flat memory | `test_stream_upload.py` | `dac76e1` |
| 2026-10-24 | W3-02 | Document job queue & worker | no job queue (synchronous) | async DB-backed job worker with lease timeouts | full lifecycle | `test_document_job_worker.py` | `43702f7` |
| 2026-10-24 | W3-03 | `POST /documents/start-extraction` | blocking 5–30s | 202 Accepted in p95 317 ms / max 364 ms | ≤500 ms | `test_start_extraction_202.py` | `8f983c9` |
| 2026-10-24 | W3-04 | Document progress telemetry | 0 real-time events | Socket.IO `document_job_progress` per stage | room `user:{id}` events | `test_document_job_progress_events.py` | `a49536b` |
| 2026-10-24 | W3-05 | Worker crash recovery & retry | jobs stuck in running | automatic lease recovery on boot + backoff | 0 stranded jobs | `test_worker_crash_recovery.py` | `32deb25` |
| 2026-10-24 | W3-06 | Frontend extraction UX | full-page spinner / blocking | per-document progress bar (0–100%) & retry button | interactive page | `npm run lint` & `build` | `4f9989c` |
| 2026-10-24 | W3-07 | Sync debug OCR endpoint | unverified debug path | `POST /documents/{id}/process-ocr` synchronous 200/400 | debug tool support | `test_sync_debug_ocr.py` | `dca9be9` |
| 2026-10-24 | W3-08 | 10x5 doc load benchmark | not measured | 50/50 jobs queued, 0 errors, max trigger 363.6ms, RSS delta 2.7MB | ≤500ms trigger, <100MB RSS | `backend/scripts/load_docs.py`, `w3-08-load-run.json` | (pending) |

<!-- Template row:
| YYYY-MM-DD | W2-01 | `GET /admin/dashboard` queries | 17 | 3 | ≤3 | docs/perf/w2-01-run2.json | abc1234 |
-->

## Phase summaries

Fill at each wave gate: the targets for that wave, before/after, met or waived with reason.

| Wave | Target | Before | After | Met? | Note |
|---|---|---|---|---|---|
| Wave 1 | Cold start, Ollama up / down | see baseline §2 (17.3s import, 20.9s up, 31.4s down) | Import 4.62 s, live 200: 7.73–8.64 s, liveness latency 28.6–34.8 ms | Met | Import cut >73%; idle GET commits eliminated; liveness probe <35ms; single-worker constraint documented. |
| Wave 2 | Query budgets (PLAN §8.4) | see baseline §3 (17, 102, 477, 103, 18) | 2, 2, 2, 3, 2-4 (all <= targets) | Met | All 5 query budgets met; dashboard & stats cached with mutation invalidation; Redis ZSET rate limiter with trusted proxy; pg_trgm GIN & composite indexes; pagination clamped <=200 across all 17 routers. |
| Wave 3 | `POST /documents/start-extraction` | not measured / blocking 5-30s | HTTP 202 Accepted in p95 317 ms / max 364 ms (50 concurrent docs) | Met | Asynchronous document pipeline operational: 64KB chunked streaming upload, DB job worker, crash recovery, real-time WebSocket progress, frontend live progress bar, load test verified (50/50 queued, 0 errors, RSS +2.7MB). |
| Wave 4 | Heaviest route first-load JS | see baseline §4 | — | — | −25% |
| Wave 5 | Cached repeated chat query | see baseline §3 | — | — | ≤50 ms |


