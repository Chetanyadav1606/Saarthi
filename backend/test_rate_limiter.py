"""
W2-07 / S9 / B-F19 / PERF P2.7: Redis sliding-window rate limiter test suite.

Verifies:
1. Two-worker test: two distinct worker middleware instances sharing a Redis backend
   enforce one unified shared rate limit across processes.
2. 429 response shape: status 429, detail and retry_after_seconds match contract exactly.
3. In-memory fallback when Redis is None.
4. Graceful fallback to in-memory when Redis raises ConnectionError (circuit breaker).
5. Trusted proxy protection (S9): untrusted clients cannot spoof X-Forwarded-For.
6. Route exemptions: health checks and docs are never blocked.
"""

import asyncio

import httpx
import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

import app.database as app_database
from app.middleware.ratelimit import RateLimitMiddleware


@pytest.fixture(autouse=True)
def no_global_redis(monkeypatch):
    """`redis_client=None` means "fall back to app.database.redis_client".

    These tests build their own middleware: those that want Redis pass a
    MockRedisZSet, and `None` is meant as the in-memory store. When REDIS_URL
    is set (CI runs a Redis service) the global client would be used instead,
    bound to another event loop, so pin it to None here.
    """
    monkeypatch.setattr(app_database, "redis_client", None)


class MockRedisZSet:
    """In-memory stub implementing Redis ZSET operations and eval for sliding window."""

    def __init__(self):
        # key -> dict of {member: score}
        self.sets = {}
        self.ttls = {}

    async def zremrangebyscore(self, key: str, min_score, max_score):
        if key not in self.sets:
            return 0
        min_val = float("-inf") if min_score == "-inf" else float(min_score)
        max_val = float("inf") if max_score == "+inf" else float(max_score)
        to_del = [m for m, s in self.sets[key].items() if min_val <= s <= max_val]
        for m in to_del:
            del self.sets[key][m]
        return len(to_del)

    async def zcard(self, key: str):
        return len(self.sets.get(key, {}))

    async def zadd(self, key: str, mapping: dict):
        if key not in self.sets:
            self.sets[key] = {}
        for m, s in mapping.items():
            self.sets[key][m] = float(s)
        return len(mapping)

    async def expire(self, key: str, ttl: int):
        self.ttls[key] = ttl
        return True

    async def eval(self, script: str, numkeys: int, *args):
        # Atomic simulation of LUA_SLIDING_WINDOW
        key = args[0]
        now = float(args[1])
        window_start = float(args[2])
        max_req = int(args[3])
        ttl = int(args[4])
        member = args[5]

        await self.zremrangebyscore(key, "-inf", window_start)
        count = await self.zcard(key)
        if count < max_req:
            await self.zadd(key, {member: now})
            await self.expire(key, ttl)
            return 1
        return 0


class FailingRedisZSet:
    """Stub simulating Redis connection failure."""

    async def eval(self, *args, **kwargs):
        raise ConnectionError("Redis server unreachable")

    async def zremrangebyscore(self, *args, **kwargs):
        raise ConnectionError("Redis server unreachable")


def make_dummy_app(middleware_cls, **middleware_kwargs):
    """Create a minimal Starlette test app with the given rate limit middleware."""
    async def ping(request: Request):
        return JSONResponse({"status": "ok"})

    async def health(request: Request):
        return JSONResponse({"status": "alive"})

    app = Starlette(
        routes=[
            Route("/api/v1/test", ping, methods=["GET", "POST"]),
            Route("/api/v1/health", health, methods=["GET"]),
            Route("/health/live", health, methods=["GET"]),
        ]
    )
    app.add_middleware(middleware_cls, **middleware_kwargs)
    return app


# ============================================================================
# 1. Two-Worker Test (Multi-Worker Shared Limit Enforced)
# ============================================================================

def test_two_workers_enforce_shared_rate_limit():
    """
    Simulate two worker processes sharing the same Redis instance.
    Together they must strictly enforce one shared limit (e.g. 5 requests total).
    """
    shared_redis = MockRedisZSet()
    limit = 5

    # Worker 1
    app1 = make_dummy_app(
        RateLimitMiddleware,
        max_requests=limit,
        window_seconds=60,
        redis_client=shared_redis,
    )
    client1 = TestClient(app1, base_url="http://testserver")

    # Worker 2
    app2 = make_dummy_app(
        RateLimitMiddleware,
        max_requests=limit,
        window_seconds=60,
        redis_client=shared_redis,
    )
    client2 = TestClient(app2, base_url="http://testserver")

    # Worker 1 handles 3 requests -> all 200
    for _ in range(3):
        res = client1.get("/api/v1/test")
        assert res.status_code == 200

    # Worker 2 handles 2 requests -> both 200 (total = 5)
    for _ in range(2):
        res = client2.get("/api/v1/test")
        assert res.status_code == 200

    # 6th request: Worker 1 rejects with 429
    res_worker1 = client1.get("/api/v1/test")
    assert res_worker1.status_code == 429
    assert res_worker1.json() == {
        "detail": "Rate limit exceeded. Try again later.",
        "retry_after_seconds": 60,
    }

    # 7th request: Worker 2 also rejects with 429
    res_worker2 = client2.get("/api/v1/test")
    assert res_worker2.status_code == 429
    assert res_worker2.json() == {
        "detail": "Rate limit exceeded. Try again later.",
        "retry_after_seconds": 60,
    }


