"""
Document job model — tracks asynchronous extraction jobs, stages, progress, and leasing (W3-02).
"""

import uuid
import enum
from datetime import datetime
from typing import Optional
import sqlalchemy as sa
from sqlalchemy import Column
from sqlmodel import SQLModel, Field
from sqlalchemy.dialects.postgresql import JSONB


class DocumentJobStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class DocumentJobStage(str, enum.Enum):
    QUEUED = "queued"
    PREPARING = "preparing"
    CLASSIFYING = "classifying"
    OCR_PROCESSING = "ocr_processing"
    EXTRACTING = "extracting"
    COMPLETED = "completed"
    FAILED = "failed"


class DocumentJob(SQLModel, table=True):
    __tablename__ = "document_jobs"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    # ON DELETE CASCADE matches migration 20261024_0014; without it a DB built by
    # create_all (app.db_bootstrap) cannot delete or replace a document that has jobs.
    document_id: uuid.UUID = Field(foreign_key="documents.id", index=True, ondelete="CASCADE")
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True, ondelete="CASCADE")

    status: DocumentJobStatus = Field(
        default=DocumentJobStatus.PENDING,
        sa_column=Column(sa.String(32), nullable=False, default=DocumentJobStatus.PENDING.value, index=True),
    )
    stage: DocumentJobStage = Field(
        default=DocumentJobStage.QUEUED,
        sa_column=Column(sa.String(32), nullable=False, default=DocumentJobStage.QUEUED.value),
    )
    progress: int = Field(default=0)  # 0 to 100
    attempts: int = Field(default=0)
    max_attempts: int = Field(default=3)

    lease_until: Optional[datetime] = Field(default=None, index=True)
    error: Optional[str] = Field(default=None)
    result_summary: Optional[dict] = Field(default=None, sa_type=JSONB)

    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    started_at: Optional[datetime] = Field(default=None)
    finished_at: Optional[datetime] = Field(default=None)
