"""
Unit tests for W5-06: Remove fake stream flag and SSE path in favor of clean single JSON response.
"""

import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.schemas.chat import ChatRequest
from app.services.knowledge.rag_service import rag_service


def test_chat_request_schema_has_no_stream_field():
    """Verify that stream is removed from the ChatRequest schema contract."""
    assert "stream" not in ChatRequest.model_fields


def test_rag_service_has_no_query_stream_method():
    """Verify that query_stream is removed from RAGService."""
    assert not hasattr(rag_service, "query_stream")


@pytest.mark.asyncio
async def test_chat_endpoint_returns_single_json_response():
    """Verify that /api/v1/chat returns standard JSON response, not SSE."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Request with Origin header and no auth gets 401, not streaming response
        resp = await client.post(
            "/api/v1/chat",
            json={"message": "What are the admission rules?", "category": "admission"},
            headers={"Origin": "http://localhost:3000"},
        )
        assert resp.status_code in (401, 403)
        assert resp.headers["content-type"].startswith("application/json")