# ============================================================================
# 2. 429 Response Shape
# ============================================================================

def test_rate_limit_429_exact_shape():
    """429 response shape must be byte-compatible with the client expectation."""
    app = make_dummy_app(
        RateLimitMiddleware,
        max_requests=2,
        window_seconds=30,
        redis_client=None,  # in-memory
    )
    client = TestClient(app)

    assert client.get("/api/v1/test").status_code == 200
    assert client.get("/api/v1/test").status_code == 200

    rejected = client.get("/api/v1/test")
    assert rejected.status_code == 429
    data = rejected.json()
    assert "detail" in data
    assert "retry_after_seconds" in data
    assert data["detail"] == "Rate limit exceeded. Try again later."
    assert data["retry_after_seconds"] == 30


# ============================================================================
# 3. In-Memory Fallback when Redis is None
# ============================================================================

def test_in_memory_fallback_when_redis_none():
    """When redis_client is None, middleware falls back cleanly to in-memory TTLCache."""
    app = make_dummy_app(
        RateLimitMiddleware,
        max_requests=3,
        window_seconds=60,
        redis_client=None,
    )
    client = TestClient(app)

    for _ in range(3):
        assert client.get("/api/v1/test").status_code == 200
    assert client.get("/api/v1/test").status_code == 429


# ============================================================================
# 4. Graceful Fallback when Redis Throws ConnectionError (Circuit Breaker)
# ============================================================================

def test_fallback_when_redis_fails():
    """When Redis throws network errors, circuit breaker engages and in-memory limiter takes over."""
    broken_redis = FailingRedisZSet()
    app = make_dummy_app(
        RateLimitMiddleware,
        max_requests=3,
        window_seconds=60,
        redis_client=broken_redis,
    )
    client = TestClient(app)

    # In-memory limiter should enforce 3 allowed requests
    for _ in range(3):
        res = client.get("/api/v1/test")
        assert res.status_code == 200

    # 4th request must be rate limited by in-memory fallback
    res = client.get("/api/v1/test")
    assert res.status_code == 429


# ============================================================================
# 5. Trusted Proxy Protection (S9)
# ============================================================================

class _PeerClient:
    """Sync client whose ASGI scope reports a chosen peer address.

    Starlette 0.38's TestClient has no ``client=`` argument (it always reports
    "testclient"), so the peer is set through httpx.ASGITransport instead.
    """

    def __init__(self, app, peer: tuple[str, int]):
        self._app = app
        self._peer = peer

    def get(self, url: str, headers: dict | None = None) -> httpx.Response:
        async def _send() -> httpx.Response:
            transport = httpx.ASGITransport(app=self._app, client=self._peer)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
                return await c.get(url, headers=headers)

        return asyncio.run(_send())


def test_trusted_proxy_ip_spoofing_prevented():
    """
    Untrusted direct clients cannot spoof their IP via X-Forwarded-For.
    Trusted proxies forward client IP correctly.
    """
    app = make_dummy_app(
        RateLimitMiddleware,
        max_requests=2,
        window_seconds=60,
        trusted_proxies=["10.0.0.1"],  # only 10.0.0.1 is trusted proxy
        redis_client=None,
    )

    # 1. Direct client (e.g. 198.51.100.5) attempts to spoof different IPs
    client_untrusted = _PeerClient(app, ("198.51.100.5", 50000))

    # Request 1 with spoofed IP A
    r1 = client_untrusted.get("/api/v1/test", headers={"X-Forwarded-For": "1.1.1.1"})
    assert r1.status_code == 200

    # Request 2 with spoofed IP B
    r2 = client_untrusted.get("/api/v1/test", headers={"X-Forwarded-For": "2.2.2.2"})
    assert r2.status_code == 200

    # Request 3 with spoofed IP C -> blocked because peer 198.51.100.5 hit limit of 2!
    r3 = client_untrusted.get("/api/v1/test", headers={"X-Forwarded-For": "3.3.3.3"})
    assert r3.status_code == 429

    # 2. Trusted proxy (10.0.0.1) forwards legitimate distinct clients
    client_trusted = _PeerClient(app, ("10.0.0.1", 50000))

    # Client X through trusted proxy gets its own limit
    for _ in range(2):
        assert client_trusted.get("/api/v1/test", headers={"X-Forwarded-For": "203.0.113.10"}).status_code == 200
    assert client_trusted.get("/api/v1/test", headers={"X-Forwarded-For": "203.0.113.10"}).status_code == 429

    # Client Y through trusted proxy gets its own limit
    assert client_trusted.get("/api/v1/test", headers={"X-Forwarded-For": "203.0.113.20"}).status_code == 200


# ============================================================================
# 6. Route Exemptions
# ============================================================================

def test_health_routes_exempt_from_rate_limiting():
    """Health probes must never be blocked by rate limiter."""
    app = make_dummy_app(
        RateLimitMiddleware,
        max_requests=1,
        window_seconds=60,
        redis_client=None,
    )
    client = TestClient(app)

    # Exceed limit on normal route
    assert client.get("/api/v1/test").status_code == 200
    assert client.get("/api/v1/test").status_code == 429

    # Health endpoints still succeed with 200
    for _ in range(5):
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/health/live").status_code == 200
