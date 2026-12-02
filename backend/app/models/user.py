import uuid
import enum
from datetime import datetime
from typing import Optional, List, Union, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship, AutoString

if TYPE_CHECKING:
    from app.models.task import UserTask
    from app.models.document import Document
    from app.models.ticket import SupportTicket
    from app.models.password_reset import PasswordResetToken
    from app.models.admission_application import AdmissionApplication
    from app.models.role import UserRoleLink
    from app.models.conversation_participant import ConversationParticipant
    from app.models.payment import Payment


class UserRole(str, enum.Enum):
    STUDENT = "student"
    ADMIN = "admin"
    MENTOR = "mentor"
    SYSTEM_ADMIN = "system_admin"
    DEPARTMENT_COORDINATOR = "department_coordinator"


class OnboardingStage(str, enum.Enum):
    PRE_ADMISSION = "pre_admission"
    DOCUMENTS = "documents"
    FEE_PAYMENT = "fee_payment"
    ORIENTATION = "orientation"
    COMPLETED = "completed"


class AdmissionStatus(str, enum.Enum):
    NOT_APPLIED = "NOT_APPLIED"
    APPLIED = "APPLIED"
    DOCUMENTS_UPLOADED = "DOCUMENTS_UPLOADED"
    DOCUMENTS_VERIFIED = "DOCUMENTS_VERIFIED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ENROLLED = "ENROLLED"


def stage_from_admission_status(status: Union[AdmissionStatus, str, None]) -> OnboardingStage:
    """Canonical mapping from AdmissionStatus to OnboardingStage (Rule A-08)."""
    if status is None:
        return OnboardingStage.PRE_ADMISSION
    if isinstance(status, str):
        try:
            status = AdmissionStatus(status)
        except ValueError:
            return OnboardingStage.PRE_ADMISSION
    mapping = {
        AdmissionStatus.NOT_APPLIED: OnboardingStage.PRE_ADMISSION,
        AdmissionStatus.APPLIED: OnboardingStage.PRE_ADMISSION,
        AdmissionStatus.DOCUMENTS_UPLOADED: OnboardingStage.DOCUMENTS,
        AdmissionStatus.DOCUMENTS_VERIFIED: OnboardingStage.FEE_PAYMENT,
        AdmissionStatus.APPROVED: OnboardingStage.FEE_PAYMENT,
        AdmissionStatus.REJECTED: OnboardingStage.PRE_ADMISSION,
        AdmissionStatus.ENROLLED: OnboardingStage.ORIENTATION,
    }
    return mapping.get(status, OnboardingStage.PRE_ADMISSION)


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    email: str = Field(unique=True, index=True, max_length=255)
    full_name: str = Field(max_length=255)
    avatar_url: Optional[str] = Field(default=None, max_length=500)

    # Authentication
    google_id: str = Field(unique=True, index=True, max_length=255)
    hashed_password: Optional[str] = Field(default=None, max_length=255)

    # Role & Profile
    role: UserRole = Field(default=UserRole.STUDENT)
    phone: Optional[str] = Field(default=None, max_length=20)
    admission_id: Optional[str] = Field(default=None, max_length=50, index=True)
    department: Optional[str] = Field(default=None, max_length=100, index=True)

    # Admission flow
    admission_status: AdmissionStatus = Field(default=AdmissionStatus.NOT_APPLIED, sa_type=AutoString)

    # Coordinator screening (W7-02). A department coordinator's approve/reject is a
    # recommendation recorded here; it never writes admission_status. Only the
    # admin approve endpoint sets APPROVED, which enrollment requires (A-18/A-23).
    screening_status: Optional[str] = Field(default=None, max_length=16)  # APPROVED | REJECTED
    screened_by: Optional[uuid.UUID] = Field(default=None, foreign_key="users.id", ondelete="SET NULL")
    screened_at: Optional[datetime] = Field(default=None)

    # Mentor assignment (FK to another user)
    mentor_id: Optional[uuid.UUID] = Field(default=None, foreign_key="users.id", index=True)

    # System admin flag (very restricted)
    is_system_admin: bool = Field(default=False)

    # Onboarding Progress
    stage: OnboardingStage = Field(default=OnboardingStage.PRE_ADMISSION)

    # Fee profile (drives fee amounts)
    fee_quota: Optional[str] = Field(default=None, max_length=32)  # merit | management
    hostel_room_type: Optional[str] = Field(default=None, max_length=32)  # single | double | triple

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # -- Relationships --
    user_tasks: List["UserTask"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"foreign_keys": "[UserTask.user_id]"},
    )
    documents: List["Document"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"foreign_keys": "[Document.user_id]"},
    )
    tickets_created: List["SupportTicket"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"foreign_keys": "[SupportTicket.user_id]"},
    )
    password_reset_tokens: List["PasswordResetToken"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"foreign_keys": "[PasswordResetToken.user_id]"},
    )
    admission_application: Optional["AdmissionApplication"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={
            "foreign_keys": "[AdmissionApplication.user_id]",
            "uselist": False,
        },
    )

    # Assigned students (if user is a mentor)
    mentored_students: List["User"] = Relationship(
        sa_relationship_kwargs={
            "foreign_keys": "User.mentor_id",
            "remote_side": "User.id",
        },
    )

    # Role links (many-to-many with roles table)
    role_links: List["UserRoleLink"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"viewonly": True},
    )

    # Message conversation participants
    conversation_participants: List["ConversationParticipant"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"foreign_keys": "[ConversationParticipant.user_id]"},
    )

    # Fee payments
    payments: List["Payment"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"foreign_keys": "[Payment.user_id]"},
    )
