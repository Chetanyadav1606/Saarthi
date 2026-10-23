"""
Unit tests for CacheService (W2-05).
Tests Redis caching, namespace isolation, TTL, JSON serialization of complex types,
get_or_set (sync and async factories), and graceful no-op fallback when Redis is absent or failing.
"""

import uuid
from datetime import datetime
from enum import Enum
import pytest

from app.services.core.cache_service import CacheService


class SampleStatus(str, Enum):
    ACTIVE = "active"
    PENDING = "pending"


class MockAsyncRedis:
    """In-memory stub for async Redis client."""

    def __init__(self):
        self.store = {}
        self.ttls = {}

    async def get(self, key: str):
        return self.store.get(key)

    async def set(self, key: str, value: str, ex: int = None):
        self.store[key] = value
        if ex is not None:
            self.ttls[key] = ex
        return True

    async def delete(self, *keys: str):
        count = 0
        for k in keys:
            if k in self.store:
                del self.store[k]
                self.ttls.pop(k, None)
                count += 1
        return count

    async def scan_iter(self, match: str = None):
        # simple prefix matching
        prefix = match.rstrip("*") if match else ""
        for k in list(self.store.keys()):
            if k.startswith(prefix):
                yield k


class BrokenAsyncRedis:
    """Stub that simulates Redis connection drop / network error."""

    async def get(self, key: str):
        raise ConnectionError("Redis server went away")

    async def set(self, key: str, value: str, ex: int = None):
        raise ConnectionError("Redis server went away")

    async def delete(self, *keys: str):
        raise ConnectionError("Redis server went away")

    async def scan_iter(self, match: str = None):
        raise ConnectionError("Redis server went away")
        yield  # make it an async generator


@pytest.mark.asyncio
async def test_cache_service_basic_get_set():
    mock_redis = MockAsyncRedis()
    service = CacheService(client=mock_redis, default_namespace="test")

    data = {"name": "Saarthi", "count": 42}
    ok = await service.set("app_info", data, ttl=60)
    assert ok is True
    assert "test:app_info" in mock_redis.store
    assert mock_redis.ttls["test:app_info"] == 60

    cached = await service.get("app_info")
    assert cached == data


@pytest.mark.asyncio
async def test_cache_service_complex_types_serialization():
    mock_redis = MockAsyncRedis()
    service = CacheService(client=mock_redis)

    test_uuid = uuid.uuid4()
    now = datetime.now()
    payload = {
        "id": test_uuid,
        "created_at": now,
        "status": SampleStatus.ACTIVE,
    }

    ok = await service.set("complex_item", payload)
    assert ok is True

    cached = await service.get("complex_item")
    assert cached["id"] == str(test_uuid)
    assert cached["created_at"] == now.isoformat()
    assert cached["status"] == "active"


@pytest.mark.asyncio
async def test_cache_service_delete_and_invalidate_prefix():
    mock_redis = MockAsyncRedis()
    service = CacheService(client=mock_redis, default_namespace="saarthi")

    await service.set("dash:admin", {"admin": 1})
    await service.set("dash:mentor", {"mentor": 2})
    await service.set("kb:faq", {"faq": 3})

    assert len(mock_redis.store) == 3

    # Delete single key
    deleted = await service.delete("kb:faq")
    assert deleted is True
    assert await service.get("kb:faq") is None

    # Invalidate prefix dash:
    count = await service.invalidate_prefix("dash:")
    assert count == 2
    assert await service.get("dash:admin") is None
    assert await service.get("dash:mentor") is None


@pytest.mark.asyncio
async def test_cache_service_get_or_set_sync():
    mock_redis = MockAsyncRedis()
    service = CacheService(client=mock_redis)

    invocations = 0

    def compute_value():
        nonlocal invocations
        invocations += 1
        return {"result": 100}

    # First call runs factory
    res1 = await service.get_or_set("calc:sync", compute_value, ttl=300)
    assert res1 == {"result": 100}
    assert invocations == 1

    # Second call returns cached without running factory
    res2 = await service.get_or_set("calc:sync", compute_value, ttl=300)
    assert res2 == {"result": 100}
    assert invocations == 1


@pytest.mark.asyncio
async def test_cache_service_get_or_set_async():
    mock_redis = MockAsyncRedis()
    service = CacheService(client=mock_redis)

    invocations = 0

    async def async_compute():
        nonlocal invocations
        invocations += 1
        return {"async_data": [1, 2, 3]}

    res1 = await service.get_or_set("calc:async", async_compute)
    assert res1 == {"async_data": [1, 2, 3]}
    assert invocations == 1

    res2 = await service.get_or_set("calc:async", async_compute)
    assert res2 == {"async_data": [1, 2, 3]}
    assert invocations == 1


@pytest.mark.asyncio
async def test_cache_service_fallback_when_client_none():
    """When Redis client is None (e.g. Redis unavailable), service is a graceful no-op."""
    service = CacheService(client=None)
    # Ensure _get_client returns None
    service._get_client = lambda: None

    assert await service.get("any_key") is None
    assert await service.set("any_key", {"a": 1}) is False
    assert await service.delete("any_key") is False
    assert await service.invalidate_prefix("prefix") == 0

    # get_or_set transparently executes factory and returns fresh value
    fresh = await service.get_or_set("calc:none", lambda: {"fallback": True})
    assert fresh == {"fallback": True}


@pytest.mark.asyncio
async def test_cache_service_fallback_when_redis_raises():
    """When Redis operations fail with network errors, service catches and degrades cleanly."""
    broken_redis = BrokenAsyncRedis()
    service = CacheService(client=broken_redis)

    assert await service.get("any_key") is None
    assert await service.set("any_key", {"a": 1}) is False
    assert await service.delete("any_key") is False
    assert await service.invalidate_prefix("prefix") == 0

    # get_or_set falls back to fresh factory execution without crashing
    fresh = await service.get_or_set("calc:broken", lambda: {"healthy": True})
    assert fresh == {"healthy": True}
