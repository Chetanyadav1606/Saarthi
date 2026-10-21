"""
Document model — tracks uploaded files, OCR results, classification, and verification status.
"""

import uuid
import enum
from datetime import datetime
from typing import Optional, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy.dialects.postgresql import JSONB

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.task import UserTask


class DocumentStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    EXTRACTION_COMPLETED = "extraction_completed"
    FAILED = "failed"
    VERIFIED = "verified"
    REJECTED = "rejected"


class Document(SQLModel, table=True):
    __tablename__ = "documents"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    task_id: Optional[uuid.UUID] = Field(default=None, foreign_key="user_tasks.id", index=True)

    # File info
    filename: str = Field(max_length=255)
    original_filename: str = Field(max_length=255)
    file_path: str = Field(max_length=500)
    file_type: str = Field(max_length=50)
    file_size_bytes: int = Field(default=0)
    file_hash: Optional[str] = Field(default=None, max_length=64, index=True)
    document_type: Optional[str] = Field(default=None, max_length=64, index=True)
    document_type_display: Optional[str] = Field(default=None, max_length=128)
    classification_confidence: Optional[float] = Field(default=None)

    # Verification
    status: DocumentStatus = Field(default=DocumentStatus.UPLOADED)
    rejection_reason: Optional[str] = Field(default=None)
    verification_errors: Optional[dict] = Field(default=None, sa_type=JSONB)
    verification_details: Optional[dict] = Field(default=None, sa_type=JSONB)

    # Quality & Deduplication
    image_quality_score: Optional[float] = Field(default=None)
    quality_issues: Optional[dict] = Field(default=None, sa_type=JSONB)
    perceptual_hash: Optional[str] = Field(default=None, max_length=64, index=True)
    duplicate_of: Optional[uuid.UUID] = Field(default=None, foreign_key="documents.id")

    # OCR results
    ocr_text: Optional[str] = Field(default=None)
    ocr_confidence: Optional[float] = Field(default=None)
    ocr_engine: Optional[str] = Field(default=None, max_length=64)
    schema_version: Optional[str] = Field(default=None, max_length=8)
    extracted_fields: Optional[dict] = Field(default=None, sa_type=JSONB)

    # Admin verification
    verified_by: Optional[uuid.UUID] = Field(default=None, foreign_key="users.id")
    verified_at: Optional[datetime] = Field(default=None)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    user: Optional["User"] = Relationship(
        back_populates="documents",
        sa_relationship_kwargs={"foreign_keys": "[Document.user_id]"},
    )
    user_task: Optional["UserTask"] = Relationship(back_populates="documents")
