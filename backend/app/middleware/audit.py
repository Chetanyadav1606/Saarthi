import time
import logging
from typing import Optional
import json
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("saarthi.audit")

class AdminAuditMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)

    async def dispatch(self, request: Request, call_next) -> Response:
        # We only want to audit admin routes that are mutating state
        path = request.url.path
        method = request.method
        
        if not path.startswith("/api/v1/admin") or method in ("GET", "OPTIONS"):
            return await call_next(request)

        # Log the request attempt
        client_ip = request.client.host if request.client else "unknown"
        user_agent = request.headers.get("user-agent", "unknown")
        
        logger.info(f"Admin Action Attempt: {method} {path} from {client_ip} by {user_agent}")
        
        start_time = time.time()
        response = await call_next(request)
        process_time = time.time() - start_time
        
        # In a full implementation, we'd extract the user_id from the token
        # and write a record to the audit_logs table asynchronously.
        success = 200 <= response.status_code < 400
        logger.info(
            f"Admin Action Completed: {method} {path} - Status: {response.status_code} "
            f"Success: {success} Time: {process_time:.3f}s"
        )
        
        return response
