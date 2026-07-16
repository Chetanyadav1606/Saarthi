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
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = [c["name"] for c in inspector.get_columns("admission_applications")]

    # Add gender, aadhaar_masked, nationality, category, stream, seat_no_10/12, passing_year_10/12
    if "gender" not in columns:
        op.add_column("admission_applications", sa.Column("gender", sa.String(length=32), nullable=True))
    if "aadhaar_masked" not in columns:
        op.add_column("admission_applications", sa.Column("aadhaar_masked", sa.String(length=20), nullable=True))
    if "nationality" not in columns:
        op.add_column("admission_applications", sa.Column("nationality", sa.String(length=120), nullable=True))
    if "category" not in columns:
        op.add_column("admission_applications", sa.Column("category", sa.String(length=64), nullable=True))
    if "stream" not in columns:
        op.add_column("admission_applications", sa.Column("stream", sa.String(length=120), nullable=True))
    if "seat_no_10" not in columns:
        op.add_column("admission_applications", sa.Column("seat_no_10", sa.String(length=64), nullable=True))
    if "seat_no_12" not in columns:
        op.add_column("admission_applications", sa.Column("seat_no_12", sa.String(length=64), nullable=True))
    if "passing_year_10" not in columns:
        op.add_column("admission_applications", sa.Column("passing_year_10", sa.String(length=10), nullable=True))
    if "passing_year_12" not in columns:
        op.add_column("admission_applications", sa.Column("passing_year_12", sa.String(length=10), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = [c["name"] for c in inspector.get_columns("admission_applications")]

    if "gender" in columns:
        op.drop_column("admission_applications", "gender")
    if "aadhaar_masked" in columns:
        op.drop_column("admission_applications", "aadhaar_masked")
    if "nationality" in columns:
        op.drop_column("admission_applications", "nationality")
    if "category" in columns:
        op.drop_column("admission_applications", "category")
    if "stream" in columns:
        op.drop_column("admission_applications", "stream")
    if "seat_no_10" in columns:
        op.drop_column("admission_applications", "seat_no_10")
    if "seat_no_12" in columns:
        op.drop_column("admission_applications", "seat_no_12")
    if "passing_year_10" in columns:
        op.drop_column("admission_applications", "passing_year_10")
    if "passing_year_12" in columns:
        op.drop_column("admission_applications", "passing_year_12")
