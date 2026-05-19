"""
Message model — stores messages sent between mentors and students.
"""

import uuid
from datetime import datetime
from sqlmodel import SQLModel, Field


class Message(SQLModel, table=True):
    __tablename__ = "messages"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    sender_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    receiver_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    content: str = Field()
    is_read: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)
