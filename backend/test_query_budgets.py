"""
Query budget regression test suite (W2-10).
Asserts strict query budgets on the seeded database volume:
- GET /admin/dashboard: <= 3 queries (baseline was 17)
- GET /admin/applications: <= 4 queries (limit=50, baseline was 102)
- GET /admin/all-documents: <= 3 queries (limit=500, baseline was 477)
- GET /mentor/stats: <= 3 queries (for mentor managing up to 100 students, baseline was 103)
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlmodel import select

from app.main import app
from app.database import reset_query_counter, engine
from app.config import get_settings
from app.models.user import User, UserRole
from app.services.auth.auth_service import create_access_token


from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession


@pytest_asyncio.fixture
async def auth_headers():
    test_engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        admin_user = (
            await session.execute(
                select(User).where(User.role.in_([UserRole.ADMIN, UserRole.SYSTEM_ADMIN]))
            )
        ).scalars().first()
        mentor_user = (
            await session.execute(
                select(User).where(User.role == UserRole.MENTOR)
            )
        ).scalars().first()
        student_user = (
            await session.execute(
                select(User).where(User.role == UserRole.STUDENT)
            )
        ).scalars().first()

    assert admin_user is not None, "Seeded admin user required"
    assert mentor_user is not None, "Seeded mentor user required"
    assert student_user is not None, "Seeded student user required"

    admin_token = create_access_token(user_id=admin_user.id, role=admin_user.role.value)
    mentor_token = create_access_token(user_id=mentor_user.id, role=mentor_user.role.value)
    student_token = create_access_token(user_id=student_user.id, role=student_user.role.value)

    yield {
        "admin": {"Authorization": f"Bearer {admin_token}"},
        "mentor": {"Authorization": f"Bearer {mentor_token}"},
        "student": {"Authorization": f"Bearer {student_token}"},
    }
    await test_engine.dispose()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await engine.dispose()


@pytest.mark.asyncio
async def test_admin_dashboard_query_budget(client, auth_headers):
    """GET /admin/dashboard must execute <= 3 queries (budget target: <= 3)."""
    settings = get_settings()
    orig = getattr(settings, "SQL_QUERY_COUNT", False)
    settings.SQL_QUERY_COUNT = True
    try:
        reset_query_counter()
        resp = await client.get("/api/v1/admin/dashboard", headers=auth_headers["admin"])
        assert resp.status_code == 200, resp.text
        queries = int(resp.headers.get("X-SQL-Queries", 0))
        assert queries <= 3, f"GET /admin/dashboard exceeded budget of 3 (got {queries})"
    finally:
        settings.SQL_QUERY_COUNT = orig


@pytest.mark.asyncio
async def test_admin_applications_query_budget(client, auth_headers):
    """GET /admin/applications must execute <= 4 queries at limit=50 (budget target: <= 4)."""
    settings = get_settings()
    orig = getattr(settings, "SQL_QUERY_COUNT", False)
    settings.SQL_QUERY_COUNT = True
    try:
        reset_query_counter()
        resp = await client.get("/api/v1/admin/applications?limit=50", headers=auth_headers["admin"])
        assert resp.status_code == 200, resp.text
        queries = int(resp.headers.get("X-SQL-Queries", 0))
        assert queries <= 4, f"GET /admin/applications exceeded budget of 4 (got {queries})"
    finally:
        settings.SQL_QUERY_COUNT = orig


@pytest.mark.asyncio
async def test_admin_all_documents_query_budget(client, auth_headers):
    """GET /admin/all-documents must execute <= 3 queries at limit=500 (budget target: <= 3)."""
    settings = get_settings()
    orig = getattr(settings, "SQL_QUERY_COUNT", False)
    settings.SQL_QUERY_COUNT = True
    try:
        reset_query_counter()
        resp = await client.get("/api/v1/admin/all-documents?limit=500", headers=auth_headers["admin"])
        assert resp.status_code == 200, resp.text
        queries = int(resp.headers.get("X-SQL-Queries", 0))
        assert queries <= 3, f"GET /admin/all-documents exceeded budget of 3 (got {queries})"
    finally:
        settings.SQL_QUERY_COUNT = orig


@pytest.mark.asyncio
async def test_mentor_stats_query_budget(client, auth_headers):
    """GET /mentor/stats must execute <= 3 queries (budget target: <= 3)."""
    settings = get_settings()
    orig = getattr(settings, "SQL_QUERY_COUNT", False)
    settings.SQL_QUERY_COUNT = True
    try:
        reset_query_counter()
        resp = await client.get("/api/v1/mentor/stats", headers=auth_headers["mentor"])
        assert resp.status_code == 200, resp.text
        queries = int(resp.headers.get("X-SQL-Queries", 0))
        assert queries <= 3, f"GET /mentor/stats exceeded budget of 3 (got {queries})"
    finally:
        settings.SQL_QUERY_COUNT = orig


@pytest.mark.asyncio
async def test_messages_conversations_query_budget(client, auth_headers):
    """GET /messages/conversations must execute <= 4 queries (budget target: <= 4, baseline was 18)."""
    settings = get_settings()
    orig = getattr(settings, "SQL_QUERY_COUNT", False)
    settings.SQL_QUERY_COUNT = True
    try:
        reset_query_counter()
        resp = await client.get("/api/v1/messages/conversations", headers=auth_headers["student"])
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert isinstance(data, list)
        queries = int(resp.headers.get("X-SQL-Queries", 0))
        assert queries <= 4, f"GET /messages/conversations exceeded budget of 4 (got {queries})"
    finally:
        settings.SQL_QUERY_COUNT = orig

