"""
User request/response schemas for API validation.
"""

import re
import uuid
from datetime import datetime
from typing import Optional
from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, field_validator
from app.models.user import UserRole, OnboardingStage, AdmissionStatus


def validate_password_complexity(v: str) -> str:
    """Validate password strength: 8-16 chars, 1 uppercase, 1 digit, 1 special char."""
    if len(v) < 8 or len(v) > 16:
        raise ValueError("Password must be between 8 and 16 characters in length")
    if not re.search(r"[A-Z]", v):
        raise ValueError("Password must contain at least one uppercase letter")
    if not re.search(r"[0-9]", v):
        raise ValueError("Password must contain at least one numeric digit")
    if not re.search(r"[^A-Za-z0-9]", v):
        raise ValueError("Password must contain at least one special character")
    return v


# --- Auth Schemas ---

class GoogleAuthRequest(BaseModel):
    """Request body when frontend sends a Google OAuth ID token."""

    token: str = Field(validation_alias=AliasChoices("token", "id_token"))


class EmailLoginRequest(BaseModel):
    """Email/password login request."""
    email: EmailStr
    password: str = Field(min_length=8, max_length=16)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return validate_password_complexity(v)


class EmailRegisterRequest(BaseModel):
    """Email/password signup request.

    The role is validated against the public-registration allowlist in the
    router so that privileged roles are rejected with a 403 instead of a
    schema-level 422.
    """
    email: EmailStr
    password: str = Field(min_length=8, max_length=16)
    name: str
    role: Optional[UserRole] = Field(
        default=UserRole.STUDENT,
        description="Public roles: student, mentor, department_coordinator",
    )

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return validate_password_complexity(v)


class ForgotPasswordRequest(BaseModel):
    """Forgot password request."""
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """Reset password with token."""
    token: str
    password: str = Field(min_length=8, max_length=16)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return validate_password_complexity(v)


class TokenResponse(BaseModel):
    """JWT access token returned after successful authentication."""
    access_token: str
    refresh_token: str = ""
    token_type: str = "bearer"
    user: "UserRead"
    permissions: list[str] = []


class RefreshRequest(BaseModel):
    """Request a new access token using a refresh token."""
    refresh_token: str


# --- User CRUD Schemas ---

class UserCreate(BaseModel):
    """Manual user creation (admin use)."""
    email: EmailStr
    full_name: str
    role: UserRole = UserRole.STUDENT
    phone: Optional[str] = None
    admission_id: Optional[str] = None
    department: Optional[str] = None


class UserRead(BaseModel):
    """User data returned in API responses."""
    id: uuid.UUID
    email: str
    full_name: str
    avatar_url: Optional[str] = None
    role: UserRole
    phone: Optional[str] = None
    admission_id: Optional[str] = None
    department: Optional[str] = None
    stage: OnboardingStage
    admission_status: AdmissionStatus = AdmissionStatus.NOT_APPLIED
    screening_status: Optional[str] = None
    screened_by: Optional[uuid.UUID] = None
    screened_at: Optional[datetime] = None
    mentor_id: Optional[uuid.UUID] = None
    is_system_admin: bool = False
    fee_quota: Optional[str] = None
    hostel_room_type: Optional[str] = None
    created_at: datetime
    student_count: Optional[int] = 0

    class Config:
        from_attributes = True


class SelfServiceUserUpdate(BaseModel):
    """Fields a user may change on their own profile.

    ``extra="forbid"`` makes privileged or unknown fields fail the request
    instead of being silently ignored or partially applied.
    """

    model_config = ConfigDict(extra="forbid")

    full_name: Optional[str] = None
    phone: Optional[str] = None
    avatar_url: Optional[str] = None


class UserUpdate(BaseModel):
    """Fields that an administrator may update on a user profile.

    Role changes deliberately live in the system-admin role service, not in a
    generic profile PATCH. Unknown fields are rejected so a stale client cannot
    silently send a privileged field such as ``role`` or ``is_system_admin``.
    """

    model_config = ConfigDict(extra="forbid")

    full_name: Optional[str] = None
    phone: Optional[str] = None
    avatar_url: Optional[str] = None
    admission_id: Optional[str] = None
    department: Optional[str] = None
    stage: Optional[OnboardingStage] = None
    admission_status: Optional[AdmissionStatus] = None
    mentor_id: Optional[uuid.UUID] = None
    fee_quota: Optional[str] = None
    hostel_room_type: Optional[str] = None


# --- Permission Schemas ---

class PermissionRead(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    description: Optional[str] = None
    resource: str
    action: str

    class Config:
        from_attributes = True


class RoleRead(BaseModel):
    id: uuid.UUID
    name: str
    description: Optional[str] = None
    is_system: bool = False

    class Config:
        from_attributes = True


# Fix forward reference
TokenResponse.model_rebuild()
