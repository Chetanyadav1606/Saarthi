"""Notification service — persistence plus live-delivery orchestration.

Discipline: notifications are persisted (and committed by the calling endpoint)
BEFORE any socket emit. Emits in this module happen only *after* the caller has
committed the session, via the socket.manager helpers.
"""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, func, update

from app.models.notification import Notification
from app.models.user import User, UserRole


class NotificationService:
    # ── Persistence ───────────────────────────────────────────────

    async def create(
        self,
        session: AsyncSession,
        *,
        recipient_id: uuid.UUID,
        sender_id: Optional[uuid.UUID] = None,
        n_type: str = "system_alert",
        title: str,
        body: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Notification:
        notification = Notification(
            recipient_id=recipient_id,
            sender_id=sender_id,
            type=n_type,
            title=title,
            body=body,
            payload=payload,
            is_read=False,
        )
        session.add(notification)
        await session.flush()
        return notification

    async def create_many(
        self,
        session: AsyncSession,
        *,
        recipient_ids: List[uuid.UUID],
        sender_id: Optional[uuid.UUID] = None,
        n_type: str = "announcement",
        title: str,
        body: str,
        payload: Optional[Dict[str, Any]] = None,
        batch_size: int = 1000,
    ) -> List[Notification]:
        if not recipient_ids:
            return []

        now = datetime.utcnow()
        notifications: List[Notification] = []

        # Bulk insert in batches (default 1,000) using a single INSERT ... RETURNING statement
        for i in range(0, len(recipient_ids), batch_size):
            chunk = recipient_ids[i : i + batch_size]
            rows = [
                {
                    "id": uuid.uuid4(),
                    "recipient_id": rid,
                    "sender_id": sender_id,
                    "type": n_type,
                    "title": title,
                    "body": body,
                    "payload": payload,
                    "is_read": False,
                    "created_at": now,
                }
                for rid in chunk
            ]
            stmt = insert(Notification).values(rows).returning(Notification)
            result = await session.execute(stmt)
            notifications.extend(result.scalars().all())

        return notifications

    async def create_assignment_notifications(
        self,
        session: AsyncSession,
        *,
        mentor: User,
        student: User,
        sender_id: Optional[uuid.UUID] = None,
    ) -> List[Notification]:
        """Create mentor-assignment notifications for both parties in one transaction.

        Returns [mentor_notice, student_notice]. The caller commits and emits.
        """
        mentor_notice = Notification(
            recipient_id=mentor.id,
            sender_id=sender_id,
            type="mentor_assignment",
            title="New student assigned",
            body=f"A student has been assigned to you: {student.full_name}",
            payload={"route": "/mentor/students", "student_id": str(student.id)},
            is_read=False,
        )
        student_notice = Notification(
            recipient_id=student.id,
            sender_id=sender_id,
            type="mentor_assignment",
            title="Mentor assigned",
            body=f"You have been assigned a mentor: {mentor.full_name}",
            payload={"route": "/messages", "mentor_id": str(mentor.id)},
            is_read=False,
        )
        session.add(mentor_notice)
        session.add(student_notice)
        await session.flush()
        return [mentor_notice, student_notice]

    async def get_user_ids_for_role(self, session: AsyncSession, role: UserRole) -> List[uuid.UUID]:
        stmt = select(User.id).where(User.role == role)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def get_user_ids_for_roles(self, session: AsyncSession, roles: List[UserRole]) -> List[uuid.UUID]:
        if not roles:
            return []
        stmt = select(User.id).where(User.role.in_(roles))
        result = await session.execute(stmt)
        return list(result.scalars().all())

    # ── Reads ─────────────────────────────────────────────────────

    async def get_page(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        unread_only: Optional[bool] = None,
    ) -> dict:
        base = select(Notification).where(Notification.recipient_id == user_id)
        count_stmt = select(func.count(Notification.id)).where(Notification.recipient_id == user_id)
        if unread_only is True:
            base = base.where(Notification.is_read == False)  # noqa: E712
            count_stmt = count_stmt.where(Notification.is_read == False)  # noqa: E712

        total_result = await session.execute(count_stmt)
        total = total_result.scalar() or 0

        offset = (page - 1) * page_size
        stmt = (
            base
            .order_by(Notification.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        result = await session.execute(stmt)
        items = result.scalars().all()

        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "has_more": offset + len(items) < total,
        }

    async def get_unread_count(self, session: AsyncSession, user_id: uuid.UUID) -> int:
        stmt = (
            select(func.count(Notification.id))
            .where(Notification.recipient_id == user_id, Notification.is_read == False)  # noqa: E712
        )
        result = await session.execute(stmt)
        return result.scalar() or 0

    async def get(self, session: AsyncSession, notification_id: uuid.UUID) -> Optional[Notification]:
        return await session.get(Notification, notification_id)

    # ── Mutations ─────────────────────────────────────────────────

    async def mark_read(self, session: AsyncSession, user_id: uuid.UUID, notification_id: uuid.UUID) -> Optional[Notification]:
        n = await session.get(Notification, notification_id)
        if not n or str(n.recipient_id) != str(user_id):
            return None
        if not n.is_read:
            n.is_read = True
            session.add(n)
        return n

    async def mark_all_read(self, session: AsyncSession, user_id: uuid.UUID) -> int:
        stmt = (
            update(Notification)
            .where(Notification.recipient_id == user_id, Notification.is_read == False)  # noqa: E712
            .values(is_read=True)
        )
        result = await session.execute(stmt)
        return result.rowcount or 0


notification_service = NotificationService()