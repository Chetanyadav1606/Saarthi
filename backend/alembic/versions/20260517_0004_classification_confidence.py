"""add classification_confidence column to documents

Revision ID: 20260517_0004
Revises: 20260513_0003
Create Date: 2026-05-17

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20260517_0004"
down_revision: Union[str, None] = "20260513_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add classification_confidence — the missing column that crashes the documents query
    op.add_column(
        "documents",
        sa.Column("classification_confidence", sa.Float(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("documents", "classification_confidence")
