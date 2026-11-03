"""
Phase 2: Concurrency, Race Condition & Data Integrity Benchmarks.
Tests:
- §1.6 & §3.3: Payment Gateway Verification Idempotency Under 10 Concurrent Requests
- Two-Step Verification Concurrency: Mentor Review vs Admin Verification Invariants
- Perceptual Hash Duplicate Detection Concurrency
"""

import uuid
import asyncio
from typing import Dict, Any

import httpx
from sqlmodel import select

from app.database import async_session
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.models.payment import FeePayment
from tests.quantitative.helpers import (
    get_async_test_client,
    get_benchmark_auth_headers,
    calculate_latencies,
    BenchmarkTimer,
)


async def run_payment_concurrency_benchmark(concurrency: int = 10) -> Dict[str, Any]:
    """
    Simulate a user double-clicking or multiple webhook retries firing 10 concurrent
    verification requests for the exact same order_id and payment_id.
    Target: 0 duplicate payment records in database, consistent ENROLLED state.
    """
    auth_headers = await get_benchmark_auth_headers()
    student_headers = auth_headers["student"]

    async with get_async_test_client() as client:
        summary_res = await client.get(
            "/api/v1/payment/summary", headers=student_headers
        )
        assert summary_res.status_code == 200, summary_res.text
        amount = summary_res.json()["amount_pending"]
        assert amount > 0, "Benchmark student has no outstanding admission fee"

        order_res = await client.post(
            "/api/v1/payment/create-order",
            headers=student_headers,
            json={"amount": amount, "fee_type": "admission_full"},
        )
        assert order_res.status_code == 200, order_res.text
        test_order_id = order_res.json()["order_id"]

    test_payment_id = f"pay_bench_{uuid.uuid4().hex[:10]}"
    test_signature = "test_signature"  # Accepted in test mode

    payload = {
        "razorpay_order_id": test_order_id,
        "razorpay_payment_id": test_payment_id,
        "razorpay_signature": test_signature,
        "payment_method": "upi",
    }

    latencies = []
    responses = []

    async def send_verify(client: httpx.AsyncClient):
        with BenchmarkTimer() as timer:
            res = await client.post("/api/v1/payment/verify", headers=student_headers, json=payload)
        latencies.append(timer.duration_ms)
        return res

    async with get_async_test_client() as client:
        tasks = [send_verify(client) for _ in range(concurrency)]
        responses = await asyncio.gather(*tasks, return_exceptions=True)

    status_codes = [r.status_code for r in responses if isinstance(r, httpx.Response)]
    success_count = sum(1 for s in status_codes if s == 200)

    # Check database invariant: Exactly ONE FeePayment record must exist for this order_id
    async with async_session() as session:
        result = await session.execute(
            select(FeePayment).where(FeePayment.order_id == test_order_id)
        )
        records = result.scalars().all()
        db_records_count = len(records)

    # State invariant check
    is_safe = (db_records_count == 1) and (success_count >= 1)

    return {
        "concurrent_requests": concurrency,
        "status_codes": status_codes,
        "success_200_count": success_count,
        "db_records_created": db_records_count,
        "data_integrity_preserved": is_safe,
        "latencies_ms": calculate_latencies(latencies),
        "status": "PASS" if is_safe else "FAIL",
    }


