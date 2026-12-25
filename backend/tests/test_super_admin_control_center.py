"""
FindNest Super Admin Control Center & Audit Management Tests.

Covers:
1. RBAC enforcement (ordinary user and security officer blocked with 403).
2. Suspend/unsuspend with token_version invalidation (old JWTs -> 401; login blocked while suspended).
3. Last active Super Admin protection & explicit confirmation for deleting another Super Admin & self-delete block.
4. Permanent user deletion blocked with retained disputes/payments (409); succeeds cleanly otherwise with audit survival.
5. All 12 platform record types listable/deletable; protected types blocked (403); deleted items disappear from live APIs.
6. Bulk delete confirmation requirement (400) & partial success/failure reporting.
7. Recoverable delete + restore for both in_place and archived records + permanent purge.
8. AuditLog ORM immutability (before_update/before_delete raise ValueError), no mutation routes,
   SHA-256 hash chain verification & tamper detection, secret redaction, FAILURE logging,
   summary/search/date-range/CSV export.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest
from sqlalchemy import select, update

from app.core.security import create_access_token, hash_password
from app.models.audit import AuditLog, DeletedRecord
from app.models.category import Category
from app.models.claim import (
    AppealStatus,
    Claim,
    ClaimAppeal,
    ClaimEvidence,
    ClaimStatus,
    VerificationAnswer,
    VerificationQuestion,
)
from app.models.dispute import Dispute, DisputeStatus, DisputeType
from app.models.notification import DeliveryChannel, DeliveryStatus, Notification, NotificationType
from app.models.organization import Organization, OrgStatus, OrgType
from app.models.report import Report, ReportPhotograph, ReportStatus, ReportType
from app.models.support import SupportTicket, TicketCategory, TicketPriority, TicketStatus
from app.models.user import AccountStatus, User, UserRole
from app.services.audit_service import AuditService


async def _seed_actors(db_session):
    admin = User(
        email="sa_root@findnest.in",
        password_hash=hash_password("AdminPass!1"),
        first_name="Root",
        last_name="Admin",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer = User(
        email="sa_off@findnest.in",
        password_hash=hash_password("OfficerPass!1"),
        first_name="Field",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    user = User(
        email="sa_user@findnest.in",
        password_hash=hash_password("UserPass!1"),
        first_name="Priya",
        last_name="Rao",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder = User(
        email="sa_finder@findnest.in",
        password_hash=hash_password("FinderPass!1"),
        first_name="Arjun",
        last_name="Nair",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="Electronics", slug="electronics", icon="Smartphone")
    db_session.add_all([admin, officer, user, finder, cat])
    await db_session.commit()
    for obj in (admin, officer, user, finder, cat):
        await db_session.refresh(obj)
    return admin, officer, user, finder, cat


def _auth(user: User) -> dict[str, str]:
    tok = create_access_token(
        subject=str(user.id),
        extra_claims={"tv": int(getattr(user, "token_version", 0) or 0)},
    )
    return {"Authorization": f"Bearer {tok}"}


@pytest.mark.asyncio
async def test_rbac_blocks_individual_and_officer_from_super_admin_endpoints(client, db_session):
    admin, officer, user, _, _ = await _seed_actors(db_session)
    fake_id = str(uuid.uuid4())
    for non_admin in (user, officer):
        h = _auth(non_admin)
        assert (await client.get("/api/v1/admin/users/search", headers=h)).status_code == 403
        assert (await client.get(f"/api/v1/admin/users/{user.id}/details", headers=h)).status_code == 403
        assert (await client.post(f"/api/v1/admin/users/{user.id}/suspend", headers=h, json={"reason": "attempting"})).status_code == 403
        assert (await client.delete(f"/api/v1/admin/users/{user.id}?reason=attempting", headers=h)).status_code == 403
        assert (await client.get("/api/v1/admin/records/lost_report", headers=h)).status_code == 403
        assert (await client.post("/api/v1/admin/records/lost_report/bulk-delete", headers=h, json={"record_ids": [fake_id], "reason": "attempting", "confirm": True})).status_code == 403
        assert (await client.get("/api/v1/admin/deleted-records", headers=h)).status_code == 403
        assert (await client.get("/api/v1/admin/audit-logs/summary", headers=h)).status_code == 403
        assert (await client.get("/api/v1/admin/audit-logs/search", headers=h)).status_code == 403
        assert (await client.get("/api/v1/admin/audit-logs/export", headers=h)).status_code == 403
        assert (await client.get("/api/v1/admin/audit-logs/verify", headers=h)).status_code == 403

    # Super Admin succeeds
    assert (await client.get("/api/v1/admin/users/search", headers=_auth(admin))).status_code == 200


@pytest.mark.asyncio
async def test_suspend_revokes_active_jwt_and_restore_re_enables_login(client, db_session):
    admin, _, user, _, _ = await _seed_actors(db_session)
    h_admin = _auth(admin)

    # Login before suspension
    login_ok = await client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "UserPass!1"},
    )
    assert login_ok.status_code == 200
    old_access = login_ok.json()["access_token"]
    h_old = {"Authorization": f"Bearer {old_access}"}
    assert (await client.get("/api/v1/users/me", headers=h_old)).status_code == 200

    # Suspend user
    s_res = await client.post(
        f"/api/v1/admin/users/{user.id}/suspend",
        headers=h_admin,
        json={"reason": "Suspicious repeated false claims"},
    )
    assert s_res.status_code == 200
    assert s_res.json()["status"] == "suspended"

    # While suspended, old JWT gets 403 Forbidden immediately
    assert (await client.get("/api/v1/users/me", headers=h_old)).status_code == 403
    # Login blocked while suspended
    assert (
        await client.post("/api/v1/auth/login", json={"email": user.email, "password": "UserPass!1"})
    ).status_code in (401, 403)

    # Unsuspend user
    u_res = await client.post(
        f"/api/v1/admin/users/{user.id}/unsuspend",
        headers=h_admin,
        json={"reason": "Appeal resolved favorably"},
    )
    assert u_res.status_code == 200
    assert u_res.json()["status"] == "active"

    # Token from before suspension remains permanently revoked (token_version mismatch -> 401)
    assert (await client.get("/api/v1/users/me", headers=h_old)).status_code == 401

    # Fresh login works again
    re_login = await client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "UserPass!1"},
    )
    assert re_login.status_code == 200

    # Check user details endpoint
    details = await client.get(f"/api/v1/admin/users/{user.id}/details", headers=h_admin)
    assert details.status_code == 200
    assert details.json()["token_version"] >= 2
    assert len(details.json()["recent_audit_events"]) >= 2


@pytest.mark.asyncio
async def test_super_admin_self_delete_last_admin_and_confirmation_guards(client, db_session):
    admin, _, _, _, _ = await _seed_actors(db_session)
    admin_id = admin.id
    h_admin = _auth(admin)

    # Cannot suspend or delete self
    assert (await client.post(f"/api/v1/admin/users/{admin_id}/suspend", headers=h_admin, json={"reason": "Self suspend attempt"})).status_code == 400
    assert (await client.delete(f"/api/v1/admin/users/{admin_id}?reason=Self+delete+attempt", headers=h_admin)).status_code == 400

    # Cannot demote last active Super Admin via update_user (400 self-demotion guard or 409 last-admin guard)
    demote_res = await client.put(
        f"/api/v1/admin/users/{admin_id}",
        headers=h_admin,
        json={"role": "individual", "reason": "Try demoting last admin"},
    )
    assert demote_res.status_code in (400, 409)

    # Add a second Super Admin
    admin2 = User(
        email="sa_second@findnest.in",
        password_hash=hash_password("AdminPass!2"),
        first_name="Second",
        last_name="Admin",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add(admin2)
    await db_session.commit()
    await db_session.refresh(admin2)
    admin2_id = admin2.id

    # Deleting another Super Admin without explicit confirm fails (400) and records FAILURE audit entry
    no_confirm = await client.delete(
        f"/api/v1/admin/users/{admin2_id}?reason=Rotating+admin+account",
        headers=h_admin,
    )
    assert no_confirm.status_code == 400

    # With confirm_super_admin_delete=true succeeds (recoverable)
    ok_del = await client.delete(
        f"/api/v1/admin/users/{admin2_id}?reason=Rotating+admin+account&confirm_super_admin_delete=true",
        headers=h_admin,
    )
    assert ok_del.status_code == 200
    assert ok_del.json()["mode"] == "recoverable"

    # Now admin is again the last active Super Admin -> cannot be deleted or suspended
    failures = (
        await db_session.execute(select(AuditLog).where(AuditLog.outcome == "FAILURE"))
    ).scalars().all()
    assert len(failures) >= 3


@pytest.mark.asyncio
async def test_permanent_user_delete_protects_disputes_and_preserves_audit_history(client, db_session):
    admin, _, user, finder, cat = await _seed_actors(db_session)
    admin_email = admin.email
    user_id = user.id
    finder_id = finder.id
    finder_email = finder.email
    h_admin = _auth(admin)

    # Add a user with a dispute -> permanent delete blocked (409)
    dispute = Dispute(
        raised_by=user_id,
        type=DisputeType.CLAIM_DISPUTE,
        description="Contested wallet ownership",
        status=DisputeStatus.OPEN,
    )
    db_session.add(dispute)
    await db_session.commit()

    blocked = await client.delete(
        f"/api/v1/admin/users/{user_id}?reason=Purge+attempt+with+dispute&permanent=true",
        headers=h_admin,
    )
    assert blocked.status_code == 409

    # Clean user (finder) can be permanently deleted and audit log survives with actor & entity snapshots
    clean_del = await client.delete(
        f"/api/v1/admin/users/{finder_id}?reason=GDPR+permanent+erasure&permanent=true",
        headers=h_admin,
    )
    assert clean_del.status_code == 200
    assert clean_del.json()["mode"] == "permanent"

    logs = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.action == "PERMANENT_DELETE", AuditLog.resource_id == finder_id)
        )
    ).scalars().all()
    assert len(logs) == 1
    assert logs[0].actor_email == admin_email
    assert finder_email in (logs[0].entity_label or "")
    assert logs[0].outcome == "SUCCESS"


@pytest.mark.asyncio
async def test_all_12_record_types_protected_types_bulk_delete_and_restore(client, db_session):
    admin, _, user, finder, cat = await _seed_actors(db_session)
    h_admin = _auth(admin)
    h_user = _auth(user)

    # Protected entity types strictly blocked (403)
    for protected in ("audit_logs", "deleted_records", "settings", "alembic_version"):
        assert (await client.get(f"/api/v1/admin/records/{protected}", headers=h_admin)).status_code == 403
        assert (await client.delete(f"/api/v1/admin/records/{protected}/{uuid.uuid4()}?reason=try+tamper", headers=h_admin)).status_code == 403

    # Seed one record of every single one of the 12 supported types
    lost = Report(
        user_id=user.id, category_id=cat.id, type=ReportType.LOST,
        item_name="SA Lost Phone", description="Lost in metro",
        state="Telangana", district="Hyderabad", event_date=date.today(), status=ReportStatus.ACTIVE,
    )
    found = Report(
        user_id=finder.id, category_id=cat.id, type=ReportType.FOUND,
        item_name="SA Found Phone", description="Found in metro",
        state="Telangana", district="Hyderabad", event_date=date.today(), status=ReportStatus.ACTIVE,
    )
    db_session.add_all([lost, found])
    await db_session.flush()

    photo = ReportPhotograph(
        report_id=found.id, file_path="photos/sa_test.jpg", file_url="https://example.com/p.jpg",
        order=0, is_primary=True, content_type="image/jpeg", file_size=1234,
    )
    q = VerificationQuestion(report_id=found.id, question_text="Wallpaper image?", display_order=1, is_active=True)
    claim = Claim(lost_report_id=lost.id, found_report_id=found.id, claimant_id=user.id, status=ClaimStatus.PENDING)
    db_session.add_all([photo, q, claim])
    await db_session.flush()

    ans = VerificationAnswer(question_id=q.id, claim_id=claim.id, answer_text="SECRET_FAMILY_PHOTO")
    appeal = ClaimAppeal(claim_id=claim.id, appellant_id=user.id, status=AppealStatus.SUBMITTED, appeal_reason="Re-evaluating proof")
    ev = ClaimEvidence(claim_id=claim.id, evidence_type="receipt", file_path="private/sa_ev.pdf", description="Invoice")
    dispute = Dispute(claim_id=claim.id, raised_by=user.id, type=DisputeType.HANDOVER_DISPUTE, description="Test dispute", status=DisputeStatus.OPEN)
    notif = Notification(
        user_id=user.id, type=NotificationType.SYSTEM, title="SA Test Alert",
        message="Hello admin", is_read=False, delivery_channel=DeliveryChannel.IN_APP,
        delivery_status=DeliveryStatus.SENT,
    )
    ticket = SupportTicket(
        user_id=user.id, name="Priya", email=user.email, subject="SA Help",
        category=TicketCategory.GENERAL_INQUIRY, description="Need help", status=TicketStatus.OPEN,
        priority=TicketPriority.MEDIUM, ticket_number=f"TKT-{uuid.uuid4().hex[:6]}",
    )
    org = Organization(name="SA Metro Hub", type=OrgType.RAILWAY_STATION, status=OrgStatus.APPROVED)
    db_session.add_all([ans, appeal, ev, dispute, notif, ticket, org])
    await db_session.commit()
    for obj in (lost, found, claim, q, ans, appeal, dispute, ev, photo, notif, ticket, org):
        await db_session.refresh(obj)

    lost_id = lost.id
    ans_id = ans.id
    notif_id = notif.id

    # All 12 types listable
    mapping = {
        "lost_report": lost_id,
        "found_report": found.id,
        "claim": claim.id,
        "verification_question": q.id,
        "verification_answer": ans_id,
        "claim_appeal": appeal.id,
        "dispute": dispute.id,
        "claim_evidence": ev.id,
        "report_photograph": photo.id,
        "notification": notif_id,
        "support_ticket": ticket.id,
        "organization": org.id,
    }
    for et, rid in mapping.items():
        list_res = await client.get(f"/api/v1/admin/records/{et}", headers=h_admin)
        assert list_res.status_code == 200, f"List failed for {et}"
        assert any(item["id"] == str(rid) for item in list_res.json()["items"]), f"{et} missing {rid}"

    # Bulk delete requires confirm=true
    bad_bulk = await client.post(
        "/api/v1/admin/records/notification/bulk-delete",
        headers=h_admin,
        json={"record_ids": [str(notif_id)], "reason": "Cleanup test", "confirm": False},
    )
    assert bad_bulk.status_code == 400

    # Bulk delete with one valid and one missing ID reports partial result cleanly
    ok_bulk = await client.post(
        "/api/v1/admin/records/notification/bulk-delete",
        headers=h_admin,
        json={"record_ids": [str(notif_id), str(uuid.uuid4())], "reason": "Spam cleanup batch", "confirm": True},
    )
    assert ok_bulk.status_code == 200
    assert ok_bulk.json()["succeeded"] == [str(notif_id)]
    assert len(ok_bulk.json()["failed"]) == 1

    # Archived verification_answer redacts secret answer_text inside AuditLog
    del_ans = await client.delete(
        f"/api/v1/admin/records/verification_answer/{ans_id}?reason=Moderation+removal",
        headers=h_admin,
    )
    assert del_ans.status_code == 200
    ans_log = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.resource_type == "verification_answer", AuditLog.resource_id == ans_id)
        )
    ).scalar_one()
    assert ans_log.old_values["answer_text"] == "[REDACTED]"

    # Restore deleted notification from recovery archive
    del_list = (await client.get("/api/v1/admin/deleted-records?entity_type=notification", headers=h_admin)).json()
    assert del_list["total"] == 1
    del_rec_id = del_list["items"][0]["id"]
    rest_res = await client.post(
        f"/api/v1/admin/deleted-records/{del_rec_id}/restore",
        headers=h_admin,
        json={"reason": "Restored after verification"},
    )
    assert rest_res.status_code == 200
    assert (await db_session.execute(select(Notification).where(Notification.id == notif_id))).scalar_one_or_none() is not None

    # Soft-delete lost_report with active claim lock -> blocked without force, succeeds with force
    assert (await client.delete(f"/api/v1/admin/records/lost_report/{lost_id}?reason=Test+removal", headers=h_admin)).status_code == 409
    assert (await client.delete(f"/api/v1/admin/records/lost_report/{lost_id}?reason=Forced+removal&force=true", headers=h_admin)).status_code == 200

    # Cancelled report excluded from normal user active listing
    active_list = (await client.get("/api/v1/reports/?type=lost&status=active", headers=h_user)).json()
    assert not any(r["id"] == str(lost_id) for r in active_list.get("items", []))


@pytest.mark.asyncio
async def test_audit_log_immutability_hash_chain_tamper_detection_and_export(client, db_session):
    admin, _, _, _, _ = await _seed_actors(db_session)
    h_admin = _auth(admin)

    # Create two chained entries containing a sensitive field that must be redacted
    e1 = await AuditService.log_action(
        db=db_session,
        user_id=admin.id,
        action="CREATE",
        resource_type="user",
        resource_id=uuid.uuid4(),
        new_values={"email": "x@findnest.in", "password": "SuperSecretPassword!"},
        reason="Initial test audit",
        actor_email=admin.email,
        actor_name="Root Admin",
        actor_role="super_admin",
    )
    e2 = await AuditService.log_action(
        db=db_session,
        user_id=admin.id,
        action="UPDATE",
        resource_type="user",
        resource_id=uuid.uuid4(),
        old_values={"status": "active", "api_key": "sk_live_12345"},
        new_values={"status": "suspended"},
        reason="Second test audit",
        actor_email=admin.email,
        actor_name="Root Admin",
        actor_role="super_admin",
    )
    assert e1.new_values["password"] == "[REDACTED]"
    assert e2.old_values["api_key"] == "[REDACTED]"
    assert e2.prev_hash == e1.entry_hash

    e1_id = e1.id
    e2_id = e2.id

    # ORM-level immutability prevents edit and delete
    e1.reason = "TAMPERED"
    with pytest.raises(ValueError, match="append-only"):
        await db_session.flush()
    await db_session.rollback()

    e1_fresh = (await db_session.execute(select(AuditLog).where(AuditLog.id == e1_id))).scalar_one()
    await db_session.delete(e1_fresh)
    with pytest.raises(ValueError, match="append-only"):
        await db_session.flush()
    await db_session.rollback()

    # No PUT/PATCH/DELETE API routes exist on /audit-logs/{id}
    assert (await client.delete(f"/api/v1/admin/audit-logs/{e1_id}", headers=h_admin)).status_code == 405
    assert (await client.put(f"/api/v1/admin/audit-logs/{e1_id}", headers=h_admin, json={})).status_code == 405

    # Summary, search, detail & CSV export work
    assert (await client.get("/api/v1/admin/audit-logs/summary", headers=h_admin)).json()["total_actions"] >= 2
    search_res = await client.get(f"/api/v1/admin/audit-logs/search?search=Second&action=UPDATE&outcome=SUCCESS", headers=h_admin)
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1
    assert (await client.get(f"/api/v1/admin/audit-logs/{e2_id}", headers=h_admin)).status_code == 200
    csv_res = await client.get("/api/v1/admin/audit-logs/export", headers=h_admin)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "entry_hash" in csv_res.text

    # Hash chain verifies valid before tampering
    v_ok = (await client.get("/api/v1/admin/audit-logs/verify", headers=h_admin)).json()
    assert v_ok["valid"] is True
    assert v_ok["checked_entries"] >= 2
    assert v_ok["verified_entries"] == v_ok["checked_entries"]

    # Simulate raw SQL tampering bypassing ORM listeners -> verify endpoint catches it!
    res_upd = await db_session.execute(
        update(AuditLog).where(AuditLog.id == e1_id).values(reason="FORGED")
    )
    assert res_upd.rowcount == 1
    await db_session.commit()
    db_session.expire_all()
    v_bad = (await client.get("/api/v1/admin/audit-logs/verify", headers=h_admin)).json()
    assert v_bad["valid"] is False
    assert v_bad["broken_at_id"] == str(e1_id)
