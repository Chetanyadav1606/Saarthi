"""
Test and verification for W5-07: Chat benchmark cold/warm/cached latencies and fallback metrics.
"""

import pytest
import os
import json

from scripts.benchmark_chat import run_chat_benchmark


@pytest.mark.asyncio
async def test_chat_benchmark_execution_and_metrics():
    results = await run_chat_benchmark(iterations_per_query=2)

    # 1. Verification of output structure
    assert "cold" in results
    assert "warm" in results
    assert "cached" in results
    assert "queries_tested" in results
    assert results["queries_tested"] > 0

    # 2. Cached target SLA (< 50ms) must be strictly met
    assert results["cached"]["target_met"] is True
    assert results["cached"]["stats_ms"]["p95"] < 50.0

    # 3. Cache speedup: cached p50 should be significantly faster than cold p50
    assert results["cached"]["stats_ms"]["p50"] <= results["cold"]["stats_ms"]["p50"]

    # 4. Verify artifact saved
    output_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "docs",
        "perf",
        "w5-07-chat-benchmark.json",
    )
    assert os.path.exists(output_path)
    with open(output_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        assert data["cached"]["target_met"] is True
