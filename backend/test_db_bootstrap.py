"""W7-01: app.db_bootstrap builds an empty database to Alembic head, upgrades a
migrated one, refuses an unknown state, and revision 0016 repairs legacy
lowercase payments.status values.

Each test uses its own scratch database (created and dropped here), so the dev
and CI databases are never touched. Needs a role allowed to CREATE DATABASE,
which the local `postgres` user and the CI service both are.
"""

import uuid

import pytest
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlmodel import Session

from app.config import get_settings
from app.db_bootstrap import BASELINE_REVISION, _alembic_config, bootstrap
from app.models.user import User

# Objects that only migrations define (not the models); a fresh DB must have them.
MIGRATION_ONLY_INDEXES = {
    "ix_users_email_trgm",          # 0013, needs pg_trgm
    "ix_users_full_name_trgm",      # 0013
    "ix_audit_logs_created_at",     # 0013
    "ix_documents_user_id_status",  # 0011
    "ix_document_jobs_status_created_at",  # 0014
}


@pytest.fixture
def scratch_db():
    base = make_url(get_settings().DATABASE_URL_SYNC)
    name = f"saarthi_bootstrap_{uuid.uuid4().hex[:10]}"
    admin = create_engine(base.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    url = base.set(database=name).render_as_string(hide_password=False)
    try:
        yield url
    finally:
        with admin.connect() as conn:
            conn.execute(
                text("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = :n"),
                {"n": name},
            )
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}"'))
        admin.dispose()


def _head() -> str:
    return ScriptDirectory.from_config(_alembic_config("unused")).get_current_head()


def _current(url: str) -> str:
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
    finally:
        engine.dispose()


def test_empty_database_is_built_to_head_with_migration_only_objects(scratch_db):
    assert bootstrap(scratch_db) == "created"
    assert _current(scratch_db) == _head()

    engine = create_engine(scratch_db)
    try:
        with engine.connect() as conn:
            extensions = set(conn.execute(text("SELECT extname FROM pg_extension")).scalars())
            indexes = set(
                conn.execute(text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")).scalars()
            )
            users_table = conn.execute(text("SELECT to_regclass('public.users')")).scalar()
            job_fk_delete_rules = set(
                conn.execute(
                    text(
                        "SELECT confdeltype FROM pg_constraint "
                        "WHERE conrelid = 'public.document_jobs'::regclass AND contype = 'f'"
                    )
                ).scalars()
            )
    finally:
        engine.dispose()

    assert users_table == "users"
    # Migration 0014 declares both document_jobs FKs ON DELETE CASCADE; the model
    # must too, or deleting/replacing a document with jobs fails on a fresh DB.
    assert job_fk_delete_rules == {"c"}
    assert "pg_trgm" in extensions
    missing = MIGRATION_ONLY_INDEXES - indexes
    assert not missing, f"fresh DB lacks migration-only indexes: {sorted(missing)}"


def test_second_run_upgrades_and_is_a_no_op(scratch_db):
    assert bootstrap(scratch_db) == "created"
    assert bootstrap(scratch_db) == "upgraded"
    assert _current(scratch_db) == _head()


def test_tables_without_alembic_version_are_refused(scratch_db):
    engine = create_engine(scratch_db)
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE users (id uuid PRIMARY KEY)"))
    finally:
        engine.dispose()

    with pytest.raises(SystemExit, match="no alembic_version"):
        bootstrap(scratch_db)


def test_empty_alembic_version_is_refused(scratch_db):
    engine = create_engine(scratch_db)
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE alembic_version (version_num varchar(32) PRIMARY KEY)"))
    finally:
        engine.dispose()

    with pytest.raises(SystemExit, match="alembic_version is empty"):
        bootstrap(scratch_db)


def test_0016_uppercases_legacy_varchar_payment_status(scratch_db):
    """Reproduce a DB migrated through 0012 (VARCHAR status, lowercase values)."""
    assert bootstrap(scratch_db) == "created"

    engine = create_engine(scratch_db)
    try:
        tag = uuid.uuid4().hex[:8]
        with Session(engine) as session:
            user = User(email=f"legacy-{tag}@example.com", full_name="Legacy Payer", google_id=f"g-{tag}")
            session.add(user)
            session.commit()
            user_id = user.id
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE payments ALTER COLUMN status DROP DEFAULT"))
            conn.execute(text("ALTER TABLE payments ALTER COLUMN status TYPE VARCHAR(32) USING status::text"))
            conn.execute(text("ALTER TABLE payments ALTER COLUMN status SET DEFAULT 'success'"))
            conn.execute(
                text(
                    "INSERT INTO payments (id, user_id, fee_type, amount, status, created_at) "
                    "VALUES (gen_random_uuid(), :u, 'admission', 1000, 'success', now()), "
                    "(gen_random_uuid(), :u, 'hostel', 500, 'failed', now())"
                ),
                {"u": user_id},
            )
            conn.execute(text("UPDATE alembic_version SET version_num = '20261024_0015'"))
    finally:
        engine.dispose()

    assert bootstrap(scratch_db) == "upgraded"

    engine = create_engine(scratch_db)
    try:
        with engine.connect() as conn:
            statuses = sorted(conn.execute(text("SELECT status FROM payments")).scalars())
            default = conn.execute(
                text(
                    "SELECT column_default FROM information_schema.columns "
                    "WHERE table_name = 'payments' AND column_name = 'status'"
                )
            ).scalar()
    finally:
        engine.dispose()

    assert statuses == ["FAILED", "SUCCESS"]
    assert "SUCCESS" in default


def test_baseline_revision_exists_in_history():
    script = ScriptDirectory.from_config(_alembic_config("unused"))
    assert script.get_revision(BASELINE_REVISION) is not None
