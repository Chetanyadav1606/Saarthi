"""
Document request/response schemas.
"""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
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
    verification_errors: Optional[Dict[str, Any]] = None
    ocr_text: Optional[str] = None
    ocr_confidence: Optional[float] = None
    ocr_engine: Optional[str] = None
    extracted_fields: Optional[Dict[str, Any]] = None
    verification_details: Optional[Dict[str, Any]] = None
    image_quality_score: Optional[float] = None
    quality_issues: Optional[Dict[str, Any]] = None
    perceptual_hash: Optional[str] = None
    duplicate_of: Optional[uuid.UUID] = None
    verified_by: Optional[uuid.UUID] = None
    verified_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentVerify(BaseModel):
    """Admin action to verify or reject a document."""
    status: DocumentStatus
    rejection_reason: Optional[str] = None


class MentorDocumentVerify(BaseModel):
    """Mentor action to accept/reject an assigned student's document with guidance."""
    status: DocumentStatus
    rejection_reason: Optional[str] = None
    fix_guidance: Optional[str] = None
    request_resubmission: bool = True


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
    ocr_engine: Optional[str] = None
    extracted_fields: Optional[Dict[str, Any]] = None
    text_preview: Optional[str] = None
    recommendation: Optional[str] = None


class StartExtractionRequest(BaseModel):
    """Request to start OCR extraction on all uploaded documents."""
    document_ids: Optional[List[uuid.UUID]] = None  # If None, process all UPLOADED docs


class ExtractionResultItem(BaseModel):
    """Result of extraction for a single document."""
    document_id: uuid.UUID
    document_type: Optional[str] = None
    document_type_display: Optional[str] = None
    classification_confidence: Optional[float] = None
    ocr_confidence: Optional[float] = None
    ocr_engine: Optional[str] = None
    extracted_fields: Optional[Dict[str, Any]] = None
    status: str
    error: Optional[str] = None


class StartExtractionResponse(BaseModel):
    """Response from the start-extraction endpoint (W3-03 async contract)."""
    job_id: Optional[uuid.UUID] = None
    job_ids: List[uuid.UUID] = Field(default_factory=list)
    document_ids: List[uuid.UUID] = Field(default_factory=list)
    message: str = "Extraction queued successfully"
    total_queued: int = 0
    # Backward compatibility fields
    results: List[ExtractionResultItem] = Field(default_factory=list)
    total_processed: int = 0
    successful: int = 0
    failed: int = 0


class ChangeDocumentTypeRequest(BaseModel):
    """Request to manually change a document's type."""
    document_type: str


class UpdateDocumentFieldsRequest(BaseModel):
    """Request to update a document's extracted fields."""
    fields: Dict[str, Any]


class AdmissionProfile(BaseModel):
    """Consolidated admission profile JSON."""
    aadhaar_card: Dict[str, Any] = {}
    school_leaving_certificate: Dict[str, Any] = {}
    college_leaving_certificate: Dict[str, Any] = {}
    ssc_result: Dict[str, Any] = {}
    hsc_result: Dict[str, Any] = {}


class GenerateProfileResponse(BaseModel):
    """Response from the generate-profile endpoint."""
    profile: AdmissionProfile
    completeness: float
    missing_fields: List[str]


class StudentDocumentSummary(BaseModel):
    """Per-student document verification summary for admin review."""
    id: uuid.UUID
    full_name: str
    email: str
    admission_id: Optional[str] = None
    admission_status: Optional[str] = None
    documents_total: int = 0
    documents_verified: int = 0
    documents_rejected: int = 0
    documents_pending: int = 0
