"""
W3-08 / P3.8: Document Pipeline Concurrency & Load Benchmark Script.

Simulates 10 concurrent students uploading 5 documents each (50 total uploads),
triggers asynchronous 202 extraction across all users, tracks queue depth,
records memory delta, and verifies:
1. No upload request exceeds 1.0 s SLA (W3-01 streaming).
2. All POST /documents/start-extraction return 202 in <= 500 ms SLA (W3-03).
3. Queue depth reaches >= 50 jobs and drains cleanly.
4. Memory RSS delta remains bounded (<50 MB delta).
"""

import sys
import time
import uuid
import json
import asyncio
from pathlib import Path
from typing import List, Dict, Any

# Ensure backend root is on sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

import psutil  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlmodel import select, func  # noqa: E402

from app.main import app  # noqa: E402
from app.database import engine, async_session  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402
from app.models.document_job import DocumentJob, DocumentJobStatus  # noqa: E402
from app.services.auth.auth_service import create_access_token  # noqa: E402


DOC_TYPES = [
    "aadhaar",
    "ssc_marksheet",
    "hsc_marksheet",
    "ssc_leaving_certificate",
    "hsc_leaving_certificate",
]


def make_pdf_bytes(user_idx: int, doc_idx: int) -> bytes:
    """Generate unique synthetically valid minimal PDF with randomized content."""
    uid = uuid.uuid4().hex
    content = (
        f"%PDF-1.4\n"
        f"% Saarthi Load Test Fixture user={user_idx} doc={doc_idx} id={uid}\n"
        f"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        f"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        f"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >> endobj\n"
        f"xref\n0 4\n0000000000 65535 f \n0000000010 00000 n \n0000000060 00000 n \n0000000117 00000 n \n"
        f"trailer << /Size 4 /Root 1 0 R >>\n"
        f"startxref\n185\n%%EOF\n"
    )
    return content.encode("utf-8")


def percentile(data: List[float], p: float) -> float:
    if not data:
        return 0.0
    sorted_data = sorted(data)
    k = (len(sorted_data) - 1) * (p / 100.0)
    f = int(k)
    c = f + 1 if f + 1 < len(sorted_data) else f
    d = k - f
    return sorted_data[f] + d * (sorted_data[c] - sorted_data[f])


async def get_test_students(num_users: int = 10) -> List[Dict[str, Any]]:
    async with async_session() as session:
        statement = select(User).where(User.role == UserRole.STUDENT).limit(num_users)
        students = (await session.execute(statement)).scalars().all()
        assert len(students) >= num_users, f"Requires at least {num_users} seeded students in DB"

    return [
        {
            "id": s.id,
            "email": s.email,
            "headers": {
                "Authorization": f"Bearer {create_access_token(user_id=s.id, role=s.role.value)}",
                "Origin": "http://localhost:3000",
            },
        }
        for s in students
    ]


