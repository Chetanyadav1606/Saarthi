"""
Unit and integration tests for W5-01: RAG query caching and invalidation.
"""

import time
import pytest
from unittest.mock import AsyncMock, patch

from app.services.knowledge.rag_service import rag_service, RAGQueryCache


def test_rag_cache_key_normalization():
    cache = RAGQueryCache(ttl=3600)
    k1 = cache.make_key("What are the admission requirements?", category="admission")
    k2 = cache.make_key("  what are the admission requirements?   ", category="Admission")
    k3 = cache.make_key("WHAT ARE THE ADMISSION REQUIREMENTS???", category="admission")
    assert k1 == k2 == k3

    k_diff_cat = cache.make_key("What are the admission requirements?", category="fee")
    assert k1 != k_diff_cat

    k_diff_q = cache.make_key("What are the hostel requirements?", category="admission")
    assert k1 != k_diff_q


@pytest.mark.asyncio
async def test_rag_query_cache_hit_and_speed():
    cache = RAGQueryCache(ttl=3600)
    service = rag_service
    service.cache = cache
    cache.clear()

    mock_results = {
        "documents": [["Engineering admission requires CET or JEE."]],
        "metadatas": [[{"question": "How to apply?", "category": "admission"}]],
        "distances": [[0.1]],
    }

    with patch.object(service.vector_store, "query", new_callable=AsyncMock) as mock_vs_query:
        mock_vs_query.return_value = mock_results

        # First query (Cache Miss)
        t0 = time.perf_counter()
        res1 = await service.query("How to apply for engineering?", category="admission")
        elapsed1 = (time.perf_counter() - t0) * 1000

        assert elapsed1 >= 0
        assert mock_vs_query.call_count == 1
        assert "Engineering admission requires CET or JEE" in res1["answer"]
        assert len(res1["sources"]) == 1

        # Second query (Cache Hit)
        t1 = time.perf_counter()
        res2 = await service.query("how to apply for engineering?", category="Admission")
        elapsed2 = (time.perf_counter() - t1) * 1000

        # Vector store must NOT have been called again
        assert mock_vs_query.call_count == 1
        assert res1["sources"] == res2["sources"]
        assert res2["answer"] == res1["answer"]
        # Must be well below 50ms SLA
        assert elapsed2 < 50.0, f"Expected cache hit < 50ms, took {elapsed2:.2f}ms"


@pytest.mark.asyncio
async def test_rag_query_cache_bypasses_doc_context():
    """Verify document context is personalized per user and never contaminates cache."""
    cache = RAGQueryCache(ttl=3600)
    service = rag_service
    service.cache = cache
    cache.clear()

    mock_results = {
        "documents": [["Hostel is available for boys and girls."]],
        "metadatas": [[{"question": "Hostel info?", "category": "hostel"}]],
        "distances": [[0.05]],
    }

    with patch.object(service.vector_store, "query", new_callable=AsyncMock) as mock_vs_query:
        mock_vs_query.return_value = mock_results

        # User A query with their own docs
        res_a = await service.query(
            "Hostel info?",
            category="hostel",
            uploaded_docs=["Aadhaar Card"],
            missing_docs=["Hostel Form"],
            doc_completion_pct=50,
        )
        assert mock_vs_query.call_count == 1
        assert "Hostel is available for boys and girls" in res_a["answer"]
        assert "Aadhaar Card" in res_a["answer"]
        assert "Hostel Form" in res_a["answer"]

        # User B query with different docs
        res_b = await service.query(
            "hostel info?",
            category="Hostel",
            uploaded_docs=["Domicile Certificate"],
            missing_docs=["Medical Certificate"],
            doc_completion_pct=25,
        )
        # Cache hit: vector store was NOT called a second time
        assert mock_vs_query.call_count == 1
        assert "Hostel is available for boys and girls" in res_b["answer"]
        # User B sees User B's docs, NOT User A's docs
        assert "Domicile Certificate" in res_b["answer"]
        assert "Medical Certificate" in res_b["answer"]
        assert "Aadhaar Card" not in res_b["answer"]


@pytest.mark.asyncio
async def test_rag_cache_invalidation():
    cache = RAGQueryCache(ttl=3600)
    service = rag_service
    service.cache = cache
    cache.clear()

    mock_results = {
        "documents": [["Initial knowledge answer."]],
        "metadatas": [[{"question": "Tuition fees?", "category": "fee"}]],
        "distances": [[0.1]],
    }

    with patch.object(service.vector_store, "query", new_callable=AsyncMock) as mock_vs_query:
        mock_vs_query.return_value = mock_results

        res1 = await service.query("What is the fee?")
        assert mock_vs_query.call_count == 1
        assert res1["answer"]

        # Hit
        res2 = await service.query("what is the fee?")
        assert mock_vs_query.call_count == 1
        assert res2["answer"] == res1["answer"]

        # Invalidate cache
        service.invalidate_cache()

        # After invalidation, must re-query vector store
        res3 = await service.query("what is the fee?")
        assert mock_vs_query.call_count == 2
        assert res3["answer"]
