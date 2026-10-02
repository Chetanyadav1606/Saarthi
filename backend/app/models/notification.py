import uuid
from datetime import datetime
from typing import Optional, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy.dialects.postgresql import JSONB

if TYPE_CHECKING:
    from app.models.user import User

class Notification(SQLModel, table=True):
    __tablename__ = "notifications"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    recipient_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    sender_id: Optional[uuid.UUID] = Field(default=None, foreign_key="users.id", index=True, nullable=True)
    type: str = Field(max_length=50)  # e.g., "message", "announcement", "system_alert"
    title: str = Field(max_length=255)
    body: str = Field()
    payload: Optional[dict] = Field(default=None, sa_type=JSONB)
    is_read: bool = Field(default=False, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    recipient: Optional["User"] = Relationship(
        sa_relationship_kwargs={"foreign_keys": "[Notification.recipient_id]"}
    )
    sender: Optional["User"] = Relationship(
        sa_relationship_kwargs={"foreign_keys": "[Notification.sender_id]"}
    )
