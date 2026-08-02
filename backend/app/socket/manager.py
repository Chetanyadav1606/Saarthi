import logging
import socketio
from app.services.auth.auth_service import decode_access_token

logger = logging.getLogger(__name__)

sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*",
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
        if not user_id:
            raise ValueError("No user ID in token")
        await sio.save_session(sid, {"user_id": user_id})
        await sio.enter_room(sid, f"user:{user_id}")
        logger.info(f"User {user_id} connected via socket (sid={sid})")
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
    conversation_id = data.get("conversation_id")
    if conversation_id:
        await sio.enter_room(sid, f"conversation:{conversation_id}")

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



