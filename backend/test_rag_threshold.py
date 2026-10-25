import pytest
from unittest.mock import AsyncMock, patch
from httpx import AsyncClient, ASGITransport

from app.config import get_settings
from app.main import app
from app.services.auth.auth_service import create_access_token
from app.services.knowledge.rag_service import rag_service, RAGQueryCache

settings = get_settings()


def _auth_headers(user_id, role="student") -> dict:
    token = create_access_token(user_id, role)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_rag_low_score_below_threshold_returns_not_found():
    """W6-08 / A-25: Chroma results below RAG_MIN_RELEVANCE_SCORE (0.25) must return 'not found' and empty sources."""
    service = rag_service
    service.cache = RAGQueryCache(ttl=3600)
    service.cache.clear()

    # Distance 0.85 -> relevance_score = 1 - 0.85 = 0.15 (below 0.25 floor)
    low_score_results = {
        "documents": [["Unrelated answer about cafeteria sandwiches"]],
        "metadatas": [[{"question": "Cafeteria hours?", "category": "general"}]],
        "distances": [[0.85]],
    }

    with patch.object(service.vector_store, "query", new_callable=AsyncMock) as mock_vs_query:
        mock_vs_query.return_value = low_score_results

        result = await service.query("Can I build a rocket on campus?")

        # 1. No bad citation in sources
        assert result["sources"] == [], f"Expected empty sources, got {result['sources']}"
        assert result["context_used"] == 0
        assert result.get("fallback") is True

        # 2. Honest 'not found' answer, not a cafeteria or general blurb citation
        ans = result["answer"].lower()
        assert "could not find" in ans or "not found" in ans
        assert "cafeteria" not in ans


@pytest.mark.asyncio
async def test_rag_high_score_above_threshold_returns_sources():
    """W6-08 / A-25: Chroma results with score >= 0.25 return verified sources and grounded answer."""
    service = rag_service
    service.cache = RAGQueryCache(ttl=3600)
    service.cache.clear()

    # Distance 0.10 -> relevance_score = 0.90 (above 0.25 floor)
    high_score_results = {
        "documents": [["Engineering admission requires passing the CET or JEE entrance exam with valid scorecard."]],
        "metadatas": [[{"question": "How to apply for engineering?", "category": "admission"}]],
        "distances": [[0.10]],
    }

    with patch.object(service.vector_store, "query", new_callable=AsyncMock) as mock_vs_query:
        mock_vs_query.return_value = high_score_results

        result = await service.query("How to apply for engineering?", category="admission")

        assert len(result["sources"]) == 1
        assert result["sources"][0]["relevance_score"] == 0.90
        assert "CET or JEE" in result["answer"]
        assert result.get("fallback") is False


@pytest.mark.asyncio
async def test_rag_mixed_scores_filters_only_sources_meeting_floor():
    """W6-08 / A-25: Only sources with relevance_score >= 0.25 are returned."""
    service = rag_service
    service.cache = RAGQueryCache(ttl=3600)
    service.cache.clear()

    # Doc 1: distance 0.20 -> score 0.80 (keep)
    # Doc 2: distance 0.90 -> score 0.10 (filter out)
    mixed_results = {
        "documents": [["Relevant admission answer", "Irrelevant answer"]],
        "metadatas": [[
            {"question": "Admission process", "category": "admission"},
            {"question": "Irrelevant question", "category": "other"},
        ]],
        "distances": [[0.20, 0.90]],
    }

    with patch.object(service.vector_store, "query", new_callable=AsyncMock) as mock_vs_query:
        mock_vs_query.return_value = mixed_results

        result = await service.query("Tell me about admission process")

        assert len(result["sources"]) == 1
        assert result["sources"][0]["question"] == "Admission process"
        assert result["sources"][0]["relevance_score"] == 0.80


@pytest.mark.asyncio
async def test_chat_direct_endpoint_marked_debug_only():
    """W6-08 / A-26: /chat/direct endpoint exists, requires auth, and is documented as debug-only in OpenAPI."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Unauthenticated gets 401 or 403 (HTTPBearer default)
        unauth_resp = await client.post(
            "/api/v1/chat/direct",
            json={"message": "test"},
            headers={"Origin": "http://localhost:3000"},
        )
        assert unauth_resp.status_code in (401, 403)

        # Invalid token gets 401
        invalid_resp = await client.post(
            "/api/v1/chat/direct",
            json={"message": "test"},
            headers={"Origin": "http://localhost:3000", "Authorization": "Bearer invalid_token"},
        )
        assert invalid_resp.status_code == 401

        # 2. Check OpenAPI route documentation
        openapi_resp = await client.get("/openapi.json")
        assert openapi_resp.status_code == 200
        openapi = openapi_resp.json()
        direct_route = openapi.get("paths", {}).get("/api/v1/chat/direct", {}).get("post", {})
        assert direct_route, "POST /api/v1/chat/direct must be registered in OpenAPI"
        desc = (direct_route.get("description", "") + direct_route.get("summary", "")).lower()
        assert "debug" in desc, "POST /chat/direct must be explicitly documented as debug-only"
