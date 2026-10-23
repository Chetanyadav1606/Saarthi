"""P0-03: PATCH /users/me must only accept self-service profile fields."""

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


async def _register(client: AsyncClient, role: UserRole) -> dict:
    email = f"p0-03-{uuid.uuid4().hex}@example.com"
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "name": "P0-03 Test User",
            "role": role.value,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    return {
        "email": email,
        "token": body["access_token"],
        "user": body["user"],
    }


@pytest_asyncio.fixture
async def student(client):
    account = await _register(client, UserRole.STUDENT)
    yield account
    await _delete_user(account["email"])


@pytest_asyncio.fixture
async def mentor(client):
    account = await _register(client, UserRole.MENTOR)
    yield account
    await _delete_user(account["email"])


def _auth(account: dict) -> dict:
    return {"Authorization": f"Bearer {account['token']}"}


@pytest.mark.asyncio
async def test_self_service_fields_are_updated(client, student):
    response = await client.patch(
        "/api/v1/users/me",
        headers=_auth(student),
        json={
            "full_name": "Updated Name",
            "phone": "9876543210",
            "avatar_url": "https://example.com/avatar.png",
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["full_name"] == "Updated Name"
    assert body["phone"] == "9876543210"
    assert body["avatar_url"] == "https://example.com/avatar.png"
    assert body["role"] == UserRole.STUDENT.value

    persisted = await client.get("/api/v1/users/me", headers=_auth(student))
    assert persisted.status_code == 200, persisted.text
    assert persisted.json()["full_name"] == "Updated Name"
    assert persisted.json()["phone"] == "9876543210"
    assert persisted.json()["avatar_url"] == "https://example.com/avatar.png"


@pytest.mark.asyncio
async def test_privileged_fields_are_rejected_without_partial_update(client, student):
    privileged_fields = (
        ("role", UserRole.SYSTEM_ADMIN.value),
        ("admission_id", "ADM-001"),
        ("admission_status", "ENROLLED"),
        ("stage", "completed"),
        ("fee_quota", "merit"),
        ("hostel_room_type", "single"),
        ("mentor_id", str(uuid.uuid4())),
        ("is_system_admin", True),
        ("email", "changed@example.com"),
    )

    for field, value in privileged_fields:
        response = await client.patch(
            "/api/v1/users/me",
            headers=_auth(student),
            json={field: value},
        )
        assert response.status_code == 422, f"{field}: {response.text}"

    mixed = await client.patch(
        "/api/v1/users/me",
        headers=_auth(student),
        json={"full_name": "Should Not Apply", "role": UserRole.SYSTEM_ADMIN.value},
    )
    assert mixed.status_code == 422, mixed.text

    persisted = await client.get("/api/v1/users/me", headers=_auth(student))
    assert persisted.status_code == 200, persisted.text
    body = persisted.json()
    assert body["full_name"] == student["user"]["full_name"]
    assert body["role"] == UserRole.STUDENT.value
    assert body["admission_id"] is None
    assert body["admission_status"] == "NOT_APPLIED"
    assert body["stage"] == "pre_admission"
    assert body["fee_quota"] is None
    assert body["hostel_room_type"] is None
    assert body["mentor_id"] is None
    assert body["is_system_admin"] is False
    assert body["email"] == student["email"]


@pytest.mark.asyncio
async def test_mentor_cannot_promote_self_to_system_admin(client, mentor):
    response = await client.patch(
        "/api/v1/users/me",
        headers=_auth(mentor),
        json={"role": UserRole.SYSTEM_ADMIN.value},
    )
    assert response.status_code == 422, response.text

    promoted = await client.patch(
        "/api/v1/users/me",
        headers=_auth(mentor),
        json={"is_system_admin": True},
    )
    assert promoted.status_code == 422, promoted.text

    persisted = await client.get("/api/v1/users/me", headers=_auth(mentor))
    assert persisted.status_code == 200, persisted.text
    body = persisted.json()
    assert body["role"] == UserRole.MENTOR.value
    assert body["is_system_admin"] is False
