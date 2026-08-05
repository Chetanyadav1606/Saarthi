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
- **Ollama** with `gemma4:e2b` (or override via `.env`)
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
OLLAMA_MODEL=gemma4:e2b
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
| `DATABASE_URL` | `postgresql+asyncpg://postgres:root@localhost:5432/saarthi` | Local dev |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | |
| `OLLAMA_MODEL` | `gemma4:e2b` | Change in `.env` |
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
- [ ] **Rate limiter** adjusted (default: 200 req/60s, in-memory)
- [ ] **Ollama** secured (not exposed publicly)
- [ ] **Logging** configured for production output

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
