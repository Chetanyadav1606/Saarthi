"""Add fee_payments table for Razorpay transactions

Revision ID: 20260805_0010
Revises: 20260804_0009
Create Date: 2026-10-02

Creates fee_payments table for Razorpay orders, payments, receipts, and status tracking.
Uses IF NOT EXISTS so it is safe on DBs patched manually.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel
from sqlalchemy.dialects import postgresql

revision: str = "20260805_0010"
down_revision: Union[str, None] = "20260804_0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = inspector.get_table_names()

    if "fee_payments" not in existing_tables:
        op.create_table(
            "fee_payments",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("user_id", sa.Uuid(), nullable=False),
            sa.Column("order_id", sqlmodel.sql.sqltypes.AutoString(length=128), nullable=False),
            sa.Column("payment_id", sqlmodel.sql.sqltypes.AutoString(length=128), nullable=True),
            sa.Column("signature", sqlmodel.sql.sqltypes.AutoString(length=256), nullable=True),
            sa.Column("amount", sa.Integer(), nullable=False),
            sa.Column("amount_in_paise", sa.Integer(), nullable=False),
            sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(length=8), nullable=False),
            sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=32), nullable=False),
            sa.Column("fee_type", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=False),
            sa.Column("payment_method", sqlmodel.sql.sqltypes.AutoString(length=32), nullable=True),
            sa.Column("receipt_number", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=False),
            sa.Column("notes", sqlmodel.sql.sqltypes.AutoString(length=1000), nullable=True),
            sa.Column("error_code", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
            sa.Column("error_description", sqlmodel.sql.sqltypes.AutoString(length=500), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_fee_payments_order_id", "fee_payments", ["order_id"])
        op.create_index("ix_fee_payments_payment_id", "fee_payments", ["payment_id"])
        op.create_index("ix_fee_payments_receipt_number", "fee_payments", ["receipt_number"])
        op.create_index("ix_fee_payments_status", "fee_payments", ["status"])
        op.create_index("ix_fee_payments_user_id", "fee_payments", ["user_id"])


def downgrade() -> None:
    op.drop_table("fee_payments")
