"""
Tests for W5-02: Structured RAG failure logging, counter, and /chat/health reporting.
"""

import logging
import pytest
from unittest.mock import AsyncMock, patch
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.services.knowledge.rag_service import rag_service


@pytest.mark.asyncio
async def test_rag_query_structured_failure_handling(caplog):
    service = rag_service
    initial_count = service.retrieval_failures_count

    with patch.object(service.vector_store, "query", new_callable=AsyncMock) as mock_vs_query:
        mock_vs_query.side_effect = RuntimeError("ChromaDB connection timeout")

        with caplog.at_level(logging.WARNING):
            result = await service.query("What are the admission rules?", category="admission")

        # 1. Counter incremented
        assert service.retrieval_failures_count == initial_count + 1
        # 2. Last failure recorded
        assert "ChromaDB connection timeout" in (service.last_failure_reason or "")
        assert service.last_failure_timestamp is not None

        # 3. Structured log emitted
        log_records = [r for r in caplog.records if "RAG retrieval failed" in r.message or "ChromaDB connection timeout" in r.message]
        assert len(log_records) > 0

        # 4. Graceful fallback returned with fallback=True
        assert result.get("fallback") is True
        assert "ChromaDB connection timeout" in result.get("retrieval_error", "")
        assert result.get("answer")


@pytest.mark.asyncio
async def test_chat_health_surfaces_rag_failure():
    service = rag_service
    service.retrieval_failures_count = 5
    service.last_failure_reason = "Simulated Chroma cluster outage"

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/chat/health")
        assert resp.status_code == 200
        data = resp.json()

        assert "rag_retrieval" in data
        rag_info = data["rag_retrieval"]
        assert rag_info["retrieval_failures_count"] >= 5
        assert "Simulated Chroma cluster outage" in rag_info["last_failure_reason"]
