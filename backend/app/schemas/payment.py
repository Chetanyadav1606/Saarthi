"""
Payment request/response schemas for both legacy fee management
and Razorpay payment gateway integration.
"""

import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from app.models.payment import PaymentStatus


# ─── Legacy Payment Schemas ───────────────────────────────────────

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
    amount: int = Field(..., description="Amount in rupees")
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
    amount: int = Field(..., description="Amount in rupees")
    receipt_number: Optional[str] = None
    paid_at: Optional[datetime] = None


class FeeTypeStatus(BaseModel):
    """Fee status for one fee type for the current student."""
    fee_type: str
    label: str
    amount: int = Field(..., description="Amount in rupees")
    semester_based: bool
    paid_entries: List[PaidEntry] = Field(default_factory=list)
    paid: bool = False


class FeeStatusResponse(BaseModel):
    fee_types: List[FeeTypeStatus]


class PaymentHistoryResponse(BaseModel):
    payments: List[PaymentRead]


# ─── Razorpay Fee Payment Schemas ─────────────────────────────────

class CreateOrderRequest(BaseModel):
    # The amount is client-supplied only so the server can reject a mismatch;
    # the fee catalogue remains the source of truth.
    amount: int = Field(..., gt=0, description="Amount to pay in rupees")
    fee_type: str = Field(
        default="admission_full",
        max_length=64,
        description="Type of fee being paid",
    )
    notes: Optional[Dict[str, Any]] = Field(default=None, description="Optional metadata")


class CreateOrderResponse(BaseModel):
    order_id: str
    amount: int
    amount_in_paise: int
    currency: str
    key_id: str
    fee_type: str
    receipt: str


class VerifyPaymentRequest(BaseModel):
    razorpay_order_id: str = Field(..., min_length=1, max_length=128)
    razorpay_payment_id: str = Field(..., min_length=1, max_length=128)
    razorpay_signature: str = Field(..., min_length=1, max_length=256)
    payment_method: Optional[str] = Field(default=None, max_length=32)


class VerifyPaymentResponse(BaseModel):
    success: bool
    message: str
    payment_id: str
    receipt_number: str
    amount_paid: int
    admission_status: str
    stage: str


class FeeItem(BaseModel):
    label: str
    amount: int
    formatted_amount: str
    mandatory: bool = True


class PaymentHistoryItem(BaseModel):
    id: str
    order_id: str
    payment_id: Optional[str] = None
    amount: int
    fee_type: str
    status: str
    payment_method: Optional[str] = None
    receipt_number: str
    created_at: str


class FeeSummaryResponse(BaseModel):
    total_due: int
    amount_paid: int
    amount_pending: int
    is_fully_paid: bool
    admission_status: str
    stage: str
    fee_breakdown: List[FeeItem]
    payment_history: List[PaymentHistoryItem]
    available_installments: List[Dict[str, Any]]
