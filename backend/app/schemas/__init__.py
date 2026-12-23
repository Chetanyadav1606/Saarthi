from app.schemas.user import (
    SelfServiceUserUpdate, UserCreate, UserRead, UserUpdate,
    GoogleAuthRequest, TokenResponse, RefreshRequest,
)
from app.schemas.task import (
    OnboardingTaskCreate, OnboardingTaskRead, OnboardingTaskUpdate,
    UserTaskRead, UserTaskUpdate, UserTaskWithDetails,
)
from app.schemas.document import (
    DocumentRead, DocumentVerify,
)
from app.schemas.ticket import (
    SupportTicketCreate, SupportTicketRead, SupportTicketUpdate,
)
from app.schemas.chat import (
    ChatRequest, ChatResponse, ChatSource,
    KnowledgeSearchRequest, KnowledgeSearchResult,
)
from app.schemas.message import (
    MessageSend, MessageResponse, ConversationSummary,
    ConversationDetail, UnreadCountResponse, ContactResponse,
    ParticipantInfo,
)
from app.schemas.knowledge import (
    KnowledgeEntryCreate, KnowledgeEntryRead, KnowledgeEntryUpdate,
)

__all__ = [
    "UserCreate", "UserRead", "UserUpdate", "SelfServiceUserUpdate",
    "GoogleAuthRequest", "TokenResponse",
    "OnboardingTaskCreate", "OnboardingTaskRead", "OnboardingTaskUpdate",
    "UserTaskRead", "UserTaskUpdate", "UserTaskWithDetails",
    "DocumentRead", "DocumentVerify",
    "SupportTicketCreate", "SupportTicketRead", "SupportTicketUpdate",
    "ChatRequest", "ChatResponse", "ChatSource",
    "KnowledgeSearchRequest", "KnowledgeSearchResult",
    "KnowledgeEntryCreate", "KnowledgeEntryRead", "KnowledgeEntryUpdate",
    "RefreshRequest",
    "MessageSend", "MessageResponse", "ConversationSummary",
    "ConversationDetail", "UnreadCountResponse", "ContactResponse",
    "ParticipantInfo",
]
