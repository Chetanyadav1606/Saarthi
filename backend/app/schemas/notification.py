import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class NotificationRead(BaseModel):
    id: uuid.UUID
    recipient_id: uuid.UUID
    sender_id: Optional[uuid.UUID] = None
    type: str
    title: str
    body: str
    payload: Optional[Dict[str, Any]] = None
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True


class NotificationPage(BaseModel):
    items: List[NotificationRead]
    total: int
    page: int
    page_size: int
    has_more: bool


class UnreadCountRead(BaseModel):
    total_unread: int


class AnnounceRequest(BaseModel):
    type: str = "announcement"
    title: str
    body: str
    roles: Optional[List[str]] = None
    recipient_ids: Optional[List[uuid.UUID]] = None
    payload: Optional[Dict[str, Any]] = None