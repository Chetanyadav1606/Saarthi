"""add document_type_display column to documents

Revision ID: 20260513_0003
Revises: 20260513_0002
Create Date: 2026-05-17

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20260513_0003"
down_revision: Union[str, None] = "20260513_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("document_type_display", sa.String(length=128), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("documents", "document_type_display")