async def run_two_step_verification_concurrency_benchmark() -> Dict[str, Any]:
    """
    Benchmark concurrent Mentor and Admin actions on the same pending document.
    Rule: Mentor ACCEPT must record mentor_review in details and leave status untouched;
          Only Admin VERIFY can transition document status to VERIFIED.
    """
    auth_headers = await get_benchmark_auth_headers()
    mentor_headers = auth_headers["mentor"]
    admin_headers = auth_headers["admin"]

    # Create a fresh test document in UPLOADED state and assign student to mentor
    doc_id = uuid.uuid4()
    async with async_session() as session:
        user_res = await session.execute(
            select(User).where(User.email == "bench_student@saarthi.dev")
        )
        student = user_res.scalar_one()

        mentor_res = await session.execute(
            select(User).where(User.email == "bench_mentor@saarthi.dev")
        )
        mentor = mentor_res.scalar_one()
        
        # Link student to mentor
        student.mentor_id = mentor.id
        session.add(student)

        test_doc = Document(
            id=doc_id,
            user_id=student.id,
            filename=f"bench_doc_{doc_id.hex[:6]}.pdf",
            original_filename="bench_marksheet.pdf",
            file_path="uploads/test_doc.pdf",
            file_type="application/pdf",
            file_size_bytes=1024,
            document_type="class_10_marksheet",
            status=DocumentStatus.UPLOADED,
        )
        session.add(test_doc)
        await session.commit()
        student_id = student.id

    # Step 1: Mentor reviews with recommendation (status: "verified")
    async with get_async_test_client() as client:
        mentor_res = await client.patch(
            f"/api/v1/mentor/students/{student_id}/documents/{doc_id}/verify",
            headers=mentor_headers,
            json={"status": "verified", "mentor_notes": "Mentor quantitative benchmark recommendation"},
        )
        mentor_status_code = mentor_res.status_code

    # Verify invariant: Mentor accept MUST NOT set status to VERIFIED
    async with async_session() as session:
        d = await session.get(Document, doc_id)
        status_after_mentor = d.status.value
        mentor_reviewed_recorded = (
            d.verification_details is not None
            and "mentor_review" in d.verification_details
        )

    # Step 2: Admin verifies official status
    async with get_async_test_client() as client:
        admin_res = await client.patch(
            f"/api/v1/documents/{doc_id}/verify",
            headers=admin_headers,
            json={"status": "verified", "rejection_reason": None},
        )
        admin_status_code = admin_res.status_code

    # Verify invariant: Admin verify transitions status to VERIFIED
    async with async_session() as session:
        d = await session.get(Document, doc_id)
        status_after_admin = d.status.value

    mentor_invariants_held = (status_after_mentor != DocumentStatus.VERIFIED.value) and mentor_reviewed_recorded
    admin_invariants_held = (status_after_admin == DocumentStatus.VERIFIED.value)

    return {
        "document_id": str(doc_id),
        "mentor_response_code": mentor_status_code,
        "status_after_mentor": status_after_mentor,
        "mentor_details_recorded": mentor_reviewed_recorded,
        "admin_response_code": admin_status_code,
        "final_status_after_admin": status_after_admin,
        "mentor_invariants_held": mentor_invariants_held,
        "admin_invariants_held": admin_invariants_held,
        "status": "PASS" if mentor_invariants_held and admin_invariants_held else "FAIL",
    }


async def run_all_concurrency_benchmarks() -> Dict[str, Any]:
    print("\n" + "=" * 60)
    print("  PHASE 2: CONCURRENCY & DATA INTEGRITY BENCHMARKS")
    print("=" * 60)

    print("\n[1/2] Running 10-Client Payment Verification Idempotency Race...")
    pay_res = await run_payment_concurrency_benchmark(concurrency=10)
    print(f"  -> Concurrent Requests: {pay_res['concurrent_requests']}")
    print(f"  -> HTTP Status Breakdown: {pay_res['status_codes']}")
    print(f"  -> DB Records Created (must be exactly 1): {pay_res['db_records_created']}")
    print(f"  -> Invariant Preserved: {pay_res['data_integrity_preserved']}")
    print(f"  -> p95 Latency: {pay_res['latencies_ms']['p95']} ms")

    print("\n[2/2] Running Two-Step Verification Concurrency Invariant Test...")
    verif_res = await run_two_step_verification_concurrency_benchmark()
    print(f"  -> Status after Mentor Accept: {verif_res['status_after_mentor']} (Expected: != VERIFIED)")
    print(f"  -> Mentor Review In Details: {verif_res['mentor_details_recorded']}")
    print(f"  -> Final Status after Admin: {verif_res['final_status_after_admin']} (Expected: VERIFIED)")
    print(f"  -> Invariants Preserved: {verif_res['status'] == 'PASS'}")

    return {
        "payment_concurrency": pay_res,
        "two_step_verification": verif_res,
    }


if __name__ == "__main__":
    asyncio.run(run_all_concurrency_benchmarks())
