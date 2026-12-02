"""Normalise legacy payments.status values to enum names (W7-01)

Revision 20261023_0012 added ``payments.status`` as ``VARCHAR(32) DEFAULT
'success'``, the lowercase enum *value*. SQLAlchemy persists and reads
``PaymentStatus`` by enum *name* (``SUCCESS``), so every row that existed
before 0012 failed to load (``LookupError: 'success' is not among the defined
enum values``) and ``GET /payments/payments`` returned 500.

This revision upper-cases those values and fixes the default. It only acts when
the column is the VARCHAR that 0012 created; on a database built by
``app.db_bootstrap`` the column is the native ``paymentstatus`` enum and nothing
changes. Idempotent.

Revision ID: 20261202_0016
Revises: 20261024_0015
Create Date: 2026-12-02
"""
from typing import Sequence, Union

from alembic import op

revision: str = "20261202_0016"
down_revision: Union[str, None] = "20261024_0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_IS_VARCHAR = """
    EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'payments'
          AND column_name = 'status' AND data_type = 'character varying'
    )
"""


def upgrade() -> None:
    op.execute(
        f"""
        DO $$
        BEGIN
            IF {_IS_VARCHAR} THEN
                UPDATE payments SET status = upper(status)
                WHERE status IS NOT NULL AND status <> upper(status);
                ALTER TABLE payments ALTER COLUMN status SET DEFAULT 'SUCCESS';
            END IF;
        END $$;
        """
    )


def downgrade() -> None:
    # Data normalisation is not reversed (lowercase values are unreadable by the
    # model); only the original default is restored.
    op.execute(
        f"""
        DO $$
        BEGIN
            IF {_IS_VARCHAR} THEN
                ALTER TABLE payments ALTER COLUMN status SET DEFAULT 'success';
            END IF;
        END $$;
        """
    )
