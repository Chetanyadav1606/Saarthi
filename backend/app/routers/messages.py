"""
Messages router — handles sending and receiving messages between users (mentor/student).
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.database import get_session
from app.models.user import User
from app.models.message import Message
from app.middleware.auth import get_current_user
from pydantic import BaseModel
import uuid
from datetime import datetime

router = APIRouter(prefix="/messages", tags=["Messages"])

class MessageCreate(BaseModel):
    receiver_id: str
    content: str

class MessageRead(BaseModel):
    id: uuid.UUID
    sender_id: uuid.UUID
    receiver_id: uuid.UUID
    content: str
    is_read: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

@router.post("/", response_model=MessageRead)
async def send_message(
    msg: MessageCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    # Verify receiver exists
    receiver_id = uuid.UUID(msg.receiver_id)
    stmt = select(User).where(User.id == receiver_id)
    result = await session.execute(stmt)
    receiver = result.scalar_one_or_none()
    
    if not receiver:
        raise HTTPException(status_code=404, detail="Receiver not found")
        
    new_message = Message(
        sender_id=current_user.id,
        receiver_id=receiver_id,
        content=msg.content
    )
    session.add(new_message)
    await session.commit()
    await session.refresh(new_message)
    return new_message

@router.get("/", response_model=List[MessageRead])
async def get_messages(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    # Get all messages where user is sender or receiver
    stmt = select(Message).where(
        (Message.sender_id == current_user.id) | (Message.receiver_id == current_user.id)
    ).order_by(Message.created_at.asc())
    
    result = await session.execute(stmt)
    messages = result.scalars().all()
    
    return messages
