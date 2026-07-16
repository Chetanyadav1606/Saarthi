import uuid
from datetime import datetime
from typing import Optional, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from app.models.message_conversation import MessageConversation
    from app.models.user import User


class ConversationParticipant(SQLModel, table=True):
    __tablename__ = "conversation_participants"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    conversation_id: uuid.UUID = Field(foreign_key="message_conversations.id", index=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    last_read_message_id: Optional[uuid.UUID] = Field(default=None, foreign_key="messages.id")
    joined_at: datetime = Field(default_factory=datetime.utcnow)

    conversation: "MessageConversation" = Relationship(back_populates="participants")
    user: "User" = Relationship(back_populates="conversation_participants")
