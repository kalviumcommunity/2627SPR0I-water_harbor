from fastapi.testclient import TestClient
from app.models.water_point import WaterPoint
from app.models.staff_account import StaffAccount
from app.core.security import hash_access_key, create_staff_session_token


def test_issue_events_and_unclaiming_lifecycle(client: TestClient, db):
    # 1. Setup test staff accounts (technician 1, technician 2, admin)
    tech1 = StaffAccount(
        identifier="tech_event_1",
        display_name="Tech One",
        access_key_hash=hash_access_key("password123"),
        role="technician",
        is_active=True,
    )
    tech2 = StaffAccount(
        identifier="tech_event_2",
        display_name="Tech Two",
        access_key_hash=hash_access_key("password123"),
        role="technician",
        is_active=True,
    )
    admin_user = StaffAccount(
        identifier="admin_event",
        display_name="Admin Boss",
        access_key_hash=hash_access_key("password123"),
        role="admin",
        is_active=True,
    )
    wp = WaterPoint(
        name="Event Test Fountain",
        location="Ground floor",
        is_active=True,
    )
    db.add_all([tech1, tech2, admin_user, wp])
    db.commit()
    db.refresh(tech1)
    db.refresh(tech2)
    db.refresh(admin_user)
    db.refresh(wp)

    token_tech1, csrf_tech1, _ = create_staff_session_token(tech1)
    token_tech2, csrf_tech2, _ = create_staff_session_token(tech2)
    token_admin, csrf_admin, _ = create_staff_session_token(admin_user)

    # 2. Student files a report -> should log 'created' event
    create_res = client.post(
        "/api/reports",
        json={"water_point_id": wp.id, "description": "Fountain water filter light blinking red"},
        headers={"Origin": "http://localhost:5173"},
    )
    assert create_res.status_code == 201
    report_id = create_res.json()["id"]

    # Student confirms report -> should log 'confirmed' event
    confirm_res = client.post(
        f"/api/reports/{report_id}/confirm",
        headers={
            "Origin": "http://localhost:5173",
            "Cookie": "wh_participant=student_confirmer_token",
        },
    )
    assert confirm_res.status_code == 200

    # 3. Tech1 claims the report -> should log 'assigned' event
    claim_res = client.post(
        f"/api/reports/{report_id}/claim",
        headers={
            "Cookie": f"wh_staff_session={token_tech1}; wh_csrf_token={csrf_tech1}",
            "X-CSRF-Token": csrf_tech1,
        },
    )
    assert claim_res.status_code == 200
    assert claim_res.json()["assigned_staff_id"] == tech1.id

    # 4. Tech2 attempts to unclaim Tech1's report -> 403 Forbidden
    unclaim_forbidden = client.post(
        f"/api/reports/{report_id}/unclaim",
        headers={
            "Cookie": f"wh_staff_session={token_tech2}; wh_csrf_token={csrf_tech2}",
            "X-CSRF-Token": csrf_tech2,
        },
    )
    assert unclaim_forbidden.status_code == 403
    assert "Only the assigned technician or an admin can unclaim" in unclaim_forbidden.json()["detail"]

    # 5. Tech1 unclaims their own report -> 200 OK & logs 'unassigned' event
    unclaim_ok = client.post(
        f"/api/reports/{report_id}/unclaim",
        headers={
            "Cookie": f"wh_staff_session={token_tech1}; wh_csrf_token={csrf_tech1}",
            "X-CSRF-Token": csrf_tech1,
        },
    )
    assert unclaim_ok.status_code == 200
    assert unclaim_ok.json()["assigned_staff_id"] is None

    # 6. Tech2 claims the report now that it's unassigned -> 200 OK
    claim2_res = client.post(
        f"/api/reports/{report_id}/claim",
        headers={
            "Cookie": f"wh_staff_session={token_tech2}; wh_csrf_token={csrf_tech2}",
            "X-CSRF-Token": csrf_tech2,
        },
    )
    assert claim2_res.status_code == 200
    assert claim2_res.json()["assigned_staff_id"] == tech2.id

    # 7. Admin unclaims Tech2's report -> 200 OK (Admin override)
    admin_unclaim = client.post(
        f"/api/reports/{report_id}/unclaim",
        headers={
            "Cookie": f"wh_staff_session={token_admin}; wh_csrf_token={csrf_admin}",
            "X-CSRF-Token": csrf_admin,
        },
    )
    assert admin_unclaim.status_code == 200
    assert admin_unclaim.json()["assigned_staff_id"] is None

    # Tech1 claims and resolves it -> logs 'resolved' event
    client.post(
        f"/api/reports/{report_id}/claim",
        headers={
            "Cookie": f"wh_staff_session={token_tech1}; wh_csrf_token={csrf_tech1}",
            "X-CSRF-Token": csrf_tech1,
        },
    )
    resolve_res = client.post(
        f"/api/reports/{report_id}/resolve",
        json={"resolution_notes": "Replaced water filter core"},
        headers={
            "Cookie": f"wh_staff_session={token_tech1}; wh_csrf_token={csrf_tech1}",
            "X-CSRF-Token": csrf_tech1,
        },
    )
    assert resolve_res.status_code == 200

    # 8. Fetch audit events timeline -> GET /api/reports/{id}/events
    events_res = client.get(
        f"/api/reports/{report_id}/events",
        headers={"Cookie": f"wh_staff_session={token_tech1}"},
    )
    assert events_res.status_code == 200
    events = events_res.json()
    event_types = [e["event_type"] for e in events]
    assert "created" in event_types
    assert "confirmed" in event_types
    assert "assigned" in event_types
    assert "unassigned" in event_types
    assert "resolved" in event_types
