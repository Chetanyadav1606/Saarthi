"""
Tests for H-02: Sentry SDK integration and structured JSON logging with sensitive data scrubbing.
Verifies:
1. Sentry is off locally when SENTRY_DSN is None/empty.
2. Sentry capture_test_event returns appropriate status.
3. Sensitive tokens, passwords, JWTs, and Aadhaar numbers are scrubbed from plain text and dicts.
4. Logging filter cleans LogRecord messages and args.
5. Structured JSON log formatter produces valid JSON.
6. POST /sysadmin/sentry-test endpoint requires system admin auth and executes cleanly.
"""

import json
import logging
import pytest
from unittest.mock import patch, MagicMock
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.config import Settings
from app.services.core.logging_service import (
    scrub_sensitive_text,
    scrub_sensitive_data,
    SensitiveDataFilter,
    SaarthiJsonFormatter,
)
from app.services.core.sentry_service import (
    init_sentry,
    capture_test_event,
    _sentry_before_send,
)


def test_scrub_sensitive_text():
    """Verify regex scrubbing of Bearer tokens, JWTs, passwords, and Aadhaar numbers."""
    # Bearer token
    raw_bearer = "Request received with Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.e30.t-ID"
    scrubbed = scrub_sensitive_text(raw_bearer)
    assert "Bearer [SCRUBBED]" in scrubbed
    assert "eyJhbGci" not in scrubbed

    # JWT in query or body
    raw_jwt = "Token is eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozG4"
    scrubbed_jwt = scrub_sensitive_text(raw_jwt)
    assert "[SCRUBBED_JWT]" in scrubbed_jwt
    assert "eyJ" not in scrubbed_jwt

    # Password in JSON string
    raw_json = '{"email": "admin@saarthi.dev", "password": "SuperSecretPassword123!"}'
    scrubbed_json = scrub_sensitive_text(raw_json)
    assert '"password": "[SCRUBBED]"' in scrubbed_json
    assert "SuperSecretPassword123!" not in scrubbed_json

    # Razorpay signature
    raw_sig = '{"razorpay_signature": "9a8b7c6d5e4f3a2b1c"}'
    scrubbed_sig = scrub_sensitive_text(raw_sig)
    assert '"razorpay_signature": "[SCRUBBED]"' in scrubbed_sig
    assert "9a8b7c6d5e4f3a2b1c" not in scrubbed_sig

    # Aadhaar number
    raw_aadhaar = "Candidate Aadhaar: 1234 5678 9012 verified successfully"
    scrubbed_aadhaar = scrub_sensitive_text(raw_aadhaar)
    assert "XXXX-XXXX-9012" in scrubbed_aadhaar
    assert "1234 5678" not in scrubbed_aadhaar


def test_scrub_sensitive_dict():
    """Verify recursive scrubbing of nested dictionaries containing secret keys."""
    payload = {
        "user": {
            "name": "Student",
            "password": "MySecretPassword!",
            "access_token": "token-12345",
        },
        "meta": {
            "authorization": "Bearer token",
            "status": "active",
        },
    }
    scrubbed = scrub_sensitive_data(payload)
    assert scrubbed["user"]["name"] == "Student"
    assert scrubbed["user"]["password"] == "[SCRUBBED]"
    assert scrubbed["user"]["access_token"] == "[SCRUBBED]"
    assert scrubbed["meta"]["authorization"] == "[SCRUBBED]"
    assert scrubbed["meta"]["status"] == "active"


def test_sensitive_data_logging_filter():
    """Verify SensitiveDataFilter redacts msg and args in logging.LogRecord."""
    log_filter = SensitiveDataFilter()
    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname="test.py",
        lineno=10,
        msg="Login attempt for user with password: SecretPass123",
        args=(),
        exc_info=None,
    )
    result = log_filter.filter(record)
    assert result is True
    assert "SecretPass123" not in record.msg
    assert "password: [SCRUBBED]" in record.msg


def test_saarthi_json_formatter():
    """Verify SaarthiJsonFormatter emits valid JSON with standard metadata."""
    formatter = SaarthiJsonFormatter(fmt="%(timestamp)s %(level)s %(logger)s %(message)s")
    record = logging.LogRecord(
        name="saarthi.test",
        level=logging.INFO,
        pathname="test.py",
        lineno=42,
        msg="User authenticated with token: eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.e30.xyz",
        args=(),
        exc_info=None,
    )
    formatted = formatter.format(record)
    parsed = json.loads(formatted)
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "saarthi.test"
    assert "[SCRUBBED]" in parsed["message"]
    assert "eyJ" not in parsed["message"]


def test_sentry_off_locally_when_dsn_empty():
    """Verify Sentry SDK is not initialized when SENTRY_DSN is None or empty."""
    settings = Settings(SENTRY_DSN=None, APP_ENV="development")
    initialized = init_sentry(settings)
    assert initialized is False

    empty_settings = Settings(SENTRY_DSN="", APP_ENV="development")
    initialized_empty = init_sentry(empty_settings)
    assert initialized_empty is False

    # capture_test_event returns disabled status
    res = capture_test_event()
    assert res["status"] == "disabled"
    assert "not configured" in res["message"]


def test_sentry_before_send_scrubbing():
    """Verify Sentry before_send hook strips sensitive headers, cookies, and tokens."""
    event = {
        "request": {
            "headers": {
                "authorization": "Bearer secret_token_value",
                "cookie": "session_id=12345",
                "content-type": "application/json",
            },
            "query_string": "token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.e30.xyz&role=student",
        },
        "breadcrumbs": {
            "values": [
                {"message": "Sent request with password: MySecretPassword"},
            ]
        },
    }

    scrubbed = _sentry_before_send(event, {})
    headers = scrubbed["request"]["headers"]
    assert headers["authorization"] == "[SCRUBBED]"
    assert headers["cookie"] == "[SCRUBBED]"
    assert "[SCRUBBED]" in scrubbed["request"]["query_string"]
    assert "eyJ" not in scrubbed["request"]["query_string"]
    assert "MySecretPassword" not in scrubbed["breadcrumbs"]["values"][0]["message"]
    assert "[SCRUBBED]" in scrubbed["breadcrumbs"]["values"][0]["message"]


@pytest.mark.asyncio
async def test_sysadmin_sentry_test_endpoint_requires_auth():
    """Verify POST /api/v1/sysadmin/sentry-test requires system admin authentication."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Unauthenticated request returns 401 or 403
        unauth_resp = await client.post("/api/v1/sysadmin/sentry-test")
        assert unauth_resp.status_code in (401, 403)
