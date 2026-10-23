"""
Payment Router — endpoints for student fee payment, Razorpay orders,
cryptographic verification, and official receipts.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, or_

from app.database import get_session
from app.middleware.auth import get_current_user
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


@router.get("/receipt/{identifier}", response_class=HTMLResponse)
async def get_fee_receipt(
    identifier: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Generate a printable HTML admission fee receipt by payment UUID, receipt number, or order ID."""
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

    # Generate receipt HTML
    formatted_date = payment.created_at.strftime("%B %d, %Y %I:%M %p")
    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Fee Receipt - {payment.receipt_number}</title>
        <style>
            body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; margin: 40px; color: #1e293b; }}
            .receipt-box {{ max-width: 680px; margin: auto; padding: 30px; border: 1px solid #e2e8f0; border-radius: 12px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1); }}
            .header {{ text-align: center; border-bottom: 2px solid #4f46e5; padding-bottom: 20px; }}
            .logo {{ font-size: 24px; font-weight: 800; color: #4f46e5; letter-spacing: -0.5px; }}
            .sub-header {{ color: #64748b; font-size: 14px; margin-top: 4px; }}
            .badge {{ display: inline-block; padding: 4px 12px; background: #ecfdf5; color: #047857; font-weight: 700; border-radius: 9999px; font-size: 12px; margin-top: 10px; }}
            .details {{ margin: 25px 0; }}
            .row {{ display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #f1f5f9; font-size: 14px; }}
            .label {{ color: #64748b; }}
            .val {{ font-weight: 600; color: #0f172a; }}
            .amount-total {{ background: #f8fafc; padding: 16px; border-radius: 8px; margin-top: 20px; display: flex; justify-content: space-between; align-items: center; }}
            .total-title {{ font-size: 16px; font-weight: 700; color: #0f172a; }}
            .total-val {{ font-size: 24px; font-weight: 800; color: #4f46e5; }}
            .footer {{ text-align: center; margin-top: 30px; font-size: 12px; color: #94a3b8; }}
            @media print {{ body {{ margin: 0; }} .receipt-box {{ border: none; box-shadow: none; }} .no-print {{ display: none; }} }}
        </style>
    </head>
    <body>
        <div class="receipt-box">
            <div class="header">
                <div class="logo">SAARTHI ADMISSION ECOSYSTEM</div>
                <div class="sub-header">Official Admission Fee E-Receipt</div>
                <div class="badge">PAYMENT SUCCESSFUL</div>
            </div>

            <div class="details">
                <div class="row">
                    <span class="label">Receipt Number:</span>
                    <span class="val">{payment.receipt_number}</span>
                </div>
                <div class="row">
                    <span class="label">Date & Time:</span>
                    <span class="val">{formatted_date}</span>
                </div>
                <div class="row">
                    <span class="label">Student Name:</span>
                    <span class="val">{current_user.full_name}</span>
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
                    <span class="label">Fee Category:</span>
                    <span class="val">{payment.fee_type.replace('_', ' ').title()}</span>
                </div>
            </div>

            <div class="amount-total">
                <span class="total-title">Total Paid:</span>
                <span class="total-val">₹{payment.amount:,}</span>
            </div>

            <div class="footer">
                <p>This is a computer-generated e-receipt and does not require a physical signature.</p>
                <p>College Admission Office &copy; 2026. All rights reserved.</p>
                <button class="no-print" onclick="window.print()" style="margin-top: 15px; padding: 8px 16px; background: #4f46e5; color: white; border: none; border-radius: 6px; cursor: pointer; font-weight: 600;">Print Receipt</button>
            </div>
        </div>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)
