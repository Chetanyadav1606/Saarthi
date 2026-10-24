"""
Saarthi — Agentic AI Powered Engineering Admission Ecosystem
FastAPI Application Entry Point

Enterprise-grade backend for engineering college admission management,
document verification, AI-powered assistance, and role-based operations.
"""

import os
# Fix protobuf incompatibility with paddleocr — must be set before any imports
os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

import asyncio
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
            # Reset vector store if empty (handles embedding function changes / data loss).
            # Keep doc_count defined even when the probe fails so startup never
            # raises UnboundLocalError (F-F38).
            doc_count = None
            try:
                from app.services.knowledge.vector_store import vector_store
                stats = await asyncio.to_thread(vector_store.get_collection_stats)
                doc_count = int(stats.get("document_count", 0) or 0)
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
    try:
        from app.services.extraction.document_job_worker import document_job_worker
        await document_job_worker.start()
    except Exception as e:
        print(f"Document job worker start skipped: {e}")
    try:
        from app.services.knowledge.ollama_service import warm_embedding_model
        asyncio.create_task(warm_embedding_model())
    except Exception as e:
        print(f"Embedding warmup task spawn skipped: {e}")

    task_sweep_runner = None
    try:
        async def _run_periodic_task_sweep():
            from app.services.core.task_service import sweep_all_user_tasks
            while True:
                try:
                    await asyncio.sleep(60)
                    async with async_session() as session:
                        await sweep_all_user_tasks(session)
                except asyncio.CancelledError:
                    break
                except Exception as ex:
                    print(f"Periodic task sweep error: {ex}")

        task_sweep_runner = asyncio.create_task(_run_periodic_task_sweep())
    except Exception as e:
        print(f"Periodic task sweep runner spawn skipped: {e}")

    yield
    print(f"Shutting down {settings.APP_NAME} Backend...")
    if task_sweep_runner:
        task_sweep_runner.cancel()
        try:
            await task_sweep_runner
        except asyncio.CancelledError:
            pass
    try:
        from app.services.extraction.document_job_worker import document_job_worker
        await document_job_worker.stop()
    except Exception:
        pass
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
    allow_origins=settings.CORS_ORIGINS,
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
app.add_middleware(
    RateLimitMiddleware,
    max_requests=settings.RATE_LIMIT_MAX_REQUESTS,
    window_seconds=settings.RATE_LIMIT_WINDOW_SECONDS,
    trusted_proxies=settings.TRUSTED_PROXIES,
)
app.add_middleware(
    CSRFMiddleware,
    allowed_origins=settings.CORS_ORIGINS,
    app_env=settings.APP_ENV,
)


# Route caches for O(1) trailing-slash normalization (W1-05 / P1.5)
_STATIC_ROUTES_NO_SLASH: frozenset[str] = frozenset()
_STATIC_ROUTES_WITH_SLASH: frozenset[str] = frozenset()
_PARAM_REGEXES_NO_SLASH: tuple = ()
_PARAM_REGEXES_WITH_SLASH: tuple = ()


def init_route_cache(application):
    """Build immutable route lookup tables for O(1) trailing-slash normalization."""
    global _STATIC_ROUTES_NO_SLASH, _STATIC_ROUTES_WITH_SLASH
    global _PARAM_REGEXES_NO_SLASH, _PARAM_REGEXES_WITH_SLASH

    static_no_slash = set()
    static_with_slash = set()
    param_no_slash = []
    param_with_slash = []

    for route in application.routes:
        path = getattr(route, "path", None)
        regex = getattr(route, "path_regex", None)
        if not path or regex is None:
            continue
        if "{" in path:
            if path.endswith("/") and path != "/":
                param_with_slash.append(regex)
            elif not path.endswith("/"):
                param_no_slash.append(regex)
        else:
            if path.endswith("/") and path != "/":
                static_with_slash.add(path)
            elif not path.endswith("/"):
                static_no_slash.add(path)

    _STATIC_ROUTES_NO_SLASH = frozenset(static_no_slash)
    _STATIC_ROUTES_WITH_SLASH = frozenset(static_with_slash)
    _PARAM_REGEXES_NO_SLASH = tuple(param_no_slash)
    _PARAM_REGEXES_WITH_SLASH = tuple(param_with_slash)


