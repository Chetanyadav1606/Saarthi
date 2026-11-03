"""P0-02: public registration must not create privileged accounts."""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlmodel import select

from app.database import async_session, engine
from app.main import app
from app.models.audit_log import AuditLog
from app.models.role import UserRoleLink
from app.models.task import UserTask
from app.models.user import User, UserRole


PASSWORD = "Valid@123"
ALLOWED_ROLES = (
    UserRole.STUDENT,
    UserRole.MENTOR,
    UserRole.DEPARTMENT_COORDINATOR,
)
FORBIDDEN_ROLES = (
    UserRole.ADMIN,
    UserRole.SYSTEM_ADMIN,
)


async def _delete_user(email: str) -> None:
    """Remove the registration side effects for one test email."""
    async with async_session() as session:
        result = await session.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if user:
            await session.execute(delete(UserTask).where(UserTask.user_id == user.id))
            await session.execute(
                delete(UserRoleLink).where(UserRoleLink.user_id == user.id)
            )
            await session.execute(
                delete(AuditLog).where(AuditLog.user_id == user.id)
            )
            await session.execute(delete(User).where(User.id == user.id))
            await session.commit()

    # pytest-asyncio gives each test a fresh loop; do not carry asyncpg
    # connections from this loop into the next one.
    await engine.dispose()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest_asyncio.fixture
async def email():
    value = f"p0-02-{uuid.uuid4().hex}@example.com"
    yield value
    await _delete_user(value)


def _payload(email: str, role: UserRole | str | None = None) -> dict:
    data = {
        "email": email,
        "password": PASSWORD,
        "name": "P0-02 Test User",
    }
    if role is not None:
        data["role"] = role.value if isinstance(role, UserRole) else role
    return data


async def _user_exists(email: str) -> bool:
    async with async_session() as session:
        result = await session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none() is not None


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ALLOWED_ROLES)
async def test_public_roles_can_register(client, email, role):
    response = await client.post("/api/v1/auth/register", json=_payload(email, role))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["user"]["role"] == role.value
    assert body["user"]["is_system_admin"] is False


@pytest.mark.asyncio
async def test_registration_defaults_to_student(client, email):
    response = await client.post("/api/v1/auth/register", json=_payload(email))

    assert response.status_code == 200, response.text
    assert response.json()["user"]["role"] == UserRole.STUDENT.value


@pytest.mark.asyncio
@pytest.mark.parametrize("role", FORBIDDEN_ROLES)
async def test_privileged_roles_are_rejected(client, email, role):
    response = await client.post("/api/v1/auth/register", json=_payload(email, role))

    assert response.status_code == 403, response.text
    assert "not allowed" in response.json()["detail"].lower()
    assert await _user_exists(email) is False


@pytest.mark.asyncio
async def test_unknown_role_is_rejected(client, email):
    response = await client.post(
        "/api/v1/auth/register", json=_payload(email, "superuser")
    )

    assert response.status_code == 422, response.text
    assert await _user_exists(email) is False
