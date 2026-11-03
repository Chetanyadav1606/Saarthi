"""
Fee Payment Model — tracks student fee transactions, Razorpay order/payment IDs,
verification status, receipts, and installment records.
"""

import uuid
import enum
from datetime import datetime
from typing import Optional, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import UniqueConstraint

if TYPE_CHECKING:
    from app.models.user import User


class PaymentStatus(str, enum.Enum):
    CREATED = "created"
    ATTEMPTED = "attempted"
    CAPTURED = "captured"
    SUCCESS = "success"
    PENDING = "pending"
    FAILED = "failed"
    REFUNDED = "refunded"


class FeeType(str, enum.Enum):
    ADMISSION_FULL = "admission_full"
    ADMISSION_INSTALLMENT_1 = "admission_installment_1"
    ADMISSION_INSTALLMENT_2 = "admission_installment_2"
    HOSTEL_FEE = "hostel_fee"
    EXAM_FEE = "exam_fee"


class Payment(SQLModel, table=True):
    """Legacy payment model preserved for backward compatibility."""
    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("user_id", "fee_type", "semester", name="uq_payment_user_fee_semester"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)

    fee_type: str = Field(max_length=32, index=True)
    semester: Optional[str] = Field(default=None, max_length=16)

    amount: int = Field(default=0, description="Amount in rupees")
    status: PaymentStatus = Field(default=PaymentStatus.SUCCESS)
    receipt_number: Optional[str] = Field(default=None, max_length=64, unique=True, index=True)
    error_message: Optional[str] = Field(default=None)

    paid_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    user: Optional["User"] = Relationship(back_populates="payments")


class FeePayment(SQLModel, table=True):
    """Razorpay fee payment transaction model."""
    __tablename__ = "fee_payments"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)

    order_id: str = Field(index=True, max_length=128)
    payment_id: Optional[str] = Field(default=None, index=True, max_length=128)
    signature: Optional[str] = Field(default=None, max_length=256)

    amount: int = Field(ge=0, description="Amount in rupees")
    amount_in_paise: int = Field(ge=0, description="Amount in paise (amount * 100)")
    currency: str = Field(default="INR", max_length=8)

    status: str = Field(default=PaymentStatus.CREATED.value, max_length=32, index=True)
    fee_type: str = Field(default=FeeType.ADMISSION_FULL.value, max_length=64)
    payment_method: Optional[str] = Field(default=None, max_length=32)

    receipt_number: str = Field(index=True, max_length=64)
    notes: Optional[str] = Field(default=None, max_length=1000)

    error_code: Optional[str] = Field(default=None, max_length=64)
    error_description: Optional[str] = Field(default=None, max_length=500)

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    user: Optional["User"] = Relationship(
        sa_relationship_kwargs={"foreign_keys": "[FeePayment.user_id]"},
    )
