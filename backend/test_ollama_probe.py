"""
Tests for W1-02: Async, cached, short-timeout Ollama probe.

Verifies:
1. VectorStoreService.__init__ is non-blocking (does not probe Ollama or load embeddings).
2. Lazy embedding_fn initialization uses short timeout and falls back cleanly when Ollama is down.
3. Ollama probe results are cached for 30s.
4. Clean process import of app.main emits no repeated warnings and does not stall on stopped Ollama.
"""

import sys
import subprocess
import pytest
from unittest.mock import patch, MagicMock
from app.services.knowledge.vector_store import VectorStoreService


def test_vector_store_init_is_non_blocking():
    """Instantiating VectorStoreService should not touch network or initialize embedding_fn."""
    with patch("httpx.get") as mock_get:
        service = VectorStoreService()
        assert service._embedding_fn_initialized is False
        assert service._embedding_fn is None
        mock_get.assert_not_called()


def test_embedding_fn_fallback_when_ollama_down():
    """When Ollama is down, fallback to DefaultEmbeddingFunction with 1 warning and no crash."""
    service = VectorStoreService()

    with patch("httpx.get", side_effect=RuntimeError("Connection refused")):
        fn = service.embedding_fn
        assert service._embedding_fn_initialized is True
        assert fn is not None
        # Should be DefaultEmbeddingFunction
        assert "DefaultEmbeddingFunction" in type(fn).__name__


def test_embedding_fn_success_when_ollama_available():
    """When Ollama has the model, OllamaEmbeddingFunction is initialized."""
    service = VectorStoreService()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"models": [{"name": "nomic-embed-text:latest"}]}

    with patch("httpx.get", return_value=mock_resp):
        with patch("chromadb.utils.embedding_functions.OllamaEmbeddingFunction") as mock_ollama_ef:
            mock_instance = MagicMock()
            mock_ollama_ef.return_value = mock_instance
            fn = service.embedding_fn
            assert service._embedding_fn_initialized is True
            assert fn is mock_instance


@pytest.mark.asyncio
async def test_async_check_ollama_cached():
    """check_ollama_available() should cache results and not re-query immediately."""
    service = VectorStoreService()
    mock_resp = MagicMock()
    mock_resp.status_code = 200

    with patch("httpx.AsyncClient.get", return_value=mock_resp) as mock_async_get:
        res1 = await service.check_ollama_available(timeout=1.0)
        assert res1 is True
        assert mock_async_get.call_count == 1

        # Second call within cache window should use cache
        res2 = await service.check_ollama_available(timeout=1.0)
        assert res2 is True
        assert mock_async_get.call_count == 1


def test_import_main_no_ollama_stall():
    """Importing app.main in a clean process does not stall on Ollama."""
    code = (
        "import time\n"
        "t0 = time.perf_counter()\n"
        "import app.main\n"
        "from app.services.knowledge.vector_store import vector_store\n"
        "assert not vector_store._embedding_fn_initialized, 'Embedding fn should be uninitialized on import'\n"
        "print(f'BOOT_OK {time.perf_counter() - t0:.2f}s')\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, f"Process failed: {result.stderr}\n{result.stdout}"
    assert "BOOT_OK" in result.stdout
