"""
Test script for Razorpay Fee Payment Service and Models.
"""

import asyncio
import os
import sys

# Set protobuf implementation before other imports
os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

from sqlmodel import select
from app.config import get_settings
from app.database import async_session
from app.models.user import User, UserRole
from app.services.payment_service import payment_service, TOTAL_ADMISSION_FEE

settings = get_settings()


async def run_tests():
    print("==================================================")
    print("Testing Razorpay Fee Payment Service")
    print("==================================================")

    async with async_session() as session:
        # 1. Fetch test student
        stmt = select(User).where(User.role == UserRole.STUDENT)
        result = await session.execute(stmt)
        student = result.scalars().first()

        if not student:
            print("ERROR: No student user found in database. Seed first.")
            return False

        print(f"Student: {student.full_name} ({student.email})")

        # 2. Get Fee Summary
        summary = await payment_service.get_fee_summary(session, student)
        print("\n--- Fee Summary ---")
        print(f"Total Due: INR {summary['total_due']}")
        print(f"Amount Paid: INR {summary['amount_paid']}")
        print(f"Amount Pending: INR {summary['amount_pending']}")
        print(f"Is Fully Paid: {summary['is_fully_paid']}")
        print(f"Breakdown Items: {len(summary['fee_breakdown'])}")
        assert summary['total_due'] == TOTAL_ADMISSION_FEE, "Total due mismatch"
        assert len(summary['fee_breakdown']) == 7, "Breakdown items mismatch"

        # 3. Create Order (the server derives this amount from the catalogue)
        print("\n--- Create Order ---")
        amount = summary["amount_pending"]
        if amount <= 0:
            print("Student has no outstanding admission fee; skipping order test.")
            return True
        order = await payment_service.create_order(
            session=session,
            user=student,
            amount_in_rupees=amount,
            fee_type="admission_full",
            notes={"test": "true"},
        )
        await session.commit()
        print(f"Order ID: {order['order_id']}")
        print(f"Amount: {order['amount']} INR ({order['amount_in_paise']} paise)")
        print(f"Receipt: {order['receipt']}")
        assert order['amount'] == amount
        assert order['order_id'] is not None

        # 4. Cryptographic HMAC Signature Test
        print("\n--- Signature Verification ---")
        test_order_id = order['order_id']
        test_payment_id = "pay_test_999888777"
        
        # Test the local mock signature only when test mode is explicitly on.
        valid_mock = payment_service.verify_signature(
            test_order_id, test_payment_id, "test_signature"
        )
        print(f"Mock signature verification: {valid_mock}")
        if settings.APP_ENV == "development" and settings.RAZORPAY_TEST_MODE:
            assert valid_mock is True

        # Test real HMAC generation & verification when a secret is configured.
        signature = "test_signature"
        if payment_service.key_secret:
            import hashlib
            import hmac

            signature = hmac.new(
                payment_service.key_secret.encode("utf-8"),
                f"{test_order_id}|{test_payment_id}".encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            hmac_valid = payment_service.verify_signature(
                test_order_id, test_payment_id, signature
            )
            print(f"Real HMAC signature verification: {hmac_valid}")
            assert hmac_valid is True

        # Test invalid signature
        invalid = payment_service.verify_signature(
            test_order_id, test_payment_id, "wrong_signature"
        )
        print(f"Invalid signature verification: {invalid}")
        assert invalid is False

        # 5. Verify & Capture Payment
        print("\n--- Verify & Capture Payment ---")
        verify_res = await payment_service.verify_and_capture_payment(
            session=session,
            user=student,
            order_id=test_order_id,
            payment_id=test_payment_id,
            signature=signature,
            payment_method="upi",
        )
        await session.commit()
        print(f"Capture result success: {verify_res.get('success')}")
        print(f"Receipt number: {verify_res.get('receipt_number')}")
        print(f"Admission Status: {verify_res.get('admission_status')}")
        assert verify_res.get("success") is True

        # 6. Verify Fee Summary Updated
        updated_summary = await payment_service.get_fee_summary(session, student)
        print("\n--- Updated Fee Summary ---")
        print(f"Amount Paid: INR {updated_summary['amount_paid']}")
        print(f"Amount Pending: INR {updated_summary['amount_pending']}")
        assert updated_summary['amount_paid'] >= amount

        print("\n==================================================")
        print("ALL RAZORPAY TESTS PASSED SUCCESSFULLY!")
        print("==================================================")
        return True


if __name__ == "__main__":
    success = asyncio.run(run_tests())
    if not success:
        sys.exit(1)
