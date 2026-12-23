"""
Users router — profile management and admin user listing.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.schemas.user import SelfServiceUserUpdate, UserRead
from app.middleware.auth import get_current_user
from app.models.user import User

router = APIRouter(prefix="/users", tags=["Users"])


@router.patch("/me", response_model=UserRead)
async def update_my_profile(
    update: SelfServiceUserUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Update only the self-service fields on the current user's profile."""
    from datetime import datetime

    update_data = update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(current_user, key, value)

    current_user.updated_at = datetime.utcnow()
    session.add(current_user)
    return UserRead.model_validate(current_user)
