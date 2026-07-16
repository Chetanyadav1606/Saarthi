from app.models.user import User, UserRole
from app.models.message_conversation import MessageConversation
from app.models.conversation_participant import ConversationParticipant


class AuthorizationService:
    def can_send_message(self, sender: User, receiver: User) -> bool:
        if sender.role == UserRole.SYSTEM_ADMIN:
            return True
        if sender.role == UserRole.ADMIN:
            return receiver.role == UserRole.MENTOR
        if sender.role == UserRole.MENTOR:
            if receiver.role == UserRole.STUDENT:
                return receiver.mentor_id == sender.id
            if receiver.role == UserRole.ADMIN:
                return True
            return False
        if sender.role == UserRole.STUDENT:
            return receiver.id == sender.mentor_id
        return False

    async def can_access_conversation(
        self, user: User, conversation: MessageConversation, participants: list[ConversationParticipant]
    ) -> bool:
        if user.role == UserRole.SYSTEM_ADMIN:
            return True
        return any(p.user_id == user.id for p in participants)


authorization_service = AuthorizationService()
