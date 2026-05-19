"""
Document request/response schemas.
"""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel
from app.models.document import DocumentStatus


class DocumentRead(BaseModel):
    """Document data returned in API responses."""
    id: uuid.UUID
    user_id: uuid.UUID
    task_id: Optional[uuid.UUID] = None
    filename: str
    original_filename: str
    file_type: str
    file_size_bytes: int
    document_type: Optional[str] = None
    document_type_display: Optional[str] = None
    classification_confidence: Optional[float] = None
    status: DocumentStatus
    rejection_reason: Optional[str] = None
    ocr_text: Optional[str] = None
    ocr_confidence: Optional[float] = None
    extracted_fields: Optional[Dict[str, Any]] = None
    verified_by: Optional[uuid.UUID] = None
    verified_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentVerify(BaseModel):
    """Admin action to verify or reject a document."""
    status: DocumentStatus
    rejection_reason: Optional[str] = None


class DocumentChecklistItem(BaseModel):
    """Single item in the document checklist."""
    type: str
    display_name: str
    status: str  # uploaded, missing, pending_verification, verified, rejected
    icon: Optional[str] = None


class DocumentChecklistResponse(BaseModel):
    """Full document checklist response."""
    required_documents: List[DocumentChecklistItem]
    completion_percentage: int
    uploaded_count: int
    total_required: int


class ProcessOCRResponse(BaseModel):
    """Result of OCR processing on a document."""
    document_id: uuid.UUID
    document_type: Optional[str] = None
    document_type_display: Optional[str] = None
    classification_confidence: Optional[float] = None
    ocr_confidence: Optional[float] = None
    extracted_fields: Optional[Dict[str, Any]] = None
    text_preview: Optional[str] = None
    recommendation: Optional[str] = None
