"""
Tests for W2-06: Cache admin dashboard (30s), mentor/coordinator stats (30s),
and knowledge stats (5 min), with explicit invalidation on mutations.
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlmodel import select

from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.config import get_settings
from app.main import app
from app.database import engine
from app.models.user import User, UserRole
from app.services.auth.auth_service import create_access_token
from app.services.core.cache_service import cache_service


@pytest_asyncio.fixture
async def admin_headers():
    test_engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        admin_user = (
            await session.execute(
                select(User).where(User.role.in_([UserRole.ADMIN, UserRole.SYSTEM_ADMIN]))
            )
        ).scalars().first()
        assert admin_user is not None
        token = create_access_token(user_id=admin_user.id, role=admin_user.role.value)
    await test_engine.dispose()
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def mentor_user_and_headers():
    test_engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        mentor_user = (
            await session.execute(
                select(User).where(User.role == UserRole.MENTOR)
            )
        ).scalars().first()
        assert mentor_user is not None
        token = create_access_token(user_id=mentor_user.id, role=mentor_user.role.value)
    await test_engine.dispose()
    return mentor_user, {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def coordinator_headers():
    test_engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        coord_user = (
            await session.execute(
                select(User).where(User.role == UserRole.DEPARTMENT_COORDINATOR)
            )
        ).scalars().first()
        assert coord_user is not None
        token = create_access_token(user_id=coord_user.id, role=coord_user.role.value)
    await test_engine.dispose()
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await engine.dispose()


@pytest.mark.asyncio
async def test_admin_dashboard_caching_and_refresh(client, admin_headers):
    # Ensure cache is clear
    await cache_service.delete("admin:dashboard")

    # First fetch: computes and caches
    r1 = await client.get("/api/v1/admin/dashboard", headers=admin_headers)
    assert r1.status_code == 200
    data1 = r1.json()

    # Second fetch: served from cache or identical
    r2 = await client.get("/api/v1/admin/dashboard", headers=admin_headers)
    assert r2.status_code == 200
    assert r2.json() == data1

    # Refresh endpoint invalidates cache and returns fresh data
    r_refresh = await client.get("/api/v1/admin/dashboard/refresh", headers=admin_headers)
    assert r_refresh.status_code == 200
    assert r_refresh.json() == data1


@pytest.mark.asyncio
async def test_mentor_dashboard_and_stats_caching(client, mentor_user_and_headers):
    mentor_user, headers = mentor_user_and_headers

    # Fetch dashboard and stats
    r_dash = await client.get("/api/v1/mentor/dashboard", headers=headers)
    assert r_dash.status_code == 200
    assert "total_students" in r_dash.json()

    r_stats = await client.get("/api/v1/mentor/stats", headers=headers)
    assert r_stats.status_code == 200
    assert "total_students" in r_stats.json()

    # Subsequent fetch returns same cached structure
    r_dash2 = await client.get("/api/v1/mentor/dashboard", headers=headers)
    assert r_dash2.status_code == 200
    assert r_dash2.json() == r_dash.json()


@pytest.mark.asyncio
async def test_coordinator_dashboard_caching(client, coordinator_headers):
    r1 = await client.get("/api/v1/coordinator/dashboard", headers=coordinator_headers)
    assert r1.status_code == 200
    data1 = r1.json()
    assert "total_applicants" in data1

    r2 = await client.get("/api/v1/coordinator/dashboard", headers=coordinator_headers)
    assert r2.status_code == 200
    assert r2.json() == data1


@pytest.mark.asyncio
async def test_knowledge_stats_caching_and_invalidation(client, admin_headers):
    # Clear cache
    await cache_service.delete("knowledge:stats")

    # Fetch knowledge stats
    r1 = await client.get("/api/v1/knowledge/stats", headers=admin_headers)
    assert r1.status_code == 200
    data1 = r1.json()
    assert "total_entries" in data1

    # Invalidate
    await cache_service.delete("knowledge:stats")

    # Fetch again
    r2 = await client.get("/api/v1/knowledge/stats", headers=admin_headers)
    assert r2.status_code == 200
    assert r2.json()["total_entries"] == data1["total_entries"]
