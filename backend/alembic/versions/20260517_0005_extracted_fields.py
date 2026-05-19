"""add extracted_fields JSON column and fix ocr_text to TEXT in documents

Revision ID: 20260517_0005
Revises: 20260517_0004
Create Date: 2026-05-17

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20260517_0005"
down_revision: Union[str, None] = "20260517_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add missing extracted_fields JSON column
    op.add_column(
        "documents",
        sa.Column("extracted_fields", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )

    # Fix ocr_text from VARCHAR to TEXT so it can hold large OCR output
    op.alter_column(
        "documents",
        "ocr_text",
        type_=sa.Text(),
        existing_type=sa.String(),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.drop_column("documents", "extracted_fields")
    op.alter_column(
        "documents",
        "ocr_text",
        type_=sa.String(length=65535),
        existing_type=sa.Text(),
        existing_nullable=True,
    )
