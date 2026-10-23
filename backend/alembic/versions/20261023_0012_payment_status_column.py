"""Add status column to payments table

Revision ID: 20261023_0012
Revises: 20260806_0011
Create Date: 2026-10-23
"""
from typing import Sequence, Union
from alembic import op

revision: str = "20261023_0012"
down_revision: Union[str, None] = "20260806_0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE payments ADD COLUMN IF NOT EXISTS status VARCHAR(32) DEFAULT 'success';"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE payments DROP COLUMN IF EXISTS status;")
