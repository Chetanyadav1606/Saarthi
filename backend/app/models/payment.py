"""
Payment model — records fee payments (admission, hostel, mess) and receipts.
Admission fee is one-time; hostel and mess fees are per-semester.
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
    SUCCESS = "success"
    PENDING = "pending"
    FAILED = "failed"


class Payment(SQLModel, table=True):
    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("user_id", "fee_type", "semester", name="uq_payment_user_fee_semester"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)

    # Fee identity
    fee_type: str = Field(max_length=32, index=True)  # admission | hostel | mess
    semester: Optional[str] = Field(default=None, max_length=16)  # None for admission

    # Amount in paise (integer)
    amount: int = Field(default=0)
    status: PaymentStatus = Field(default=PaymentStatus.SUCCESS)
    receipt_number: Optional[str] = Field(default=None, max_length=64, unique=True, index=True)
    error_message: Optional[str] = Field(default=None)

    # Timestamps
    paid_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    user: Optional["User"] = Relationship(back_populates="payments")
