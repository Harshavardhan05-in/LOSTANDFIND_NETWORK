"""
FindNest Public & User Support Integration Tests.

Tests anonymous and authenticated support ticket submission, tracking by ticket number,
thread messaging, and officer/admin status resolution.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.support import TicketCategory, TicketPriority, TicketStatus
from app.models.user import AccountStatus, User, UserRole


@pytest.mark.asyncio
async def test_public_and_auth_support_workflow(
    client: AsyncClient, db_session: AsyncSession
):
    """Test public ticket submission -> staff response -> resolution lifecycle."""
    # 1. Setup User and Support Officer
    user = User(
        email="citizen_help@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Citizen",
        last_name="Help",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer = User(
        email="support_officer@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Support",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add_all([user, officer])
    await db_session.commit()

    user_token = create_access_token(user.id)
    officer_token = create_access_token(officer.id)
    user_headers = {"Authorization": f"Bearer {user_token}"}
    officer_headers = {"Authorization": f"Bearer {officer_token}"}

    # 2. Public / Anonymous ticket submission
    public_payload = {
        "name": "Anonymous Visitor",
        "email": "visitor@example.com",
        "phone": "+919876543210",
        "subject": "Question about lost certificate process in Hyderabad",
        "category": TicketCategory.GENERAL_INQUIRY.value,
        "description": "I lost my university degree certificate near Osmania campus. Does FindNest notify college security?",
        "priority": TicketPriority.LOW.value,
    }
    pub_res = await client.post("/api/v1/support/tickets", json=public_payload)
    assert pub_res.status_code == 201, pub_res.text
    pub_ticket = pub_res.json()
    assert pub_ticket["ticket_number"].startswith("FN-TICK-")
    assert pub_ticket["user_id"] is None

    # 3. Authenticated user ticket submission
    auth_payload = {
        "name": "Citizen Help",
        "email": "citizen_help@findnest.in",
        "subject": "Dispute with finder regarding meeting location",
        "category": TicketCategory.COMPLAINT.value,
        "description": "Finder wants to meet at an unverified location instead of the police station.",
        "priority": TicketPriority.HIGH.value,
    }
    user_ticket_res = await client.post(
        "/api/v1/support/tickets", json=auth_payload, headers=user_headers
    )
    assert user_ticket_res.status_code == 201, user_ticket_res.text
    user_ticket = user_ticket_res.json()
    ticket_id = user_ticket["id"]
    ticket_number = user_ticket["ticket_number"]
    assert user_ticket["user_id"] == str(user.id)
    assert user_ticket["status"] == TicketStatus.OPEN.value

    # 4. Track ticket by ticket number
    get_res = await client.get(
        f"/api/v1/support/tickets/{ticket_number}", headers=user_headers
    )
    assert get_res.status_code == 200, get_res.text
    assert get_res.json()["id"] == ticket_id

    # 5. Officer replies to ticket
    reply_payload = {
        "message": "Hello Citizen, please only meet at verified safe spots like Cyberabad Police Station. We are reviewing this case.",
        "is_internal": False,
    }
    reply_res = await client.post(
        f"/api/v1/support/tickets/{ticket_id}/responses",
        json=reply_payload,
        headers=officer_headers,
    )
    assert reply_res.status_code == 201, reply_res.text
    assert reply_res.json()["message"] == reply_payload["message"]

    # 6. Officer updates status to RESOLVED
    update_res = await client.put(
        f"/api/v1/support/tickets/{ticket_id}",
        json={"status": TicketStatus.RESOLVED.value},
        headers=officer_headers,
    )
    assert update_res.status_code == 200, update_res.text
    assert update_res.json()["status"] == TicketStatus.RESOLVED.value

    # 7. User lists their tickets
    list_res = await client.get("/api/v1/support/tickets", headers=user_headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1
