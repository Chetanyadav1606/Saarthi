"""P0-05: access tokens are required for auth; dev-token is local-only."""

import uuid
from datetime import datetime, timedelta

import pytest
import pytest_asyncio
import socketio
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from jose import jwt
from sqlalchemy import delete

from app.config import get_settings
from app.database import async_session, engine
from app.main import app
from app.models.audit_log import AuditLog
from app.models.role import UserRoleLink
from app.models.task import UserTask
from app.models.user import User, UserRole
from app.services.auth import auth_service
from app.services.auth.auth_service import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    verify_google_token,
)
from app.socket.manager import connect as socket_connect


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest_asyncio.fixture
async def user():
    async with async_session() as session:
        user = User(
            email=f"p0-05-{uuid.uuid4().hex}@example.com",
            full_name="P0-05 Test User",
            google_id=f"p0-05-{uuid.uuid4().hex}",
            role=UserRole.STUDENT,
        )
        session.add(user)
        await session.commit()
        data = {
            "id": str(user.id),
            "email": user.email,
        }

    yield data

    async with async_session() as session:
        user_id = uuid.UUID(data["id"])
        await session.execute(delete(UserTask).where(UserTask.user_id == user_id))
        await session.execute(
            delete(UserRoleLink).where(UserRoleLink.user_id == user_id)
        )
        await session.execute(delete(AuditLog).where(AuditLog.user_id == user_id))
        await session.execute(delete(User).where(User.id == user_id))
        await session.commit()
    await engine.dispose()


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_refresh_token_cannot_authenticate_http(client, user):
    user_id = uuid.UUID(user["id"])
    refresh = create_refresh_token(user_id)

    for path in ("/api/v1/auth/me", "/api/v1/auth/permissions"):
        response = await client.get(path, headers=_auth(refresh))
        assert response.status_code == 401, f"{path}: {response.text}"

    access = create_access_token(user_id, UserRole.STUDENT.value)
    response = await client.get("/api/v1/auth/me", headers=_auth(access))
    assert response.status_code == 200, response.text


@pytest.mark.asyncio
async def test_refresh_endpoint_only_accepts_refresh_tokens(client, user):
    user_id = uuid.UUID(user["id"])
    access = create_access_token(user_id, UserRole.STUDENT.value)

    rejected = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": access},
    )
    assert rejected.status_code == 401, rejected.text

    refresh = create_refresh_token(user_id)
    accepted = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh},
    )
    assert accepted.status_code == 200, accepted.text
    new_access = accepted.json()["access_token"]

    me = await client.get("/api/v1/auth/me", headers=_auth(new_access))
    assert me.status_code == 200, me.text


@pytest.mark.asyncio
async def test_socket_rejects_refresh_token():
    refresh = create_refresh_token(uuid.uuid4())
    with pytest.raises(socketio.exceptions.ConnectionRefusedError):
        await socket_connect("test-sid", {}, {"token": refresh})


def test_decode_rejects_missing_and_wrong_token_types():
    settings = get_settings()
    exp = datetime.utcnow() + timedelta(minutes=5)

    missing_type = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": exp},
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    with pytest.raises(HTTPException) as missing:
        decode_access_token(missing_type)
    assert missing.value.status_code == 401

    refresh = create_refresh_token(uuid.uuid4())
    with pytest.raises(HTTPException) as wrong:
        decode_access_token(refresh)
    assert wrong.value.status_code == 401

    access = create_access_token(uuid.uuid4(), UserRole.STUDENT.value)
    with pytest.raises(HTTPException) as not_refresh:
        decode_refresh_token(access)
    assert not_refresh.value.status_code == 401


@pytest.mark.asyncio
async def test_dev_token_requires_development_and_explicit_flag(monkeypatch):
    monkeypatch.setattr(auth_service.settings, "APP_ENV", "production")
    monkeypatch.setattr(auth_service.settings, "ALLOW_DEV_TOKEN", True)
    with pytest.raises(HTTPException) as production:
        await verify_google_token("dev-token")
    assert production.value.status_code == 401

    monkeypatch.setattr(auth_service.settings, "APP_ENV", "development")
    monkeypatch.setattr(auth_service.settings, "ALLOW_DEV_TOKEN", False)
    with pytest.raises(HTTPException) as disabled:
        await verify_google_token("dev-token")
    assert disabled.value.status_code == 401

    monkeypatch.setattr(auth_service.settings, "ALLOW_DEV_TOKEN", True)
    info = await verify_google_token("dev-token")
    assert info["email"] == "student@example.com"


@pytest.mark.asyncio
async def test_google_endpoint_rejects_dev_token_when_flag_is_off(client, monkeypatch):
    monkeypatch.setattr(auth_service.settings, "APP_ENV", "development")
    monkeypatch.setattr(auth_service.settings, "ALLOW_DEV_TOKEN", False)

    response = await client.post("/api/v1/auth/google", json={"token": "dev-token"})
    assert response.status_code == 401, response.text
