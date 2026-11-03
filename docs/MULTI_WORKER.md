# Saarthi — Multi-Worker Mode & Clustered Architecture

> Architectural specification, process-local state audit, and clustered deployment guidelines for the Saarthi platform.

---

## 1. Overview & Current Topology

Saarthi is built as an asynchronous FastAPI application serving REST endpoints, asynchronous document extraction pipelines, LangGraph deterministic agents, and real-time Socket.IO events.

In local development and baseline testing, Saarthi runs as a single worker process (`uvicorn app.main:app --workers 1`). This document outlines the process-local state audit, shared state mechanisms implemented across waves, and the production topology required to scale across multiple worker processes.

```mermaid
graph TD
    Client["Client Browsers / Next.js Frontend"]
    LB["Load Balancer / Reverse Proxy (Nginx)"]
    
    subgraph "Application Clustered Tier"
        W1["Worker 1 (Uvicorn / FastAPI)"]
        W2["Worker 2 (Uvicorn / FastAPI)"]
        W3["Worker N (Uvicorn / FastAPI)"]
    end
    
    subgraph "Distributed State Tier"
        PG[(PostgreSQL 15 + PgBouncer)]
        RD[(Redis 7 Cache & Limiter)]
        VS[(ChromaDB Server / Qdrant)]
    end
    
    Client --> LB
    LB -->|ip_hash / sticky for Socket.IO| W1
    LB -->|round_robin for REST| W2
    LB --> W3
    
    W1 --> PG
    W2 --> PG
    W3 --> PG
    
    W1 --> RD
    W2 --> RD
    W3 --> RD
    
    W1 --> VS
    W2 --> VS
    W3 --> VS
```

---

## 2. Process-Local State Audit

A comprehensive audit of platform state was conducted to identify any in-process state that could drift or cause race conditions in a multi-worker cluster:

| Subsystem | State Mechanism | Multi-Worker Status | Resolution / Architecture |
|---|---|---|---|
| **Rate Limiter** | Sliding window IP request logs | **Multi-Worker Safe** | Implemented in **W2-07**: `RateLimitMiddleware` uses atomic Redis Lua script (`LUA_SLIDING_WINDOW` with `ZREMRANGEBYSCORE` & `ZADD`). All workers share the identical window counters. In-memory `TTLCache` serves only as a circuit-breaker fallback during Redis outages. |
| **Response Caching** | Dashboard, stats, and query cache | **Multi-Worker Safe** | Implemented in **W2-05 / W2-06**: `CacheService` stores serialized JSON in Redis with shared TTLs and explicit mutation invalidations (`invalidate_prefix`). All workers share the same cached responses and observe invalidations immediately. |
| **Document Extraction Jobs** | Job queue, leases, status tracking | **Multi-Worker Safe** | Implemented in **W3-02 / W3-05**: `DocumentJobWorker` coordinates via database leasing on `DocumentJob` table (`status=RUNNING`, `lease_until=now + 60s`). When Worker 1 leases a job, Worker 2 cannot claim it. If Worker 1 crashes, any worker recovering stale jobs claims and re-queues expired leases. |
| **Document Job Broker** | In-process asyncio Queue (`InMemoryJobBroker`) | **Local to Process** | `InMemoryJobBroker` uses `asyncio.Queue` local to each process. For multi-worker horizontal scaling, jobs are coordinated via the PostgreSQL lease state machine or dispatched via a distributed broker (Redis Streams or ARQ). |
| **Socket.IO Realtime** | Rooms, connections, event broadcasts | **Requires Redis Manager** | Single-worker uses `socketio.AsyncServer(async_mode='asgi')` in-memory. For multi-worker scaling, configure `socketio.AsyncRedisManager(settings.REDIS_URL)` so events emitted on Worker 1 broadcast to sockets connected to Worker 2. |
| **Vector Database (RAG)** | Local filesystem SQLite (`./chroma_data`) | **Single-Node Constrained** | Chroma embedded SQLite locks files under concurrent writes from multiple processes. For multi-worker production, deploy Chroma in client/server mode (`HttpClient(host, port)`) or Qdrant. |
| **Periodic Background Sweeps** | Task deadline sweep, Ollama warm-up | **Single-Leader Recommended** | In-process `asyncio.create_task` runs in FastAPI lifespan. In multi-worker deployments, sweeps should either run in a designated worker (Leader election via Redis lock `SET task_sweep_lock NX EX 60`) or via an external scheduler (cron / Kubernetes CronJob). |
| **Database Connection Pooling** | SQLAlchemy async pool | **Configured per Worker** | Each worker allocates connection pool size (`pool_size=10, max_overflow=5`). Use PgBouncer in front of PostgreSQL when scaling beyond 4 workers to prevent connection exhaustion. |

---

## 3. Verification & Smoke Test

The multi-worker architecture is covered by automated regression tests in [`backend/test_multi_worker_smoke.py`](file:///c:/Users/singh/OneDrive/Desktop/saarthi_shubham/Saarthi/backend/test_multi_worker_smoke.py):

1. **Mutual Exclusion on Job Claiming**: Validates that when Worker 1 claims an uploaded document job with a 60-second lease, Worker 2 attempting to claim the same job returns `None` (blocked).
2. **Cross-Worker Crash Recovery**: Validates that when Worker 1 crashes leaving an expired lease (`lease_until < now`), Worker 2 executing `recover_stale_jobs()` claims the job, re-queues it to `PENDING`, and enqueues it for execution.
3. **Cache Coherence**: Validates that a key written by Worker 1 to shared Redis is immediately readable by Worker 2, and deleting/invalidating from Worker 2 causes Worker 1 to observe a cache miss.
4. **Synchronized Rate Limiting**: Validates that requests routed across Worker 1 and Worker 2 decrement the shared sliding window quota atomically, blocking subsequent requests regardless of which worker receives them.

Execute the multi-worker smoke test:
```powershell
cd backend
python -m pytest test_multi_worker_smoke.py -v
```

---

## 4. Production Clustered Deployment Guide

### Gunicorn Multi-Worker Process Model

In production environments running on Linux/Docker, run FastAPI behind Gunicorn with Uvicorn worker classes:

```bash
gunicorn app.main:app \
    --workers 4 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:8000 \
    --timeout 120 \
    --keep-alive 5 \
    --log-config app/services/core/logging_service.py
```

### Nginx Reverse Proxy Configuration

When scaling to multiple backend containers or worker processes, configure Nginx with sticky sessions for WebSocket connections and round-robin for REST:

```nginx
upstream saarthi_backend {
    # ip_hash ensures WebSocket connections from the same client stick to the same worker
    ip_hash;
    server 127.0.0.1:8001;
    server 127.0.0.1:8002;
    server 127.0.0.1:8003;
    server 127.0.0.1:8004;
}

server {
    listen 80;
    server_name api.saarthi.edu;

    # REST Endpoints
    location /api/ {
        proxy_pass http://saarthi_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # WebSocket / Socket.IO
    location /ws/ {
        proxy_pass http://saarthi_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 86400s;
        proxy_send_timeout 86400s;
    }
}
```

---

## 5. Summary Checklist for Clustered Scale-Out

- [x] Redis server running and accessible (`REDIS_URL` configured in all workers).
- [x] Rate limiting uses Redis sliding-window (`RateLimitMiddleware`).
- [x] Caching uses Redis (`CacheService`).
- [x] Document extraction jobs use database leasing with lease timeouts (`DocumentJob`).
- [x] Database connection pool sized with headroom for `workers × (pool_size + max_overflow)`.
- [x] Nginx configured with `ip_hash` or Redis message manager for WebSocket traffic.
