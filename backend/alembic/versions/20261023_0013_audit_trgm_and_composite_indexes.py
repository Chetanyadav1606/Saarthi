"""Add pg_trgm GIN indexes and performance composite indexes (W2-08 / P2.8 / F-F20)

Revision ID: 20261023_0013
Revises: 20261023_0012
Create Date: 2026-10-23

Adds:
- pg_trgm extension and GIN trigram indexes on users(full_name, email) for fast ILIKE search
- Composite and single-column indexes on users (role, admission_status, role+admission_status, role+mentor_id)
- Chronological and filtered indexes on audit_logs (created_at DESC, user_id+created_at, action+created_at)
- Filtered indexes on notifications (recipient_id+created_at, recipient_id+is_read)
- Document status and chronological ordering index (status, created_at DESC)
- Support ticket status and assignment indexes (status, assigned_to+status)
"""
from typing import Sequence, Union
from alembic import op

revision: str = "20261023_0013"
down_revision: Union[str, None] = "20261023_0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Trigram extension for text search
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")

    # 2. GIN trigram indexes on users for autocomplete / ILIKE search
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_users_full_name_trgm ON users USING gin (full_name gin_trgm_ops);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_users_email_trgm ON users USING gin (email gin_trgm_ops);"
    )

    # 3. User role & admission status indexes
    op.execute("CREATE INDEX IF NOT EXISTS ix_users_role ON users (role);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_users_admission_status ON users (admission_status);")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_users_role_admission_status ON users (role, admission_status);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_users_role_mentor_id ON users (role, mentor_id);"
    )

    # 4. Audit logs indexes
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_audit_logs_created_at ON audit_logs (created_at DESC);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_audit_logs_user_id_created_at ON audit_logs (user_id, created_at DESC);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_audit_logs_action_created_at ON audit_logs (action, created_at DESC);"
    )

    # 5. Notifications indexes
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_notifications_recipient_created ON notifications (recipient_id, created_at DESC);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_notifications_recipient_is_read ON notifications (recipient_id, is_read);"
    )

    # 6. Documents indexes
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_documents_status_created_at ON documents (status, created_at DESC);"
    )

    # 7. Support tickets indexes
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_support_tickets_status ON support_tickets (status);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_support_tickets_assigned_to_status ON support_tickets (assigned_to, status);"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_support_tickets_assigned_to_status;")
    op.execute("DROP INDEX IF EXISTS ix_support_tickets_status;")
    op.execute("DROP INDEX IF EXISTS ix_documents_status_created_at;")
    op.execute("DROP INDEX IF EXISTS ix_notifications_recipient_is_read;")
    op.execute("DROP INDEX IF EXISTS ix_notifications_recipient_created;")
    op.execute("DROP INDEX IF EXISTS ix_audit_logs_action_created_at;")
    op.execute("DROP INDEX IF EXISTS ix_audit_logs_user_id_created_at;")
    op.execute("DROP INDEX IF EXISTS ix_audit_logs_created_at;")
    op.execute("DROP INDEX IF EXISTS ix_users_role_mentor_id;")
    op.execute("DROP INDEX IF EXISTS ix_users_role_admission_status;")
    op.execute("DROP INDEX IF EXISTS ix_users_admission_status;")
    op.execute("DROP INDEX IF EXISTS ix_users_role;")
    op.execute("DROP INDEX IF EXISTS ix_users_email_trgm;")
    op.execute("DROP INDEX IF EXISTS ix_users_full_name_trgm;")
