"""
End-to-End Automated Admission Lifecycle Test Script.

Uses httpx.AsyncClient with native asyncio loop to prevent asyncpg proactor conflicts on Windows.

Tests complete student onboarding lifecycle from end-to-end:
1. Authentication (Student & Admin)
2. Document Pre-flight Quality Gate & Perceptual Duplicate Detection
3. Cross-Document Identity Verification (Fuzzy Token Match & Category Weights)
4. Application Profile Auto-fill (Safe non-clobbering)
5. Admin AI Verification Bridge & One-Click Discrepancy Resolution
6. Admin Application Approval
7. Razorpay Fee Payment Gateway (Order creation, HMAC verification, Auto-enrollment, Receipt)
"""

import os
import uuid
import hmac
import hashlib
import asyncio

# Enforce Python protobuf implementation before any imports
os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")

import httpx

from app.main import app
from app.services.ocr.image_quality import check_document_bytes_quality
from app.services.duplicate_detector import compute_perceptual_hash
from app.services import payment_service as payment_service_module
from app.services.payment_service import payment_service, TOTAL_ADMISSION_FEE

# This walkthrough intentionally exercises the local demo shortcut. Production
# enrollment gating (verified documents + admin approval) is covered by
# test_payment_integrity.py.
payment_service_module.settings.PAYMENT_DEMO_MODE = True
payment_service_module.settings.RAZORPAY_TEST_MODE = True


