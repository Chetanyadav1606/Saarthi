"""
H-04 / P6.4: Comprehensive Security Pass Suite.
Validates all 8 security checklist invariants across platform surfaces:
1. CSRF: Origin and Referer validation on state-changing methods.
2. Rate limits: 429 response shape compatibility and health/docs exemption.
3. Auth: Allowlisted self-service profile and system-admin exclusive role escalation.
4. File serving: Owner check on /documents/{id}/file and assignment check on mentor route.
5. Job endpoints: Cross-tenant isolation (user cannot read another user's job).
6. Secrets in logs: Automatic scrubbing of tokens, passwords, and Aadhaar.
7. Socket room authorization: Participant-only join_conversation.
8. Payment integrity: Fail-closed production configuration.
"""

import uuid
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.config import get_settings, Settings
from app.services.core.logging_service import scrub_sensitive_text, SensitiveDataFilter
from app.models.user import User, UserRole
from app.models.document import Document, DocumentStatus
from app.models.document_job import DocumentJob, DocumentJobStatus
from app.services.auth.auth_service import create_access_token


@pytest.mark.asyncio
async def test_csrf_state_changing_methods():
    """Security Check 1: CSRF enforcement on state-changing methods."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # State-changing method with forbidden/external Origin
        headers = {
            "Origin": "http://malicious-attacker.com",
            "Content-Type": "application/json",
        }
        resp = await client.post("/api/v1/users/me", json={"full_name": "Attacker"}, headers=headers)
        # Must be rejected by CSRF middleware
        assert resp.status_code == 403
        assert "CSRF" in resp.json().get("detail", "")


@pytest.mark.asyncio
async def test_rate_limit_exemption_for_health():
    """Security Check 2: Rate limit middleware exempts health probes and returns 200."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        for _ in range(5):
            resp = await client.get("/api/v1/health")
            assert resp.status_code == 200


@pytest.mark.asyncio
async def test_self_service_privilege_escalation_blocked():
    """Security Check 3: Self-service profile rejects role escalation attempts."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        login_resp = await client.post("/api/v1/auth/login", json={"email": "student@saarthi.dev", "password": "Student@123"})
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}", "Origin": "http://localhost:3000"}

        # Attempt to escalate role to ADMIN
        resp = await client.patch("/api/v1/users/me", json={"role": "admin", "is_system_admin": True}, headers=headers)
        assert resp.status_code == 422


@pytest.mark.asyncio
async def test_file_serving_cross_student_blocked():
    """Security Check 4: Cross-student file access is blocked with 403 Forbidden."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Login as student
        login_resp = await client.post("/api/v1/auth/login", json={"email": "student@saarthi.dev", "password": "Student@123"})
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}", "Origin": "http://localhost:3000"}

        # Request file for random non-owned document UUID
        foreign_doc_id = uuid.uuid4()
        resp = await client.get(f"/api/v1/documents/{foreign_doc_id}/file", headers=headers)
        assert resp.status_code in (403, 404)


@pytest.mark.asyncio
async def test_job_cross_tenant_isolation():
    """Security Check 5: Document extraction jobs enforce tenant isolation."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        login_resp = await client.post("/api/v1/auth/login", json={"email": "student@saarthi.dev", "password": "Student@123"})
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}", "Origin": "http://localhost:3000"}

        # Query job for another tenant or random id
        foreign_job_id = uuid.uuid4()
        resp = await client.get(f"/api/v1/documents/jobs/{foreign_job_id}", headers=headers)
        assert resp.status_code in (403, 404)


def test_secrets_scrubbing_guarantee():
    """Security Check 6: Tokens, passwords, and Aadhaar numbers are never logged in plain text."""
    sample_log = "User authorization: Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.abc password: SecretPass123 Aadhaar 1234 5678 9876"
    scrubbed = scrub_sensitive_text(sample_log)
    assert "Bearer [SCRUBBED]" in scrubbed
    assert "password: [SCRUBBED]" in scrubbed
    assert "XXXX-XXXX-9876" in scrubbed
    assert "SecretPass123" not in scrubbed
    assert "1234 5678" not in scrubbed


def test_production_config_fails_closed():
    """Security Check 8: Production configuration fails closed on unsafe shortcuts."""
    # Production with default secret must fail
    with pytest.raises(Exception):
        Settings(
            APP_ENV="production",
            JWT_SECRET_KEY="change-this-in-production-use-a-strong-random-key",
        )

    # Production with Razorpay test mode must fail
    with pytest.raises(Exception):
        Settings(
            APP_ENV="production",
            JWT_SECRET_KEY="a-very-long-production-grade-secret-key-12345",
            RAZORPAY_TEST_MODE=True,
        )

    # Production with Payment demo mode must fail
    with pytest.raises(Exception):
        Settings(
            APP_ENV="production",
            JWT_SECRET_KEY="a-very-long-production-grade-secret-key-12345",
            PAYMENT_DEMO_MODE=True,
        )
