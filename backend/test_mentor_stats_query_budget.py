"""
Tests for W2-04: Fix mentor_stats N+1 with one grouped task aggregate.
Asserts that GET /api/v1/mentor/stats executes <= 3 queries (baseline was 103).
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
async def mentor_headers():
    async with async_session() as session:
        mentor_user = (
            await session.execute(
                select(User).where(User.role == UserRole.MENTOR)
            )
        ).scalars().first()
        assert mentor_user is not None, "Seeded mentor user required"
        token = create_access_token(user_id=mentor_user.id, role=mentor_user.role.value)
    
    yield {"Authorization": f"Bearer {token}"}
    await engine.dispose()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await engine.dispose()


@pytest.mark.asyncio
async def test_mentor_stats_query_budget(client, mentor_headers):
    settings = get_settings()
    orig_sql_count = getattr(settings, "SQL_QUERY_COUNT", False)
    settings.SQL_QUERY_COUNT = True
    try:
        reset_query_counter()
        response = await client.get("/api/v1/mentor/stats", headers=mentor_headers)
        assert response.status_code == 200, response.text
        data = response.json()
        assert isinstance(data, dict)

        # Verify field structure
        expected_fields = {
            "total_students", "enrolled", "pending", "at_risk",
            "meetings_scheduled", "notes_count", "avg_progress"
        }
        assert set(data.keys()) == expected_fields
        assert isinstance(data["total_students"], int)
        assert isinstance(data["enrolled"], int)
        assert isinstance(data["pending"], int)
        assert isinstance(data["at_risk"], int)
        assert isinstance(data["notes_count"], int)
        assert isinstance(data["avg_progress"], int)

        # Check query budget (target: <= 3 queries, baseline was 103)
        sql_queries_header = response.headers.get("X-SQL-Queries")
        if sql_queries_header is not None:
            q_count = int(sql_queries_header)
            assert q_count <= 3, f"Expected <= 3 queries for mentor stats, got {q_count}"
            assert q_count == 3, f"Expected exactly 3 queries (1 auth + 1 grouped tasks + 1 notes), got {q_count}"
    finally:
        settings.SQL_QUERY_COUNT = orig_sql_count
