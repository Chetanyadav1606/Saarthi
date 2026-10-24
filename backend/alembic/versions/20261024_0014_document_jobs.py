"""Add document_jobs table and indexes for async document processing (W3-02 / P3.2)

Revision ID: 20261024_0014
Revises: 20261023_0013
Create Date: 2026-10-24

Adds:
- document_jobs table for asynchronous document extraction jobs
- Indexes on status+created_at, document_id, user_id, and lease_until
"""
from typing import Sequence, Union
from alembic import op

revision: str = "20261024_0014"
down_revision: Union[str, None] = "20261023_0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS document_jobs (
            id UUID PRIMARY KEY,
            document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
            user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            status VARCHAR(32) NOT NULL DEFAULT 'pending',
            stage VARCHAR(32) NOT NULL DEFAULT 'queued',
            progress INTEGER NOT NULL DEFAULT 0,
            attempts INTEGER NOT NULL DEFAULT 0,
            max_attempts INTEGER NOT NULL DEFAULT 3,
            lease_until TIMESTAMPTZ,
            error TEXT,
            result_summary JSONB,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            started_at TIMESTAMPTZ,
            finished_at TIMESTAMPTZ
        );
    """)

    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_document_jobs_status_created_at ON document_jobs (status, created_at);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_document_jobs_document_id ON document_jobs (document_id);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_document_jobs_user_id ON document_jobs (user_id);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_document_jobs_lease_until ON document_jobs (lease_until);"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS document_jobs CASCADE;")