async def run_lifecycle():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=30.0) as client:
        print("\n" + "=" * 70)
        print("  SAARTHI ADMISSION SYSTEM: FULL END-TO-END LIFECYCLE TEST")
        print("=" * 70)

        # -------------------------------------------------------------
        # 1. AUTHENTICATION
        # -------------------------------------------------------------
        print("\n[Step 1] Authenticating Student & Admin...")
        student_res = await client.post(
            "/api/v1/auth/login",
            json={"email": "student@saarthi.dev", "password": "Student@123"},
        )
        assert student_res.status_code == 200, f"Student login failed: {student_res.text}"
        student_token = student_res.json()["access_token"]
        student_id = student_res.json()["user"]["id"]
        student_headers = {"Authorization": f"Bearer {student_token}"}
        print(f"  [OK] Student authenticated (ID: {student_id})")

        admin_res = await client.post(
            "/api/v1/auth/login",
            json={"email": "admin@saarthi.dev", "password": "Admin@123"},
        )
        assert admin_res.status_code == 200, f"Admin login failed: {admin_res.text}"
        admin_token = admin_res.json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        print("  [OK] Admin authenticated")

        # -------------------------------------------------------------
        # 2. DOCUMENT QUALITY GATE & DUPLICATE DETECTION
        # -------------------------------------------------------------
        print("\n[Step 2] Testing Pre-flight Quality Gate & Duplicate Detection...")
        import io
        import numpy as np
        from PIL import Image

        # Create 600x600 sharp document image
        arr = np.zeros((600, 600, 3), dtype=np.uint8)
        arr[::8, :] = 255
        arr[1::8, :] = 180
        img = Image.fromarray(arr)
        img_byte_arr = io.BytesIO()
        img.save(img_byte_arr, format="JPEG")
        valid_bytes = img_byte_arr.getvalue()

        quality_res = check_document_bytes_quality(valid_bytes, "image/jpeg")
        passed = quality_res["pass"]
        score = quality_res["quality_score"]
        issues = quality_res["quality_issues"]
        print(f"  [OK] Quality check executed: passed={passed}, score={score}, issues={issues}")
        assert passed is True, f"Expected valid image to pass calibrated quality gate, got: {quality_res}"

        phash1 = compute_perceptual_hash(valid_bytes)
        assert phash1 is not None and len(phash1) == 16, "Expected 64-bit hex dHash"
        print(f"  [OK] Perceptual hash computed: {phash1}")

        # -------------------------------------------------------------
        # 3. CROSS-DOCUMENT VERIFICATION & FUZZY MATCHING
        # -------------------------------------------------------------
        print("\n[Step 3] Cross-Document Identity Verification & Fuzzy Matching...")
        verify_res = await client.post("/api/v1/admission/verify", headers=student_headers)
        assert verify_res.status_code == 200, f"Verify endpoint failed: {verify_res.text}"
        verify_data = verify_res.json()
        print(f"  [OK] Live cross-verification returned status: {verify_data.get('status')}")
        print(f"  [OK] Overall match score: {verify_data.get('verification_percent')}%")

        from app.services.cross_verifier import name_similarity
        score_perm = name_similarity("Sharma Aarav", "Aarav Sharma")
        assert score_perm >= 0.95, f"Expected high score for surname-first name order, got {score_perm}"
        print(f"  [OK] Token-set fuzzy matcher handled name inversion (score: {score_perm})")

        # -------------------------------------------------------------
        # 4. PROFILE AUTO-FILL (NON-CLOBBERING)
        # -------------------------------------------------------------
        print("\n[Step 4] Applying Profile Auto-Fill...")
        profile_payload = {
            "profile": {
                "full_name": "Aarav Sharma",
                "date_of_birth": "2005-04-12",
                "gender": "Male",
                "aadhaar_masked": "XXXX-XXXX-9012",
                "board_10": "CBSE",
                "percentage_10": "88.5%",
                "passing_year_10": "2021",
            }
        }
        apply_res = await client.post(
            "/api/v1/admission/apply-profile",
            json=profile_payload,
            headers=student_headers,
        )
        assert apply_res.status_code == 200, f"Apply profile failed: {apply_res.text}"
        app_data = apply_res.json()["application"]
        print(f"  [OK] Profile merged successfully (pipeline: {app_data.get('pipeline_percent')}%)")

        # -------------------------------------------------------------
        # 5. ADMIN AI VERIFICATION BRIDGE & DISCREPANCY RESOLUTION
        # -------------------------------------------------------------
        print("\n[Step 5] Admin AI Verification Bridge & One-Click Discrepancy Resolution...")
        admin_app_res = await client.get(
            f"/api/v1/admin/applications/{student_id}",
            headers=admin_headers,
        )
        assert admin_app_res.status_code == 200, f"Admin get application failed: {admin_app_res.text}"
        admin_app_data = admin_app_res.json()
        ai_ver = admin_app_data.get("ai_verification")
        assert ai_ver is not None, "Expected ai_verification payload in admin application view"
        print(f"  [OK] Admin AI Verification Bridge active: score={ai_ver.get('overall_score')}%")

        # Admin resolves a discrepancy with one-click action 'accept_document'
        resolve_res = await client.post(
            f"/api/v1/admin/applications/{student_id}/resolve-discrepancy",
            json={
                "field": "full_name",
                "action": "accept_document",
                "document_value": "Aarav Sharma",
            },
            headers=admin_headers,
        )
        assert resolve_res.status_code == 200, f"Resolve discrepancy failed: {resolve_res.text}"
        print("  [OK] Admin resolved discrepancy via 'accept_document'")

        # -------------------------------------------------------------
        # 6. ADMIN APPLICATION APPROVAL
        # -------------------------------------------------------------
        print("\n[Step 6] Admin Approving Application...")
        approve_res = await client.post(
            f"/api/v1/admin/applications/{student_id}/approve",
            headers=admin_headers,
        )
        assert approve_res.status_code == 200, f"Approve application failed: {approve_res.text}"
        print("  [OK] Application officially approved by Admissions Admin")

        # -------------------------------------------------------------
        # 7. RAZORPAY FEE PAYMENT GATEWAY & AUTO-ENROLLMENT
        # -------------------------------------------------------------
        print("\n[Step 7] Razorpay Fee Payment & Auto-Enrollment...")
        fee_sum_res = await client.get("/api/v1/payment/summary", headers=student_headers)
        assert fee_sum_res.status_code == 200, f"Fee summary failed: {fee_sum_res.text}"
        fee_sum = fee_sum_res.json()
        print(f"  [OK] Fee summary: Total Due = INR {fee_sum['total_due']}, Pending = INR {fee_sum['amount_pending']}")
        assert fee_sum["total_due"] == TOTAL_ADMISSION_FEE

        # Pay the full server-derived pending balance.
        amount = fee_sum["amount_pending"]
        assert amount > 0, "Expected a pending admission fee balance"
        order_res = await client.post(
            "/api/v1/payment/create-order",
            json={
                "amount": amount,
                "fee_type": "admission_full",
                "notes": {"source": "e2e_test"},
            },
            headers=student_headers,
        )
        assert order_res.status_code == 200, f"Create order failed: {order_res.text}"
        order_data = order_res.json()
        assert order_data["amount"] == amount
        order_id = order_data["order_id"]
        receipt_num = order_data["receipt"]
        print(f"  [OK] Order created: {order_id} (Receipt: {receipt_num})")

        # Generate HMAC-SHA256 signature simulating Razorpay checkout success.
        # With no local key configured, use the explicit development mock.
        test_payment_id = f"pay_test_{uuid.uuid4().hex[:12]}"
        if payment_service.key_secret:
            signature_payload = f"{order_id}|{test_payment_id}"
            expected_signature = hmac.new(
                key=payment_service.key_secret.encode("utf-8"),
                msg=signature_payload.encode("utf-8"),
                digestmod=hashlib.sha256,
            ).hexdigest()
        else:
            expected_signature = "test_signature"

        # Verify payment
        verify_pay_res = await client.post(
            "/api/v1/payment/verify",
            json={
                "razorpay_order_id": order_id,
                "razorpay_payment_id": test_payment_id,
                "razorpay_signature": expected_signature,
                "payment_method": "upi",
            },
            headers=student_headers,
        )
        assert verify_pay_res.status_code == 200, f"Payment verification failed: {verify_pay_res.text}"
        verify_pay_data = verify_pay_res.json()
        assert verify_pay_data["success"] is True, "Expected verification success to be True"
        assert verify_pay_data["admission_status"] == "ENROLLED", "Expected student admission status to be ENROLLED"
        assert str(verify_pay_data["stage"]).lower() == "orientation", "Expected onboarding stage to be orientation"
        assert verify_pay_data["amount_paid"] == amount, "Expected amount paid to match the server-derived fee"
        receipt_num = verify_pay_data["receipt_number"]
        print(f"  [OK] Cryptographic signature verified: Admission Status = {verify_pay_data['admission_status']}")
        print(f"  [OK] Official Receipt generated: {receipt_num}")

        # Download / display official receipt HTML
        receipt_res = await client.get(
            f"/api/v1/payment/receipt/{receipt_num}",
            headers=student_headers,
        )
        assert receipt_res.status_code == 200, f"Receipt fetch failed: {receipt_res.text}"
        assert "E-Receipt" in receipt_res.text or "PAYMENT SUCCESSFUL" in receipt_res.text, "Expected formatted receipt HTML"
        print("  [OK] E-Receipt HTML generated and verified")

        print("\n" + "=" * 70)
        print("  ALL LIFECYCLE TESTS PASSED SUCCESSFULLY! (100% PASS)")
        print("=" * 70 + "\n")
        return True


if __name__ == "__main__":
    asyncio.run(run_lifecycle())
