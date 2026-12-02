"""Add coordinator screening columns to users (W7-02)

A department coordinator's approve/reject becomes a screening recommendation
(``screening_status``, ``screened_by``, ``screened_at``) instead of a write to
``admission_status``. Only the admin approve endpoint sets ``APPROVED``, which
enrollment requires (A-18, A-23).

Idempotent (``IF NOT EXISTS``): on a fresh database built by
``app.db_bootstrap`` the columns already exist from ``create_all``.

Revision ID: 20261202_0017
Revises: 20261202_0016
Create Date: 2026-12-02
"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261202_0017"
down_revision: Union[str, None] = "20261202_0016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS screening_status VARCHAR(16);")
    op.execute(
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS screened_by UUID "
        "REFERENCES users(id) ON DELETE SET NULL;"
    )
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS screened_at TIMESTAMP WITHOUT TIME ZONE;")


def downgrade() -> None:
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS screened_at;")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS screened_by;")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS screening_status;")
