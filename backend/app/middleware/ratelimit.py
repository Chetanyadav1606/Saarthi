"""
In-memory rate limiting middleware.
Tracks request counts per client IP and rejects excess requests with 429.
"""

import time
import logging
from cachetools import TTLCache
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger("saarthi.ratelimit")


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_requests: int = 100, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        # TTLCache automatically evicts expired keys. 
        # We store the request counts. Key: client_ip, Value: list of timestamps.
        # Maxsize limits the number of unique IPs tracked to prevent OOM.
        self._requests = TTLCache(maxsize=10000, ttl=window_seconds)

    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for health checks and docs
        path = request.url.path
        if path in ("/", "/api/v1/health", "/docs", "/redoc", "/openapi.json"):
            return await call_next(request)

        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            client_ip = forwarded.split(",")[0].strip()
        else:
            client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        window_start = now - self.window_seconds

        history = self._requests.get(client_ip, [])
        # Prune old entries manually for this specific IP
        history = [t for t in history if t > window_start]

        if len(history) >= self.max_requests:
            logger.warning(f"Rate limit exceeded for {client_ip}")
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Try again later.",
                    "retry_after_seconds": self.window_seconds,
                },
            )

        history.append(now)
        self._requests[client_ip] = history
        return await call_next(request)
