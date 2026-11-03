"""
FindNest Super Admin Endpoints.

Provides administrative platform statistics, user moderation, dispute resolution,
security officer accreditation, runtime parameters, and security audit logging.
"""

from __future__ import annotations

import uuid
from typing import Any
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import AccountStatus, User, UserRole
from app.schemas.admin import (
    AdminUserUpdate,
    AuditLogResponse,
    DashboardStatsResponse,
    DisputeResolutionRequest,
    OfficerCreateRequest,
    OfficerDetailResponse,
    OfficerUpdateRequest,
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
    PlatformSettingsSchema,
)
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.handover import DisputeResponse
from app.schemas.user import UserResponse
from app.services.admin_service import AdminService

router = APIRouter()


class ReportStatusUpdate(BaseModel):
    status: str
    reason: str | None = None


# ── Platform Stats ───────────────────────────────────────────────────────────
@router.get("/stats", response_model=DashboardStatsResponse)
async def get_admin_dashboard_stats(
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve aggregate platform metrics across users, reports, claims, recoveries, and escrow."""
    return await AdminService.get_dashboard_stats(db)


# ── User Directory & Moderation ──────────────────────────────────────────────
@router.get("/users", response_model=list[UserResponse])
async def list_all_users(
    role: UserRole | None = Query(None, description="Filter by User Role"),
    status: AccountStatus | None = Query(None, description="Filter by Account Status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Super Admin user directory with moderation filters."""
    return await AdminService.list_users(db, role=role, status=status, skip=skip, limit=limit)


@router.put("/users/{user_id}", response_model=UserResponse)
async def update_user_status(
    user_id: uuid.UUID,
    payload: AdminUserUpdate,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Suspend, ban, reactivate, or change roles of users with mandatory audit trail."""
    return await AdminService.update_user(db, current_admin, user_id, payload)


# ── Security Officer Management ──────────────────────────────────────────────
@router.get("/officers", response_model=list[OfficerDetailResponse])
async def list_security_officers(
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """List all accredited Security Officers with badges, posts, and clearance rates."""
    return await AdminService.list_officers(db)


@router.post("/officers", response_model=OfficerDetailResponse, status_code=status.HTTP_201_CREATED)
async def accredit_security_officer(
    payload: OfficerCreateRequest,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Accredit and onboard a new Security Officer to the verification network."""
    return await AdminService.create_officer(db, current_admin, payload)


@router.put("/officers/{officer_id}", response_model=OfficerDetailResponse)
async def update_security_officer(
    officer_id: uuid.UUID,
    payload: OfficerUpdateRequest,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Update officer status, availability, badge, or post."""
    return await AdminService.update_officer(db, current_admin, officer_id, payload)


# ── Report Moderation ────────────────────────────────────────────────────────
@router.get("/reports")
async def list_admin_reports(
    type: str | None = Query(None, description="lost or found"),
    status: str | None = Query(None, description="active, recovered, etc."),
    limit: int = Query(50, ge=1, le=100),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Audit and moderate lost & found reports across all districts."""
    return await AdminService.list_admin_reports(db, report_type=type, status=status, limit=limit)


@router.put("/reports/{report_id}/status")
async def update_report_status(
    report_id: uuid.UUID,
    payload: ReportStatusUpdate,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Admin status override for a report."""
    return await AdminService.update_admin_report_status(db, current_admin, report_id, payload.status, payload.reason)


# ── Disputes ─────────────────────────────────────────────────────────────────
@router.get("/disputes", response_model=list[DisputeResponse])
async def list_disputes(
    status: str | None = Query(None, description="Filter disputes by status"),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """List disputes requiring Super Admin review and resolution."""
    return await AdminService.list_disputes(db, status=status)


@router.post("/disputes/{dispute_id}/resolve", response_model=DisputeResponse)
async def resolve_dispute(
    dispute_id: uuid.UUID,
    payload: DisputeResolutionRequest,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Super Admin resolution of contested claim or handover dispute."""
    return await AdminService.resolve_dispute(db, current_admin, dispute_id, payload)


# ── Platform Settings ────────────────────────────────────────────────────────
@router.get("/settings", response_model=PlatformSettingsSchema)
async def get_platform_settings(
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
):
    """Retrieve runtime AI neural weights and operational thresholds."""
    return AdminService.get_platform_settings()


@router.post("/settings", response_model=PlatformSettingsSchema)
async def update_platform_settings(
    payload: PlatformSettingsSchema,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Persist updated AI weights and global system parameters."""
    return await AdminService.update_platform_settings(db, current_admin, payload)


# ── Organizations ────────────────────────────────────────────────────────────
@router.get("/organizations", response_model=list[OrganizationResponse])
async def list_organizations(
    status: str | None = Query(None),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """List registered organizations (transit hubs, colleges, malls)."""
    return await AdminService.list_organizations(db, status=status)


@router.post("/organizations", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
async def create_organization(
    payload: OrganizationCreate,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Register and approve an organization."""
    return await AdminService.create_organization(db, current_admin, payload)


@router.put("/organizations/{org_id}", response_model=OrganizationResponse)
async def update_organization(
    org_id: uuid.UUID,
    payload: OrganizationUpdate,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Update organization approval status or profile details."""
    return await AdminService.update_organization(db, current_admin, org_id, payload)


# ── Audit Logs ───────────────────────────────────────────────────────────────
@router.get("/audit-logs", response_model=list[AuditLogResponse])
async def list_audit_logs(
    limit: int = Query(50, ge=1, le=200),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Inspection endpoint for immutable system audit logs."""
    return await AdminService.list_audit_logs(db, limit=limit)
