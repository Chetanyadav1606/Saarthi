from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
import logging

logger = logging.getLogger("saarthi.csrf")

class CSRFMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, allowed_origins: list[str] = None):
        super().__init__(app)
        self.allowed_origins = allowed_origins or []

    async def dispatch(self, request: Request, call_next):
        # Skip CSRF for safe methods
        if request.method in ("GET", "HEAD", "OPTIONS", "TRACE"):
            return await call_next(request)

        # Skip CSRF for public routes or docs if needed
        path = request.url.path
        if path.startswith(("/docs", "/redoc", "/openapi.json", "/api/v1/auth")):
            return await call_next(request)

        origin = request.headers.get("origin")
        referer = request.headers.get("referer")

        # Simple Origin/Referer check
        is_valid = False
        if origin and origin in self.allowed_origins:
            is_valid = True
        elif referer and any(referer.startswith(o) for o in self.allowed_origins):
            is_valid = True
        elif not origin and not referer:
            # For API clients without origin/referer (like mobile apps) we might want to let them pass
            # or require a specific custom header. For now, strict mode requires an Origin.
            # However, for testing via Postman, we might just allow it if there's no Origin.
            is_valid = True 

        if not is_valid:
            logger.warning(f"CSRF violation attempt from Origin: {origin}, Referer: {referer}")
            return JSONResponse(
                status_code=403,
                content={"detail": "CSRF verification failed"}
            )

        return await call_next(request)
