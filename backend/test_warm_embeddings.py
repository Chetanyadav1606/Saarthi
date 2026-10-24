"""
Unit tests for W5-05: Warm embedding model in non-blocking background task.
"""

import pytest
from unittest.mock import AsyncMock, patch

from app.services.knowledge.ollama_service import warm_embedding_model


@pytest.mark.asyncio
async def test_warm_embedding_model_success():
    with patch("app.services.knowledge.ollama_service.ollama_service.check_health", new_callable=AsyncMock) as mock_health, \
         patch("app.services.knowledge.ollama_service.ollama_service.generate_single_embedding", new_callable=AsyncMock) as mock_embed:

        mock_health.return_value = {"status": "connected"}
        mock_embed.return_value = [0.1] * 768

        success = await warm_embedding_model(max_retries=2, initial_delay=0.01)

        assert success is True
        mock_health.assert_called_once()
        mock_embed.assert_called_once_with("warmup probe", model="nomic-embed-text")


@pytest.mark.asyncio
async def test_warm_embedding_model_retries_and_gracefully_exits():
    with patch("app.services.knowledge.ollama_service.ollama_service.check_health", new_callable=AsyncMock) as mock_health, \
         patch("app.services.knowledge.ollama_service.ollama_service.generate_single_embedding", new_callable=AsyncMock) as mock_embed:

        mock_health.side_effect = RuntimeError("Ollama connection refused")

        success = await warm_embedding_model(max_retries=3, initial_delay=0.01, backoff=1.0)

        assert success is False
        assert mock_health.call_count == 3
        mock_embed.assert_not_called()
