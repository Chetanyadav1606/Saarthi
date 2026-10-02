"""
Payment request/response schemas.
"""

import uuid
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field
from app.models.payment import PaymentStatus


class PayRequest(BaseModel):
    """Pay a fee. semester is required for hostel/mess, must be None for admission."""
    fee_type: str
    semester: Optional[str] = None


class PaymentRead(BaseModel):
    """A single payment record."""
    id: uuid.UUID
    user_id: uuid.UUID
    fee_type: str
    semester: Optional[str] = None
    amount: int  # paise
    status: PaymentStatus
    receipt_number: Optional[str] = None
    paid_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class PaidEntry(BaseModel):
    """A paid installment of a fee type (semester + payment info)."""
    semester: Optional[str] = None
    payment_id: uuid.UUID
    amount: int
    receipt_number: Optional[str] = None
    paid_at: Optional[datetime] = None


class FeeTypeStatus(BaseModel):
    """Fee status for one fee type for the current student."""
    fee_type: str
    label: str
    amount: int  # paise
    semester_based: bool
    paid_entries: List[PaidEntry] = Field(default_factory=list)
    paid: bool = False


class FeeStatusResponse(BaseModel):
    fee_types: List[FeeTypeStatus]


class PaymentHistoryResponse(BaseModel):
    payments: List[PaymentRead]
