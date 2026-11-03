"""Add department column and index to users, with backfill (W6-01 / A-28)

Revision ID: 20261024_0015
Revises: 20261024_0014
Create Date: 2026-10-24

Adds:
- department column to users table (VARCHAR(100), nullable)
- Index ix_users_department on users(department)
- Backfills users.department from admission_applications.program_choice
- Sets default department for seeded department_coordinator accounts
"""
from typing import Sequence, Union
from alembic import op

revision: str = "20261024_0015"
down_revision: Union[str, None] = "20261024_0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add column if not exists
    op.execute("""
        ALTER TABLE users
        ADD COLUMN IF NOT EXISTS department VARCHAR(100);
    """)

    # 2. Add index for fast coordinator filtering
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_users_department
        ON users (department);
    """)

    # 3. Backfill student departments from admission_applications where available
    op.execute("""
        UPDATE users u
        SET department = a.program_choice
        FROM admission_applications a
        WHERE a.user_id = u.id
          AND u.department IS NULL
          AND a.program_choice IS NOT NULL;
    """)

    # 4. Set default department for coordinator accounts if unassigned
    op.execute("""
        UPDATE users
        SET department = 'Computer Engineering'
        WHERE role = 'DEPARTMENT_COORDINATOR'
          AND (department IS NULL OR department = '');
    """)


def downgrade() -> None:
    op.execute("""
        DROP INDEX IF EXISTS ix_users_department;
    """)
    op.execute("""
        ALTER TABLE users
        DROP COLUMN IF EXISTS department;
    """)
