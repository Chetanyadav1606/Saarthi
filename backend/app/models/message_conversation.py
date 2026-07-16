import uuid
from datetime import datetime
from typing import Optional, List, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from app.models.message import Message
    from app.models.conversation_participant import ConversationParticipant


class MessageConversation(SQLModel, table=True):
    __tablename__ = "message_conversations"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    type: str = Field(default="direct", max_length=20)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_message_at: Optional[datetime] = Field(default=None)

    participants: List["ConversationParticipant"] = Relationship(back_populates="conversation")
    messages: List["Message"] = Relationship(back_populates="conversation")
