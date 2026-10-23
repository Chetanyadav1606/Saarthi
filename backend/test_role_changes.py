"""P0-04: role changes must go through one audited system-admin path."""

import json
import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlmodel import select

from app.database import async_session, engine
from app.main import app
from app.models.audit_log import AuditLog
from app.models.role import Role, UserRoleLink
from app.models.task import UserTask
from app.models.user import User, UserRole
from app.services.auth.auth_service import create_access_token
from app.services.auth import rbac_service


async def _make_user(
    session, role: UserRole, is_system_admin: bool | None = None
) -> User:
    user = User(
        email=f"p0-04-{uuid.uuid4().hex}@example.com",
        full_name="P0-04 Test User",
        google_id=f"p0-04-{uuid.uuid4().hex}",
        role=role,
        is_system_admin=(
            role == UserRole.SYSTEM_ADMIN if is_system_admin is None else is_system_admin
        ),
    )
    session.add(user)
    await session.flush()

    role_row = (
        await session.execute(select(Role).where(Role.name == role.value))
    ).scalar_one()
    session.add(UserRoleLink(user_id=user.id, role_id=role_row.id))
    return user


def _account(user: User) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "token": create_access_token(user.id, user.role.value),
    }


def _auth(account: dict) -> dict:
    return {"Authorization": f"Bearer {account['token']}"}


async def _cleanup(ids: list[uuid.UUID]) -> None:
    async with async_session() as session:
        await session.execute(delete(UserTask).where(UserTask.user_id.in_(ids)))
        await session.execute(
            delete(UserRoleLink).where(UserRoleLink.user_id.in_(ids))
        )
        await session.execute(delete(AuditLog).where(AuditLog.user_id.in_(ids)))
        await session.execute(delete(User).where(User.id.in_(ids)))
        await session.commit()
    await engine.dispose()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest_asyncio.fixture
async def accounts():
    async with async_session() as session:
        await rbac_service.seed_default_roles(session)
        sysadmin = await _make_user(session, UserRole.SYSTEM_ADMIN)
        admin = await _make_user(session, UserRole.ADMIN)
        target = await _make_user(session, UserRole.STUDENT)
        await session.commit()

        data = {
            "sysadmin": _account(sysadmin),
            "admin": _account(admin),
            "target": _account(target),
        }

    ids = [uuid.UUID(value["id"]) for value in data.values()]
    yield data
    await _cleanup(ids)


async def _role_links(user_id: str) -> list[str]:
    async with async_session() as session:
        return await rbac_service.get_user_roles(session, uuid.UUID(user_id))


async def _audit_logs(resource_id: str) -> list[AuditLog]:
    async with async_session() as session:
        result = await session.execute(
            select(AuditLog).where(
                AuditLog.action == "user.role_changed",
                AuditLog.resource_id == resource_id,
            )
        )
        return list(result.scalars().all())


async def _get_user(user_id: str) -> User:
    async with async_session() as session:
        user = await session.get(User, uuid.UUID(user_id))
        assert user is not None
        return user


@pytest.mark.asyncio
async def test_sysadmin_change_syncs_flag_link_and_audit(client, accounts):
    target = accounts["target"]
    response = await client.post(
        f"/api/v1/sysadmin/users/{target['id']}/role",
        params={"role_name": UserRole.MENTOR.value},
        headers=_auth(accounts["sysadmin"]),
    )

    assert response.status_code == 200, response.text
    user = await _get_user(target["id"])
    assert user.role == UserRole.MENTOR
    assert user.is_system_admin is False
    assert await _role_links(target["id"]) == [UserRole.MENTOR.value]

    logs = await _audit_logs(target["id"])
    assert len(logs) == 1
    assert logs[0].user_id == uuid.UUID(accounts["sysadmin"]["id"])
    details = json.loads(logs[0].details)
    assert details["old_role"] == UserRole.STUDENT.value
    assert details["new_role"] == UserRole.MENTOR.value


@pytest.mark.asyncio
async def test_roles_endpoint_uses_the_same_service(client, accounts):
    target = accounts["target"]
    response = await client.post(
        f"/api/v1/roles/users/{target['id']}/assign",
        params={"role_name": UserRole.DEPARTMENT_COORDINATOR.value},
        headers=_auth(accounts["sysadmin"]),
    )

    assert response.status_code == 200, response.text
    user = await _get_user(target["id"])
    assert user.role == UserRole.DEPARTMENT_COORDINATOR
    assert user.is_system_admin is False
    assert await _role_links(target["id"]) == [UserRole.DEPARTMENT_COORDINATOR.value]
    assert len(await _audit_logs(target["id"])) == 1


