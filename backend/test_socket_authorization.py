"""P0-07: Socket.IO room joins require membership; CORS comes from config."""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.config import get_settings
from app.database import async_session, engine
from app.main import app
from app.models.audit_log import AuditLog
from app.models.conversation_participant import ConversationParticipant
from app.models.message_conversation import MessageConversation
from app.models.role import UserRoleLink
from app.models.task import UserTask
from app.models.user import User, UserRole
from app.socket.manager import join_conversation, sio


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest_asyncio.fixture
async def conversation():
    """Create a direct conversation for one participant and an outsider."""
    async with async_session() as session:
        member = User(
            email=f"p0-07-member-{uuid.uuid4().hex}@example.com",
            full_name="P0-07 Member",
            google_id=f"p0-07-member-{uuid.uuid4().hex}",
            role=UserRole.STUDENT,
        )
        outsider = User(
            email=f"p0-07-outsider-{uuid.uuid4().hex}@example.com",
            full_name="P0-07 Outsider",
            google_id=f"p0-07-outsider-{uuid.uuid4().hex}",
            role=UserRole.STUDENT,
        )
        session.add(member)
        session.add(outsider)
        await session.flush()

        conversation = MessageConversation(type="direct")
        session.add(conversation)
        await session.flush()
        session.add(
            ConversationParticipant(
                conversation_id=conversation.id,
                user_id=member.id,
            )
        )
        await session.commit()

        data = {
            "conversation_id": conversation.id,
            "member_id": member.id,
            "outsider_id": outsider.id,
        }

    yield data

    user_ids = [data["member_id"], data["outsider_id"]]
    async with async_session() as session:
        await session.execute(
            delete(ConversationParticipant).where(
                ConversationParticipant.conversation_id == data["conversation_id"]
            )
        )
        await session.execute(
            delete(MessageConversation).where(
                MessageConversation.id == data["conversation_id"]
            )
        )
        await session.execute(delete(UserTask).where(UserTask.user_id.in_(user_ids)))
        await session.execute(
            delete(UserRoleLink).where(UserRoleLink.user_id.in_(user_ids))
        )
        await session.execute(delete(AuditLog).where(AuditLog.user_id.in_(user_ids)))
        await session.execute(delete(User).where(User.id.in_(user_ids)))
        await session.commit()

    await engine.dispose()


def _patch_socket_session(monkeypatch, user_id):
    entered_rooms = []

    async def fake_get_session(_sid):
        return {"user_id": str(user_id), "role": UserRole.STUDENT.value}

    async def fake_enter_room(_sid, room, namespace=None):
        entered_rooms.append(room)

    monkeypatch.setattr(sio, "get_session", fake_get_session)
    monkeypatch.setattr(sio, "enter_room", fake_enter_room)
    return entered_rooms


@pytest.mark.asyncio
async def test_participant_can_join_conversation(conversation, monkeypatch):
    entered_rooms = _patch_socket_session(monkeypatch, conversation["member_id"])

    result = await join_conversation(
        "sid-member",
        {"conversation_id": str(conversation["conversation_id"])},
    )

    assert result["ok"] is True
    assert result["conversation_id"] == str(conversation["conversation_id"])
    assert entered_rooms == [f"conversation:{conversation['conversation_id']}"]


@pytest.mark.asyncio
async def test_outsider_cannot_join_conversation(conversation, monkeypatch):
    entered_rooms = _patch_socket_session(monkeypatch, conversation["outsider_id"])

    result = await join_conversation(
        "sid-outsider",
        {"conversation_id": str(conversation["conversation_id"])},
    )

    assert result == {
        "ok": False,
        "error": "Not a participant in this conversation",
    }
    assert entered_rooms == []


@pytest.mark.asyncio
async def test_join_rejects_invalid_conversation_id(monkeypatch):
    entered_rooms = _patch_socket_session(monkeypatch, uuid.uuid4())

    result = await join_conversation("sid-member", {"conversation_id": "not-a-uuid"})

    assert result == {"ok": False, "error": "Invalid conversation_id"}
    assert entered_rooms == []


def test_socket_cors_is_not_wildcard():
    origins = sio.eio.cors_allowed_origins

    assert isinstance(origins, list)
    assert "*" not in origins
    assert origins == get_settings().CORS_ORIGINS


@pytest.mark.asyncio
async def test_socket_handshake_rejects_unlisted_origin(client):
    response = await client.get(
        "/socket.io/?EIO=4&transport=polling",
        headers={"Origin": "https://evil.example"},
    )

    assert response.status_code == 400
    assert "origin" in response.text.lower()
