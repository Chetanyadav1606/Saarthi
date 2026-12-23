"""
Payments router: read-only access to payments made before Razorpay (A-19).
All new payments go through /payment/*.

- GET /payments           : legacy payment history
- GET /receipts/{id}      : one legacy payment record
- GET /receipts/{id}/pdf  : its receipt as a PDF
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.config import get_settings
from app.database import get_session
from app.middleware.auth import get_current_user
from app.models.user import User, UserRole
from app.models.payment import Payment
from app.schemas.payment import (
    PaymentRead, PaymentHistoryResponse,
)
from app.services.fees.receipt_pdf import build_receipt_pdf

settings = get_settings()

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.get("/payments", response_model=PaymentHistoryResponse)
async def payment_history(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Full payment history for the current student."""
    stmt = (
        select(Payment)
        .where(Payment.user_id == current_user.id)
        .order_by(Payment.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await session.execute(stmt)
    payments = result.scalars().all()
    return PaymentHistoryResponse(
        payments=[PaymentRead.model_validate(p) for p in payments]
    )


async def _get_owned_payment(
    payment_id: uuid.UUID,
    session: AsyncSession,
    current_user: User,
) -> Payment:
    payment = await session.get(Payment, payment_id)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    if payment.user_id != current_user.id and current_user.role == UserRole.STUDENT:
        raise HTTPException(status_code=403, detail="Access denied")
    return payment


def _build_receipt_filename(payment: Payment, admission_id: str | None) -> str:
    """Build a stable receipt filename that is useful for students and admins."""
    parts = ["Receipt"]
    if admission_id:
        parts.append(admission_id.strip())
    if payment.receipt_number:
        parts.append(payment.receipt_number)
    else:
        parts.append(str(payment.id))
    return "-".join(parts) + ".pdf"


@router.get("/receipts/{payment_id}", response_model=PaymentRead)
async def get_receipt(
    payment_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get a single payment/receipt record."""
    payment = await _get_owned_payment(payment_id, session, current_user)
    return PaymentRead.model_validate(payment)


@router.get("/receipts/{payment_id}/pdf")
async def download_receipt_pdf(
    payment_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Download the receipt PDF for a payment."""
    payment = await _get_owned_payment(payment_id, session, current_user)

    pdf_bytes = build_receipt_pdf(
        receipt_number=payment.receipt_number or "N/A",
        paid_at=(payment.paid_at or payment.created_at).strftime("%d %b %Y, %I:%M %p"),
        student_name=current_user.full_name,
        admission_id=current_user.admission_id,
        fee_type=payment.fee_type,
        semester=payment.semester,
        amount=payment.amount,
    )

    filename = _build_receipt_filename(payment, current_user.admission_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
