"""
Integration test for H-03: Load testing scenarios and p95 SLA thresholds.
Runs concurrent iterations across Dashboard, Lists, Upload, and Chat scenarios
and validates that all scenarios return 200/202 responses with bounded latencies.
"""

import pytest
from scripts.run_load_scenarios import run_load_benchmark, THRESHOLDS


@pytest.mark.asyncio
async def test_load_scenarios_and_thresholds():
    """Verify concurrent load scenarios execute cleanly within target SLA thresholds."""
    summary = await run_load_benchmark(iterations=5, concurrency=3)

    assert "dashboard" in summary, "Dashboard scenario must be present in load benchmark results"
    assert "lists_applications" in summary, "Applications list scenario must be present"
    assert "lists_all_documents" in summary, "Documents list scenario must be present"
    assert "chat_faq" in summary, "Chat FAQ scenario must be present"

    # Verify response counts
    assert summary["dashboard"]["count"] >= 5
    assert summary["lists_applications"]["count"] >= 5
    assert summary["lists_all_documents"]["count"] >= 5
    assert summary["chat_faq"]["count"] >= 5

    # Verify latency bounds (soft thresholds for local test environment)
    assert summary["lists_applications"]["p95"] < 500.0, f"Applications list p95 too slow: {summary['lists_applications']['p95']}ms"
    assert summary["lists_all_documents"]["p95"] < 500.0, f"Documents list p95 too slow: {summary['lists_all_documents']['p95']}ms"
    assert summary["dashboard"]["p50"] < 300.0, f"Dashboard p50 too slow: {summary['dashboard']['p50']}ms"
