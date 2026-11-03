import asyncio
import uuid
import logging
import socketio
from sqlmodel import select

from app.config import get_settings
from app.models.conversation_participant import ConversationParticipant
from app.services.auth.auth_service import decode_access_token
from app.database import async_session

logger = logging.getLogger(__name__)

settings = get_settings()

sio = socketio.AsyncServer(
    async_mode="asgi",
    # Never use "*" here: Engine.IO CORS must match the HTTP allowlist.
    cors_allowed_origins=settings.CORS_ORIGINS,
    ping_interval=25,
    ping_timeout=60,
)


@sio.event
async def connect(sid, environ, auth):
    token = None
    if auth and isinstance(auth, dict):
        token = auth.get("token")
    if not token:
        logger.warning(f"Socket connection {sid} rejected: no token")
        raise socketio.exceptions.ConnectionRefusedError("Authentication required")

    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        role = payload.get("role")
        if not user_id:
            raise ValueError("No user ID in token")
        await sio.save_session(sid, {"user_id": user_id, "role": role})
        await sio.enter_room(sid, f"user:{user_id}")
        if role:
            await sio.enter_room(sid, f"role:{role}")
        logger.info(f"User {user_id} connected via socket (sid={sid}, role={role})")
    except Exception as e:
        logger.warning(f"Socket connection {sid} rejected: {e}")
        raise socketio.exceptions.ConnectionRefusedError("Invalid token")


@sio.event
async def disconnect(sid):
    session = await sio.get_session(sid)
    user_id = session.get("user_id") if session else "unknown"
    logger.info(f"User {user_id} disconnected (sid={sid})")


@sio.event
async def join_conversation(sid, data):
    """Join a conversation room only after proving participant membership."""
    if not isinstance(data, dict):
        return {"ok": False, "error": "Invalid payload"}

    conversation_id = data.get("conversation_id")
    if not conversation_id:
        return {"ok": False, "error": "conversation_id is required"}
    try:
        conversation_uuid = uuid.UUID(str(conversation_id))
    except (TypeError, ValueError):
        return {"ok": False, "error": "Invalid conversation_id"}

    try:
        session = await sio.get_session(sid)
    except KeyError:
        session = {}
    user_id = (session or {}).get("user_id")
    try:
        user_uuid = uuid.UUID(str(user_id))
    except (TypeError, ValueError):
        logger.warning("Socket %s refused conversation join: missing user session", sid)
        return {"ok": False, "error": "Authentication required"}

    async with async_session() as db:
        result = await db.execute(
            select(ConversationParticipant.id)
            .where(
                ConversationParticipant.conversation_id == conversation_uuid,
                ConversationParticipant.user_id == user_uuid,
            )
            .limit(1)
        )
        participant_id = result.scalar_one_or_none()

    if participant_id is None:
        logger.warning(
            "Socket %s refused conversation join: user %s is not a participant of %s",
            sid,
            user_uuid,
            conversation_uuid,
        )
        return {"ok": False, "error": "Not a participant in this conversation"}

    await sio.enter_room(sid, f"conversation:{conversation_uuid}")
    return {"ok": True, "conversation_id": str(conversation_uuid)}


@sio.event
async def typing_start(sid, data):
    session = await sio.get_session(sid)
    user_id = session.get("user_id")
    conversation_id = data.get("conversation_id")
    if user_id and conversation_id:
        await sio.emit(
            "typing_start",
            {"user_id": user_id, "conversation_id": conversation_id},
            room=f"conversation:{conversation_id}",
            skip_sid=sid,
        )


@sio.event
async def typing_stop(sid, data):
    session = await sio.get_session(sid)
    user_id = session.get("user_id")
    conversation_id = data.get("conversation_id")
    if user_id and conversation_id:
        await sio.emit(
            "typing_stop",
            {"user_id": user_id, "conversation_id": conversation_id},
            room=f"conversation:{conversation_id}",
            skip_sid=sid,
        )


# ─── Chat helpers (existing) ──────────────────────────────────────

