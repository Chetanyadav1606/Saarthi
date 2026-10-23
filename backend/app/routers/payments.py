"""
Payments router — pseudo (mock) fee payment flow.

- GET /fees        — fee status for the current student (amounts + paid entries)
- POST /pay        — create a SUCCESS payment + receipt number (always succeeds)
                    admission payment auto-confirms admission (ENROLLED)
- GET /payments    — payment history for the current student
- GET /receipts/{id}      — a single payment record (ownership-checked)
- GET /receipts/{id}/pdf  — download the receipt PDF (ownership-checked)
"""

import uuid
import logging
from typing import List
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.config import get_settings
from app.database import get_session
from app.middleware.auth import get_current_user
from app.models.user import User, UserRole, AdmissionStatus
from app.models.payment import Payment
from app.schemas.payment import (
    PayRequest, PaymentRead, FeeTypeStatus, FeeStatusResponse,
    PaidEntry, PaymentHistoryResponse,
)
from app.services.fees import fee_catalog
from app.services.fees.receipt_pdf import build_receipt_pdf

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter(prefix="/payments", tags=["Payments"])


def _generate_receipt_number() -> str:
    """Unique receipt number across all students/fee types."""
    suffix = uuid.uuid4().hex[:10].upper()
    return f"RCP-{datetime.utcnow().strftime('%Y%m%d')}-{suffix}"


@router.get("/fees", response_model=FeeStatusResponse)
async def get_fee_status(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List fee types with resolved amounts and paid entries for the current student."""
    payments_stmt = (
        select(Payment)
        .where(Payment.user_id == current_user.id)
        .order_by(Payment.created_at.asc())
    )
    result = await session.execute(payments_stmt)
    payments = result.scalars().all()

    paid_by_fee = {}
    for p in payments:
        paid_by_fee.setdefault(p.fee_type, []).append(p)

    fee_types: List[FeeTypeStatus] = []
    for ft in fee_catalog.all_fee_types():
        amount = fee_catalog.get_fee_amount(
            ft,
            fee_quota=current_user.fee_quota,
            hostel_room_type=current_user.hostel_room_type,
        )
        entries = []
        for p in paid_by_fee.get(ft, []):
            entries.append(PaidEntry(
                semester=p.semester,
                payment_id=p.id,
                amount=p.amount,
                receipt_number=p.receipt_number,
                paid_at=p.paid_at,
            ))
        fee_types.append(FeeTypeStatus(
            fee_type=ft,
            label=fee_catalog.get_fee_label(ft),
            amount=amount,
            semester_based=fee_catalog.is_semester_based(ft),
            paid_entries=entries,
            paid=bool(entries),
        ))

    return FeeStatusResponse(fee_types=fee_types)


@router.post("/pay", response_model=PaymentRead, status_code=201)
async def pay_fee(
    body: PayRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Pseudo-pay a fee. This legacy mock surface is local-development only."""
    if (settings.APP_ENV or "").strip().lower() != "development":
        raise HTTPException(
            status_code=410,
            detail="Legacy mock payment flow is disabled outside development",
        )

    if not fee_catalog.is_valid_fee_type(body.fee_type):
        raise HTTPException(status_code=400, detail="Unknown fee type")

    if body.fee_type == "admission" and not settings.PAYMENT_DEMO_MODE:
        raise HTTPException(
            status_code=403,
            detail=(
                "Admission enrollment requires verified documents and admin "
                "approval; the payment demo shortcut is disabled"
            ),
        )

    semester_based = fee_catalog.is_semester_based(body.fee_type)

    if semester_based:
        if not body.semester:
            raise HTTPException(
                status_code=400,
                detail=f"{body.fee_type.title()} fee requires a semester",
            )
    else:
        if body.semester:
            raise HTTPException(
                status_code=400,
                detail="Admission fee is a one-time payment and has no semester",
            )

    # Duplicate check — one payment per (user, fee_type, semester)
    existing_stmt = (
        select(Payment)
        .where(Payment.user_id == current_user.id)
        .where(Payment.fee_type == body.fee_type)
    )
    if body.semester:
        existing_stmt = existing_stmt.where(Payment.semester == body.semester)
    existing = (await session.execute(existing_stmt)).scalar_one_or_none()
    if existing:
        detail = (
            f"{fee_catalog.get_fee_label(body.fee_type)} for semester {body.semester} already paid"
            if body.semester
            else f"{fee_catalog.get_fee_label(body.fee_type)} already paid"
        )
        raise HTTPException(status_code=409, detail=detail)

    amount = fee_catalog.get_fee_amount(
        body.fee_type,
        fee_quota=current_user.fee_quota,
        hostel_room_type=current_user.hostel_room_type,
    )

    payment = Payment(
        user_id=current_user.id,
        fee_type=body.fee_type,
        semester=body.semester,
        amount=amount,
        receipt_number=_generate_receipt_number(),
        paid_at=datetime.utcnow(),
    )
    session.add(payment)
    await session.flush()

    notice = None
    if body.fee_type == "admission":
        # Confirm admission — always enroll
        current_user.admission_status = AdmissionStatus.ENROLLED
        current_user.updated_at = datetime.utcnow()
        session.add(current_user)

        from app.services.notification.notification_service import notification_service
        notice = await notification_service.create(
            session,
            recipient_id=current_user.id,
            sender_id=None,
            n_type="system_alert",
            title="Admission Confirmed",
            body="Your admission fee has been received. Your admission is confirmed.",
            payload={"route": "/payment"},
        )

    await session.commit()

    if notice:
        from app.socket.manager import emit_notification, _serialize_notification
        try:
            await emit_notification(str(notice.recipient_id), _serialize_notification(notice))
        except Exception as e:
            logger.warning(f"Failed to emit payment notification: {e}")

    return PaymentRead.model_validate(payment)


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
