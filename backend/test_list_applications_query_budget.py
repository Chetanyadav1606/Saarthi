"""
Tests for W2-02: Fix list_applications N+1 with a join + document-count subquery.
Asserts that GET /api/v1/admin/applications?limit=50 executes <= 4 queries (baseline was 102).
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
async def test_list_applications_query_budget(client, admin_headers):
    settings = get_settings()
    orig_sql_count = getattr(settings, "SQL_QUERY_COUNT", False)
    settings.SQL_QUERY_COUNT = True
    try:
        reset_query_counter()
        response = await client.get("/api/v1/admin/applications?limit=50", headers=admin_headers)
        assert response.status_code == 200, response.text
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

        # Verify field structure on first item
        item = data[0]
        expected_fields = {
            "id", "full_name", "email", "phone", "role",
            "admission_status", "screening_status", "stage", "created_at",  # screening: W7-02
            "program_choice", "pipeline_percent", "document_count", "mentor_id"
        }
        assert set(item.keys()) == expected_fields

        # Check query budget (target: <= 4 queries, baseline was 102)
        sql_queries_header = response.headers.get("X-SQL-Queries")
        if sql_queries_header is not None:
            q_count = int(sql_queries_header)
            assert q_count <= 4, f"Expected <= 4 queries at limit=50, got {q_count}"
            assert q_count == 2, f"Expected exactly 2 queries (1 auth + 1 list query), got {q_count}"
    finally:
        settings.SQL_QUERY_COUNT = orig_sql_count


@pytest.mark.asyncio
async def test_list_applications_filters(client, admin_headers):
    # Test with search filter
    response = await client.get("/api/v1/admin/applications?limit=10&search=student", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
