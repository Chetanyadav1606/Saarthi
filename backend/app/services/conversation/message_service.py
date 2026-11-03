import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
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
        self,
        session: AsyncSession,
        user: User,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> list[dict]:
        OtherParticipant = aliased(ConversationParticipant)
        OtherUser = aliased(User)

        convs_stmt = (
            select(MessageConversation, ConversationParticipant, OtherUser)
            .join(
                ConversationParticipant,
                (ConversationParticipant.conversation_id == MessageConversation.id)
                & (ConversationParticipant.user_id == user.id),
            )
            .outerjoin(
                OtherParticipant,
                (OtherParticipant.conversation_id == MessageConversation.id)
                & (OtherParticipant.user_id != user.id),
            )
            .outerjoin(
                OtherUser,
                OtherUser.id == OtherParticipant.user_id,
            )
            .order_by(
                MessageConversation.last_message_at.desc().nullslast(),
                MessageConversation.updated_at.desc(),
            )
        )
        if offset is not None:
            convs_stmt = convs_stmt.offset(offset)
        if limit is not None:
            convs_stmt = convs_stmt.limit(limit)

        result = await session.execute(convs_stmt)
        rows = result.all()
        if not rows:
            return []

        conv_map = {}
        for conv, my_p, other_u in rows:
            if conv.id not in conv_map:
                conv_map[conv.id] = (conv, my_p, other_u)

        valid_entries = [(c, p, u) for c, p, u in conv_map.values() if u is not None]
        if not valid_entries:
            return []

        conv_ids = [c.id for c, _, _ in valid_entries]

        # 1. Fetch last message for each conversation in ONE query via window function
        subq = (
            select(
                Message.id.label("msg_id"),
                func.row_number().over(
                    partition_by=Message.conversation_id,
                    order_by=Message.created_at.desc(),
                ).label("rn"),
            )
            .where(
                Message.conversation_id.in_(conv_ids),
                Message.deleted_at.is_(None),
            )
            .subquery()
        )
        last_msgs_stmt = (
            select(Message)
            .join(subq, Message.id == subq.c.msg_id)
            .where(subq.c.rn == 1)
        )
        last_msgs_result = await session.execute(last_msgs_stmt)
        last_message_by_conv = {m.conversation_id: m for m in last_msgs_result.scalars().all()}

        # 2. Fetch unread counts for all conversations in ONE query
        ReadMsg = aliased(Message)
        unread_stmt = (
            select(
                Message.conversation_id,
                func.count(Message.id).label("unread_count"),
            )
            .join(
                ConversationParticipant,
                (ConversationParticipant.conversation_id == Message.conversation_id)
                & (ConversationParticipant.user_id == user.id),
            )
            .outerjoin(
                ReadMsg,
                ReadMsg.id == ConversationParticipant.last_read_message_id,
            )
            .where(
                Message.conversation_id.in_(conv_ids),
                Message.sender_id != user.id,
                Message.deleted_at.is_(None),
                (ReadMsg.created_at.is_(None)) | (Message.created_at > ReadMsg.created_at),
            )
            .group_by(Message.conversation_id)
        )
        unread_result = await session.execute(unread_stmt)
        unread_by_conv = {cid: cnt for cid, cnt in unread_result.all()}

        from app.schemas.message import MessageResponse, ParticipantInfo

        results = []
        for conv, my_participant, other in valid_entries:
            last_message = last_message_by_conv.get(conv.id)
            unread_count = unread_by_conv.get(conv.id, 0)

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
