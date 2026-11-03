"""
FindNest Schemas Package.

Exports all Pydantic request and response schemas across domains.
"""

from app.schemas.admin import (
    AdminActionRequest,
    AdminUserUpdate,
    DashboardStatsResponse,
)
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    VerifyEmailRequest,
    VerifyPhoneRequest,
)
from app.schemas.claim import (
    ClaimCreate,
    ClaimEvidenceCreate,
    ClaimEvidenceResponse,
    ClaimResponse,
    ClaimUpdate,
    VerificationAnswerCreate,
    VerificationAnswerResponse,
    VerificationQuestionCreate,
    VerificationQuestionResponse,
)
from app.schemas.common import (
    ErrorResponse,
    MessageResponse,
    PaginatedResponse,
    PaginationParams,
)
from app.schemas.handover import (
    DisputeResponse,
    HandoverConfirmRequest,
    HandoverDisputeCreate,
    HandoverResponse,
    HandoverScheduleCreate,
    RecoveryRecordResponse,
)
from app.schemas.match import (
    MatchEvidenceResponse,
    MatchResponse,
)
from app.schemas.message import (
    ConversationResponse,
    MessageCreate,
    MessageResponse,
)
from app.schemas.notification import NotificationResponse
from app.schemas.report import (
    PrivateItemDetailCreate,
    PrivateItemDetailResponse,
    ReportCreate,
    ReportPhotoResponse,
    ReportResponse,
    ReportUpdate,
)
from app.schemas.user import (
    SecurityOfficerProfileResponse,
    UserProfileResponse,
    UserResponse,
    UserUpdateRequest,
)

__all__ = [
    "PaginationParams",
    "PaginatedResponse",
    "MessageResponse",
    "ErrorResponse",
    "LoginRequest",
    "RegisterRequest",
    "TokenResponse",
    "RefreshTokenRequest",
    "PasswordResetRequest",
    "PasswordResetConfirm",
    "VerifyEmailRequest",
    "VerifyPhoneRequest",
    "ChangePasswordRequest",
    "UserResponse",
    "UserProfileResponse",
    "SecurityOfficerProfileResponse",
    "UserUpdateRequest",
    "ReportCreate",
    "ReportUpdate",
    "ReportResponse",
    "ReportPhotoResponse",
    "PrivateItemDetailCreate",
    "PrivateItemDetailResponse",
    "MatchResponse",
    "MatchEvidenceResponse",
    "ClaimCreate",
    "ClaimUpdate",
    "ClaimResponse",
    "ClaimEvidenceCreate",
    "ClaimEvidenceResponse",
    "VerificationQuestionCreate",
    "VerificationQuestionResponse",
    "VerificationAnswerCreate",
    "VerificationAnswerResponse",
    "ConversationResponse",
    "MessageCreate",
    "MessageResponse",
    "NotificationResponse",
    "DashboardStatsResponse",
    "AdminUserUpdate",
    "AdminActionRequest",
    "HandoverScheduleCreate",
    "HandoverConfirmRequest",
    "HandoverDisputeCreate",
    "HandoverResponse",
    "RecoveryRecordResponse",
    "DisputeResponse",
]
