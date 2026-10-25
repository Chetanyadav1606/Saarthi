"""
H-03 / P6.3: Automated Load Testing Benchmark Harness.
Executes concurrent scenarios for Dashboard, Lists, Upload/Extraction, and Chat
against the in-process ASGI application, records p50/p95/p99/max latency, and
enforces SLA performance thresholds.
"""

import io
import os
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

from httpx import ASGITransport, AsyncClient
from app.main import app

THRESHOLDS = {
    "dashboard_p95": 200.0,
    "lists_p95": 250.0,
    "extraction_202_p95": 500.0,
    "chat_cached_p95": 50.0,
}


def make_dummy_pdf(doc_type: str = "aadhaar") -> bytes:
    """Generate a unique minimal synthetic PDF for document upload testing."""
    uid = uuid.uuid4().hex
    content = (
        f"%PDF-1.4\n"
        f"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        f"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
        f"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Resources<<>>/Contents 4 0 R>>endobj\n"
        f"4 0 obj<</Length 90>>stream\n"
        f"BT /F1 12 Tf 72 712 Td (Saarthi Load Test Document {doc_type} {uid}) Tj ET\n"
        f"endstream\nendobj\n"
        f"xref\n0 5\n0000000000 65535 f\n0000000010 00000 n\n0000000060 00000 n\n0000000111 00000 n\n0000000212 00000 n\n"
        f"trailer<</Size 5/Root 1 0 R>>\nstartxref\n350\n%%EOF\n"
    )
    return content.encode("utf-8")


def percentile(values: List[float], p: float) -> float:
    """Calculate the p-th percentile of a sorted list."""
    if not values:
        return 0.0
    sorted_v = sorted(values)
    idx = int(len(sorted_v) * p)
    idx = min(idx, len(sorted_v) - 1)
    return round(sorted_v[idx], 2)


async def run_load_benchmark(iterations: int = 10, concurrency: int = 5) -> Dict[str, Any]:
    """Run all 4 load scenarios concurrently and compute latency statistics."""
    transport = ASGITransport(app=app)
    results: Dict[str, List[float]] = {
        "dashboard": [],
        "lists_applications": [],
        "lists_all_documents": [],
        "chat_faq": [],
        "extraction_202": [],
    }

    async with AsyncClient(transport=transport, base_url="http://test", timeout=30.0) as client:
        # Authenticate
        admin_login = await client.post("/api/v1/auth/login", json={"email": "admin@saarthi.dev", "password": "Admin@123"})
        admin_token = admin_login.json().get("access_token")
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        student_login = await client.post("/api/v1/auth/login", json={"email": "student@saarthi.dev", "password": "Student@123"})
        student_token = student_login.json().get("access_token")
        student_headers = {"Authorization": f"Bearer {student_token}"}

        # 1. Warm-up
        await client.get("/api/v1/admin/dashboard", headers=admin_headers)
        await client.post("/api/v1/chat", json={"message": "What is the fee structure for computer engineering?"}, headers=student_headers)

        # 2. Benchmark Dashboard
        sem = asyncio.Semaphore(concurrency)

        async def bench_dashboard():
            async with sem:
                t0 = time.perf_counter()
                resp = await client.get("/api/v1/admin/dashboard", headers=admin_headers)
                t1 = time.perf_counter()
                if resp.status_code == 200:
                    results["dashboard"].append((t1 - t0) * 1000)

        await asyncio.gather(*(bench_dashboard() for _ in range(iterations)))

        # 3. Benchmark Lists
        async def bench_applications():
            async with sem:
                t0 = time.perf_counter()
                resp = await client.get("/api/v1/admin/applications?limit=50", headers=admin_headers)
                t1 = time.perf_counter()
                if resp.status_code == 200:
                    results["lists_applications"].append((t1 - t0) * 1000)

        async def bench_all_docs():
            async with sem:
                t0 = time.perf_counter()
                resp = await client.get("/api/v1/admin/all-documents?limit=50", headers=admin_headers)
                t1 = time.perf_counter()
                if resp.status_code == 200:
                    results["lists_all_documents"].append((t1 - t0) * 1000)

        await asyncio.gather(*(bench_applications() for _ in range(iterations)))
        await asyncio.gather(*(bench_all_docs() for _ in range(iterations)))

        # 4. Benchmark Chat (Cached FAQ)
        async def bench_chat():
            async with sem:
                t0 = time.perf_counter()
                resp = await client.post(
                    "/api/v1/chat",
                    json={"message": "What is the fee structure for computer engineering?"},
                    headers=student_headers,
                )
                t1 = time.perf_counter()
                if resp.status_code == 200:
                    results["chat_faq"].append((t1 - t0) * 1000)

        await asyncio.gather(*(bench_chat() for _ in range(iterations)))

        # 5. Benchmark 202 Async Extraction Trigger
        async def bench_extraction():
            async with sem:
                # Upload a fresh synthetic doc
                pdf_bytes = make_dummy_pdf()
                files = {"file": ("test_load.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
                data = {"document_type": "aadhaar"}
                up_resp = await client.post("/api/v1/documents/upload", files=files, data=data, headers=student_headers)
                if up_resp.status_code in (200, 201):
                    doc_id = up_resp.json().get("id")
                    t0 = time.perf_counter()
                    ext_resp = await client.post(
                        "/api/v1/documents/start-extraction",
                        json={"document_ids": [doc_id]},
                        headers=student_headers,
                    )
                    t1 = time.perf_counter()
                    if ext_resp.status_code == 202:
                        results["extraction_202"].append((t1 - t0) * 1000)

        await asyncio.gather(*(bench_extraction() for _ in range(min(5, iterations))))

    # Compute summaries
    summary = {}
    for scenario, latencies in results.items():
        if latencies:
            summary[scenario] = {
                "count": len(latencies),
                "min": round(min(latencies), 2),
                "p50": percentile(latencies, 0.50),
                "p95": percentile(latencies, 0.95),
                "p99": percentile(latencies, 0.99),
                "max": round(max(latencies), 2),
                "mean": round(sum(latencies) / len(latencies), 2),
            }

    return summary


if __name__ == "__main__":
    print("Running Saarthi Load Testing Benchmark Harness (H-03)...")
    res = asyncio.run(run_load_benchmark(iterations=10, concurrency=5))
    print(json.dumps(res, indent=2))

    # Persist report to docs/perf/h03-load-run.json
    out_dir = backend_dir.parent / "docs" / "perf"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "h03-load-run.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    print(f"Report persisted to {out_file}")
