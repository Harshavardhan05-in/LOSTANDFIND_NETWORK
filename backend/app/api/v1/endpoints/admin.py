"""
FindNest Super Admin Endpoints.

Provides administrative platform statistics, user moderation, dispute resolution,
security officer accreditation, runtime parameters, and security audit logging.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_role
from app.models.audit import AuditLog
from app.models.user import AccountStatus, User, UserRole
from app.schemas.admin import (
    AdminBulkDeleteRequest,
    AdminRestoreRequest,
    AdminUserUpdate,
    AuditLogResponse,
    AuditReasonRequest,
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
from app.services.audit_service import AuditService
from app.services.super_admin_control_service import SuperAdminControlService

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


@router.get("/users/search", response_model=PaginatedResponse[UserResponse])
async def search_all_users(
    search: str | None = Query(None, description="Search email, name, or user ID"),
    role: UserRole | None = Query(None, description="Filter by User Role"),
    status_filter: AccountStatus | None = Query(None, alias="status", description="Filter by Account Status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Paginated Super Admin user search including suspended and deleted account history."""
    return await SuperAdminControlService.search_users(
        db=db,
        search=search,
        role=role,
        account_status=status_filter,
        page=page,
        page_size=page_size,
    )


@router.get("/users/{user_id}/details")
async def get_user_admin_details(
    user_id: uuid.UUID,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Inspect user profile, activity counts, and recent audit history."""
    return await SuperAdminControlService.get_user_details(db, user_id)


@router.post("/users/{user_id}/suspend", response_model=UserResponse)
async def suspend_user_account(
    user_id: uuid.UUID,
    payload: AuditReasonRequest,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Temporarily suspend a user account and revoke all active sessions/tokens."""
    return await SuperAdminControlService.suspend_user(db, current_admin, user_id, payload.reason)


@router.post("/users/{user_id}/unsuspend", response_model=UserResponse)
async def unsuspend_user_account(
    user_id: uuid.UUID,
    payload: AdminRestoreRequest,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Restore access for a suspended or deactivated user account."""
    return await SuperAdminControlService.unsuspend_user(db, current_admin, user_id, payload.reason)


@router.post("/users/{user_id}/restore", response_model=UserResponse)
async def restore_user_account(
    user_id: uuid.UUID,
    payload: AdminRestoreRequest,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Restore a soft-deleted or suspended user account."""
    return await SuperAdminControlService.unsuspend_user(db, current_admin, user_id, payload.reason)


@router.delete("/users/{user_id}")
async def delete_user_account(
    user_id: uuid.UUID,
    reason: str = Query(..., min_length=5, max_length=1000, description="Mandatory audit reason"),
    permanent: bool = Query(False, description="Permanently delete account instead of recoverable deletion"),
    confirm_super_admin_delete: bool = Query(
        False, description="Required when deleting another Super Admin account"
    ),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Recoverably or permanently delete a user account with full relationship safeguards."""
    return await SuperAdminControlService.delete_user(
        db=db,
        admin_user=current_admin,
        target_id=user_id,
        reason=reason,
        permanent=permanent,
        confirm_super_admin_delete=confirm_super_admin_delete,
    )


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


# ── Unified Record Management ────────────────────────────────────────────────
@router.get("/records/{entity_type}")
async def list_platform_records(
    entity_type: str,
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """List, search, and paginate any supported platform-managed record type."""
    return await SuperAdminControlService.list_records(
        db=db, entity_type=entity_type, search=search, page=page, page_size=page_size
    )


@router.post("/records/{entity_type}/bulk-delete")
async def bulk_delete_platform_records(
    entity_type: str,
    payload: AdminBulkDeleteRequest,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Explicitly confirmed bulk deletion across selected record IDs."""
    return await SuperAdminControlService.bulk_delete_records(
        db=db,
        admin_user=current_admin,
        entity_type=entity_type,
        record_ids=payload.record_ids,
        reason=payload.reason,
        permanent=payload.permanent,
        force=payload.force,
        confirm=payload.confirm,
    )


@router.delete("/records/{entity_type}/{record_id}")
async def delete_platform_record(
    entity_type: str,
    record_id: uuid.UUID,
    reason: str = Query(..., min_length=5, max_length=1000, description="Mandatory audit reason"),
    permanent: bool = Query(False, description="Permanently delete instead of archiving for recovery"),
    force: bool = Query(False, description="Override active claim/appeal safety lock"),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Recoverably or permanently delete a supported platform-managed record."""
    return await SuperAdminControlService.delete_record(
        db=db,
        admin_user=current_admin,
        entity_type=entity_type,
        record_id=record_id,
        reason=reason,
        permanent=permanent,
        force=force,
    )


# ── Deleted Records & Recovery ───────────────────────────────────────────────
@router.get("/deleted-records")
async def list_deleted_records(
    entity_type: str | None = Query(None),
    include_restored: bool = Query(False),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Browse recoverable deleted records and restoration history."""
    return await SuperAdminControlService.list_deleted_records(
        db=db,
        entity_type=entity_type,
        include_restored=include_restored,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.post("/deleted-records/{deleted_id}/restore")
async def restore_deleted_record(
    deleted_id: uuid.UUID,
    payload: AdminRestoreRequest,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Restore a soft-deleted or archived platform record."""
    return await SuperAdminControlService.restore_deleted_record(
        db=db, admin_user=current_admin, deleted_id=deleted_id, reason=payload.reason
    )


@router.delete("/deleted-records/{deleted_id}")
async def purge_deleted_record(
    deleted_id: uuid.UUID,
    reason: str = Query(..., min_length=5, max_length=1000, description="Mandatory audit reason"),
    confirm_permanent: bool = Query(False, description="Explicit confirmation for permanent purge"),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Permanently purge a recoverable deleted record archive and clean up retained files."""
    return await SuperAdminControlService.purge_deleted_record(
        db=db,
        admin_user=current_admin,
        deleted_id=deleted_id,
        reason=reason,
        confirm_permanent=confirm_permanent,
    )


# ── Audit Logs (Append-Only — Read/Search/Export/Verify Only) ────────────────
@router.get("/audit-logs", response_model=list[AuditLogResponse])
async def list_audit_logs(
    limit: int = Query(50, ge=1, le=200),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Inspection endpoint for immutable system audit logs."""
    return await AdminService.list_audit_logs(db, limit=limit)


@router.get("/audit-logs/summary")
async def get_audit_summary(
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Aggregate KPI counts for the Super Admin Audit History dashboard."""
    return await SuperAdminControlService.get_audit_summary(db)


@router.get("/audit-logs/search", response_model=PaginatedResponse[AuditLogResponse])
async def search_audit_logs(
    search: str | None = Query(None),
    action: str | None = Query(None),
    entity_type: str | None = Query(None),
    outcome: str | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Paginated, filterable search over permanent Super Admin audit logs."""
    return await SuperAdminControlService.search_audit_logs(
        db=db,
        search=search,
        action=action,
        entity_type=entity_type,
        outcome=outcome,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )


@router.get("/audit-logs/export")
async def export_audit_logs(
    search: str | None = Query(None),
    action: str | None = Query(None),
    entity_type: str | None = Query(None),
    outcome: str | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    limit: int = Query(1000, ge=1, le=1000),
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Export filtered audit logs as CSV."""
    csv_data = await SuperAdminControlService.export_audit_logs_csv(
        db=db,
        search=search,
        action=action,
        entity_type=entity_type,
        outcome=outcome,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )
    return Response(
        content=csv_data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="findnest-audit-logs.csv"'},
    )


@router.get("/audit-logs/verify")
async def verify_audit_log_integrity(
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Verify the tamper-evident SHA-256 hash chain across all chained audit entries."""
    return await AuditService.verify_hash_chain(db)


@router.get("/audit-logs/{log_id}", response_model=AuditLogResponse)
async def get_audit_log_detail(
    log_id: uuid.UUID,
    current_admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve full details for a single immutable audit log entry."""
    entry = (await db.execute(select(AuditLog).where(AuditLog.id == log_id))).scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit log entry not found.")
    return entry
