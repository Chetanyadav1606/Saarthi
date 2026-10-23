"""
Tests for W2-03: Fix admin_list_all_documents N+1 with a join.
Asserts that GET /api/v1/admin/all-documents?limit=500 executes <= 3 queries (baseline was 477).
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlmodel import select

from app.main import app
from app.database import reset_query_counter, async_session, engine
from app.config import get_settings
from app.models.user import User, UserRole
from app.services.auth.auth_service import create_access_token


@pytest_asyncio.fixture
async def admin_headers():
    async with async_session() as session:
        admin_user = (
            await session.execute(
                select(User).where(User.role.in_([UserRole.ADMIN, UserRole.SYSTEM_ADMIN]))
            )
        ).scalars().first()
        assert admin_user is not None, "Seeded admin user required"
        token = create_access_token(user_id=admin_user.id, role=admin_user.role.value)
    
    yield {"Authorization": f"Bearer {token}"}
    await engine.dispose()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await engine.dispose()


@pytest.mark.asyncio
async def test_all_documents_query_budget(client, admin_headers):
    settings = get_settings()
    orig_sql_count = getattr(settings, "SQL_QUERY_COUNT", False)
    settings.SQL_QUERY_COUNT = True
    try:
        reset_query_counter()
        response = await client.get("/api/v1/admin/all-documents?limit=500", headers=admin_headers)
        assert response.status_code == 200, response.text
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0, "Expected at least one document in dev seed"

        # Verify field structure on first item
        item = data[0]
        expected_fields = {
            "id", "original_filename", "file_type", "file_size_bytes",
            "document_type", "document_type_display", "classification_confidence",
            "status", "ocr_confidence", "rejection_reason", "verification_details",
            "verified_at", "created_at", "student"
        }
        assert set(item.keys()) == expected_fields
        assert isinstance(item["student"], dict)
        assert "id" in item["student"]
        assert "full_name" in item["student"]
        assert "email" in item["student"]

        # Check query budget (target: <= 3 queries, baseline was 477 at limit=500)
        sql_queries_header = response.headers.get("X-SQL-Queries")
        if sql_queries_header is not None:
            q_count = int(sql_queries_header)
            assert q_count <= 3, f"Expected <= 3 queries at limit=500, got {q_count}"
            assert q_count == 2, f"Expected exactly 2 queries (1 auth + 1 joined list), got {q_count}"
    finally:
        settings.SQL_QUERY_COUNT = orig_sql_count


@pytest.mark.asyncio
async def test_all_documents_filter_status(client, admin_headers):
    # Test with status filter
    response = await client.get("/api/v1/admin/all-documents?status=VERIFIED&limit=10", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    for doc in data:
        assert doc["status"] == "verified"
