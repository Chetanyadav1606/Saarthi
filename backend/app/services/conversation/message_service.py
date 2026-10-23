import uuid
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select, func

from app.models.user import User, UserRole
from app.models.message import Message
from app.models.message_conversation import MessageConversation
from app.models.conversation_participant import ConversationParticipant
from app.services.auth.authorization_service import authorization_service


class MessageService:
    async def create_or_get_conversation(
        self, session: AsyncSession, user_a_id: uuid.UUID, user_b_id: uuid.UUID
    ) -> MessageConversation:
        stmt = (
            select(MessageConversation)
            .join(
                ConversationParticipant,
                ConversationParticipant.conversation_id == MessageConversation.id,
            )
            .where(
                MessageConversation.type == "direct",
                ConversationParticipant.user_id.in_([user_a_id, user_b_id]),
            )
            .group_by(MessageConversation.id)
            .having(func.count(ConversationParticipant.id) == 2)
        )
        result = await session.execute(stmt)
        existing = result.scalars().first()

        if existing:
            return existing

        conversation = MessageConversation(type="direct")
        session.add(conversation)
        await session.flush()
        await session.refresh(conversation)

        for uid in (user_a_id, user_b_id):
            participant = ConversationParticipant(
                conversation_id=conversation.id,
                user_id=uid,
            )
            session.add(participant)
        await session.flush()
        await session.refresh(conversation)
        return conversation

    async def send_message(
        self,
        session: AsyncSession,
        sender: User,
        receiver_id: uuid.UUID,
        content: str,
    ) -> Message:
        receiver = await session.get(User, receiver_id)
        if not receiver:
            raise ValueError("Receiver not found")

        if not await authorization_service.can_send_message(session, sender, receiver):
            raise PermissionError("You are not allowed to message this user")

        conversation = await self.create_or_get_conversation(
            session, sender.id, receiver_id
        )

        message = Message(
            conversation_id=conversation.id,
            sender_id=sender.id,
            content=content,
            message_type="text",
        )
        session.add(message)

        conversation.last_message_at = datetime.utcnow()
        conversation.updated_at = datetime.utcnow()
        session.add(conversation)

        await session.flush()
        await session.refresh(message)
        return message

    async def get_conversations(
        self, session: AsyncSession, user: User
    ) -> list[dict]:
        participant_stmt = (
            select(ConversationParticipant)
            .where(ConversationParticipant.user_id == user.id)
        )
        result = await session.execute(participant_stmt)
        my_participations = result.scalars().all()

        conv_ids = [p.conversation_id for p in my_participations]
        if not conv_ids:
            return []

        convs_stmt = (
            select(MessageConversation)
            .where(MessageConversation.id.in_(conv_ids))
            .order_by(MessageConversation.last_message_at.desc().nullslast(), MessageConversation.updated_at.desc())
        )
        result = await session.execute(convs_stmt)
        conversations = result.scalars().all()

        participant_map = {p.conversation_id: p for p in my_participations}

        results = []
        for conv in conversations:
            other_participants_stmt = (
                select(User)
                .join(
                    ConversationParticipant,
                    ConversationParticipant.user_id == User.id,
                )
                .where(
                    ConversationParticipant.conversation_id == conv.id,
                    ConversationParticipant.user_id != user.id,
                )
            )
            result = await session.execute(other_participants_stmt)
            other_users = result.scalars().all()

            if not other_users:
                continue

            other = other_users[0]

            last_msg_stmt = (
                select(Message)
                .where(Message.conversation_id == conv.id, Message.deleted_at.is_(None))
                .order_by(Message.created_at.desc())
                .limit(1)
            )
            result = await session.execute(last_msg_stmt)
            last_message = result.scalar_one_or_none()

            my_participant = participant_map[conv.id]
            unread_stmt = (
                select(func.count(Message.id))
                .where(
                    Message.conversation_id == conv.id,
                    Message.sender_id != user.id,
                    Message.deleted_at.is_(None),
                )
            )
            if my_participant.last_read_message_id:
                unread_stmt = unread_stmt.where(
                    Message.created_at > (
                        select(Message.created_at)
                        .where(Message.id == my_participant.last_read_message_id)
                        .scalar_subquery()
                    )
                )
            result = await session.execute(unread_stmt)
            unread_count = result.scalar() or 0

            from app.schemas.message import MessageResponse, ParticipantInfo

            results.append({
                "id": conv.id,
                "type": conv.type,
                "other_participant": ParticipantInfo(
                    user_id=other.id,
                    full_name=other.full_name,
                    avatar_url=other.avatar_url,
                    role=other.role.value if hasattr(other.role, "value") else other.role,
                ),
                "last_message": MessageResponse.model_validate(last_message) if last_message else None,
                "last_message_at": conv.last_message_at,
                "unread_count": unread_count,
                "created_at": conv.created_at,
                "updated_at": conv.updated_at,
            })

        return results

    async def get_conversation_messages(
        self,
        session: AsyncSession,
        conversation_id: uuid.UUID,
        user: User,
        page: int = 1,
        page_size: int = 50,
    ) -> dict:
        conversation = await session.get(MessageConversation, conversation_id)
        if not conversation:
            raise ValueError("Conversation not found")

        participants_stmt = (
            select(ConversationParticipant)
            .where(ConversationParticipant.conversation_id == conversation_id)
        )
        result = await session.execute(participants_stmt)
        participants = result.scalars().all()

        if not await authorization_service.can_access_conversation(user, conversation, participants):
            raise PermissionError("You do not have access to this conversation")

        offset = (page - 1) * page_size
        msgs_stmt = (
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.deleted_at.is_(None),
            )
            .order_by(Message.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        result = await session.execute(msgs_stmt)
        messages = list(reversed(result.scalars().all()))

        total_stmt = (
            select(func.count(Message.id))
            .where(
                Message.conversation_id == conversation_id,
                Message.deleted_at.is_(None),
            )
        )
        result = await session.execute(total_stmt)
        total = result.scalar() or 0

        participant_infos = []
        for p in participants:
            p_user = await session.get(User, p.user_id)
            if p_user:
                from app.schemas.message import ParticipantInfo
                participant_infos.append(
                    ParticipantInfo(
                        user_id=p_user.id,
                        full_name=p_user.full_name,
                        avatar_url=p_user.avatar_url,
                        role=p_user.role.value if hasattr(p_user.role, "value") else p_user.role,
                    )
                )

        from app.schemas.message import MessageResponse

        return {
            "id": conversation.id,
            "type": conversation.type,
            "participants": participant_infos,
            "messages": [MessageResponse.model_validate(m) for m in messages],
            "total_messages": total,
            "page": page,
            "page_size": page_size,
        }

    async def mark_conversation_read(
        self,
        session: AsyncSession,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> None:
        last_msg_stmt = (
            select(Message.id)
            .where(
                Message.conversation_id == conversation_id,
                Message.deleted_at.is_(None),
            )
            .order_by(Message.created_at.desc())
            .limit(1)
        )
        result = await session.execute(last_msg_stmt)
        last_msg_id = result.scalar_one_or_none()

        if not last_msg_id:
            return

        participant_stmt = (
            select(ConversationParticipant)
            .where(
                ConversationParticipant.conversation_id == conversation_id,
                ConversationParticipant.user_id == user_id,
            )
        )
        result = await session.execute(participant_stmt)
        participant = result.scalar_one_or_none()

        if participant:
            participant.last_read_message_id = last_msg_id
            session.add(participant)
            await session.flush()

    async def get_unread_count(
        self, session: AsyncSession, user: User
    ) -> int:
        participants_stmt = (
            select(ConversationParticipant)
            .where(ConversationParticipant.user_id == user.id)
        )
        result = await session.execute(participants_stmt)
        participants = result.scalars().all()

        total = 0
        for p in participants:
            msg_stmt = select(func.count(Message.id)).where(
                Message.conversation_id == p.conversation_id,
                Message.sender_id != user.id,
                Message.deleted_at.is_(None),
            )
            if p.last_read_message_id:
                last_read = await session.get(Message, p.last_read_message_id)
                if last_read:
                    msg_stmt = msg_stmt.where(Message.created_at > last_read.created_at)
            result = await session.execute(msg_stmt)
            total += result.scalar() or 0

        return total

    async def get_contacts(
        self,
        session: AsyncSession,
        user: User,
        limit: int = 50,
        offset: int = 0,
        search: str | None = None,
    ) -> list[User]:
        from sqlmodel import or_

        if user.role == UserRole.STUDENT:
            if user.mentor_id:
                mentor = await session.get(User, user.mentor_id)
                if mentor:
                    if not search or (
                        search.lower() in (mentor.full_name or "").lower()
                        or search.lower() in (mentor.email or "").lower()
                    ):
                        return [mentor]
            return []

        if user.role == UserRole.MENTOR:
            students_stmt = select(User).where(
                User.mentor_id == user.id,
                User.role == UserRole.STUDENT,
            )
            if search:
                students_stmt = students_stmt.where(
                    or_(
                        User.full_name.ilike(f"%{search}%"),
                        User.email.ilike(f"%{search}%"),
                    )
                )
            students_stmt = students_stmt.order_by(User.full_name).offset(offset).limit(limit)
            result = await session.execute(students_stmt)
            students = list(result.scalars().all())

            admins: list[User] = []
            if len(students) < limit and offset == 0:
                admins_stmt = select(User).where(
                    User.role.in_([UserRole.ADMIN, UserRole.SYSTEM_ADMIN])
                )
                if search:
                    admins_stmt = admins_stmt.where(
                        or_(
                            User.full_name.ilike(f"%{search}%"),
                            User.email.ilike(f"%{search}%"),
                        )
                    )
                admins_stmt = admins_stmt.order_by(User.full_name).limit(limit - len(students))
                result = await session.execute(admins_stmt)
                admins = list(result.scalars().all())

            return (students + admins)[:limit]

        if user.role == UserRole.ADMIN:
            staff_stmt = select(User).where(
                User.role.in_([UserRole.MENTOR, UserRole.SYSTEM_ADMIN])
            )
            if search:
                staff_stmt = staff_stmt.where(
                    or_(
                        User.full_name.ilike(f"%{search}%"),
                        User.email.ilike(f"%{search}%"),
                    )
                )
            staff_stmt = staff_stmt.order_by(User.full_name).offset(offset).limit(limit)
            result = await session.execute(staff_stmt)
            return list(result.scalars().all())

        if user.role == UserRole.SYSTEM_ADMIN:
            staff_stmt = select(User).where(
                User.role.in_([UserRole.ADMIN, UserRole.MENTOR])
            )
            if search:
                staff_stmt = staff_stmt.where(
                    or_(
                        User.full_name.ilike(f"%{search}%"),
                        User.email.ilike(f"%{search}%"),
                    )
                )
            staff_stmt = staff_stmt.order_by(User.full_name).offset(offset).limit(limit)
            result = await session.execute(staff_stmt)
            return list(result.scalars().all())

        return []


message_service = MessageService()
