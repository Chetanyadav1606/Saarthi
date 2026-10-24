"""
Rate limiting middleware (W2-07 / S9 / B-F19 / PERF P2.7).
Supports Redis-backed sliding-window rate limiting with in-memory fallback.
Multi-worker safe across clustered instances with trusted-proxy IP verification.
"""

import asyncio
import logging
import time
import uuid
from typing import List, Optional, Set
from cachetools import TTLCache
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger("saarthi.ratelimit")

LUA_SLIDING_WINDOW = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window_start = tonumber(ARGV[2])
local max_req = tonumber(ARGV[3])
local ttl = tonumber(ARGV[4])
local member = ARGV[5]

redis.call("ZREMRANGEBYSCORE", key, "-inf", window_start)
local count = redis.call("ZCARD", key)
if count < max_req then
    redis.call("ZADD", key, now, member)
    redis.call("EXPIRE", key, ttl)
    return 1
else
    return 0
end
"""

# Default route exemptions that should never be blocked by the rate limiter
EXEMPT_ROUTES: frozenset[str] = frozenset({
    "/",
    "/api/v1/health",
    "/api/v1/health/live",
    "/api/v1/health/ready",
    "/health",
    "/health/live",
    "/health/ready",
    "/docs",
    "/redoc",
    "/openapi.json",
})


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        max_requests: int = 200,
        window_seconds: int = 60,
        redis_client=None,
        trusted_proxies: Optional[List[str]] = None,
        prefix: str = "saarthi:ratelimit",
    ):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._custom_redis = redis_client
        self._prefix = prefix
        self.trusted_proxies: Set[str] = set(trusted_proxies if trusted_proxies is not None else ["127.0.0.1", "::1"])

        # Redis circuit breaker state
        self._redis_available: Optional[bool] = None
        self._last_redis_failure: float = 0.0
        self._cooldown_seconds: float = 30.0

        # In-memory fallback: TTLCache evicts expired keys automatically.
        self._requests = TTLCache(maxsize=10000, ttl=window_seconds)

    def _get_redis_client(self):
        """Get the active Redis client, respecting circuit-breaker cooldown."""
        if self._custom_redis is not None:
            return self._custom_redis

        if self._redis_available is False:
            if time.time() - self._last_redis_failure < self._cooldown_seconds:
                return None
            # Cooldown expired: allow a retry probe
            self._redis_available = None

        try:
            from app.database import redis_client
            return redis_client
        except Exception:
            return None

    def get_client_ip(self, request: Request) -> str:
        """
        Extract client IP with trusted proxy check (S9).
        Only trust X-Forwarded-For if the direct peer is in trusted_proxies.
        """
        peer_ip = request.client.host if request.client else "unknown"
        if peer_ip in self.trusted_proxies:
            forwarded = request.headers.get("x-forwarded-for")
            if forwarded:
                return forwarded.split(",")[0].strip()
        return peer_ip

    async def _check_redis(self, client, redis_key: str, now: float, window_start: float) -> Optional[bool]:
        """
        Atomic sliding window check via Redis sorted set.
        Returns True if allowed, False if rate limit exceeded, None on error.
        """
        try:
            member = f"{now}:{uuid.uuid4().hex[:8]}"
            ttl = self.window_seconds + 5
            if hasattr(client, "eval"):
                res = await asyncio.wait_for(
                    client.eval(
                        LUA_SLIDING_WINDOW,
                        1,
                        redis_key,
                        str(now),
                        str(window_start),
                        str(self.max_requests),
                        str(ttl),
                        member,
                    ),
                    timeout=0.2,
                )
                self._redis_available = True
                return bool(res)
            else:
                # Direct commands fallback for basic mock stubs
                async def _fallback_commands():
                    await client.zremrangebyscore(redis_key, "-inf", window_start)
                    count = await client.zcard(redis_key)
                    if count < self.max_requests:
                        await client.zadd(redis_key, {member: now})
                        await client.expire(redis_key, ttl)
                        return True
                    return False

                res = await asyncio.wait_for(_fallback_commands(), timeout=0.2)
                self._redis_available = True
                return bool(res)
        except Exception as e:
            logger.warning(
                f"Redis rate limiter failed: {e}. Falling back to in-memory rate limiter "
                f"(cooldown {self._cooldown_seconds}s)."
            )
            self._redis_available = False
            self._last_redis_failure = time.time()
            return None

    def _check_in_memory(self, client_ip: str, now: float, window_start: float) -> bool:
        """Sliding window check via in-memory TTLCache timestamps."""
        history = self._requests.get(client_ip, [])
        history = [t for t in history if t > window_start]

        if len(history) >= self.max_requests:
            return False

        history.append(now)
        self._requests[client_ip] = history
        return True

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path in EXEMPT_ROUTES or path.startswith(("/docs", "/redoc")):
            return await call_next(request)

        client_ip = self.get_client_ip(request)
        now = time.time()
        window_start = now - self.window_seconds
        redis_key = f"{self._prefix}:{client_ip}"

        allowed = None
        redis_client = self._get_redis_client()
        if redis_client is not None:
            allowed = await self._check_redis(redis_client, redis_key, now, window_start)

        if allowed is None:
            # Redis unavailable or failed: use in-memory fallback
            allowed = self._check_in_memory(client_ip, now, window_start)

        if not allowed:
            logger.warning(f"Rate limit exceeded for {client_ip}")
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Try again later.",
                    "retry_after_seconds": self.window_seconds,
                },
            )

        return await call_next(request)