@app.middleware("http")
async def normalize_trailing_slash(request: Request, call_next):
    """Internally normalize the trailing slash when a registered route's variant
    is requested. Prevents Starlette's 307 redirects, which browsers follow
    cross-origin while stripping the Authorization header, breaking the Next.js proxy.
    Uses O(1) set lookups for static routes with zero regex iteration."""
    path = request.scope.get("path", "")
    if path != "/":
        if path.endswith("/"):
            candidate = path[:-1]
            if candidate in _STATIC_ROUTES_NO_SLASH or (
                _PARAM_REGEXES_NO_SLASH and any(rx.fullmatch(candidate) for rx in _PARAM_REGEXES_NO_SLASH)
            ):
                request.scope["path"] = candidate
                request.scope["raw_path"] = candidate.encode("utf-8")
        else:
            candidate = path + "/"
            if candidate in _STATIC_ROUTES_WITH_SLASH or (
                _PARAM_REGEXES_WITH_SLASH and any(rx.fullmatch(candidate) for rx in _PARAM_REGEXES_WITH_SLASH)
            ):
                request.scope["path"] = candidate
                request.scope["raw_path"] = candidate.encode("utf-8")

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


@app.get("/api/v1/health/live", tags=["Health"])
@app.get("/health/live", tags=["Health"])
async def liveness_check():
    """Cheap liveness probe (<20ms).
    Returns 200 alive without probing DB, Redis, Ollama, or Chroma."""
    return {
        "app": settings.APP_NAME,
        "status": "alive",
        "version": "2.0.0",
        "environment": settings.APP_ENV,
    }


@app.get("/api/v1/health/ready", tags=["Health"])
@app.get("/health/ready", tags=["Health"])
async def readiness_check():
    """Readiness probe with bounded dependency checks."""
    from app.services import health_service

    try:
        snapshot = await health_service.get_health_snapshot()
    except Exception as e:  # pragma: no cover - final guard; probes already catch
        snapshot = {
            "database": {"status": "error", "message": str(e)},
            "redis": {"status": "error", "message": str(e)},
            "ollama": {"status": "error", "message": str(e)},
            "vector_store": {"status": "error", "message": str(e)},
        }

    healthy = health_service.is_healthy(snapshot)
    return {
        "app": settings.APP_NAME,
        "status": "ready" if healthy else "degraded",
        "version": "2.0.0",
        "database": health_service.status_text(snapshot["database"]),
        "redis": health_service.status_text(snapshot["redis"]),
        "ollama": snapshot["ollama"],
        "vector_store": snapshot["vector_store"],
    }


@app.get("/api/v1/health", tags=["Health"])
@app.get("/health", tags=["Health"])
async def health_check():
    """Backward-compatible health endpoint alias to readiness check."""
    from app.services import health_service

    try:
        snapshot = await health_service.get_health_snapshot()
    except Exception as e:  # pragma: no cover - final guard; probes already catch
        snapshot = {
            "database": {"status": "error", "message": str(e)},
            "redis": {"status": "error", "message": str(e)},
            "ollama": {"status": "error", "message": str(e)},
            "vector_store": {"status": "error", "message": str(e)},
        }

    return {
        "app": settings.APP_NAME,
        "status": "healthy" if health_service.is_healthy(snapshot) else "degraded",
        "version": "2.0.0",
        "database": health_service.status_text(snapshot["database"]),
        "redis": health_service.status_text(snapshot["redis"]),
        "ollama": snapshot["ollama"],
        "vector_store": snapshot["vector_store"],
    }


# Initialize route lookup tables once all routers and routes are registered
init_route_cache(_fastapi_app)

import socketio as _socketio
from app.socket.manager import sio as _sio
app = _socketio.ASGIApp(_sio, other_asgi_app=app)
