"""
Messages router — conversation-based messaging between students, mentors, and admins.
"""

import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.database import get_session
from app.middleware.auth import get_current_user, require_mentor
from app.models.user import User
from app.models.conversation_participant import ConversationParticipant
from app.services.conversation.message_service import message_service
from app.services.conversation.mentor_message_service import mentor_message_service
from app.schemas.message import (
    MessageSend,
    BatchMessageSend,
    MessageResponse,
    UnreadCountResponse,
    ContactResponse,
)
from app.socket.manager import notify_messages_read

router = APIRouter(prefix="/messages", tags=["Messages"])


@router.get("/conversations")
async def get_conversations(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get all conversations for the current user with last message and unread count."""
    conversations = await message_service.get_conversations(
        session, current_user, limit=limit, offset=offset
    )
    return conversations


@router.get("/conversations/{conversation_id}")
async def get_conversation_messages(
    conversation_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get paginated messages for a specific conversation."""
    try:
        result = await message_service.get_conversation_messages(
            session, conversation_id, current_user, page=page, page_size=page_size
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))


@router.post("", response_model=MessageResponse)
async def send_message(
    msg: MessageSend,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Send a message to another user. Creates or reuses an existing conversation."""
    try:
        message = await message_service.send_message(
            session, current_user, msg.receiver_id, msg.content
        )

        from app.models.message_conversation import MessageConversation
        conv = await session.get(MessageConversation, message.conversation_id)

        # Persist notification in the SAME transaction as the message (single commit).
        from app.services.notification.notification_service import notification_service
        notification = await notification_service.create(
            session,
            recipient_id=msg.receiver_id,
            sender_id=current_user.id,
            n_type="message",
            title=f"New message from {current_user.full_name}",
            body=msg.content[:500],
            payload={"route": "/messages", "conversation_id": str(conv.id)},
        )

        await session.commit()
        await session.refresh(message)

        from app.schemas.message import MessageResponse as MR
        message_data = MR.model_validate(message).model_dump(mode="json")
        message_data["conversation"] = {
            "id": str(conv.id),
            "type": conv.type,
            "last_message_at": conv.last_message_at.isoformat() if conv.last_message_at else None,
        }

        from app.socket.manager import notify_new_message, emit_notification, _serialize_notification
        await notify_new_message(
            conversation_id=str(message.conversation_id),
            message_data=message_data,
            sender_id=str(current_user.id),
            receiver_id=str(msg.receiver_id),
        )
        # Live delivery only — the notification row is already committed above.
        await emit_notification(str(msg.receiver_id), _serialize_notification(notification))

        return message
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))


@router.post("/mentor/batch")
async def mentor_batch_message(
    msg: BatchMessageSend,
    session: AsyncSession = Depends(get_session),
    mentor: User = Depends(require_mentor),
):
    """Mentor broadcasts a message to all (or a subset of) assigned students."""
    try:
        result = await mentor_message_service.send_to_students(
            session, mentor, msg.content, msg.student_ids
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))

    await session.commit()

    from app.schemas.message import MessageResponse as MR
    from app.socket.manager import (
        notify_new_message,
        emit_notification,
        _serialize_notification,
    )

    sent = []
    for message, student in result["messages"]:
        message_data = MR.model_validate(message).model_dump(mode="json")
        message_data["conversation"] = {
            "id": str(message.conversation_id),
            "type": "direct",
        }
        await notify_new_message(
            conversation_id=str(message.conversation_id),
            message_data=message_data,
            sender_id=str(mentor.id),
            receiver_id=str(student.id),
        )
        sent.append({
            "student_id": str(student.id),
            "conversation_id": str(message.conversation_id),
            "message_id": str(message.id),
        })

    for notice in result["notifications"]:
        await emit_notification(str(notice.recipient_id), _serialize_notification(notice))

    return {
        "message": f"Message sent to {len(sent)} student(s)",
        "sent_count": len(sent),
        "recipients": sent,
    }


@router.patch("/conversations/{conversation_id}/read")
async def mark_conversation_read(
    conversation_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Mark all messages in a conversation as read by the current user."""
    await message_service.mark_conversation_read(
        session, conversation_id, current_user.id
    )
    await session.commit()

    stmt = (
        select(ConversationParticipant)
        .where(
            ConversationParticipant.conversation_id == conversation_id,
            ConversationParticipant.user_id != current_user.id,
        )
    )
    result = await session.execute(stmt)
    other = result.scalar_one_or_none()

    if other:
        await notify_messages_read(
            conversation_id=str(conversation_id),
            read_by_user_id=str(current_user.id),
            other_user_id=str(other.user_id),
        )

    return {"status": "ok"}


@router.get("/unread-count", response_model=UnreadCountResponse)
async def get_unread_count(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get total unread message count for the current user."""
    count = await message_service.get_unread_count(session, current_user)
    return UnreadCountResponse(total_unread=count)


@router.get("/contacts", response_model=list[ContactResponse])
async def get_contacts(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    search: str | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get paginated list of users the current user can start a conversation with."""
    contacts = await message_service.get_contacts(
        session, current_user, limit=limit, offset=offset, search=search
    )
    return [
        ContactResponse(
            user_id=u.id,
            full_name=u.full_name,
            avatar_url=u.avatar_url,
            role=u.role.value if hasattr(u.role, "value") else str(u.role),
            email=u.email,
        )
        for u in contacts
    ]
