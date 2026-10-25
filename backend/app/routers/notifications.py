"""Notifications router — REST endpoints for fetching/updating notifications.

All notification-triggering code paths persist to the DB and commit BEFORE any
socket emit (see app/socket/manager.py). Socket emits are live-delivery
optimizations, never the source of truth.
"""

import uuid
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.middleware.auth import get_current_user, require_permission
from app.models.user import User, UserRole
from app.schemas.notification import (
    AnnounceRequest,
    NotificationPage,
    NotificationRead,
    UnreadCountRead,
)
from app.services.notification.notification_service import notification_service
from app.socket.manager import (
    emit_notifications_chunked,
    emit_notification_read,
    emit_unread_count,
    _serialize_notification,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=NotificationPage)
async def list_notifications(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    unread: Optional[bool] = Query(default=None),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Paginated notification list, newest first. Optional `unread=true` filter."""
    result = await notification_service.get_page(
        session, current_user.id, page=page, page_size=page_size, unread_only=unread
    )
    result["items"] = [NotificationRead.model_validate(n) for n in result["items"]]
    return result


@router.get("/unread-count", response_model=UnreadCountRead)
async def get_unread_count(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    total = await notification_service.get_unread_count(session, current_user.id)
    return UnreadCountRead(total_unread=total)


@router.post("/{notification_id}/read", response_model=NotificationRead)
async def mark_notification_read(
    notification_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    n = await notification_service.mark_read(session, current_user.id, notification_id)
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    await session.commit()
    await emit_notification_read(str(current_user.id), str(n.id))
    await emit_unread_count(str(current_user.id))
    return NotificationRead.model_validate(n)


@router.post("/read-all")
async def mark_all_notifications_read(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    await notification_service.mark_all_read(session, current_user.id)
    await session.commit()
    await emit_unread_count(str(current_user.id))
    return {"status": "ok", "updated": True}


@router.post("/announce", status_code=201)
async def announce(
    request: AnnounceRequest,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_permission("announcements.send")),
):
    """Broadcast an announcement to a set of roles and/or individual users.

    Creates Notification rows via a single bulk insert (write-time fan-out), commits once,
    then emits `notification:new` in chunks via background tasks.
    """
    valid_roles: list[UserRole] = []
    for role_str in request.roles or []:
        try:
            valid_roles.append(UserRole(role_str))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid role: {role_str}")

    role_ids = await notification_service.get_user_ids_for_roles(session, valid_roles)
    direct_ids = request.recipient_ids or []
    recipient_ids = list(dict.fromkeys(role_ids + direct_ids))

    if not recipient_ids:
        raise HTTPException(status_code=400, detail="Provide at least one role or recipient_id")

    notifications = await notification_service.create_many(
        session,
        recipient_ids=recipient_ids,
        sender_id=current_user.id,
        n_type=request.type,
        title=request.title,
        body=request.body,
        payload=request.payload,
    )

    await session.commit()
    if notifications:
        serialized = [_serialize_notification(n) for n in notifications]
        background_tasks.add_task(emit_notifications_chunked, serialized)

    return {
        "status": "ok",
        "sent_to": len(notifications),
        "roles": request.roles or [],
    }