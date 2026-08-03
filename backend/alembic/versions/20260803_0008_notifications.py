"""Create notifications table

Revision ID: 20260803_0008
Revises: 20260717_0007
Create Date: 2026-08-03

- Creates notifications table (id, recipient_id, sender_id, type, title, body, payload, is_read, created_at)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel
from sqlalchemy.dialects import postgresql

revision: str = "20260803_0008"
down_revision: Union[str, None] = "20260717_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = inspector.get_table_names()

    if "notifications" not in existing_tables:
        op.create_table(
            "notifications",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("recipient_id", sa.Uuid(), nullable=False),
            sa.Column("sender_id", sa.Uuid(), nullable=True),
            sa.Column("type", sqlmodel.sql.sqltypes.AutoString(length=50), nullable=False),
            sa.Column("title", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
            sa.Column("body", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("is_read", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["recipient_id"], ["users.id"], ),
            sa.ForeignKeyConstraint(["sender_id"], ["users.id"], ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f("ix_notifications_recipient_id"), "notifications", ["recipient_id"], unique=False)
        op.create_index(op.f("ix_notifications_is_read"), "notifications", ["is_read"], unique=False)
        op.create_index(op.f("ix_notifications_sender_id"), "notifications", ["sender_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_notifications_sender_id"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_is_read"), table_name="notifications")
    op.drop_index(op.f("ix_notifications_recipient_id"), table_name="notifications")
    op.drop_table("notifications")