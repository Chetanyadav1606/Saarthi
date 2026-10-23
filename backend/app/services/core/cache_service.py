"""
Cache service — async Redis caching with JSON serialization, namespace isolation,
configurable TTL, and transparent no-op fallback when Redis is unavailable.
"""

import time
import inspect
import json
import logging
import uuid
from datetime import date, datetime
from enum import Enum
from typing import Any, Callable, Optional

from app.config import get_settings

logger = logging.getLogger("saarthi.cache")


class CacheJSONEncoder(json.JSONEncoder):
    """JSON encoder that handles UUID, datetime, date, and Enum types."""

    def default(self, obj: Any) -> Any:
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        if isinstance(obj, uuid.UUID):
            return str(obj)
        if isinstance(obj, Enum):
            return obj.value
        return super().default(obj)


class CacheService:
    """Async Redis cache service with graceful degradation on Redis absence/failure."""

    def __init__(
        self,
        client: Optional[Any] = None,
        default_ttl: Optional[int] = None,
        default_namespace: str = "saarthi",
    ) -> None:
        self._client = client
        self._default_ttl = default_ttl
        self.default_namespace = default_namespace
        self._redis_available: Optional[bool] = None
        self._last_failure_time: float = 0.0
        self._cooldown_seconds: float = 30.0

    @property
    def default_ttl(self) -> int:
        if self._default_ttl is not None:
            return self._default_ttl
        return get_settings().REDIS_CACHE_TTL

    def _get_client(self) -> Optional[Any]:
        if self._client is not None:
            return self._client
        if self._redis_available is False:
            if time.monotonic() - self._last_failure_time < self._cooldown_seconds:
                return None
        try:
            from app.database import redis_client
            return redis_client
        except Exception:
            return None

    def _mark_failure(self) -> None:
        if self._client is None:
            self._redis_available = False
            self._last_failure_time = time.monotonic()

    def _mark_success(self) -> None:
        if self._client is None:
            self._redis_available = True

    def make_key(self, key: str, namespace: Optional[str] = None) -> str:
        ns = namespace if namespace is not None else self.default_namespace
        return f"{ns}:{key}" if ns else key

    async def get(self, key: str, namespace: Optional[str] = None) -> Optional[Any]:
        """Fetch a cached JSON value by key. Returns None if absent or Redis fails."""
        client = self._get_client()
        if client is None:
            return None

        full_key = self.make_key(key, namespace)
        try:
            raw = await client.get(full_key)
            self._mark_success()
            if raw is None:
                return None
            return json.loads(raw)
        except Exception as e:
            self._mark_failure()
            logger.debug("Cache get error for %s: %s", full_key, e)
            return None

    async def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
        namespace: Optional[str] = None,
    ) -> bool:
        """Store a JSON-serializable value in cache with TTL. Returns False on failure."""
        client = self._get_client()
        if client is None:
            return False

        full_key = self.make_key(key, namespace)
        effective_ttl = ttl if ttl is not None else self.default_ttl
        try:
            payload = json.dumps(value, cls=CacheJSONEncoder)
            await client.set(full_key, payload, ex=effective_ttl)
            self._mark_success()
            return True
        except Exception as e:
            self._mark_failure()
            logger.debug("Cache set error for %s: %s", full_key, e)
            return False

    async def delete(self, key: str, namespace: Optional[str] = None) -> bool:
        """Delete a key from cache. Returns True on success, False on failure."""
        client = self._get_client()
        if client is None:
            return False

        full_key = self.make_key(key, namespace)
        try:
            await client.delete(full_key)
            self._mark_success()
            return True
        except Exception as e:
            self._mark_failure()
            logger.debug("Cache delete error for %s: %s", full_key, e)
            return False

    async def invalidate_prefix(self, prefix: str, namespace: Optional[str] = None) -> int:
        """Delete all keys matching prefix* in namespace. Returns count deleted."""
        client = self._get_client()
        if client is None:
            return 0

        pattern = f"{self.make_key(prefix, namespace)}*"
        count = 0
        try:
            keys = []
            async for k in client.scan_iter(match=pattern):
                keys.append(k)
            if keys:
                count = await client.delete(*keys)
            self._mark_success()
            return count
        except Exception as e:
            self._mark_failure()
            logger.debug("Cache invalidate_prefix error for %s: %s", pattern, e)
            return 0

    async def clear(self, namespace: Optional[str] = None) -> int:
        """Clear all keys in namespace."""
        return await self.invalidate_prefix("", namespace=namespace)

    async def get_or_set(
        self,
        key: str,
        factory: Callable[[], Any],
        ttl: Optional[int] = None,
        namespace: Optional[str] = None,
    ) -> Any:
        """
        Return cached value if present; otherwise invoke factory (sync or async),
        cache the result, and return it. Degrades cleanly when Redis is unavailable.
        """
        cached = await self.get(key, namespace=namespace)
        if cached is not None:
            return cached

        # Execute factory
        if inspect.iscoroutinefunction(factory):
            fresh_value = await factory()
        else:
            result = factory()
            if inspect.isawaitable(result):
                fresh_value = await result
            else:
                fresh_value = result

        await self.set(key, fresh_value, ttl=ttl, namespace=namespace)
        return fresh_value


cache_service = CacheService()
