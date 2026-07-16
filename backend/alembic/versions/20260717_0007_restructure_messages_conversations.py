"""Restructure messages table for conversation-based model

Revision ID: 20260717_0007
Revises: 20260601_0006
Create Date: 2026-07-17

- Drops old messages table (sender_id, receiver_id, is_read model)
- Creates message_conversations table
- Creates conversation_participants table
- Creates new messages table with conversation_id FK
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel
from sqlalchemy.dialects import postgresql

revision: str = "20260717_0007"
down_revision: Union[str, None] = "20260601_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = inspector.get_table_names()

    # ---- Drop old messages table if it has the legacy schema ----
    if "messages" in existing_tables:
        msg_cols = [c["name"] for c in inspector.get_columns("messages")]
        if "receiver_id" in msg_cols:
            # Old schema — drop it entirely (data is dev/test only)
            # Drop any FK constraints referencing messages first
            if "conversation_participants" in existing_tables:
                cp_fks = inspector.get_foreign_keys("conversation_participants")
                for fk in cp_fks:
                    if fk.get("referred_table") == "messages" and fk.get("name"):
                        op.drop_constraint(fk["name"], "conversation_participants", type_="foreignkey")
            op.drop_table("messages")

    # ---- Create message_conversations if missing ----
    if "message_conversations" not in existing_tables:
        op.create_table(
            "message_conversations",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("type", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False, server_default="direct"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.Column("last_message_at", sa.DateTime(), nullable=True),
            sa.PrimaryKeyConstraint("id"),
        )

    # ---- Create new messages table ----
    if "messages" not in inspector.get_table_names():
        op.create_table(
            "messages",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("conversation_id", sa.Uuid(), nullable=False),
            sa.Column("sender_id", sa.Uuid(), nullable=False),
            sa.Column("content", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("message_type", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False, server_default="text"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("edited_at", sa.DateTime(), nullable=True),
            sa.Column("deleted_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["conversation_id"], ["message_conversations.id"]),
            sa.ForeignKeyConstraint(["sender_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f("ix_messages_conversation_id"), "messages", ["conversation_id"], unique=False)
        op.create_index(op.f("ix_messages_sender_id"), "messages", ["sender_id"], unique=False)

    # ---- Create conversation_participants if missing ----
    if "conversation_participants" not in existing_tables:
        op.create_table(
            "conversation_participants",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("conversation_id", sa.Uuid(), nullable=False),
            sa.Column("user_id", sa.Uuid(), nullable=False),
            sa.Column("last_read_message_id", sa.Uuid(), nullable=True),
            sa.Column("joined_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["conversation_id"], ["message_conversations.id"]),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.ForeignKeyConstraint(["last_read_message_id"], ["messages.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f("ix_conversation_participants_conversation_id"), "conversation_participants", ["conversation_id"], unique=False)
        op.create_index(op.f("ix_conversation_participants_user_id"), "conversation_participants", ["user_id"], unique=False)
    else:
        # Table exists but may be missing last_read_message_id FK to new messages table — add it if needed
        cp_cols = [c["name"] for c in inspector.get_columns("conversation_participants")]
        if "last_read_message_id" not in cp_cols:
            op.add_column(
                "conversation_participants",
                sa.Column("last_read_message_id", sa.Uuid(), nullable=True),
            )
        # Ensure FK to messages exists
        cp_fks = [fk["referred_table"] for fk in inspector.get_foreign_keys("conversation_participants")]
        if "messages" not in cp_fks:
            op.create_foreign_key(
                None, "conversation_participants", "messages",
                ["last_read_message_id"], ["id"],
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = inspector.get_table_names()

    if "conversation_participants" in existing_tables:
        op.drop_table("conversation_participants")
    if "messages" in existing_tables:
        op.drop_table("messages")
    if "message_conversations" in existing_tables:
        op.drop_table("message_conversations")

    # Recreate old messages table
    op.create_table(
        "messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("sender_id", sa.Uuid(), nullable=False),
        sa.Column("receiver_id", sa.Uuid(), nullable=False),
        sa.Column("content", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["receiver_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["sender_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_messages_receiver_id"), "messages", ["receiver_id"], unique=False)
    op.create_index(op.f("ix_messages_sender_id"), "messages", ["sender_id"], unique=False)
