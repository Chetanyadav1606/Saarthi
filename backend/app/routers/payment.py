"""
Payment Router — endpoints for student fee payment, Razorpay orders,
cryptographic verification, and official receipts.
"""

import uuid

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, or_

from app.database import get_session
from app.middleware.auth import get_current_user, get_current_user_flexible
from app.models.user import User
from app.models.payment import FeePayment
from app.schemas.payment import (
    CreateOrderRequest,
    CreateOrderResponse,
    VerifyPaymentRequest,
    VerifyPaymentResponse,
    FeeSummaryResponse,
)
from app.services.payment_service import PaymentError, payment_service
from app.services.fees.receipt_pdf import build_receipt_pdf
from app.services.fees.fee_catalog import get_fee_label

router = APIRouter(prefix="/payment", tags=["Fee Payment & Razorpay"])


@router.get("/summary", response_model=FeeSummaryResponse)
async def get_my_fee_summary(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Fetch current user's fee structure, payments made, and pending balance."""
    summary = await payment_service.get_fee_summary(session, current_user)
    return FeeSummaryResponse(**summary)


@router.post("/create-order", response_model=CreateOrderResponse)
async def create_payment_order(
    request: CreateOrderRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Create a new Razorpay order after validating the server-derived amount."""
    try:
        order = await payment_service.create_order(
            session=session,
            user=current_user,
            amount_in_rupees=request.amount,
            fee_type=request.fee_type,
            notes=request.notes,
        )
    except PaymentError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.message,
        ) from exc
    return CreateOrderResponse(**order)


@router.post("/verify", response_model=VerifyPaymentResponse)
async def verify_payment(
    request: VerifyPaymentRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """
    Verify Razorpay signature, validate order ownership/amount/status, mark the
    fee payment captured, and enroll only when the enrollment gate allows it.
    """
    res = await payment_service.verify_and_capture_payment(
        session=session,
        user=current_user,
        order_id=request.razorpay_order_id,
        payment_id=request.razorpay_payment_id,
        signature=request.razorpay_signature,
        payment_method=request.payment_method,
    )
    if not res.get("success"):
        raise HTTPException(
            status_code=res.get("status_code", 400),
            detail=res.get("message", "Payment verification failed"),
        )
    return VerifyPaymentResponse(**res)


async def _resolve_fee_payment(identifier: str, session: AsyncSession, current_user: User) -> FeePayment:
    try:
        pid = uuid.UUID(identifier)
        stmt = select(FeePayment).where(FeePayment.id == pid)
    except ValueError:
        stmt = select(FeePayment).where(
            or_(
                FeePayment.receipt_number == identifier,
                FeePayment.order_id == identifier,
                FeePayment.payment_id == identifier,
            )
        )
    result = await session.execute(stmt)
    payment = result.scalar_one_or_none()

    if not payment:
        raise HTTPException(status_code=404, detail="Payment record not found")

    if current_user.role == "student" and payment.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to access this receipt")

    return payment


@router.get("/receipt/{identifier}", response_class=HTMLResponse)
async def get_fee_receipt(
    identifier: str,
    token: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user_flexible),
):
    """Generate a printable HTML admission fee receipt by payment UUID, receipt number, or order ID."""
    payment = await _resolve_fee_payment(identifier, session, current_user)

    formatted_date = payment.created_at.strftime("%B %d, %Y %I:%M %p")
    fee_title = get_fee_label(payment.fee_type)
    dept_val = current_user.department or "Engineering Admissions"
    adm_id = current_user.admission_id or f"ADM-{payment.created_at.year}-{str(current_user.id)[:6].upper()}"
    quota_val = (current_user.fee_quota or "Merit").title()
    token_qs = f"?token={token}" if token else ""

    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Fee Receipt - {payment.receipt_number}</title>
        <style>
            body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; margin: 40px; color: #1e293b; background: #f8fafc; }}
            .receipt-box {{ max-width: 680px; margin: auto; padding: 35px; border: 1px solid #e2e8f0; border-radius: 14px; box-shadow: 0 4px 12px -2px rgba(0,0,0,0.08); background: #ffffff; }}
            .header {{ text-align: center; border-bottom: 2px solid #4f46e5; padding-bottom: 22px; }}
            .logo {{ font-size: 22px; font-weight: 800; color: #4f46e5; letter-spacing: -0.5px; }}
            .sub-header {{ color: #64748b; font-size: 13px; margin-top: 4px; }}
            .badge {{ display: inline-block; padding: 4px 14px; background: #ecfdf5; color: #047857; font-weight: 700; border-radius: 9999px; font-size: 12px; margin-top: 12px; border: 1px solid #a7f3d0; }}
            .details {{ margin: 25px 0; }}
            .row {{ display: flex; justify-content: space-between; padding: 9px 0; border-bottom: 1px solid #f1f5f9; font-size: 14px; }}
            .label {{ color: #64748b; font-weight: 500; }}
            .val {{ font-weight: 600; color: #0f172a; text-align: right; }}
            .amount-total {{ background: #f8fafc; padding: 18px; border-radius: 10px; margin-top: 22px; display: flex; justify-content: space-between; align-items: center; border: 1px solid #e2e8f0; }}
            .total-title {{ font-size: 15px; font-weight: 700; color: #0f172a; }}
            .total-val {{ font-size: 24px; font-weight: 800; color: #4f46e5; }}
            .footer {{ text-align: center; margin-top: 30px; font-size: 12px; color: #94a3b8; }}
            .btn-group {{ margin-top: 18px; display: flex; justify-content: center; gap: 12px; }}
            .btn {{ padding: 9px 18px; border-radius: 7px; font-size: 13px; font-weight: 600; cursor: pointer; text-decoration: none; border: none; display: inline-flex; align-items: center; }}
            .btn-primary {{ background: #4f46e5; color: white; }}
            .btn-secondary {{ background: #059669; color: white; }}
            @media print {{ body {{ margin: 0; background: white; }} .receipt-box {{ border: none; box-shadow: none; padding: 10px; }} .no-print {{ display: none; }} }}
        </style>
    </head>
    <body>
        <div class="receipt-box">
            <div class="header">
                <div class="logo">SAARTHI ADMISSION ECOSYSTEM</div>
                <div class="sub-header">College of Engineering &amp; Technology | Official E-Receipt</div>
                <div class="badge">PAYMENT CONFIRMED (CAPTURED)</div>
            </div>

            <div class="details">
                <div class="row">
                    <span class="label">Receipt Number:</span>
                    <span class="val">{payment.receipt_number}</span>
                </div>
                <div class="row">
                    <span class="label">Date &amp; Time:</span>
                    <span class="val">{formatted_date}</span>
                </div>
                <div class="row">
                    <span class="label">Student Name:</span>
                    <span class="val">{current_user.full_name}</span>
                </div>
                <div class="row">
                    <span class="label">Admission / Roll ID:</span>
                    <span class="val">{adm_id}</span>
                </div>
                <div class="row">
                    <span class="label">Department / Branch:</span>
                    <span class="val">{dept_val}</span>
                </div>
                <div class="row">
                    <span class="label">Fee Quota:</span>
                    <span class="val">{quota_val}</span>
                </div>
                <div class="row">
                    <span class="label">Email:</span>
                    <span class="val">{current_user.email}</span>
                </div>
                <div class="row">
                    <span class="label">Razorpay Order ID:</span>
                    <span class="val">{payment.order_id}</span>
                </div>
                <div class="row">
                    <span class="label">Transaction Reference:</span>
                    <span class="val">{payment.payment_id or 'rzp_pay_success'}</span>
                </div>
                <div class="row">
                    <span class="label">Payment Mode:</span>
                    <span class="val">{(payment.payment_method or 'Razorpay Gateway').upper()}</span>
                </div>
                <div class="row">
                    <span class="label">Fee Description:</span>
                    <span class="val">{fee_title}</span>
                </div>
            </div>

            <div class="amount-total">
                <span class="total-title">Total Amount Paid:</span>
                <span class="total-val">INR {payment.amount:,.2f}</span>
            </div>

            <div class="footer">
                <p>This is a computer-generated e-receipt and serves as authentic proof of admission fee clearance.</p>
                <p>Saarthi Admissions &amp; Accounts Office &copy; 2026. All rights reserved.</p>
                <div class="btn-group no-print">
                    <button class="btn btn-primary" onclick="window.print()">Print Receipt</button>
                    <a class="btn btn-secondary" href="/api/v1/payment/receipt/{payment.id}/pdf{token_qs}">Download Official PDF</a>
                </div>
            </div>
        </div>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


@router.get("/receipt/{identifier}/pdf")
async def download_fee_receipt_pdf(
    identifier: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user_flexible),
):
    """Download canonical PDF receipt for FeePayment transaction."""
    payment = await _resolve_fee_payment(identifier, session, current_user)

    formatted_date = payment.created_at.strftime("%d %b %Y, %I:%M %p")
    pdf_bytes = build_receipt_pdf(
        receipt_number=payment.receipt_number,
        paid_at=formatted_date,
        student_name=current_user.full_name,
        admission_id=current_user.admission_id,
        fee_type=payment.fee_type,
        semester=None,
        amount=payment.amount,
        department=current_user.department,
        quota=current_user.fee_quota,
        order_id=payment.order_id,
        payment_id=payment.payment_id,
        payment_method=payment.payment_method,
    )

    filename = f"FeeReceipt-{payment.receipt_number}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
