# Models package - Import all models for Alembic discovery

from app.models.base import Base, TimestampMixin
from app.models.user import User, UserProfile, SecurityOfficerProfile
from app.models.organization import Organization
from app.models.category import Category
from app.models.report import Report, ReportPhotograph, PrivateItemDetail
from app.models.match import AIMatch, MatchEvidence, ImageEmbedding, TextEmbedding
from app.models.claim import Claim, ClaimAppeal, ClaimEvidence, VerificationQuestion, VerificationAnswer
from app.models.message import Conversation, Message, MessageAttachment
from app.models.notification import Notification
from app.models.handover import HandoverRecord, RecoveryRecord
from app.models.wallet import CreditAccount, CreditTransaction, ReputationHistory
from app.models.payment import PaymentRecord, Refund
from app.models.dispute import Dispute
from app.models.officer import OfficerAssignment
from app.models.support import SupportTicket, TicketResponse
from app.models.audit import AuditLog, DeletedRecord
from app.models.search import SearchHistory, SavedSearch
from app.models.job import BackgroundJob

__all__ = [
    "Base",
    "TimestampMixin",
    "User",
    "UserProfile",
    "SecurityOfficerProfile",
    "Organization",
    "Category",
    "Report",
    "ReportPhotograph",
    "PrivateItemDetail",
    "AIMatch",
    "MatchEvidence",
    "ImageEmbedding",
    "TextEmbedding",
    "Claim",
    "ClaimAppeal",
    "ClaimEvidence",
    "VerificationQuestion",
    "VerificationAnswer",
    "Conversation",
    "Message",
    "MessageAttachment",
    "Notification",
    "HandoverRecord",
    "RecoveryRecord",
    "CreditAccount",
    "CreditTransaction",
    "ReputationHistory",
    "PaymentRecord",
    "Refund",
    "Dispute",
    "OfficerAssignment",
    "SupportTicket",
    "TicketResponse",
    "AuditLog",
    "SearchHistory",
    "SavedSearch",
    "BackgroundJob",
]
