"""
Interview model for scheduling physical/online admission interviews.
"""

import uuid
from datetime import datetime, date
from typing import Optional, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from app.models.user import User


class Interview(SQLModel, table=True):
    __tablename__ = "interviews"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    student_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    
    date: str = Field(max_length=32, description="YYYY-MM-DD")
    time: str = Field(max_length=32, description="HH:MM AM/PM")
    panel: str = Field(max_length=255)
    program: str = Field(max_length=255)
    status: str = Field(default="scheduled", max_length=32)
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    student: Optional["User"] = Relationship(
        sa_relationship_kwargs={"foreign_keys": "[Interview.student_id]"}
    )
