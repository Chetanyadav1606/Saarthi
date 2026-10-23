"""
Tests for cached Chroma collection handle (W1-08 / P1.10).
Asserts that vector_store.collection caches the handle rather than invoking
client.get_or_create_collection() on every access or query.
"""

from unittest.mock import MagicMock
import pytest
from app.services.knowledge.vector_store import VectorStoreService


def test_collection_handle_cached():
    """Accessing .collection multiple times calls get_or_create_collection only once."""
    service = VectorStoreService()
    mock_client = MagicMock()
    mock_coll = MagicMock()
    mock_client.get_or_create_collection.return_value = mock_coll
    service._client = mock_client
    service._embedding_fn = None
    service._embedding_fn_initialized = True

    # First access
    c1 = service.collection
    assert c1 is mock_coll
    assert mock_client.get_or_create_collection.call_count == 1

    # Second and subsequent accesses must return cached instance without calling client again
    c2 = service.collection
    c3 = service.collection
    assert c2 is mock_coll
    assert c3 is mock_coll
    assert mock_client.get_or_create_collection.call_count == 1


@pytest.mark.asyncio
async def test_reset_collection_invalidates_cache():
    """reset_collection clears the cached collection and recreates it."""
    service = VectorStoreService()
    mock_client = MagicMock()
    mock_coll_1 = MagicMock()
    mock_coll_2 = MagicMock()
    mock_client.get_or_create_collection.side_effect = [mock_coll_1, mock_coll_2]
    service._client = mock_client
    service._embedding_fn = None
    service._embedding_fn_initialized = True

    # Initial access
    assert service.collection is mock_coll_1
    assert mock_client.get_or_create_collection.call_count == 1

    # Reset
    await service.reset_collection()
    assert mock_client.delete_collection.call_count == 1
    # Should have fetched a fresh collection handle
    assert mock_client.get_or_create_collection.call_count == 2
    assert service.collection is mock_coll_2
    assert mock_client.get_or_create_collection.call_count == 2


def test_get_collection_stats_uses_cached_handle():
    """get_collection_stats reuses the cached collection."""
    service = VectorStoreService()
    mock_client = MagicMock()
    mock_coll = MagicMock()
    mock_coll.count.return_value = 42
    mock_client.get_or_create_collection.return_value = mock_coll
    service._client = mock_client
    service._embedding_fn = None
    service._embedding_fn_initialized = True

    stats = service.get_collection_stats()
    assert stats["status"] == "healthy"
    assert stats["document_count"] == 42
    assert mock_client.get_or_create_collection.call_count == 1

    # Second call uses cached collection
    stats2 = service.get_collection_stats()
    assert stats2["document_count"] == 42
    assert mock_client.get_or_create_collection.call_count == 1