async def notify_new_message(conversation_id: str, message_data: dict, sender_id: str, receiver_id: str):
    await sio.emit(
        "new_message",
        message_data,
        room=f"user:{receiver_id}",
    )
    await sio.emit(
        "message_sent",
        message_data,
        room=f"user:{sender_id}",
    )
    await sio.emit(
        "conversation_updated",
        {"conversation_id": conversation_id},
        room=f"user:{receiver_id}",
    )
    await sio.emit(
        "conversation_updated",
        {"conversation_id": conversation_id},
        room=f"user:{sender_id}",
    )


async def notify_messages_read(conversation_id: str, read_by_user_id: str, other_user_id: str):
    await sio.emit(
        "messages_read",
        {"conversation_id": conversation_id, "read_by": read_by_user_id},
        room=f"user:{other_user_id}",
    )


# ─── Notification emit helpers ────────────────────────────────────
# All DB persistence happens BEFORE these helpers are called. Emits are a
# live-delivery optimization, never the source of truth.

async def emit_to_user(user_id, event: str, payload: dict):
    await sio.emit(event, payload, room=f"user:{user_id}")


async def emit_to_role(role: str, event: str, payload: dict):
    await sio.emit(event, payload, room=f"role:{role}")


async def emit_notification(user_id, notification: dict):
    await emit_to_user(user_id, "notification:new", notification)


async def emit_notifications_chunked(
    notifications: list[dict],
    chunk_size: int = 50,
) -> None:
    """Emit serialized notifications in concurrent chunks to avoid event-loop blocking."""
    if not notifications:
        return
    for i in range(0, len(notifications), chunk_size):
        chunk = notifications[i : i + chunk_size]
        await asyncio.gather(
            *(emit_notification(n["recipient_id"], n) for n in chunk),
            return_exceptions=True,
        )


async def emit_unread_count(user_id):
    from app.services.notification.notification_service import notification_service
    async with async_session() as session:
        total = await notification_service.get_unread_count(session, user_id)
    await emit_to_user(user_id, "notification:unread_count", {"total_unread": total})


async def emit_notification_read(user_id, notification_id: str):
    await emit_to_user(user_id, "notification:read", {"id": notification_id})


def _serialize_notification(n) -> dict:
    return {
        "id": str(n.id),
        "recipient_id": str(n.recipient_id),
        "sender_id": str(n.sender_id) if n.sender_id else None,
        "type": n.type,
        "title": n.title,
        "body": n.body,
        "payload": n.payload,
        "is_read": n.is_read,
        "created_at": n.created_at.isoformat() if n.created_at else None,
    }


# ─── Client → server notification events ──────────────────────────
# DB update first (atomic in its own session+commit), then emit back.

@sio.on("notification:mark_read")
async def notification_mark_read(sid, data):
    session = await sio.get_session(sid)
    user_id = session.get("user_id")
    notification_id = (data or {}).get("id")
    if not user_id or not notification_id:
        return
    try:
        nid = uuid.UUID(str(notification_id))
    except (ValueError, TypeError):
        logger.warning(f"Invalid notification id in mark_read: {notification_id}")
        return

    from app.models.notification import Notification
    from sqlmodel import select

    async with async_session() as db:
        stmt = select(Notification).where(Notification.id == nid)
        result = await db.execute(stmt)
        n = result.scalar_one_or_none()
        if n and str(n.recipient_id) == user_id and not n.is_read:
            n.is_read = True
            db.add(n)
            await db.commit()
            await emit_to_user(user_id, "notification:read", {"id": str(n.id)})
            await emit_unread_count(user_id)


@sio.on("notification:mark_all_read")
async def notification_mark_all_read(sid, data=None):
    session = await sio.get_session(sid)
    user_id = session.get("user_id")
    if not user_id:
        return

    from app.models.notification import Notification
    from sqlmodel import update

    async with async_session() as db:
        await db.execute(
            update(Notification)
            .where(Notification.recipient_id == uuid.UUID(user_id), Notification.is_read == False)  # noqa: E712
            .values(is_read=True)
        )
        await db.commit()
        await emit_unread_count(user_id)