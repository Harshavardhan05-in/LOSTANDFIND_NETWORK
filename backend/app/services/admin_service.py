"""
FindNest Super Admin Service.

Aggregates operational metrics, manages user moderation and role overrides,
resolves disputes, and manages audit trails.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.claim import Claim, ClaimStatus
from app.models.dispute import Dispute, DisputeStatus
from app.models.handover import HandoverRecord, HandoverStatus, RecoveryRecord
from app.models.match import AIMatch
from app.models.organization import Organization, OrgStatus, OrgType
from app.models.payment import PaymentRecord, PaymentStatus
from app.models.report import Report, ReportPhotograph, ReportStatus, ReportType
from app.models.user import AccountStatus, SecurityOfficerProfile, User, UserProfile, UserRole
from app.models.wallet import CreditAccount
from app.schemas.admin import (
    AdminUserUpdate,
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
from app.services.audit_service import AuditService

# Default in-memory platform runtime settings
_PLATFORM_SETTINGS = {
    "vision_weight": 0.40,
    "text_weight": 0.30,
    "geo_weight": 0.15,
    "time_weight": 0.15,
    "alert_threshold": 0.60,
    "officer_radius_km": 15,
    "escrow_fee_percent": 0.0,
}


class AdminService:
    """Service providing core Super Admin capabilities."""

    @staticmethod
    async def get_dashboard_stats(db: AsyncSession) -> dict:
        """Compute live system-wide operational statistics."""
        # User counts
        users_res = await db.execute(
            select(
                func.count(User.id),
                func.count(User.id).filter(User.status == AccountStatus.ACTIVE),
                func.count(User.id).filter(User.status == AccountStatus.SUSPENDED),
                func.count(User.id).filter(User.role == UserRole.SECURITY_OFFICER),
            )
        )
        total_u, active_u, suspended_u, officer_u = users_res.one()

        # Report counts
        rep_res = await db.execute(
            select(
                func.count(Report.id).filter(Report.type == ReportType.LOST),
                func.count(Report.id).filter(Report.type == ReportType.FOUND),
                func.count(Report.id).filter(Report.status == ReportStatus.ACTIVE),
            )
        )
        lost_r, found_r, active_r = rep_res.one()

        # AI matches
        match_count = await db.scalar(select(func.count(AIMatch.id))) or 0

        # Recoveries
        rec_count = await db.scalar(select(func.count(RecoveryRecord.id))) or 0

        # Pending claims
        pending_c = (
            await db.scalar(
                select(func.count(Claim.id)).where(
                    Claim.status.in_([ClaimStatus.PENDING, ClaimStatus.UNDER_REVIEW])
                )
            )
            or 0
        )

        # Disputed cases
        dispute_c = (
            await db.scalar(
                select(func.count(Dispute.id)).where(
                    Dispute.status.in_([DisputeStatus.OPEN, DisputeStatus.INVESTIGATING])
                )
            )
            or 0
        )

        # Total credits and rewards
        credits_sum = (
            await db.scalar(select(func.coalesce(func.sum(CreditAccount.total_earned), Decimal("0.00"))))
            or Decimal("0.00")
        )

        rewards_sum = (
            await db.scalar(
                select(
                    func.coalesce(
                        func.sum(PaymentRecord.amount), Decimal("0.00")
                    )
                ).where(PaymentRecord.status == PaymentStatus.SETTLED)
            )
            or Decimal("0.00")
        )

        return {
            "total_users": total_u or 0,
            "active_users": active_u or 0,
            "suspended_users": suspended_u or 0,
            "total_lost_reports": lost_r or 0,
            "total_found_reports": found_r or 0,
            "active_reports": active_r or 0,
            "ai_matches_generated": match_count,
            "successful_recoveries": rec_count,
            "pending_claims": pending_c,
            "disputed_cases": dispute_c,
            "active_security_officers": officer_u or 0,
            "credits_issued_total": credits_sum,
            "rewards_paid_total": rewards_sum,
        }

    @staticmethod
    async def list_users(
        db: AsyncSession,
        role: UserRole | None = None,
        status: AccountStatus | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> list[User]:
        """List platform users with optional role and status filters."""
        stmt = select(User).order_by(User.created_at.desc())
        if role:
            stmt = stmt.where(User.role == role)
        if status:
            stmt = stmt.where(User.status == status)
        stmt = stmt.offset(skip).limit(limit)
        res = await db.execute(stmt)
        return list(res.scalars().all())

    @staticmethod
    async def update_user(
        db: AsyncSession,
        admin_user: User,
        target_id: uuid.UUID,
        payload: AdminUserUpdate,
    ) -> User:
        """Modify user status, role, or verification flags with audit logging."""
        res = await db.execute(select(User).where(User.id == target_id))
        target = res.scalar_one_or_none()
        if not target:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

        if target.id == admin_user.id:
            if payload.role is not None and payload.role != UserRole.SUPER_ADMIN:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Super Admins cannot demote their own role.",
                )
            if payload.status is not None and payload.status != AccountStatus.ACTIVE:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Super Admins cannot suspend or deactivate their own account.",
                )

        # Protect the last active Super Admin from demotion/suspension
        if target.role == UserRole.SUPER_ADMIN and (
            (payload.role is not None and payload.role != UserRole.SUPER_ADMIN)
            or (payload.status is not None and payload.status != AccountStatus.ACTIVE)
        ):
            other_sa_count = await db.scalar(
                select(func.count(User.id)).where(
                    User.role == UserRole.SUPER_ADMIN,
                    User.status == AccountStatus.ACTIVE,
                    User.id != target.id,
                )
            )
            if not other_sa_count:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cannot demote or deactivate the last active Super Admin account.",
                )

        old_values = {
            "role": target.role.value if hasattr(target.role, "value") else str(target.role),
            "status": target.status.value if hasattr(target.status, "value") else str(target.status),
            "email_verified": target.email_verified,
            "phone_verified": target.phone_verified,
        }

        status_changed = payload.status is not None and payload.status != target.status
        if payload.role is not None:
            target.role = payload.role
        if payload.status is not None:
            target.status = payload.status
            if payload.status == AccountStatus.DELETED:
                target.deleted_at = datetime.now(timezone.utc)
            elif payload.status == AccountStatus.ACTIVE:
                target.deleted_at = None
        if status_changed:
            target.token_version = int(getattr(target, "token_version", 0) or 0) + 1
        if payload.email_verified is not None:
            target.email_verified = payload.email_verified
        if payload.phone_verified is not None:
            target.phone_verified = payload.phone_verified

        new_values = {
            "role": target.role.value if hasattr(target.role, "value") else str(target.role),
            "status": target.status.value if hasattr(target.status, "value") else str(target.status),
            "email_verified": target.email_verified,
            "phone_verified": target.phone_verified,
        }

        await AuditService.log_action(
            db=db,
            user_id=admin_user.id,
            action="admin_update_user",
            resource_type="user",
            resource_id=target.id,
            old_values=old_values,
            new_values=new_values,
            reason=payload.reason,
            commit=False,
        )

        await db.commit()
        await db.refresh(target)
        return target

    @staticmethod
    async def list_disputes(
        db: AsyncSession,
        status: str | None = None,
    ) -> list[Dispute]:
        """List platform disputes."""
        stmt = select(Dispute).order_by(Dispute.created_at.desc())
        if status and status != "all":
            try:
                parsed_status = DisputeStatus(status.lower())
            except ValueError:
                raise HTTPException(
                    status_code=422,
                    detail=f"Invalid dispute status '{status}'",
                )
            stmt = stmt.where(Dispute.status == parsed_status)
        res = await db.execute(stmt)
        return list(res.scalars().all())

    @staticmethod
    async def resolve_dispute(
        db: AsyncSession,
        admin_user: User,
        dispute_id: uuid.UUID,
        payload: DisputeResolutionRequest,
    ) -> Dispute:
        """Resolve an active dispute."""
        res = await db.execute(select(Dispute).where(Dispute.id == dispute_id))
        dispute = res.scalar_one_or_none()
        if not dispute:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Dispute not found",
            )

        if dispute.status in (DisputeStatus.RESOLVED, DisputeStatus.CLOSED):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Dispute is already {dispute.status.value}.",
            )

        target_status_raw = (payload.status or "").lower().strip()
        if target_status_raw not in ("resolved", "closed"):
            raise HTTPException(
                status_code=422,
                detail="Dispute resolution status must be 'resolved' or 'closed'.",
            )

        old_status = dispute.status
        dispute.status = DisputeStatus.RESOLVED if target_status_raw == "resolved" else DisputeStatus.CLOSED
        dispute.resolution = payload.resolution
        dispute.resolved_at = datetime.now(timezone.utc)
        dispute.assigned_to = admin_user.id

        await AuditService.log_action(
            db=db,
            user_id=admin_user.id,
            action="admin_resolve_dispute",
            resource_type="dispute",
            resource_id=dispute.id,
            old_values={"status": old_status},
            new_values={"status": dispute.status, "resolution": payload.resolution},
            reason=payload.resolution,
            commit=False,
        )

        await db.commit()
        await db.refresh(dispute)
        return dispute

    @staticmethod
    async def list_audit_logs(
        db: AsyncSession,
        limit: int = 50,
    ) -> list[AuditLog]:
        """Retrieve recent system audit logs."""
        res = await db.execute(
            select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
        )
        return list(res.scalars().all())

    @staticmethod
    async def create_officer(
        db: AsyncSession,
        admin_user: User,
        payload: OfficerCreateRequest,
    ) -> dict:
        """Accredit and create a new Security Officer user and profile."""
        email = payload.email.lower().strip()
        user_res = await db.execute(select(User).where(User.email == email))
        user = user_res.scalar_one_or_none()

        if payload.organization_id is not None:
            org_res = await db.execute(
                select(Organization).where(Organization.id == payload.organization_id)
            )
            if not org_res.scalar_one_or_none():
                raise HTTPException(
                    status_code=422,
                    detail="Referenced organization does not exist.",
                )

        clean_phone = payload.phone.strip() if payload.phone else None
        if clean_phone:
            phone_stmt = select(User).where(User.phone == clean_phone)
            if user:
                phone_stmt = phone_stmt.where(User.id != user.id)
            if (await db.execute(phone_stmt)).scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Phone number is already registered to another user.",
                )

        if user:
            if user.role == UserRole.SUPER_ADMIN:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot overwrite a Super Admin account as a Security Officer.",
                )
            if not user.email_verified:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot promote user to Security Officer before their email address is verified.",
                )
            if user.status != AccountStatus.ACTIVE:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot promote an inactive or suspended account to Security Officer.",
                )
            # Promote existing verified user
            user.role = UserRole.SECURITY_OFFICER
            user.first_name = payload.first_name.strip()
            user.last_name = payload.last_name.strip()
            if clean_phone:
                user.phone = clean_phone
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Cannot provision a new unverified Security Officer account while email verification "
                    "is unavailable. Have the user register and verify their email before promoting them."
                ),
            )

        # Profile
        prof_res = await db.execute(select(UserProfile).where(UserProfile.user_id == user.id))
        prof = prof_res.scalar_one_or_none()
        if not prof:
            prof = UserProfile(
                user_id=user.id,
                address=payload.station,
                district=payload.district,
                state=payload.state,
                city=payload.district,
                trust_score=Decimal("100.00"),
            )
            db.add(prof)
        else:
            prof.address = payload.station
            prof.district = payload.district
            prof.state = payload.state

        # Security Officer Profile
        sec_res = await db.execute(select(SecurityOfficerProfile).where(SecurityOfficerProfile.user_id == user.id))
        sec_prof = sec_res.scalar_one_or_none()
        badge = payload.badge_number or f"TS-SEC-{uuid.uuid4().hex[:3].upper()}"
        if not sec_prof:
            sec_prof = SecurityOfficerProfile(
                user_id=user.id,
                badge_number=badge,
                is_available=True,
                is_verified=True,
                max_active_cases=15,
                organization_id=payload.organization_id,
            )
            db.add(sec_prof)
        else:
            sec_prof.badge_number = badge
            sec_prof.is_available = True
            sec_prof.is_verified = True
            if payload.organization_id:
                sec_prof.organization_id = payload.organization_id

        await AuditService.log_action(
            db=db,
            user_id=admin_user.id,
            action="admin_accredit_officer",
            resource_type="officer",
            resource_id=user.id,
            old_values={},
            new_values={"badge_number": badge, "station": payload.station, "district": payload.district},
            reason=f"Accredited Security Officer {user.first_name} {user.last_name} at station {payload.station}",
            commit=False,
        )

        await db.commit()
        await db.refresh(user)

        return {
            "id": user.id,
            "name": f"{user.first_name} {user.last_name}".strip(),
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "phone": user.phone,
            "badge_number": sec_prof.badge_number,
            "station": prof.address or payload.station,
            "district": prof.district or payload.district,
            "state": prof.state or payload.state,
            "status": user.status.value,
            "is_available": sec_prof.is_available,
            "active_cases": 0,
            "total_clearances": 0,
            "joined_date": user.created_at.strftime("%d %b %Y"),
        }

    @staticmethod
    async def list_officers(db: AsyncSession) -> list[dict]:
        """List all accredited Security Officers with real profiles and case counts."""
        res = await db.execute(
            select(User)
            .where(User.role == UserRole.SECURITY_OFFICER)
            .order_by(User.created_at.desc())
        )
        officers = list(res.scalars().all())

        output = []
        for off in officers:
            # fetch officer profile
            sec_res = await db.execute(select(SecurityOfficerProfile).where(SecurityOfficerProfile.user_id == off.id))
            sec_prof = sec_res.scalar_one_or_none()

            user_p_res = await db.execute(select(UserProfile).where(UserProfile.user_id == off.id))
            user_p = user_p_res.scalar_one_or_none()

            # compute active cases
            active_c = await db.scalar(
                select(func.count(Claim.id)).where(
                    Claim.assigned_officer_id == off.id,
                    Claim.status.in_([ClaimStatus.PENDING, ClaimStatus.UNDER_REVIEW, ClaimStatus.MORE_EVIDENCE_REQUIRED]),
                )
            ) or 0

            # compute total recoveries
            clearances = await db.scalar(
                select(func.count(RecoveryRecord.id)).where(RecoveryRecord.verified_by == off.id)
            ) or (user_p.total_recoveries if user_p else 0)

            badge = sec_prof.badge_number if sec_prof else f"SO-{off.id.hex[:4].upper()}"
            is_avail = sec_prof.is_available if sec_prof else True
            station = user_p.address if (user_p and user_p.address) else "HITEC City Metro Safe Spot Desk"
            district = user_p.district if (user_p and user_p.district) else "Hyderabad"
            state = user_p.state if (user_p and user_p.state) else "Telangana"

            output.append({
                "id": off.id,
                "name": f"{off.first_name} {off.last_name}".strip(),
                "first_name": off.first_name,
                "last_name": off.last_name,
                "email": off.email,
                "phone": off.phone,
                "badge_number": badge,
                "station": station,
                "district": f"{district}, {state}",
                "state": state,
                "status": off.status.value,
                "is_available": is_avail,
                "active_cases": active_c,
                "total_clearances": clearances,
                "joined_date": off.created_at.strftime("%d %b %Y"),
            })
        return output

    @staticmethod
    async def update_officer(
        db: AsyncSession,
        admin_user: User,
        officer_id: uuid.UUID,
        payload: OfficerUpdateRequest,
    ) -> dict:
        """Modify officer status, badge, availability, or jurisdiction."""
        user_res = await db.execute(select(User).where(User.id == officer_id))
        user = user_res.scalar_one_or_none()
        if not user or user.role != UserRole.SECURITY_OFFICER:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Officer not found")

        sec_res = await db.execute(select(SecurityOfficerProfile).where(SecurityOfficerProfile.user_id == user.id))
        sec_prof = sec_res.scalar_one_or_none()
        if not sec_prof:
            sec_prof = SecurityOfficerProfile(user_id=user.id, badge_number=f"SO-{user.id.hex[:4].upper()}", is_available=True)
            db.add(sec_prof)

        user_p_res = await db.execute(select(UserProfile).where(UserProfile.user_id == user.id))
        user_p = user_p_res.scalar_one_or_none()
        if not user_p:
            user_p = UserProfile(user_id=user.id, trust_score=Decimal("100.00"))
            db.add(user_p)

        old_values = {
            "status": user.status.value,
            "badge_number": sec_prof.badge_number,
            "is_available": sec_prof.is_available,
        }

        if payload.status:
            user.status = payload.status
        if payload.phone:
            clean_phone = payload.phone.strip()
            dup_phone = await db.execute(
                select(User).where(User.phone == clean_phone, User.id != user.id)
            )
            if dup_phone.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Phone number is already registered to another user.",
                )
            user.phone = clean_phone
        if payload.badge_number:
            clean_badge = payload.badge_number.strip()
            dup_badge = await db.execute(
                select(SecurityOfficerProfile).where(
                    SecurityOfficerProfile.badge_number == clean_badge,
                    SecurityOfficerProfile.user_id != user.id,
                )
            )
            if dup_badge.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Badge number is already assigned to another officer.",
                )
            sec_prof.badge_number = clean_badge
        if payload.is_available is not None:
            sec_prof.is_available = payload.is_available
        if payload.max_active_cases is not None:
            sec_prof.max_active_cases = payload.max_active_cases
        if payload.station:
            user_p.address = payload.station
        if payload.district:
            user_p.district = payload.district
        if payload.state:
            user_p.state = payload.state

        new_values = {
            "status": user.status.value,
            "badge_number": sec_prof.badge_number,
            "is_available": sec_prof.is_available,
        }

        await AuditService.log_action(
            db=db,
            user_id=admin_user.id,
            action="admin_update_officer",
            resource_type="officer",
            resource_id=user.id,
            old_values=old_values,
            new_values=new_values,
            reason=f"Updated Security Officer {user.first_name} {user.last_name}",
            commit=False,
        )

        await db.commit()
        await db.refresh(user)

        active_cases_count = await db.scalar(
            select(func.count(Claim.id)).where(
                Claim.assigned_officer_id == user.id,
                Claim.status.in_([ClaimStatus.PENDING, ClaimStatus.UNDER_REVIEW, ClaimStatus.MORE_EVIDENCE_REQUIRED]),
            )
        ) or 0

        return {
            "id": user.id,
            "name": f"{user.first_name} {user.last_name}".strip(),
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "phone": user.phone,
            "badge_number": sec_prof.badge_number,
            "station": user_p.address or "Station",
            "district": f"{user_p.district or 'Hyderabad'}, {user_p.state or 'Telangana'}",
            "state": user_p.state or "Telangana",
            "status": user.status.value,
            "is_available": sec_prof.is_available,
            "active_cases": active_cases_count,
            "total_clearances": user_p.total_recoveries,
            "joined_date": user.created_at.strftime("%d %b %Y"),
        }

    @staticmethod
    def get_platform_settings() -> dict:
        """Retrieve current platform settings."""
        return _PLATFORM_SETTINGS

    @staticmethod
    async def update_platform_settings(
        db: AsyncSession,
        admin_user: User,
        payload: PlatformSettingsSchema,
    ) -> dict:
        """Update runtime platform settings with audit log."""
        global _PLATFORM_SETTINGS
        old_val = dict(_PLATFORM_SETTINGS)
        _PLATFORM_SETTINGS = payload.model_dump()

        await AuditService.log_action(
            db=db,
            user_id=admin_user.id,
            action="admin_update_settings",
            resource_type="settings",
            resource_id=admin_user.id,
            old_values=old_val,
            new_values=_PLATFORM_SETTINGS,
            reason="Updated platform neural weights and operational parameters",
            commit=False,
        )
        await db.commit()
        return _PLATFORM_SETTINGS

    @staticmethod
    async def list_admin_reports(
        db: AsyncSession,
        report_type: str | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict]:
        """List reports with reporter details for administrative moderation."""
        stmt = (
            select(Report, User)
            .join(User, Report.user_id == User.id)
            .order_by(Report.created_at.desc())
        )
        if report_type and report_type != "all":
            try:
                parsed_type = ReportType(report_type.lower())
            except ValueError:
                raise HTTPException(status_code=422, detail=f"Invalid report type '{report_type}'")
            stmt = stmt.where(Report.type == parsed_type)
        if status and status != "all":
            try:
                parsed_status = ReportStatus(status.lower())
            except ValueError:
                raise HTTPException(status_code=422, detail=f"Invalid report status '{status}'")
            stmt = stmt.where(Report.status == parsed_status)
        stmt = stmt.limit(limit)

        res = await db.execute(stmt)
        rows = res.all()

        output = []
        for r, u in rows:
            output.append({
                "id": str(r.id),
                "title": r.item_name,
                "type": r.type.value if hasattr(r.type, "value") else str(r.type),
                "reporter": f"{u.first_name} {u.last_name} ({u.email})",
                "district": f"{r.district}, {r.state}",
                "status": r.status.value if hasattr(r.status, "value") else str(r.status),
                "date": r.created_at.strftime("%d %b %Y"),
                "description": r.description,
                "landmark": r.landmark or r.area or r.city or "Transit Station",
            })
        return output

    @staticmethod
    async def update_admin_report_status(
        db: AsyncSession,
        admin_user: User,
        report_id: uuid.UUID,
        new_status: str,
        reason: str | None = None,
    ) -> dict:
        """Administrative moderation of a report status."""
        res = await db.execute(select(Report).where(Report.id == report_id))
        report = res.scalar_one_or_none()
        if not report:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

        old_status = report.status.value if hasattr(report.status, "value") else str(report.status)
        try:
            report.status = ReportStatus(new_status.lower())
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Invalid report status '{new_status}'")

        if report.status in [
            ReportStatus.RECOVERED,
            ReportStatus.RETURNED,
            ReportStatus.CLOSED,
            ReportStatus.CANCELLED,
            ReportStatus.EXPIRED,
        ]:
            from app.services.match_service import MatchService

            await MatchService.expire_matches_for_reports(db, [report.id])

        await AuditService.log_action(
            db=db,
            user_id=admin_user.id,
            action="admin_update_report_status",
            resource_type="report",
            resource_id=report.id,
            old_values={"status": old_status},
            new_values={"status": report.status.value},
            reason=reason or f"Admin changed report status to {report.status.value}",
            commit=False,
        )
        await db.commit()
        await db.refresh(report)
        return {"id": str(report.id), "status": report.status.value, "success": True}

    @staticmethod
    async def create_organization(
        db: AsyncSession,
        admin_user: User,
        payload: OrganizationCreate,
    ) -> Organization:
        """Create a new registered organization."""
        try:
            org_type = OrgType(payload.type.lower())
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Invalid organization type '{payload.type}'")
        org = Organization(
            name=payload.name,
            type=org_type,
            description=payload.description,
            address=payload.address,
            state=payload.state,
            district=payload.district,
            city=payload.city,
            contact_email=payload.contact_email,
            contact_phone=payload.contact_phone,
            status=OrgStatus.APPROVED,
            verified_by=admin_user.id,
            verified_at=datetime.now(timezone.utc),
        )
        db.add(org)
        await db.flush()
        await AuditService.log_action(
            db=db,
            user_id=admin_user.id,
            action="admin_create_organization",
            resource_type="organization",
            resource_id=org.id,
            old_values={},
            new_values={"name": org.name, "type": org.type.value, "status": org.status.value},
            reason=f"Registered organization {org.name}",
            commit=False,
        )
        await db.commit()
        await db.refresh(org)
        return org

    @staticmethod
    async def list_organizations(
        db: AsyncSession,
        status: str | None = None,
    ) -> list[Organization]:
        """List platform organizations."""
        stmt = select(Organization).order_by(Organization.created_at.desc())
        if status and status != "all":
            try:
                parsed_status = OrgStatus(status.lower())
            except ValueError:
                raise HTTPException(status_code=422, detail=f"Invalid organization status '{status}'")
            stmt = stmt.where(Organization.status == parsed_status)
        res = await db.execute(stmt)
        return list(res.scalars().all())

    @staticmethod
    async def update_organization(
        db: AsyncSession,
        admin_user: User,
        org_id: uuid.UUID,
        payload: OrganizationUpdate,
    ) -> Organization:
        """Update an organization's details or approval status."""
        res = await db.execute(select(Organization).where(Organization.id == org_id))
        org = res.scalar_one_or_none()
        if not org:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

        old_values = {
            "name": org.name,
            "type": org.type.value if hasattr(org.type, "value") else str(org.type),
            "status": org.status.value if hasattr(org.status, "value") else str(org.status),
        }

        if payload.name:
            org.name = payload.name
        if payload.type:
            try:
                org.type = OrgType(payload.type.lower())
            except ValueError:
                raise HTTPException(status_code=422, detail=f"Invalid organization type '{payload.type}'")
        if payload.description is not None:
            org.description = payload.description
        if payload.address is not None:
            org.address = payload.address
        if payload.state is not None:
            org.state = payload.state
        if payload.district is not None:
            org.district = payload.district
        if payload.city is not None:
            org.city = payload.city
        if payload.contact_email is not None:
            org.contact_email = payload.contact_email
        if payload.contact_phone is not None:
            org.contact_phone = payload.contact_phone
        if payload.status:
            try:
                org.status = OrgStatus(payload.status.lower())
            except ValueError:
                raise HTTPException(status_code=422, detail=f"Invalid organization status '{payload.status}'")

        await AuditService.log_action(
            db=db,
            user_id=admin_user.id,
            action="admin_update_organization",
            resource_type="organization",
            resource_id=org.id,
            old_values=old_values,
            new_values={
                "name": org.name,
                "type": org.type.value if hasattr(org.type, "value") else str(org.type),
                "status": org.status.value if hasattr(org.status, "value") else str(org.status),
            },
            reason=f"Updated organization {org.name}",
            commit=False,
        )

        await db.commit()
        await db.refresh(org)
        return org
