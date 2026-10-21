"""Add performance composite indexes for high-frequency queries

Revision ID: 20260806_0011
Revises: 20260805_0010
Create Date: 2026-10-02

Adds composite indexes for:
- documents(user_id, status)
- fee_payments(user_id, status)
- user_tasks(user_id, status)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "20260806_0011"
down_revision: Union[str, None] = "20260805_0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Safe index creation with IF NOT EXISTS
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_documents_user_id_status ON documents (user_id, status);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_fee_payments_user_id_status ON fee_payments (user_id, status);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_user_tasks_user_id_status ON user_tasks (user_id, status);"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_documents_user_id_status;")
    op.execute("DROP INDEX IF EXISTS ix_fee_payments_user_id_status;")
    op.execute("DROP INDEX IF EXISTS ix_user_tasks_user_id_status;")
