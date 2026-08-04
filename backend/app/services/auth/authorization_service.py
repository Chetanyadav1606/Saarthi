from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.models.user import User, UserRole
from app.models.message_conversation import MessageConversation
from app.models.conversation_participant import ConversationParticipant
from app.models.ticket import SupportTicket


class AuthorizationService:
    async def can_send_message(
        self, session: AsyncSession, sender: User, receiver: User
    ) -> bool:
        if sender.role == UserRole.SYSTEM_ADMIN:
            return True
        if sender.role == UserRole.ADMIN:
            return receiver.role in (UserRole.MENTOR, UserRole.STUDENT, UserRole.SYSTEM_ADMIN)
        if sender.role == UserRole.MENTOR:
            if receiver.role == UserRole.STUDENT:
                if receiver.mentor_id == sender.id:
                    return True
                # A mentor may also message a student whose ticket is assigned to them.
                stmt = (
                    select(SupportTicket.id)
                    .where(
                        SupportTicket.assigned_to == sender.id,
                        SupportTicket.user_id == receiver.id,
                    )
                    .limit(1)
                )
                result = await session.execute(stmt)
                return result.scalar_one_or_none() is not None
            if receiver.role in (UserRole.ADMIN, UserRole.SYSTEM_ADMIN):
                return True
            return False
        if sender.role == UserRole.STUDENT:
            if receiver.id == sender.mentor_id:
                return True
            # A student may also message the mentor handling one of their tickets.
            if receiver.role == UserRole.MENTOR:
                stmt = (
                    select(SupportTicket.id)
                    .where(
                        SupportTicket.user_id == sender.id,
                        SupportTicket.assigned_to == receiver.id,
                    )
                    .limit(1)
                )
                result = await session.execute(stmt)
                return result.scalar_one_or_none() is not None
            return False
        return False

    async def can_access_conversation(
        self, user: User, conversation: MessageConversation, participants: list[ConversationParticipant]
    ) -> bool:
        if user.role == UserRole.SYSTEM_ADMIN:
            return True
        return any(p.user_id == user.id for p in participants)


authorization_service = AuthorizationService()
