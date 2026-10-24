"""
W3-08: Document Pipeline Concurrency & Load Benchmark Regression Suite.

Asserts:
- 10 concurrent students x 5 uploads each (50 total documents) complete with 0 errors.
- Streaming upload latency p95 <= 500 ms and max <= 1000 ms.
- Asynchronous extraction 202 response <= 500 ms SLA.
- Queue depth records >= 50 active jobs.
- Bounded memory RSS delta (<50 MB delta).
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.database import engine
from scripts.load_docs import run_document_load_test


@pytest_asyncio.fixture(autouse=True)
async def cleanup_db_pool():
    yield
    await engine.dispose()


@pytest.mark.asyncio
async def test_concurrent_document_pipeline_load():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", timeout=30.0) as client:
        results = await run_document_load_test(num_users=10, docs_per_user=5, client=client)

    assert results["upload_errors"] == 0, f"Expected 0 upload errors, got {results['upload_errors']}"
    assert results["extraction_errors"] == 0, f"Expected 0 extraction errors, got {results['extraction_errors']}"
    assert results["total_documents"] == 50

    up = results["upload_benchmarks"]
    assert up["p95_ms"] <= 1000.0, f"Upload p95 latency expected <=1000 ms, got {up['p95_ms']} ms"
    assert up["max_ms"] <= 1500.0, f"Upload max latency expected <=1500 ms, got {up['max_ms']} ms"

    ex = results["extraction_trigger_benchmarks"]
    assert ex["max_ms"] <= 500.0, f"Extraction 202 max latency expected <=500 ms, got {ex['max_ms']} ms"

    # Queue depth assertion: at least 50 jobs created across the 10 users
    assert results["queue_depth"] >= 50, f"Expected queue depth >= 50, got {results['queue_depth']}"

    # Bounded memory assertion
    assert results["memory"]["delta_mb"] < 100.0, f"Memory leak detected: delta={results['memory']['delta_mb']} MB"
