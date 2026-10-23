import pytest
from httpx import AsyncClient, ASGITransport
from sqlmodel import select

from app.main import app
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.config import get_settings
from app.database import engine
from app.models.user import User, UserRole
from app.services.auth.auth_service import create_access_token


@pytest.mark.asyncio
async def test_pagination_limits_enforced():
    """Verify that all list endpoints enforce limit <= 200 and offset >= 0."""
    test_engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        admin = (await session.execute(
            select(User).where(User.role == UserRole.ADMIN)
        )).scalars().first()
        sysadmin = (await session.execute(
            select(User).where(User.role == UserRole.SYSTEM_ADMIN)
        )).scalars().first()
        student = (await session.execute(
            select(User).where(User.role == UserRole.STUDENT)
        )).scalars().first()
        mentor = (await session.execute(
            select(User).where(User.role == UserRole.MENTOR)
        )).scalars().first()
        coord = (await session.execute(
            select(User).where(User.role == UserRole.DEPARTMENT_COORDINATOR)
        )).scalars().first()
    await test_engine.dispose()

    admin_token = create_access_token(user_id=admin.id, role=admin.role.value) if admin else ""
    sysadmin_token = create_access_token(user_id=sysadmin.id, role=sysadmin.role.value) if sysadmin else ""
    student_token = create_access_token(user_id=student.id, role=student.role.value) if student else ""
    mentor_token = create_access_token(user_id=mentor.id, role=mentor.role.value) if mentor else ""
    coord_token = create_access_token(user_id=coord.id, role=coord.role.value) if coord else ""

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Test limit > 200 returns 422 on audited endpoints
        endpoints_to_test = [
            ("/api/v1/documents/my-documents", student_token),
            ("/api/v1/documents/pending", admin_token),
            ("/api/v1/mentor/notes", mentor_token),
            ("/api/v1/messages/contacts", student_token),
            ("/api/v1/admin/mentors", admin_token),
            ("/api/v1/admin/students/document-summary", admin_token),
            ("/api/v1/tickets/", admin_token),
            ("/api/v1/coordinator/interviews", coord_token),
            ("/api/v1/knowledge/entries", admin_token),
            ("/api/v1/sysadmin/users", sysadmin_token),
            ("/api/v1/users/", admin_token),
            ("/api/v1/tasks/templates", admin_token),
            ("/api/v1/roles/", admin_token),
            ("/api/v1/payments/payments", student_token),
        ]

        for path, token in endpoints_to_test:
            if not token:
                continue
            headers = {"Authorization": f"Bearer {token}"}
            
            # limit > 200 should return 422
            resp_over = await client.get(f"{path}?limit=201", headers=headers)
            assert resp_over.status_code == 422, f"Endpoint {path} allowed limit=201: {resp_over.status_code}"

            # offset < 0 should return 422
            resp_neg = await client.get(f"{path}?offset=-1", headers=headers)
            assert resp_neg.status_code == 422, f"Endpoint {path} allowed offset=-1: {resp_neg.status_code}"

            # valid limit & offset should return 200
            resp_valid = await client.get(f"{path}?limit=5&offset=0", headers=headers)
            assert resp_valid.status_code == 200, f"Endpoint {path} failed valid pagination: {resp_valid.status_code}"
    await engine.dispose()