@pytest.mark.asyncio
async def test_admin_cannot_change_roles_through_any_route(client, accounts):
    target = accounts["target"]
    admin_headers = _auth(accounts["admin"])
    sysadmin_headers = _auth(accounts["sysadmin"])

    for url in (
        f"/api/v1/sysadmin/users/{target['id']}/role",
        f"/api/v1/roles/users/{target['id']}/assign",
    ):
        response = await client.post(
            url,
            params={"role_name": UserRole.SYSTEM_ADMIN.value},
            headers=admin_headers,
        )
        assert response.status_code == 403, response.text

    for url, headers in (
        (f"/api/v1/admin/users/{target['id']}", admin_headers),
        (f"/api/v1/users/{target['id']}", admin_headers),
        (f"/api/v1/sysadmin/users/{target['id']}", sysadmin_headers),
    ):
        response = await client.patch(
            url,
            json={"role": UserRole.SYSTEM_ADMIN.value},
            headers=headers,
        )
        assert response.status_code == 422, f"{url}: {response.text}"

    # An allowed admin profile PATCH must still work.
    allowed = await client.patch(
        f"/api/v1/admin/users/{target['id']}",
        json={"fee_quota": "merit"},
        headers=admin_headers,
    )
    assert allowed.status_code == 200, allowed.text

    user = await _get_user(target["id"])
    assert user.role == UserRole.STUDENT
    assert user.is_system_admin is False
    assert await _role_links(target["id"]) == [UserRole.STUDENT.value]
    assert await _audit_logs(target["id"]) == []


@pytest.mark.asyncio
async def test_sysadmin_can_promote_and_demote_when_not_last(client, accounts):
    target = accounts["target"]
    headers = _auth(accounts["sysadmin"])

    promoted = await client.post(
        f"/api/v1/sysadmin/users/{target['id']}/role",
        params={"role_name": UserRole.SYSTEM_ADMIN.value},
        headers=headers,
    )
    assert promoted.status_code == 200, promoted.text
    user = await _get_user(target["id"])
    assert user.role == UserRole.SYSTEM_ADMIN
    assert user.is_system_admin is True
    assert await _role_links(target["id"]) == [UserRole.SYSTEM_ADMIN.value]

    # The actor is still a system admin, so this is not the last one.
    demoted = await client.post(
        f"/api/v1/sysadmin/users/{target['id']}/role",
        params={"role_name": UserRole.STUDENT.value},
        headers=headers,
    )
    assert demoted.status_code == 200, demoted.text
    user = await _get_user(target["id"])
    assert user.role == UserRole.STUDENT
    assert user.is_system_admin is False
    assert await _role_links(target["id"]) == [UserRole.STUDENT.value]
    assert len(await _audit_logs(target["id"])) == 2


@pytest.mark.asyncio
async def test_last_system_admin_cannot_be_demoted(
    client, accounts, monkeypatch
):
    sysadmin = accounts["sysadmin"]

    async def one_system_admin(_session):
        return 1

    monkeypatch.setattr(rbac_service, "_count_system_admins", one_system_admin)

    response = await client.post(
        f"/api/v1/sysadmin/users/{sysadmin['id']}/role",
        params={"role_name": UserRole.ADMIN.value},
        headers=_auth(sysadmin),
    )

    assert response.status_code == 409, response.text
    user = await _get_user(sysadmin["id"])
    assert user.role == UserRole.SYSTEM_ADMIN
    assert user.is_system_admin is True
    assert await _role_links(sysadmin["id"]) == [UserRole.SYSTEM_ADMIN.value]
    assert await _audit_logs(sysadmin["id"]) == []


@pytest.mark.asyncio
async def test_invalid_role_is_rejected_without_changes(client, accounts):
    target = accounts["target"]
    response = await client.post(
        f"/api/v1/sysadmin/users/{target['id']}/role",
        params={"role_name": "overlord"},
        headers=_auth(accounts["sysadmin"]),
    )

    assert response.status_code == 400, response.text
    user = await _get_user(target["id"])
    assert user.role == UserRole.STUDENT
    assert await _role_links(target["id"]) == [UserRole.STUDENT.value]
    assert await _audit_logs(target["id"]) == []
