"""
Saarthi Sentry Integration Service.
Provides environment-gated Sentry SDK initialization, sensitive PII scrubbing,
and staging/test event validation.
"""

import logging
from typing import Optional, Dict, Any
from app.services.core.logging_service import scrub_sensitive_text

logger = logging.getLogger("saarthi.sentry")


def _sentry_before_send(event: Dict[str, Any], hint: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Scrub sensitive request headers, cookies, and tokens before transmission to Sentry."""
    try:
        request_data = event.get("request", {})
        if request_data:
            # Scrub sensitive request headers
            headers = request_data.get("headers", {})
            for sensitive_header in ("authorization", "cookie", "set-cookie", "x-razorpay-signature"):
                if sensitive_header in headers:
                    headers[sensitive_header] = "[SCRUBBED]"

            # Scrub query string parameters if present
            query_string = request_data.get("query_string", "")
            if query_string and isinstance(query_string, str):
                request_data["query_string"] = scrub_sensitive_text(query_string)

        # Scrub breadcrumbs
        breadcrumbs = event.get("breadcrumbs", {}).get("values", [])
        for b in breadcrumbs:
            msg = b.get("message")
            if msg and isinstance(msg, str):
                b["message"] = scrub_sensitive_text(msg)

    except Exception as e:
        logger.warning("Error in Sentry before_send scrubbing: %s", e)

    return event


def init_sentry(settings: Any) -> bool:
    """
    Initialize Sentry SDK if SENTRY_DSN is configured.
    Returns True if initialized, False if disabled or unconfigured.
    """
    dsn = getattr(settings, "SENTRY_DSN", None)
    if not dsn or not isinstance(dsn, str) or not dsn.strip():
        logger.info("Sentry is disabled (SENTRY_DSN not configured)")
        return False

    try:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.starlette import StarletteIntegration

        sample_rate = float(getattr(settings, "SENTRY_TRACES_SAMPLE_RATE", 0.1))

        sentry_sdk.init(
            dsn=dsn.strip(),
            environment=getattr(settings, "APP_ENV", "development"),
            release=f"saarthi@{getattr(settings, 'VERSION', '2.0.0')}",
            traces_sample_rate=sample_rate,
            send_default_pii=False,
            before_send=_sentry_before_send,
            ignore_errors=[
                KeyboardInterrupt,
            ],
            integrations=[
                StarletteIntegration(transaction_style="endpoint"),
                FastApiIntegration(transaction_style="endpoint"),
            ],
        )
        logger.info("Sentry initialized successfully for environment: %s", getattr(settings, "APP_ENV", "development"))
        return True
    except Exception as e:
        logger.error("Failed to initialize Sentry SDK: %s", e)
        return False


def capture_test_event(user_email: Optional[str] = None) -> Dict[str, Any]:
    """Capture a test event to verify Sentry integration in staging/development."""
    try:
        import sentry_sdk
        if sentry_sdk.is_initialized():
            event_id = sentry_sdk.capture_message(
                f"Saarthi Sentry Test Event from {user_email or 'system'}",
                level="info",
            )
            return {
                "status": "captured",
                "event_id": str(event_id),
                "message": "Sentry event successfully transmitted",
            }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Failed to send Sentry test event: {str(e)}",
        }

    return {
        "status": "disabled",
        "message": "Sentry is disabled (SENTRY_DSN not configured)",
    }
