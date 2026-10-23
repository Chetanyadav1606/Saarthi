"""
Saarthi — Agentic AI Powered Engineering Admission Ecosystem
FastAPI Application Entry Point

Enterprise-grade backend for engineering college admission management,
document verification, AI-powered assistance, and role-based operations.
"""

import os
# Fix protobuf incompatibility with paddleocr — must be set before any imports
os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import init_db, close_db
from app.routers import auth, users, tasks, documents, tickets, chat, knowledge, admission, admin, roles, mentor, coordinator, sysadmin, messages, merge, notifications, payments, payment

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.DEBUG if settings.DEBUG else logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

# Enable Uvicorn debug logging
for _name in ("uvicorn", "uvicorn.access", "uvicorn.error", "uvicorn.asgi"):
    logging.getLogger(_name).setLevel(logging.DEBUG if settings.DEBUG else logging.INFO)
logging.getLogger("saarthi.access").setLevel(logging.DEBUG)
logging.getLogger(__name__).setLevel(logging.DEBUG if settings.DEBUG else logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB and seed knowledge base on startup."""
    print(f"Starting {settings.APP_NAME} Backend...")
    try:
        await init_db()
        print("Database tables created/verified")
        try:
            from app.database import async_session
            from app.services.knowledge.knowledge_service import knowledge_service
            # Reset vector store if empty (handles embedding function changes / data loss)
            try:
                from app.services.knowledge.vector_store import vector_store
                stats = vector_store.get_collection_stats()
                doc_count = stats.get("document_count", 0)
                if doc_count == 0:
                    print("Vector store is empty — resetting collection and re-seeding")
                    await vector_store.reset_collection()
            except Exception as ve:
                print(f"Vector store check skipped: {ve}")
            async with async_session() as session:
                if doc_count == 0:
                    from app.models.knowledge import KnowledgeEntry
                    from sqlmodel import select
                    result = await session.execute(select(KnowledgeEntry))
                    existing_entries = result.scalars().all()
                    for entry in existing_entries:
                        entry.chroma_id = None
                        session.add(entry)
                    await session.flush()
                new_count = await knowledge_service.ingest_default_faqs(session)
                re_count = await knowledge_service.re_embed_existing(session)
                await session.commit()
                if new_count > 0 or re_count > 0:
                    print(f"Knowledge base seeded: {new_count} new + {re_count} re-embedded = {new_count + re_count} total")
                else:
                    print("Knowledge base already seeded")
        except Exception as e:
            print(f"Knowledge base seeding skipped: {e}")
    except Exception as e:
        print(f"Database initialization skipped: {e}")
    yield
    print(f"Shutting down {settings.APP_NAME} Backend...")
    try:
        await close_db()
    except Exception:
        pass


app = FastAPI(
    title=f"{settings.APP_NAME} API",
    description=(
        "Enterprise-grade Agentic AI Institute Onboarding Platform. "
        "Provides admission management, document verification with AI-assisted OCR, "
        "RAG-powered knowledge base, role-based access control, "
        "and intelligent student onboarding workflows."
    ),
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    contact={
        "name": "Saarthi Team",
        "email": "admin@saarthi.edu",
    },
)

# Keep a stable reference to the FastAPI instance; `app` is rebound to the
# Socket.IO ASGI wrapper at module bottom and must not be used in middleware.
_fastapi_app = app


# ─── Global Exception Handlers ────────────────────────────────────
# These must be registered AFTER router includes so they take precedence
# over default Starlette/FastAPI handlers. Each handler uses
# logger.exception() to guarantee a traceback in the logs at the point
# of failure regardless of where the exception originates.

_logger = logging.getLogger("saarthi.error")

from fastapi.exceptions import ResponseValidationError, RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException


@app.exception_handler(ResponseValidationError)
async def response_validation_handler(request: Request, exc: ResponseValidationError):
    _logger.exception(
        "ResponseValidationError on %s %s: body=%s",
        request.method, request.url.path, exc.body,
    )
    try:
        return JSONResponse(
            status_code=500,
            content={
                "detail": f"Response validation failed: {exc.errors()}",
                "stage": "response_serialization",
                "error_type": "ResponseValidationError",
            },
        )
    except Exception:
        _logger.exception("ResponseValidationError handler itself failed")
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.exception_handler(RequestValidationError)
async def request_validation_handler(request: Request, exc: RequestValidationError):
    _logger.exception(
        "RequestValidationError on %s %s: body=%s errors=%s",
        request.method, request.url.path, exc.body, exc.errors(),
    )
    return JSONResponse(
        status_code=422,
        content=jsonable_encoder({"detail": exc.errors(), "body": exc.body}),
    )


@app.exception_handler(StarletteHTTPException)
async def starlette_http_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code >= 500:
        _logger.exception("HTTP %d on %s %s", exc.status_code, request.method, request.url.path)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    _logger.exception(
        "Unhandled exception on %s %s: %s", request.method, request.url.path, exc,
    )
    try:
        detail = str(exc) if settings.APP_ENV == "development" else "Internal server error. Please try again later."
        return JSONResponse(status_code=500, content={"detail": detail, "error_type": type(exc).__name__})
    except Exception:
        _logger.exception("global_exception_handler itself failed")
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.FRONTEND_URL,
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:3002",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://127.0.0.1:3002",
        "http://192.168.0.104:3000",
        "http://192.168.0.104:3001",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With"],
)

from app.middleware.logging import RequestLoggingMiddleware
from app.middleware.ratelimit import RateLimitMiddleware
from app.middleware.audit import AdminAuditMiddleware
from app.middleware.csrf import CSRFMiddleware

app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(AdminAuditMiddleware)
app.add_middleware(RateLimitMiddleware, max_requests=200, window_seconds=60)
app.add_middleware(CSRFMiddleware, allowed_origins=[
        settings.FRONTEND_URL,
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:3002",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://127.0.0.1:3002",
        "http://192.168.0.104:3000",
        "http://192.168.0.104:3001",
])


@app.middleware("http")
async def normalize_trailing_slash(request: Request, call_next):
    """Internally append the trailing slash when the no-slash form of a registered
    route is requested. Prevents Starlette's 307 redirects, which browsers follow
    cross-origin while stripping the Authorization header, breaking the Next.js proxy."""
    path = request.scope.get("path", "")
    if path != "/" and not path.endswith("/"):
        candidate = path + "/"
        for route in _fastapi_app.routes:
            regex = getattr(route, "path_regex", None)
            if regex is not None and regex.fullmatch(candidate):
                request.scope["path"] = candidate
                request.scope["raw_path"] = candidate.encode("utf-8")
                break
    return await call_next(request)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(tasks.router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(tickets.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(knowledge.router, prefix="/api/v1")
app.include_router(admission.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(roles.router, prefix="/api/v1")
app.include_router(mentor.router, prefix="/api/v1")
app.include_router(coordinator.router, prefix="/api/v1")
app.include_router(sysadmin.router, prefix="/api/v1")
app.include_router(messages.router, prefix="/api/v1")
app.include_router(merge.router, prefix="/api/v1")
app.include_router(notifications.router, prefix="/api/v1")
app.include_router(payments.router, prefix="/api/v1")
app.include_router(payment.router, prefix="/api/v1")


@app.get("/", tags=["Health"])
async def root():
    return {
        "app": settings.APP_NAME,
        "status": "healthy",
        "version": "2.0.0",
        "environment": settings.APP_ENV,
        "description": "Agentic AI Institute Onboarding Platform",
    }


@app.get("/api/v1/health", tags=["Health"])
async def health_check():
    from app.database import engine
    from sqlalchemy import text
    from app.services.knowledge.ollama_service import ollama_service
    from app.services.knowledge.vector_store import vector_store

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {e}"

    try:
        from app.database import redis_client
        if redis_client:
            redis_ping = await redis_client.ping()
            redis_status = "connected" if redis_ping else "unresponsive"
        else:
            redis_status = "not_configured"
    except Exception as e:
        redis_status = f"error: {e}"

    ollama_status = await ollama_service.check_health()
    vector_status = vector_store.get_collection_stats()

    is_healthy = db_status == "connected" and redis_status in ("connected", "not_configured")

    return {
        "app": settings.APP_NAME,
        "status": "healthy" if is_healthy else "degraded",
        "version": "2.0.0",
        "database": db_status,
        "redis": redis_status,
        "ollama": ollama_status,
        "vector_store": vector_status,
    }


import socketio as _socketio
from app.socket.manager import sio as _sio
app = _socketio.ASGIApp(_sio, other_asgi_app=app)
