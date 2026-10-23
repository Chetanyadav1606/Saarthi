"""Add image quality + duplicate detection columns to documents

Revision ID: 20260804_0009
Revises: 20260803_0008
Create Date: 2026-10-02

Covers model fields added for pre-flight quality and duplicate detection:
image_quality_score, quality_issues, perceptual_hash,
duplicate_of, verification_details.
Uses IF NOT EXISTS so it is safe on DBs patched manually.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20260804_0009"
down_revision: Union[str, None] = "b2577bbdd8c0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS image_quality_score DOUBLE PRECISION")
    op.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS quality_issues JSONB")
    op.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS perceptual_hash VARCHAR(64)")
    op.execute(
        "ALTER TABLE documents ADD COLUMN IF NOT EXISTS duplicate_of UUID "
        "REFERENCES documents(id)"
    )
    op.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS verification_details JSONB")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_documents_perceptual_hash "
        "ON documents (perceptual_hash)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_documents_perceptual_hash")
    op.drop_column("documents", "verification_details")
    op.drop_column("documents", "duplicate_of")
    op.drop_column("documents", "perceptual_hash")
    op.drop_column("documents", "quality_issues")
    op.drop_column("documents", "image_quality_score")