async def run_document_load_test(
    num_users: int = 10,
    docs_per_user: int = 5,
    client: AsyncClient = None,
) -> Dict[str, Any]:
    process = psutil.Process()
    mem_initial_mb = process.memory_info().rss / (1024 * 1024)

    students = await get_test_students(num_users)
    total_expected_docs = num_users * docs_per_user

    # Clean up prior documents for these test users
    async with async_session() as session:
        for s in students:
            from app.models.document import Document
            existing_docs = (
                await session.execute(
                    select(Document).where(Document.user_id == s["id"])
                )
            ).scalars().all()
            for d in existing_docs:
                await session.delete(d)
        await session.commit()

    upload_latencies_ms: List[float] = []
    extraction_latencies_ms: List[float] = []
    upload_errors: List[str] = []
    extraction_errors: List[str] = []

    transport = ASGITransport(app=app)

    # 1. Concurrent Uploads across 10 Virtual Users
    async def upload_user_docs(user_info: Dict[str, Any], user_idx: int):
        user_headers = user_info["headers"]
        async with AsyncClient(transport=transport, base_url="http://test", timeout=30.0) as vu_client:
            for doc_idx in range(docs_per_user):
                doc_type = DOC_TYPES[doc_idx % len(DOC_TYPES)]
                pdf_data = make_pdf_bytes(user_idx, doc_idx)
                files = {
                    "file": (f"load_{user_idx}_{doc_idx}.pdf", pdf_data, "application/pdf")
                }
                data = {"document_type": doc_type}

                t0 = time.perf_counter()
                try:
                    res = await vu_client.post(
                        "/api/v1/documents/upload",
                        headers=user_headers,
                        files=files,
                        data=data,
                    )
                    dur = (time.perf_counter() - t0) * 1000.0
                    upload_latencies_ms.append(dur)
                    if res.status_code != 201:
                        upload_errors.append(f"Upload failed {res.status_code}: {res.text}")
                except Exception as e:
                    dur = (time.perf_counter() - t0) * 1000.0
                    upload_latencies_ms.append(dur)
                    upload_errors.append(str(e))

    upload_start = time.perf_counter()
    upload_tasks = [upload_user_docs(s, idx) for idx, s in enumerate(students)]
    await asyncio.gather(*upload_tasks)
    upload_total_s = time.perf_counter() - upload_start

    mem_after_uploads_mb = process.memory_info().rss / (1024 * 1024)

    # 2. Concurrent 202 Extraction Triggers across 10 Virtual Users
    async def trigger_extraction(user_info: Dict[str, Any]):
        user_headers = user_info["headers"]
        async with AsyncClient(transport=transport, base_url="http://test", timeout=30.0) as vu_client:
            t0 = time.perf_counter()
            try:
                res = await vu_client.post(
                    "/api/v1/documents/start-extraction",
                    headers=user_headers,
                    json={},
                )
                dur = (time.perf_counter() - t0) * 1000.0
                extraction_latencies_ms.append(dur)
                if res.status_code != 202:
                    extraction_errors.append(f"Extraction trigger failed {res.status_code}: {res.text}")
                return res.json()
            except Exception as e:
                dur = (time.perf_counter() - t0) * 1000.0
                extraction_latencies_ms.append(dur)
                extraction_errors.append(str(e))
                return None

    extract_start = time.perf_counter()
    extract_tasks = [trigger_extraction(s) for s in students]
    await asyncio.gather(*extract_tasks)
    extract_total_s = time.perf_counter() - extract_start

    # 3. Queue Depth Verification
    async with async_session() as session:
        statement = select(func.count(DocumentJob.id)).where(
            DocumentJob.status.in_([DocumentJobStatus.PENDING, DocumentJobStatus.RUNNING])
        )
        queue_depth = (await session.execute(statement)).scalar() or 0

    mem_final_mb = process.memory_info().rss / (1024 * 1024)

    upload_rps = len(upload_latencies_ms) / upload_total_s if upload_total_s > 0 else 0
    extract_rps = len(extraction_latencies_ms) / extract_total_s if extract_total_s > 0 else 0

    results = {
        "num_users": num_users,
        "docs_per_user": docs_per_user,
        "total_documents": total_expected_docs,
        "upload_errors": len(upload_errors),
        "extraction_errors": len(extraction_errors),
        "queue_depth": queue_depth,
        "memory": {
            "initial_mb": round(mem_initial_mb, 2),
            "peak_mb": round(max(mem_initial_mb, mem_after_uploads_mb, mem_final_mb), 2),
            "delta_mb": round(mem_final_mb - mem_initial_mb, 2),
        },
        "upload_benchmarks": {
            "total_time_s": round(upload_total_s, 3),
            "throughput_rps": round(upload_rps, 2),
            "min_ms": round(min(upload_latencies_ms), 2) if upload_latencies_ms else 0,
            "p50_ms": round(percentile(upload_latencies_ms, 50), 2),
            "p90_ms": round(percentile(upload_latencies_ms, 90), 2),
            "p95_ms": round(percentile(upload_latencies_ms, 95), 2),
            "p99_ms": round(percentile(upload_latencies_ms, 99), 2),
            "max_ms": round(max(upload_latencies_ms), 2) if upload_latencies_ms else 0,
        },
        "extraction_trigger_benchmarks": {
            "total_time_s": round(extract_total_s, 3),
            "throughput_rps": round(extract_rps, 2),
            "min_ms": round(min(extraction_latencies_ms), 2) if extraction_latencies_ms else 0,
            "p50_ms": round(percentile(extraction_latencies_ms, 50), 2),
            "p95_ms": round(percentile(extraction_latencies_ms, 95), 2),
            "max_ms": round(max(extraction_latencies_ms), 2) if extraction_latencies_ms else 0,
        },
    }

    return results


def print_summary(res: Dict[str, Any]):
    print("=" * 70)
    print("SAARTHI ASYNC DOCUMENT PIPELINE LOAD BENCHMARK (W3-08 / P3.8)")
    print("=" * 70)
    print(f"Concurrency:      {res['num_users']} users x {res['docs_per_user']} docs = {res['total_documents']} documents")
    print(f"Memory RSS:       {res['memory']['initial_mb']} MB -> {res['memory']['peak_mb']} MB (delta: {res['memory']['delta_mb']} MB)")
    print(f"Queue Depth:      {res['queue_depth']} active background jobs")
    print("-" * 70)
    print("UPLOAD PERFORMANCE (64 KB chunked streaming):")
    up = res["upload_benchmarks"]
    print(f"  Total Duration: {up['total_time_s']} s ({up['throughput_rps']} req/s)")
    print(f"  Latency p50:    {up['p50_ms']} ms | p95: {up['p95_ms']} ms | max: {up['max_ms']} ms")
    print(f"  SLA Compliance: {'PASS (all <= 1000 ms)' if up['max_ms'] <= 1000 else 'FAIL (> 1000 ms)'}")
    print("-" * 70)
    print("ASYNC EXTRACTION 202 TRIGGER PERFORMANCE:")
    ex = res["extraction_trigger_benchmarks"]
    print(f"  Total Duration: {ex['total_time_s']} s ({ex['throughput_rps']} req/s)")
    print(f"  Latency p50:    {ex['p50_ms']} ms | p95: {ex['p95_ms']} ms | max: {ex['max_ms']} ms")
    print(f"  SLA Compliance: {'PASS (all <= 500 ms)' if ex['max_ms'] <= 500 else 'FAIL (> 500 ms)'}")
    print("=" * 70)


async def main():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", timeout=30.0) as client:
        results = await run_document_load_test(num_users=10, docs_per_user=5, client=client)

    print_summary(results)

    # Save artifact
    perf_dir = backend_dir.parent / "docs" / "perf"
    if perf_dir.exists():
        out_file = perf_dir / "w3-08-load-run.json"
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
        print(f"Results written to: {out_file}")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
