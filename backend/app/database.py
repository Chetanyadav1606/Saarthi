"""
Database engine, session, and initialization for async SQLModel + PostgreSQL.
Supports alembic migrations with create_all fallback.
"""

import contextvars
from starlette.requests import Request
from sqlmodel import SQLModel
from sqlalchemy import event
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import Session, sessionmaker
from app.config import get_settings

try:
    from redis.asyncio import Redis
except ImportError:  # pragma: no cover - redis is an optional runtime dependency
    Redis = None

settings = get_settings()

# Redis is optional: health reports "not_configured" when it is unavailable.
redis_client = None
if Redis is not None and settings.REDIS_URL:
    try:
        redis_timeout = max(0.1, float(settings.HEALTH_PROBE_TIMEOUT_SECONDS))
        redis_client = Redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=redis_timeout,
            socket_timeout=redis_timeout,
        )
    except Exception:
        redis_client = None

# Async engine for PostgreSQL
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.SQL_ECHO,
    future=True,
    pool_size=20,
    max_overflow=10,
)

# Async session factory
async_session = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# SQL Query Counter for dev/profiling (P0-13 / P0.3)
_query_count_var: contextvars.ContextVar[list[int] | None] = contextvars.ContextVar("sql_query_counter", default=None)


def reset_query_counter() -> list[int]:
    """Reset the query counter for the current request context and return the counter container."""
    container = [0]
    _query_count_var.set(container)
    return container


def get_query_count() -> int:
    """Return the number of SQL queries executed in the current context, or 0 if not tracked."""
    container = _query_count_var.get()
    return container[0] if container is not None else 0


def _before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    current_settings = get_settings()
    if getattr(current_settings, "SQL_QUERY_COUNT", False):
        container = _query_count_var.get()
        if container is not None:
            container[0] += 1


event.listen(engine.sync_engine, "before_cursor_execute", _before_cursor_execute)


# Set on a session once it has sent writes that are not committed yet. A flush
# empties session.new/dirty/deleted, so those alone cannot tell.
_UNCOMMITTED = "uncommitted_writes"


@event.listens_for(Session, "after_flush")
def _mark_flushed(session, _flush_context) -> None:
    session.info[_UNCOMMITTED] = True


@event.listens_for(Session, "do_orm_execute")
def _mark_bulk_write(state) -> None:
    if state.is_insert or state.is_update or state.is_delete:
        state.session.info[_UNCOMMITTED] = True


@event.listens_for(Session, "after_commit")
@event.listens_for(Session, "after_rollback")
def _clear_mark(session) -> None:
    session.info.pop(_UNCOMMITTED, None)


async def get_session(request: Request = None) -> AsyncSession:
    """Dependency that yields an async database session.

    Commits only for mutating operations when the session has pending changes
    (new, dirty, or deleted objects) or writes that were flushed but not yet
    committed. Read-only requests (GET/HEAD/OPTIONS/TRACE)
    exit without issuing an extra COMMIT query.
    """
    async with async_session() as session:
        try:
            yield session
            is_safe_method = request is not None and request.method in ("GET", "HEAD", "OPTIONS", "TRACE")
            has_writes = (
                session.new or session.dirty or session.deleted
                or session.info.get(_UNCOMMITTED) is True
            )
            if not is_safe_method and session.is_active and has_writes:
                await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """Create all database tables on startup (fallback when alembic hasn't run)."""
    import app.models  # noqa: F401 — register models with SQLModel metadata

    # Try to run alembic migrations first in a worker thread off the event loop (W1-09)
    try:
        import asyncio
        import os
        from alembic.config import Config
        from alembic.command import upgrade as alembic_upgrade

        def _run_alembic():
            alembic_cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
            alembic_upgrade(alembic_cfg, "head")

        await asyncio.to_thread(_run_alembic)
        print("Alembic migrations applied to head")
    except Exception as e:
        print(f"Alembic migration skipped ({e})")

    # Always create any tables not covered by Alembic migrations
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    print("All database tables verified")

    # Seed RBAC roles and permissions
    try:
        from app.services.auth.rbac_service import (
            seed_default_roles, seed_permissions, seed_role_permissions,
        )

        async with async_session() as session:
            await seed_default_roles(session)
            await seed_permissions(session)
            await seed_role_permissions(session)
            await session.commit()
            print("RBAC roles and permissions seeded")
    except Exception as e:
        print(f"RBAC seeding skipped: {e}")


async def close_db():
    """Dispose of the database engine and Redis client on shutdown."""
    if redis_client is not None:
        try:
            await redis_client.aclose()
        except Exception:
            pass
    await engine.dispose()
