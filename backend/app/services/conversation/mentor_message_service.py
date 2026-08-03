"""Mentor messaging service — broadcast messages to assigned students.

Persistence only: callers are responsible for committing the session and
emitting live socket events (see routers/messages.py).
"""

import uuid
from typing import List, Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.models.user import User, UserRole
from app.services.conversation.message_service import message_service
from app.services.notification.notification_service import notification_service

MAX_BATCH_STUDENTS = 200
MAX_MESSAGE_LENGTH = 5000


class MentorMessageService:
    async def send_to_students(
        self,
        session: AsyncSession,
        mentor: User,
        content: str,
        student_ids: Optional[List[uuid.UUID]] = None,
    ) -> dict:
        """Send a message to all (or a subset of) the mentor's assigned students.

        Creates one direct conversation per student, one message per student,
        and one notification per student — all flushed (not committed) here.
        Returns {"messages": [(Message, User), ...], "notifications": [...]}.
        """
        if mentor.role != UserRole.MENTOR:
            raise PermissionError("Only mentors can broadcast messages")

        content = (content or "").strip()
        if not content:
            raise ValueError("Message content cannot be empty")
        if len(content) > MAX_MESSAGE_LENGTH:
            raise ValueError(f"Message content must be at most {MAX_MESSAGE_LENGTH} characters")

        stmt = select(User).where(
            User.mentor_id == mentor.id,
            User.role == UserRole.STUDENT,
        )
        if student_ids:
            stmt = stmt.where(User.id.in_(student_ids))
        result = await session.execute(stmt)
        students = list(result.scalars().all())

        if not students:
            raise ValueError("No assigned students to message")
        if len(students) > MAX_BATCH_STUDENTS:
            raise ValueError(f"Cannot broadcast to more than {MAX_BATCH_STUDENTS} students at once")

        sent = []
        for student in students:
            msg = await message_service.send_message(session, mentor, student.id, content)
            sent.append((msg, student))

        notifications = await notification_service.create_many(
            session,
            recipient_ids=[s.id for _, s in sent],
            sender_id=mentor.id,
            n_type="announcement",
            title=f"Message from {mentor.full_name}",
            body=content[:500],
            payload={"route": "/messages"},
        )

        return {"messages": sent, "notifications": notifications}


mentor_message_service = MentorMessageService()
