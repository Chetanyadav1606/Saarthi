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
        assert admin_user is not None, "Seeded admin user required for test"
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
async def test_admin_dashboard_shape_and_query_count(client, admin_headers):
    # Enable SQL query counting
    settings = get_settings()
    orig_sql_count = getattr(settings, "SQL_QUERY_COUNT", False)
    settings.SQL_QUERY_COUNT = True
    try:
        reset_query_counter()
        
        response = await client.get("/api/v1/admin/dashboard", headers=admin_headers)
        assert response.status_code == 200, response.text
        data = response.json()

        # Check structure
        assert "users" in data
        assert "admissions" in data
        assert "documents" in data
        assert "tasks" in data
        assert "tickets" in data
        assert "conversations" in data
        assert "knowledge_base" in data

        assert set(data["users"].keys()) == {"total", "students", "admins", "mentors"}
        assert set(data["admissions"].keys()) == {"applied", "documents_uploaded", "verified", "approved", "enrolled"}
        assert set(data["documents"].keys()) == {"total", "pending_verification"}
        assert set(data["tasks"].keys()) == {"total", "completed", "completion_rate"}
        assert set(data["tickets"].keys()) == {"open"}
        assert set(data["conversations"].keys()) == {"total"}
        assert set(data["knowledge_base"].keys()) == {"total_entries"}

        # Query count: target is <= 3 queries (baseline was 16).
        # RequestLoggingMiddleware logs and sends X-SQL-Queries header when SQL_QUERY_COUNT is enabled.
        # Executes: 1 query for auth user lookup + 1 single cross-joined aggregate query = 2 queries total!
        sql_queries_header = response.headers.get("X-SQL-Queries")
        if sql_queries_header is not None:
            q_count = int(sql_queries_header)
            assert q_count <= 3, f"Expected <= 3 queries, got {q_count}"
            assert q_count == 2, f"Expected exactly 2 queries (1 auth + 1 aggregate), got {q_count}"
    finally:
        settings.SQL_QUERY_COUNT = orig_sql_count


@pytest.mark.asyncio
async def test_admin_dashboard_refresh(client, admin_headers):
    from app.services.core.cache_service import cache_service

    await cache_service.delete("admin:dashboard")
    response = await client.get("/api/v1/admin/dashboard", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert "users" in data
    assert "tasks" in data


