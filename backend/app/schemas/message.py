import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class MessageSend(BaseModel):
    receiver_id: uuid.UUID
    content: str


class BatchMessageSend(BaseModel):
    content: str
    student_ids: Optional[list[uuid.UUID]] = None


class MessageResponse(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    sender_id: uuid.UUID
    content: str
    message_type: str
    created_at: datetime
    edited_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ParticipantInfo(BaseModel):
    user_id: uuid.UUID
    full_name: str
    avatar_url: Optional[str] = None
    role: str

    class Config:
        from_attributes = True


class ConversationSummary(BaseModel):
    id: uuid.UUID
    type: str
    other_participant: ParticipantInfo
    last_message: Optional[MessageResponse] = None
    last_message_at: Optional[datetime] = None
    unread_count: int = 0
    created_at: datetime
    updated_at: datetime


class ConversationDetail(BaseModel):
    id: uuid.UUID
    type: str
    participants: list[ParticipantInfo]
    messages: list[MessageResponse]
    total_messages: int
    page: int
    page_size: int


class UnreadCountResponse(BaseModel):
    total_unread: int


class ContactResponse(BaseModel):
    user_id: uuid.UUID
    full_name: str
    avatar_url: Optional[str] = None
    role: str
    email: str

    class Config:
        from_attributes = True
