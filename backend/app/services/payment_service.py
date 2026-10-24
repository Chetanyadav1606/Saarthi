"""
Payment Service — Razorpay order creation, HMAC-SHA256 signature verification,
receipt metadata, and admission enrollment gating.

Money rules (PLAN A-20):
- API/schema amounts are rupees; only the Razorpay SDK boundary uses paise.
- The server derives the amount from the fee catalogue and rejects client
  amount mismatches instead of trusting the browser.
- Verification checks order ownership, amount, status and signature, and is
  idempotent for a successful replay.
"""

import hashlib
import hmac
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.config import get_settings
from app.models.document import Document, DocumentStatus
from app.models.payment import FeePayment, FeeType, PaymentStatus
from app.models.task import OnboardingTask, TaskStatus, UserTask
from app.models.user import AdmissionStatus, OnboardingStage, User
from app.services.fees import fee_catalog

logger = logging.getLogger(__name__)
settings = get_settings()

DEFAULT_FEE_BREAKDOWN = [
    {"label": "Tuition Fee (Merit Quota)", "amount": 85000, "formatted_amount": "₹85,000", "mandatory": True},
    {"label": "Development Fee", "amount": 12000, "formatted_amount": "₹12,000", "mandatory": True},
    {"label": "Laboratory Fee", "amount": 5000, "formatted_amount": "₹5,000", "mandatory": True},
    {"label": "Library Fee", "amount": 3000, "formatted_amount": "₹3,000", "mandatory": True},
    {"label": "Exam Fee", "amount": 4000, "formatted_amount": "₹4,000", "mandatory": True},
    {"label": "Student Welfare Fund", "amount": 2000, "formatted_amount": "₹2,000", "mandatory": True},
    {"label": "Caution Deposit (Refundable)", "amount": 10000, "formatted_amount": "₹10,000", "mandatory": True},
]

TOTAL_ADMISSION_FEE = sum(item["amount"] for item in DEFAULT_FEE_BREAKDOWN)  # 121,000 INR

ADMISSION_FEE_TYPES = {
    FeeType.ADMISSION_FULL.value,
    FeeType.ADMISSION_INSTALLMENT_1.value,
    FeeType.ADMISSION_INSTALLMENT_2.value,
}
# Historical records may use the old "admission_fee" label.
ADMISSION_STORED_FEE_TYPES = ADMISSION_FEE_TYPES | {"admission_fee"}
SUPPORTED_FEE_TYPES = ADMISSION_FEE_TYPES | {FeeType.HOSTEL_FEE.value}
FEE_TYPE_ALIASES = {
    "admission": FeeType.ADMISSION_FULL.value,
    "admission_fee": FeeType.ADMISSION_FULL.value,
    "hostel": FeeType.HOSTEL_FEE.value,
}
CAPTURED_STATUSES = {
    PaymentStatus.CAPTURED.value,
    PaymentStatus.SUCCESS.value,
}


