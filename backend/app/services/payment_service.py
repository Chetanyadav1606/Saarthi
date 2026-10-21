"""
Payment Service — Razorpay test order creation, cryptographic HMAC-SHA256 signature
verification, receipt generation, and admission enrollment automation.
"""

import hmac
import hashlib
import uuid
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional

import httpx
from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.user import User, AdmissionStatus, OnboardingStage
from app.models.payment import FeePayment, PaymentStatus, FeeType
from app.models.task import UserTask, TaskStatus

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

TOTAL_ADMISSION_FEE = sum(item["amount"] for item in DEFAULT_FEE_BREAKDOWN) # 121,000 INR


class PaymentService:
    """Manages student fee payments and Razorpay gateway interactions."""

    def __init__(self):
        self.key_id = settings.RAZORPAY_KEY_ID or "rzp_test_Tdpl4UIKEm20Om"
        self.key_secret = settings.RAZORPAY_KEY_SECRET or "4tRX9gq7JwCFo7OD0ASQ4EnB"
        self.api_url = "https://api.razorpay.com/v1/orders"

    async def create_order(
        self,
        session: AsyncSession,
        user: User,
        amount_in_rupees: int,
        fee_type: str = "admission_full",
        notes: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Create a Razorpay order via REST API or local test order."""
        amount_in_paise = amount_in_rupees * 100
        receipt_no = f"RCP-{datetime.now(timezone.utc).year}-{uuid.uuid4().hex[:8].upper()}"

        order_id = None
        # Attempt calling Razorpay REST API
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
                            "notes": notes or {
                                "user_id": str(user.id),
                                "student_name": user.full_name,
                                "fee_type": fee_type,
                            },
                        },
                    )
                    if resp.status_code in (200, 201):
                        data = resp.json()
                        order_id = data.get("id")
                    else:
                        logger.warning(
                            "Razorpay order API returned %s: %s. Using local test order.",
                            resp.status_code,
                            resp.text,
                        )
            except Exception as e:
                logger.warning("Failed connecting to Razorpay API (%s). Using test fallback.", e)

        # Fallback for test mode if live API request fails or credentials invalid
        if not order_id:
            order_id = f"order_test_{uuid.uuid4().hex[:14]}"

        # Record payment attempt in database
        payment_record = FeePayment(
            user_id=user.id,
            order_id=order_id,
            amount=amount_in_rupees,
            amount_in_paise=amount_in_paise,
            currency="INR",
            status=PaymentStatus.CREATED.value,
            fee_type=fee_type,
            receipt_number=receipt_no,
            notes=str(notes) if notes else None,
        )
        session.add(payment_record)
        await session.flush()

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

        # If running in test mode with mock checkout
        if settings.RAZORPAY_TEST_MODE and signature in ("test_signature", "mock_signature"):
            return True

        if not self.key_secret:
            return settings.RAZORPAY_TEST_MODE

        expected = hmac.new(
            self.key_secret.encode("utf-8"),
            f"{order_id}|{payment_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(expected, signature)

    async def verify_and_capture_payment(
        self,
        session: AsyncSession,
        user: User,
        order_id: str,
        payment_id: str,
        signature: str,
        payment_method: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Verify signature, update payment status, and enroll student."""
        # Check signature
        is_valid = self.verify_signature(order_id, payment_id, signature)
        if not is_valid:
            return {
                "success": False,
                "message": "Invalid payment signature. Transaction could not be verified.",
            }

        # Find payment record
        stmt = select(FeePayment).where(FeePayment.order_id == order_id)
        result = await session.execute(stmt)
        payment = result.scalar_one_or_none()

        if not payment:
            # Create captured payment record if order was created out of band
            receipt_no = f"RCP-{datetime.now(timezone.utc).year}-{uuid.uuid4().hex[:8].upper()}"
            payment = FeePayment(
                user_id=user.id,
                order_id=order_id,
                payment_id=payment_id,
                signature=signature,
                amount=TOTAL_ADMISSION_FEE,
                amount_in_paise=TOTAL_ADMISSION_FEE * 100,
                status=PaymentStatus.CAPTURED.value,
                fee_type=FeeType.ADMISSION_FULL.value,
                payment_method=payment_method or "upi",
                receipt_number=receipt_no,
            )
            session.add(payment)
        else:
            payment.payment_id = payment_id
            payment.signature = signature
            payment.status = PaymentStatus.CAPTURED.value
            payment.payment_method = payment_method or "razorpay"
            payment.updated_at = datetime.utcnow()
            session.add(payment)

        # Transition student to ENROLLED status and ORIENTATION stage
        user.admission_status = AdmissionStatus.ENROLLED
        user.stage = OnboardingStage.ORIENTATION
        user.updated_at = datetime.utcnow()
        session.add(user)

        # Complete fee payment task if assigned
        from app.models.task import OnboardingTask
        task_stmt = (
            select(UserTask)
            .join(OnboardingTask, UserTask.task_id == OnboardingTask.id)
            .where(
                UserTask.user_id == user.id,
                OnboardingTask.title.ilike("%Admission Fee%"),
            )
        )
        task_res = await session.execute(task_stmt)
        fee_task = task_res.scalar_one_or_none()
        if fee_task:
            fee_task.status = TaskStatus.COMPLETED
            fee_task.completed_at = datetime.utcnow()
            session.add(fee_task)

        await session.commit()

        # Emit Socket.IO event if available
        try:
            from app.socket.manager import sio
            await sio.emit(
                "payment_completed",
                {
                    "user_id": str(user.id),
                    "amount": payment.amount,
                    "receipt_number": payment.receipt_number,
                    "admission_status": user.admission_status,
                },
                room=f"user_{user.id}",
            )
        except Exception:
            pass

        return {
            "success": True,
            "message": "Payment verified and recorded successfully! You are now enrolled.",
            "payment_id": payment_id,
            "receipt_number": payment.receipt_number,
            "amount_paid": payment.amount,
            "admission_status": user.admission_status,
            "stage": user.stage,
        }

    async def get_fee_summary(self, session: AsyncSession, user: User) -> Dict[str, Any]:
        """Aggregate total fees, payments made, and pending balance."""
        stmt = (
            select(FeePayment)
            .where(FeePayment.user_id == user.id)
            .order_by(FeePayment.created_at.desc())
        )
        result = await session.execute(stmt)
        payments = result.scalars().all()

        paid_total = sum(p.amount for p in payments if p.status == PaymentStatus.CAPTURED)
        pending = max(0, TOTAL_ADMISSION_FEE - paid_total)

        payment_history = [
            {
                "id": str(p.id),
                "order_id": p.order_id,
                "payment_id": p.payment_id,
                "amount": p.amount,
                "fee_type": p.fee_type,
                "status": p.status,
                "payment_method": p.payment_method,
                "receipt_number": p.receipt_number,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in payments
        ]

        # Installments available
        installments = [
            {
                "label": "Full Payment (100%)",
                "amount": pending,
                "fee_type": "admission_full",
                "description": "Complete total admission fee in a single transaction",
            }
        ]
        if pending > 0:
            installment_1_amt = int(round(pending * 0.6))
            installment_2_amt = pending - installment_1_amt
            installments.append({
                "label": "60% First Installment",
                "amount": installment_1_amt,
                "fee_type": "admission_installment_1",
                "description": "Pay 60% now, remainder before semester start",
            })
            installments.append({
                "label": "40% Second Installment",
                "amount": installment_2_amt,
                "fee_type": "admission_installment_2",
                "description": "Remaining 40% balance",
            })

        return {
            "total_due": TOTAL_ADMISSION_FEE,
            "amount_paid": paid_total,
            "amount_pending": pending,
            "is_fully_paid": pending == 0,
            "admission_status": user.admission_status,
            "stage": user.stage,
            "fee_breakdown": DEFAULT_FEE_BREAKDOWN,
            "payment_history": payment_history,
            "available_installments": installments,
        }


payment_service = PaymentService()
