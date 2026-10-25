"""Schemas for the agentic admission application."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AdmissionApplicationRead(BaseModel):
    id: str
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    date_of_birth: Optional[str] = None
    address_line1: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = None
    program_choice: Optional[str] = None
    previous_institution: Optional[str] = None
    board_10: Optional[str] = None
    percentage_10: Optional[str] = None
    board_12: Optional[str] = None
    percentage_12: Optional[str] = None

    gender: Optional[str] = None
    aadhaar_masked: Optional[str] = None
    nationality: Optional[str] = None
    category: Optional[str] = None
    stream: Optional[str] = None
    seat_no_10: Optional[str] = None
    seat_no_12: Optional[str] = None
    passing_year_10: Optional[str] = None
    passing_year_12: Optional[str] = None

    guardian_name: Optional[str] = None
    guardian_phone: Optional[str] = None
    extracurriculars: Optional[str] = None
    statement_of_purpose: Optional[str] = None
    pipeline_percent: int = 0
    updated_at: Optional[str] = None


class AdmissionApplicationPatch(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=255)
    email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=32)
    date_of_birth: Optional[str] = None
    address_line1: Optional[str] = Field(default=None, max_length=255)
    city: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=120)
    postal_code: Optional[str] = Field(default=None, max_length=20)
    country: Optional[str] = Field(default=None, max_length=120)
    program_choice: Optional[str] = Field(default=None, max_length=255)
    previous_institution: Optional[str] = Field(default=None, max_length=255)
    board_10: Optional[str] = Field(default=None, max_length=64)
    percentage_10: Optional[str] = Field(default=None, max_length=32)
    board_12: Optional[str] = Field(default=None, max_length=64)
    percentage_12: Optional[str] = Field(default=None, max_length=32)

    gender: Optional[str] = Field(default=None, max_length=32)
    aadhaar_masked: Optional[str] = Field(default=None, max_length=20)
    nationality: Optional[str] = Field(default=None, max_length=120)
    category: Optional[str] = Field(default=None, max_length=64)
    stream: Optional[str] = Field(default=None, max_length=120)
    seat_no_10: Optional[str] = Field(default=None, max_length=64)
    seat_no_12: Optional[str] = Field(default=None, max_length=64)
    passing_year_10: Optional[str] = Field(default=None, max_length=10)
    passing_year_12: Optional[str] = Field(default=None, max_length=10)

    guardian_name: Optional[str] = Field(default=None, max_length=255)
    guardian_phone: Optional[str] = Field(default=None, max_length=32)
    extracurriculars: Optional[str] = Field(default=None, max_length=2000)
    statement_of_purpose: Optional[str] = Field(default=None, max_length=4000)


class AutoFillResponse(BaseModel):
    application: Dict[str, Any]
    auto_filled_fields: List[str]
    still_missing_fields: List[str]
    documents_used: List[Dict[str, Any]]


class AdmissionProfileApplyRequest(BaseModel):
    """Step-3 consolidated profile (same shape as /documents/generate-profile)."""

    profile: Dict[str, Any]


class AdmissionAssistantChatRequest(BaseModel):
    """Optional dedicated endpoint body (same as chat message)."""

    message: str = Field(..., min_length=1, max_length=8000)
    last_question: Optional[str] = Field(default=None, max_length=1000)
    active_slot: Optional[str] = Field(default=None, max_length=64)


class AdmissionAssistantChatResponse(BaseModel):
    answer: str
    application: Dict[str, Any]
    pipeline_percent: int
    fields_updated: List[str] = []


class AdmissionVerificationResponse(BaseModel):
    """Result of cross-verification of student application against uploaded documents."""
    success: bool
    status: str
    message: Optional[str] = None
    verification_score: float = 0.0
    verification_percent: Optional[int] = None
    field_checks: Optional[List[Dict[str, Any]]] = None
    cross_doc_checks: Optional[List[Dict[str, Any]]] = None
    discrepancies: Optional[List[Dict[str, Any]]] = None
    auto_fill_recommendations: Optional[Dict[str, Any]] = None
    documents_analyzed: Optional[int] = 0