class PaymentError(Exception):
    """A payment request that must fail closed with a specific HTTP status."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _enum_value(value: Any) -> Any:
    return value.value if hasattr(value, "value") else value


def _normalize_fee_type(fee_type: str) -> str:
    normalized = (fee_type or "").strip().lower()
    normalized = FEE_TYPE_ALIASES.get(normalized, normalized)
    if normalized not in SUPPORTED_FEE_TYPES:
        raise PaymentError(f"Unsupported fee type: {fee_type}", 400)
    return normalized


def _admission_total_rupees(user: User) -> int:
    return fee_catalog.get_fee_amount(
        "admission",
        fee_quota=user.fee_quota,
        hostel_room_type=user.hostel_room_type,
    )


def _installment_amounts(
    total_due: int,
    pending: int,
    *,
    paid_first: int = 0,
    paid_second: int = 0,
) -> tuple[Optional[int], Optional[int]]:
    """Return the currently payable 60% / 40% installment amounts.

    The split is based on the full admission fee, not the shrinking pending
    balance, so a student who paid the first 60% is asked for the original 40%
    remainder. If a legacy partial payment exists, the two installments still
    partition whatever is pending.
    """
    first_target = int(round(total_due * 0.6))
    second_target = total_due - first_target

    if pending <= 0:
        return None, None

    remaining_first = max(0, first_target - paid_first)
    remaining_second = max(0, second_target - paid_second)

    if remaining_first > 0:
        first = min(remaining_first, pending)
        second = (
            min(remaining_second, pending - first)
            if remaining_second > 0
            else None
        )
    else:
        first = None
        second = min(remaining_second, pending) if remaining_second > 0 else None

    return (first if first and first > 0 else None), (
        second if second and second > 0 else None
    )


def _build_fee_breakdown(user: User, total_due: int) -> list[dict]:
    quota = (user.fee_quota or "merit").strip().title()
    breakdown = [dict(item) for item in DEFAULT_FEE_BREAKDOWN]
    breakdown[0]["label"] = f"Tuition Fee ({quota} Quota)"
    delta = total_due - TOTAL_ADMISSION_FEE
    if delta:
        breakdown[0]["amount"] += delta
        breakdown[0]["formatted_amount"] = f"₹{breakdown[0]['amount']:,}"
    return breakdown


def _failure(message: str, status_code: int = 400) -> Dict[str, Any]:
    return {"success": False, "message": message, "status_code": status_code}


class PaymentService:
    """Manages student fee payments and Razorpay gateway interactions."""

    def __init__(self):
        # Never fall back to credentials committed in source control. If these
        # are empty, order creation fails closed outside the local test path.
        self.key_id = settings.RAZORPAY_KEY_ID
        self.key_secret = settings.RAZORPAY_KEY_SECRET
        self.api_url = "https://api.razorpay.com/v1/orders"

    async def _captured_total(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        fee_types: Optional[set[str]] = None,
        *,
        exclude_payment_id: Optional[uuid.UUID] = None,
    ) -> int:
        stmt = select(FeePayment).where(
            FeePayment.user_id == user_id,
            FeePayment.status.in_(list(CAPTURED_STATUSES)),
        )
        if fee_types is not None:
            stmt = stmt.where(FeePayment.fee_type.in_(list(fee_types)))
        if exclude_payment_id is not None:
            stmt = stmt.where(FeePayment.id != exclude_payment_id)
        result = await session.execute(stmt)
        return sum(p.amount for p in result.scalars().all())

    async def _expected_amount(
        self,
        session: AsyncSession,
        user: User,
        fee_type: str,
    ) -> int:
        """Derive the amount (rupees) the server will accept for this fee."""
        fee_type = _normalize_fee_type(fee_type)

        if fee_type in ADMISSION_FEE_TYPES:
            total_due = _admission_total_rupees(user)
            paid = await self._captured_total(
                session, user.id, ADMISSION_STORED_FEE_TYPES
            )
            pending = max(0, total_due - paid)
            if pending <= 0:
                raise PaymentError("No outstanding admission fee balance", 400)

            if fee_type == FeeType.ADMISSION_FULL.value:
                return pending

            paid_first = await self._captured_total(
                session, user.id, {FeeType.ADMISSION_INSTALLMENT_1.value}
            )
            paid_second = await self._captured_total(
                session, user.id, {FeeType.ADMISSION_INSTALLMENT_2.value}
            )
            first, second = _installment_amounts(
                total_due,
                pending,
                paid_first=paid_first,
                paid_second=paid_second,
            )

            if fee_type == FeeType.ADMISSION_INSTALLMENT_1.value:
                if first is None:
                    raise PaymentError(
                        "The first installment is already paid or no balance remains",
                        400,
                    )
                return first
            if second is None:
                raise PaymentError(
                    "The second installment is already paid or no balance remains",
                    400,
                )
            return second

        if fee_type == FeeType.HOSTEL_FEE.value:
            total_due = fee_catalog.get_fee_amount(
                "hostel",
                fee_quota=user.fee_quota,
                hostel_room_type=user.hostel_room_type,
            )
            paid = await self._captured_total(
                session, user.id, {FeeType.HOSTEL_FEE.value}
            )
            pending = max(0, total_due - paid)
            if pending <= 0:
                raise PaymentError("No outstanding hostel fee balance", 400)
            return pending

        raise PaymentError(f"Unsupported fee type: {fee_type}", 400)

    async def _create_gateway_order(
        self,
        amount_in_paise: int,
        receipt_no: str,
        notes: Dict[str, Any],
    ) -> str:
        """Create a Razorpay order, with a local-only mock fallback."""
        if self.key_id and self.key_secret:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(
                        self.api_url,
                        auth=(self.key_id, self.key_secret),
                        json={
                            "amount": amount_in_paise,
                            "currency": "INR",
                            "receipt": receipt_no,
                            "notes": notes,
                        },
                    )
                if resp.status_code in (200, 201):
                    order_id = (resp.json() or {}).get("id")
                    if order_id:
                        return order_id
                logger.warning(
                    "Razorpay order API returned %s: %s",
                    resp.status_code,
                    resp.text[:500],
                )
            except Exception as exc:  # network / malformed response
                logger.warning("Failed connecting to Razorpay API: %s", exc)

            if not (
                (settings.APP_ENV or "").strip().lower() == "development"
                and settings.RAZORPAY_TEST_MODE
            ):
                raise PaymentError(
                    "Payment gateway could not create the order. Please try again later.",
                    502,
                )
        elif not (
            (settings.APP_ENV or "").strip().lower() == "development"
            and settings.RAZORPAY_TEST_MODE
        ):
            raise PaymentError("Payment gateway is not configured", 503)

        # Local mock checkout only. Production never reaches this branch.
        return f"order_test_{uuid.uuid4().hex[:14]}"

    async def create_order(
        self,
        session: AsyncSession,
        user: User,
        amount_in_rupees: int,
        fee_type: str = FeeType.ADMISSION_FULL.value,
        notes: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Validate the client amount against the catalogue and create an order."""
        fee_type = _normalize_fee_type(fee_type)
        expected_amount = await self._expected_amount(session, user, fee_type)

        if amount_in_rupees != expected_amount:
            raise PaymentError(
                "Amount mismatch: the server expected "
                f"₹{expected_amount:,} for {fee_type}, not ₹{amount_in_rupees:,}.",
                400,
            )

        amount_in_paise = amount_in_rupees * 100
        receipt_no = f"RCP-{datetime.now(timezone.utc).year}-{uuid.uuid4().hex[:8].upper()}"

        # Server-owned notes cannot be spoofed by the browser.
        order_notes: Dict[str, Any] = dict(notes or {})
        order_notes.update(
            {
                "user_id": str(user.id),
                "student_name": user.full_name,
                "fee_type": fee_type,
            }
        )

        order_id = await self._create_gateway_order(
            amount_in_paise=amount_in_paise,
            receipt_no=receipt_no,
            notes=order_notes,
        )

        payment_record = FeePayment(
            user_id=user.id,
            order_id=order_id,
            amount=amount_in_rupees,
            amount_in_paise=amount_in_paise,
            currency="INR",
            status=PaymentStatus.CREATED.value,
            fee_type=fee_type,
            receipt_number=receipt_no,
            notes=str(order_notes)[:1000],
        )
        session.add(payment_record)
        await session.flush()

        from app.services.core.audit_service import audit_service
        await audit_service.log(
            session,
            action="payment.order_created",
            resource="payment_order",
            user_id=user.id,
            user_email=user.email,
            resource_id=order_id,
            details={
                "amount": amount_in_rupees,
                "amount_in_paise": amount_in_paise,
                "fee_type": fee_type,
                "receipt_number": receipt_no,
            },
        )
        await session.commit()

        return {
            "order_id": order_id,
            "amount": amount_in_rupees,
            "amount_in_paise": amount_in_paise,
            "currency": "INR",
            "key_id": self.key_id,
            "fee_type": fee_type,
            "receipt": receipt_no,
        }

    def verify_signature(
        self,
        order_id: str,
        payment_id: str,
        signature: str,
    ) -> bool:
        """Cryptographically verify the Razorpay payment signature."""
        if not signature or not payment_id or not order_id:
            return False

        # The mock bypass is local-only and requires both explicit switches.
        if (
            (settings.APP_ENV or "").strip().lower() == "development"
            and settings.RAZORPAY_TEST_MODE
            and signature in ("test_signature", "mock_signature")
        ):
            return True

        if not self.key_secret:
            return False

        expected = hmac.new(
            self.key_secret.encode("utf-8"),
            f"{order_id}|{payment_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(expected, signature)

    async def _find_order(
        self, session: AsyncSession, order_id: str
    ) -> Optional[FeePayment]:
        stmt = (
            select(FeePayment)
            .where(FeePayment.order_id == order_id)
            .order_by(FeePayment.created_at.desc())
            .limit(1)
            .with_for_update()
        )
        result = await session.execute(stmt)
        return result.scalars().first()

    async def _has_verified_document(
        self, session: AsyncSession, user_id: uuid.UUID
    ) -> bool:
        stmt = (
            select(Document.id)
            .where(
                Document.user_id == user_id,
                Document.status == DocumentStatus.VERIFIED,
            )
            .limit(1)
        )
        result = await session.execute(stmt)
        return result.first() is not None

    async def _can_enroll(
        self,
        session: AsyncSession,
        user: User,
        payment: Optional[FeePayment] = None,
    ) -> tuple[bool, Optional[str]]:
        """Enrollment authority: demo shortcut or approval + docs + full fee."""
        status = _enum_value(user.admission_status)
        if status == AdmissionStatus.ENROLLED.value:
            return True, None

        if (
            (settings.APP_ENV or "").strip().lower() == "development"
            and settings.PAYMENT_DEMO_MODE
        ):
            return True, None

        if payment and payment.fee_type not in ADMISSION_STORED_FEE_TYPES:
            return False, "a completed admission fee payment"

        missing: list[str] = []
        if status != AdmissionStatus.APPROVED.value:
            missing.append("admin approval")
        if not await self._has_verified_document(session, user.id):
            missing.append("verified documents")
        if payment:
            paid = await self._captured_total(
                session, user.id, ADMISSION_STORED_FEE_TYPES
            )
            if paid < _admission_total_rupees(user):
                missing.append("full admission fee payment")

        if missing:
            return False, " and ".join(missing)
        return True, None

    async def _complete_fee_task(
        self, session: AsyncSession, user_id: uuid.UUID
    ) -> None:
        task_stmt = (
            select(UserTask)
            .join(OnboardingTask, UserTask.task_id == OnboardingTask.id)
            .where(
                UserTask.user_id == user_id,
                OnboardingTask.title.ilike("%Admission Fee%"),
            )
            .limit(1)
        )
        task_res = await session.execute(task_stmt)
        fee_task = task_res.scalars().first()
        if fee_task:
            fee_task.status = TaskStatus.COMPLETED
            fee_task.completed_at = datetime.utcnow()
            session.add(fee_task)

    def _success_result(
        self,
        payment: FeePayment,
        user: User,
        *,
        message: Optional[str] = None,
    ) -> Dict[str, Any]:
        status = _enum_value(user.admission_status)
        stage = _enum_value(user.stage)
        if message is None:
            if status == AdmissionStatus.ENROLLED.value:
                message = (
                    "Payment verified and recorded successfully! "
                    "You are now enrolled."
                )
            else:
                message = (
                    "Payment recorded successfully. Enrollment is pending "
                    "verified documents and admin approval."
                )
        return {
            "success": True,
            "message": message,
            "payment_id": payment.payment_id or "",
            "receipt_number": payment.receipt_number or "",
            "amount_paid": payment.amount,
            "admission_status": status,
            "stage": stage,
        }

    async def verify_and_capture_payment(
        self,
        session: AsyncSession,
        user: User,
        order_id: str,
        payment_id: str,
        signature: str,
        payment_method: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Verify, capture, and (when authorized) enroll. Safe to replay."""
        async def _record_failure(msg: str, status_code: int) -> Dict[str, Any]:
            try:
                from app.services.core.audit_service import audit_service
                await audit_service.log(
                    session,
                    action="payment.failed",
                    resource="payment",
                    user_id=user.id,
                    user_email=user.email,
                    resource_id=payment_id or order_id,
                    details={"order_id": order_id, "reason": msg},
                    success=False,
                )
                await session.commit()
            except Exception as log_exc:
                logger.warning("Failed to record payment failure audit: %s", log_exc)
            return _failure(msg, status_code)

        if not self.verify_signature(order_id, payment_id, signature):
            return await _record_failure(
                "Invalid payment signature. Transaction could not be verified.",
                400,
            )

        payment = await self._find_order(session, order_id)
        if not payment:
            # Never create a captured payment for an order we did not issue.
            return await _record_failure(
                "Payment order not found. Create the order through Saarthi first.",
                404,
            )

        if payment.user_id != user.id:
            return await _record_failure("This payment order does not belong to you.", 403)

        if payment.currency != "INR":
            return await _record_failure("Unsupported payment currency.", 400)
        if payment.amount <= 0 or payment.amount_in_paise != payment.amount * 100:
            return await _record_failure("Payment order amount is invalid.", 400)

        payment_status = _enum_value(payment.status)
        if payment_status in CAPTURED_STATUSES:
            if payment.payment_id == payment_id:
                # Idempotent replay: return the original result without
                # re-enrolling, re-notifying, or touching the fee task.
                return self._success_result(payment, user)
            return await _record_failure(
                "This order has already been captured by another payment.",
                409,
            )

        if payment_status in (PaymentStatus.FAILED.value, PaymentStatus.REFUNDED.value):
            return await _record_failure("This payment order can no longer be used.", 409)
        if payment.payment_id and payment.payment_id != payment_id:
            return await _record_failure(
                "This order is already linked to another payment.",
                409,
            )

        try:
            expected_amount = await self._expected_amount(
                session, user, payment.fee_type
            )
        except PaymentError as exc:
            return await _record_failure(exc.message, exc.status_code)

        if payment.amount != expected_amount:
            return await _record_failure(
                "Order amount does not match the current fee due "
                f"(expected ₹{expected_amount:,}).",
                400,
            )

        payment.payment_id = payment_id
        payment.signature = signature
        payment.status = PaymentStatus.CAPTURED.value
        payment.payment_method = payment_method or "razorpay"
        payment.updated_at = datetime.utcnow()
        payment.error_code = None
        payment.error_description = None
        session.add(payment)
        await session.flush()

        can_enroll, pending_reason = await self._can_enroll(
            session, user, payment
        )
        if can_enroll:
            user.admission_status = AdmissionStatus.ENROLLED
            user.stage = OnboardingStage.ORIENTATION
            user.updated_at = datetime.utcnow()
            session.add(user)
            await self._complete_fee_task(session, user.id)

        from app.services.notification.notification_service import (
            notification_service,
        )

        is_admission_payment = payment.fee_type in ADMISSION_STORED_FEE_TYPES
        if can_enroll and is_admission_payment:
            title = "Admission Confirmed"
            body = (
                "Your admission fee has been received and your enrollment is "
                "confirmed."
            )
        elif can_enroll:
            title = "Payment Received"
            body = "Your fee payment has been recorded successfully."
        else:
            title = "Fee Payment Received"
            body = (
                "Your payment has been recorded. Enrollment is pending "
                f"{pending_reason or 'admission approval'}."
            )

        notice = await notification_service.create(
            session,
            recipient_id=user.id,
            sender_id=None,
            n_type="system_alert",
            title=title,
            body=body,
            payload={
                "route": "/payment",
                "order_id": payment.order_id,
                "fee_type": payment.fee_type,
                "admission_status": _enum_value(user.admission_status),
            },
        )

        from app.services.core.audit_service import audit_service
        await audit_service.log(
            session,
            action="payment.captured",
            resource="payment",
            user_id=user.id,
            user_email=user.email,
            resource_id=payment_id,
            details={
                "order_id": order_id,
                "amount": payment.amount,
                "fee_type": payment.fee_type,
                "enrolled": can_enroll,
            },
        )

        await session.commit()

        # Persistence is committed before any live delivery.
        try:
            from app.socket.manager import (
                _serialize_notification,
                emit_notification,
                emit_to_user,
            )

            await emit_notification(
                str(notice.recipient_id), _serialize_notification(notice)
            )
            await emit_to_user(
                str(user.id),
                "payment_completed",
                {
                    "user_id": str(user.id),
                    "amount": payment.amount,
                    "receipt_number": payment.receipt_number,
                    "admission_status": _enum_value(user.admission_status),
                },
            )
        except Exception as exc:
            logger.warning("Failed to emit payment notification: %s", exc)

        return self._success_result(payment, user)

    async def get_fee_summary(self, session: AsyncSession, user: User) -> Dict[str, Any]:
        """Aggregate total fees, payments made, and pending balance."""
        stmt = (
            select(FeePayment)
            .where(FeePayment.user_id == user.id)
            .order_by(FeePayment.created_at.desc())
        )
        result = await session.execute(stmt)
        payments = result.scalars().all()

        captured = [
            p for p in payments if _enum_value(p.status) in CAPTURED_STATUSES
        ]
        paid_total = sum(
            p.amount
            for p in captured
            if p.fee_type in ADMISSION_STORED_FEE_TYPES
        )
        paid_first = sum(
            p.amount
            for p in captured
            if p.fee_type == FeeType.ADMISSION_INSTALLMENT_1.value
        )
        paid_second = sum(
            p.amount
            for p in captured
            if p.fee_type == FeeType.ADMISSION_INSTALLMENT_2.value
        )
        total_due = _admission_total_rupees(user)
        pending = max(0, total_due - paid_total)

        payment_history = [
            {
                "id": str(p.id),
                "order_id": p.order_id,
                "payment_id": p.payment_id,
                "amount": p.amount,
                "fee_type": p.fee_type,
                "status": _enum_value(p.status),
                "payment_method": p.payment_method,
                "receipt_number": p.receipt_number or "",
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in payments
        ]

        installments = [
            {
                "label": "Full Payment (100%)",
                "amount": pending,
                "fee_type": FeeType.ADMISSION_FULL.value,
                "description": "Complete total admission fee in a single transaction",
            }
        ]
        if pending > 0:
            installment_1_amt, installment_2_amt = _installment_amounts(
                total_due,
                pending,
                paid_first=paid_first,
                paid_second=paid_second,
            )
            if installment_1_amt is not None:
                installments.append(
                    {
                        "label": "60% First Installment",
                        "amount": installment_1_amt,
                        "fee_type": FeeType.ADMISSION_INSTALLMENT_1.value,
                        "description": "Pay 60% now, remainder before semester start",
                    }
                )
            if installment_2_amt is not None:
                installments.append(
                    {
                        "label": "40% Second Installment",
                        "amount": installment_2_amt,
                        "fee_type": FeeType.ADMISSION_INSTALLMENT_2.value,
                        "description": "Remaining 40% balance",
                    }
                )

        return {
            "total_due": total_due,
            "amount_paid": paid_total,
            "amount_pending": pending,
            "is_fully_paid": pending == 0,
            "admission_status": _enum_value(user.admission_status),
            "stage": _enum_value(user.stage),
            "fee_breakdown": _build_fee_breakdown(user, total_due),
            "payment_history": payment_history,
            "available_installments": installments,
        }


payment_service = PaymentService()
