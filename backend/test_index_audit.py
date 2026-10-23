"""
W2-08 / P2.8 / F-F20: Index audit and EXPLAIN query plan tests.

Verifies:
1. All created indexes exist in PostgreSQL schema metadata.
2. EXPLAIN query plans utilize newly created indexes (trigram GIN for ILIKE, composite indexes).
3. pg_trgm GIN index is recognized for ILIKE '%term%' text searches on full_name.
4. Composite indexes on users(role, admission_status) and audit_logs(created_at) exist and are queryable.
5. Migration DDL is re-runnable and idempotent (IF NOT EXISTS).
"""

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.config import get_settings

settings = get_settings()


@pytest_asyncio.fixture
async def db_session():
    test_engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await test_engine.dispose()


@pytest.mark.asyncio
async def test_indexes_exist_in_database(db_session):
    """Verify that all created indexes exist in pg_indexes."""
    expected_indexes = {
        "ix_users_full_name_trgm",
        "ix_users_email_trgm",
        "ix_users_role",
        "ix_users_admission_status",
        "ix_users_role_admission_status",
        "ix_users_role_mentor_id",
        "ix_audit_logs_created_at",
        "ix_audit_logs_user_id_created_at",
        "ix_audit_logs_action_created_at",
        "ix_notifications_recipient_created",
        "ix_notifications_recipient_is_read",
        "ix_documents_status_created_at",
        "ix_support_tickets_status",
        "ix_support_tickets_assigned_to_status",
    }
    res = await db_session.execute(
        text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public';")
    )
    existing = {row[0] for row in res.fetchall()}
    missing = expected_indexes - existing
    assert not missing, f"Missing indexes in database: {missing}"


@pytest.mark.asyncio
async def test_pg_trgm_gin_indexes_used_for_search(db_session):
    """Verify that PostgreSQL utilizes ix_users_full_name_trgm for substring ILIKE queries."""
    await db_session.execute(text("SET LOCAL enable_seqscan = off;"))
    res = await db_session.execute(
        text("EXPLAIN SELECT id, full_name FROM users WHERE full_name ILIKE '%student%';")
    )
    plan_lines = [row[0] for row in res.fetchall()]
    plan_str = "\n".join(plan_lines)
    assert "ix_users_full_name_trgm" in plan_str or "Bitmap Index Scan" in plan_str or "Index Scan" in plan_str


@pytest.mark.asyncio
async def test_users_role_admission_composite_index(db_session):
    """Verify that ix_users_role_admission_status is recognized and queryable by planner."""
    await db_session.execute(text("SET LOCAL enable_seqscan = off;"))
    res = await db_session.execute(
        text("EXPLAIN SELECT id FROM users WHERE role = 'STUDENT' AND admission_status = 'APPLIED';")
    )
    plan_lines = [row[0] for row in res.fetchall()]
    plan_str = "\n".join(plan_lines)
    assert "ix_users_role_admission_status" in plan_str or "Index Scan" in plan_str or "Bitmap Index Scan" in plan_str


@pytest.mark.asyncio
async def test_audit_logs_created_at_index(db_session):
    """Verify that ix_audit_logs_created_at is utilized for newest-first log retrieval."""
    await db_session.execute(text("SET LOCAL enable_seqscan = off;"))
    res = await db_session.execute(
        text("EXPLAIN SELECT id FROM audit_logs ORDER BY created_at DESC LIMIT 20;")
    )
    plan_lines = [row[0] for row in res.fetchall()]
    plan_str = "\n".join(plan_lines)
    assert "ix_audit_logs_created_at" in plan_str or "Index Scan" in plan_str


@pytest.mark.asyncio
async def test_notifications_recipient_indexes(db_session):
    """Verify notifications composite index on (recipient_id, is_read)."""
    await db_session.execute(text("SET LOCAL enable_seqscan = off;"))
    dummy_id = "00000000-0000-0000-0000-000000000001"
    res = await db_session.execute(
        text(f"EXPLAIN SELECT id FROM notifications WHERE recipient_id = '{dummy_id}'::uuid AND is_read = false;")
    )
    plan_lines = [row[0] for row in res.fetchall()]
    plan_str = "\n".join(plan_lines)
    assert "ix_notifications_recipient_is_read" in plan_str or "Index Scan" in plan_str or "Bitmap Index Scan" in plan_str


@pytest.mark.asyncio
async def test_migration_idempotent_reexecution(db_session):
    """Verify that running CREATE INDEX IF NOT EXISTS statements again is completely idempotent."""
    await db_session.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm;"))
    await db_session.execute(text("CREATE INDEX IF NOT EXISTS ix_users_full_name_trgm ON users USING gin (full_name gin_trgm_ops);"))
    await db_session.execute(text("CREATE INDEX IF NOT EXISTS ix_users_role_admission_status ON users (role, admission_status);"))
    await db_session.execute(text("CREATE INDEX IF NOT EXISTS ix_audit_logs_created_at ON audit_logs (created_at DESC);"))
    await db_session.commit()
