from typing import Optional
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
import logging

logger = logging.getLogger("saarthi.csrf")


class CSRFMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        allowed_origins: Optional[list[str]] = None,
        app_env: Optional[str] = None,
    ):
        super().__init__(app)
        self.allowed_origins = [o.rstrip("/") for o in (allowed_origins or []) if o]
        self.app_env = (app_env or "development").strip().lower()

    async def dispatch(self, request: Request, call_next):
        # Skip CSRF for safe methods
        if request.method in ("GET", "HEAD", "OPTIONS", "TRACE"):
            return await call_next(request)

        # Skip CSRF for public documentation and authentication endpoints
        path = request.url.path
        if path.startswith(("/docs", "/redoc", "/openapi.json", "/api/v1/auth")):
            return await call_next(request)

        origin = request.headers.get("origin")
        referer = request.headers.get("referer")

        # Origin / Referer validation
        is_valid = False
        if origin:
            is_valid = origin.rstrip("/") in self.allowed_origins
        elif referer:
            # Check exact match or path prefix (must follow origin with '/') to prevent subdomain hijacking
            for allowed in self.allowed_origins:
                if referer == allowed or referer.startswith(allowed + "/"):
                    is_valid = True
                    break
        else:
            # Both Origin and Referer are absent
            # In development: allow API testing tools and direct scripts without Origin/Referer
            # In production: state-changing requests fail closed without Origin or Referer (A-05)
            if self.app_env == "development":
                is_valid = True
            else:
                is_valid = False

        if not is_valid:
            logger.warning(
                f"CSRF violation attempt: method={request.method}, path={path}, "
                f"Origin={origin}, Referer={referer}, env={self.app_env}"
            )
            return JSONResponse(
                status_code=403,
                content={"detail": "CSRF verification failed"},
            )

        return await call_next(request)
