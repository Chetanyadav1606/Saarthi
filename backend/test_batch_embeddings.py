"""
Unit tests for W5-04: Batch embeddings (one /api/embed request per list).
"""

import pytest
import httpx
from unittest.mock import patch

from app.services.knowledge.ollama_service import ollama_service


@pytest.mark.asyncio
async def test_batch_embeddings_single_http_call():
    texts = [f"Sample query text number {i}" for i in range(10)]
    mock_vectors = [[float(i) + j * 0.01 for j in range(128)] for i in range(10)]

    http_requests = []

    def mock_handler(request: httpx.Request) -> httpx.Response:
        http_requests.append(request)
        assert request.url.path == "/api/embed"
        import json
        body = json.loads(request.content.decode("utf-8"))
        assert body["model"] == "nomic-embed-text"
        assert body["input"] == texts
        return httpx.Response(200, json={"model": "nomic-embed-text", "embeddings": mock_vectors})

    transport = httpx.MockTransport(mock_handler)
    with patch("httpx.AsyncClient", return_value=httpx.AsyncClient(transport=transport)):
        embeddings = await ollama_service.generate_embeddings(texts)

    # 1. Exactly 1 HTTP request made for 10 texts
    assert len(http_requests) == 1, f"Expected 1 HTTP request, got {len(http_requests)}"

    # 2. Returned vectors match expected vectors exactly
    assert len(embeddings) == 10
    assert embeddings == mock_vectors


@pytest.mark.asyncio
async def test_batch_embeddings_empty_list():
    embeddings = await ollama_service.generate_embeddings([])
    assert embeddings == []


@pytest.mark.asyncio
async def test_batch_embeddings_single_text():
    mock_vector = [0.123] * 64

    def mock_handler(request: httpx.Request) -> httpx.Response:
        import json
        body = json.loads(request.content.decode("utf-8"))
        assert body["input"] == ["single text"]
        return httpx.Response(200, json={"model": "nomic-embed-text", "embeddings": [mock_vector]})

    transport = httpx.MockTransport(mock_handler)
    with patch("httpx.AsyncClient", return_value=httpx.AsyncClient(transport=transport)):
        embedding = await ollama_service.generate_single_embedding("single text")

    assert embedding == mock_vector
