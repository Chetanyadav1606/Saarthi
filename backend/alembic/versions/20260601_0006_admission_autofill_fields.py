"""add fields to admission_applications

Revision ID: 20260601_0006
Revises: b0e20cbcc792
Create Date: 2026-06-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel

revision: str = "20260601_0006"
down_revision: Union[str, None] = "b0e20cbcc792"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add gender, aadhaar_masked, nationality, category, stream, seat_no_10/12, passing_year_10/12
    op.add_column("admission_applications", sa.Column("gender", sa.String(length=32), nullable=True))
    op.add_column("admission_applications", sa.Column("aadhaar_masked", sa.String(length=20), nullable=True))
    op.add_column("admission_applications", sa.Column("nationality", sa.String(length=120), nullable=True))
    op.add_column("admission_applications", sa.Column("category", sa.String(length=64), nullable=True))
    op.add_column("admission_applications", sa.Column("stream", sa.String(length=120), nullable=True))
    op.add_column("admission_applications", sa.Column("seat_no_10", sa.String(length=64), nullable=True))
    op.add_column("admission_applications", sa.Column("seat_no_12", sa.String(length=64), nullable=True))
    op.add_column("admission_applications", sa.Column("passing_year_10", sa.String(length=10), nullable=True))
    op.add_column("admission_applications", sa.Column("passing_year_12", sa.String(length=10), nullable=True))


def downgrade() -> None:
    op.drop_column("admission_applications", "gender")
    op.drop_column("admission_applications", "aadhaar_masked")
    op.drop_column("admission_applications", "nationality")
    op.drop_column("admission_applications", "category")
    op.drop_column("admission_applications", "stream")
    op.drop_column("admission_applications", "seat_no_10")
    op.drop_column("admission_applications", "seat_no_12")
    op.drop_column("admission_applications", "passing_year_10")
    op.drop_column("admission_applications", "passing_year_12")
