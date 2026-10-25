# Saarthi — Setup & Deployment

## Table of Contents
1. [System Requirements](#system-requirements)
2. [Local Dev Setup](#local-dev-setup)
3. [Environment Variables](#environment-variables)
4. [Docker Deployment](#docker-deployment)
5. [Production Checklist](#production-checklist)
6. [Monitoring](#monitoring)

---

## System Requirements

- **Node.js** 18+ (20 LTS recommended)
- **Python** 3.10+ (3.11 recommended)
- **PostgreSQL** 12+ (15 recommended)
- **Ollama** with `nomic-embed-text` (embeddings), `glm-ocr:q8_0` + `qwen2.5:1.5b` (OCR/extraction), and `qwen3.5:4b` (chat)
- **2GB RAM** minimum (4GB recommended), **500MB** disk

---

## Local Dev Setup

### Backend
```powershell
cd backend
python -m venv venv; .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `backend/.env`:
```
DATABASE_URL=postgresql+asyncpg://postgres:root@localhost:5432/saarthi
EMBEDDING_MODEL_NAME=nomic-embed-text
OCR_ENGINE=glm-ocr
OCR_MODEL=glm-ocr:q8_0
EXTRACTOR_LLM=qwen2.5:1.5b
PDF_TEXT_LAYER_ENABLED=true
OLLAMA_MODEL=qwen3.5:4b
OLLAMA_VISION_MODEL=qwen3-vl:4b
JWT_SECRET_KEY=change-me-in-production
```

Seed & run:
```powershell
python -m app.seed
uvicorn app.main:app --reload --port 8000
# API docs → http://localhost:8000/docs
```

### Frontend
```powershell
cd frontend
npm install
npm run dev
# → http://localhost:3000
```

API proxy (`/api/v1/*`) routes to `localhost:8000` (configured in `next.config.mjs`).

---

## Docker Deployment

```powershell
docker-compose -f backend\deployment\docker\docker-compose.yml up -d
```

Services: backend, frontend, postgres, ollama.  
Docker DB: `saarthi_user:saarthi_password@postgres:5432/saarthi_db`

### Kubernetes
See `backend/deployment/kubernetes/` for manifests. Adjust resource limits for production.

---

## Environment Variables

| Variable | Default | Notes |
|----------|---------|-------|
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/saarthi` | Local dev uses `:root` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server host |
| `EMBEDDING_MODEL_NAME` | `nomic-embed-text` | **Mandatory** for vector RAG embeddings |
| `OCR_ENGINE` | `glm-ocr` | `glm-ocr` (primary) or `paddleocr` (fallback) |
| `PDF_TEXT_LAYER_ENABLED` | `true` | Tier 0 — read a born-digital PDF's own text layer instead of OCR-ing it (≈40ms, no model calls). No effect on scans |
| `OCR_MODEL` | `glm-ocr:q8_0` | Document perception model |
| `EXTRACTOR_LLM` | `qwen2.5:1.5b` | Structured JSON extractor |
| `OLLAMA_MODEL` | `qwen3.5:4b` | Default chat model |
| `OLLAMA_VISION_MODEL` | `qwen3-vl:4b` | Vision fallback model |
| `JWT_SECRET_KEY` | dev placeholder | **Must change in production** |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | `60000` (~42 days) | Set to `60` for production |

Env vars defined in `backend/app/config.py` with defaults. Override via `.env`.

---

## Production Checklist

- [ ] **JWT_SECRET_KEY** changed from default
- [ ] **HTTPS/SSL** configured (see SSL/TLS setup)
- [ ] **DB password** changed from default
- [ ] **JWT expiry** set to 60 min
- [ ] **CORS** restricted in `main.py`
- [ ] **Rate limiter** adjusted (Redis sliding-window or in-memory fallback)
- [ ] **Ollama** secured (not exposed publicly)
- [ ] **Logging** configured for production output (JSON formatter)
- [ ] **Worker deployment model** selected (single-worker or clustered with Redis, see below)

### Concurrency & Multi-Worker Architecture (ADR / W1-10 / H-07)

The backend supports single-worker local development (`uvicorn app.main:app --workers 1`) and clustered multi-worker deployment when backed by Redis and shared PostgreSQL.

Key subsystem readiness:
1. **Rate limiting**: `RateLimitMiddleware` uses an atomic Redis sliding window (W2-07), sharing counters across workers.
2. **Caching**: `CacheService` caches dashboard and query statistics in Redis with cluster-wide invalidation (W2-05/W2-06).
3. **Document Jobs**: Database-level atomic leasing on `DocumentJob` ensures mutual exclusion across workers with crash recovery (W3-02/W3-05).
4. **Clustered Guidelines**: See [docs/MULTI_WORKER.md](MULTI_WORKER.md) for Gunicorn multi-worker configuration, Nginx sticky WebSocket balancing, and connection pool sizing.

### SSL/TLS
Place certs in `certs/` directory and set env:
```
SSL_CERT_PATH=./certs/fullchain.pem
SSL_KEY_PATH=./certs/privkey.pem
```


---

## Monitoring

- **Backend:** FastAPI auto-generates OpenAPI docs + Swagger UI at `/docs`
- **Rate limiter:** In-memory counters (resets on restart — not Redis-backed)
- **Logging:** Console output by default. Configure file/structured logging in production.

---

## Rollback

Docker: `docker-compose down; git checkout <previous-tag>; docker-compose up -d`  
Database: Alembic migrations with `downgrade` support (`alembic downgrade -1`). Falls back to `SQLModel.metadata.create_all` if no migrations found.
