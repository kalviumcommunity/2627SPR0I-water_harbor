from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.report import IssueReport, ReportStatus
from app.models.staff_account import StaffAccount
from app.models.water_point import WaterPoint
from app.core.security import create_staff_session_token, hash_access_key


def test_staff_admin_management_lifecycle(client: TestClient, db: Session):
    # 1. Setup admin and technician accounts
    admin = StaffAccount(
        identifier="root_admin",
        display_name="Root Administrator",
        access_key_hash=hash_access_key("AdminSecret123!"),
        role="admin",
        is_active=True,
    )
    tech = StaffAccount(
        identifier="field_tech",
        display_name="Field Technician",
        access_key_hash=hash_access_key("TechSecret123!"),
        role="technician",
        is_active=True,
    )
    db.add_all([admin, tech])
    db.commit()
    db.refresh(admin)
    db.refresh(tech)

    admin_token, admin_csrf, _ = create_staff_session_token(admin)
    tech_token, tech_csrf, _ = create_staff_session_token(tech)

    admin_read_headers = {
        "Cookie": f"wh_staff_session={admin_token}; wh_csrf_token={admin_csrf}",
    }
    admin_headers = {
        "Cookie": f"wh_staff_session={admin_token}; wh_csrf_token={admin_csrf}",
        "X-CSRF-Token": admin_csrf,
    }
    tech_read_headers = {
        "Cookie": f"wh_staff_session={tech_token}; wh_csrf_token={tech_csrf}",
    }

    # 2. Technician tries to list accounts (without CSRF header) -> 403 Forbidden
    res = client.get("/api/staff/accounts", headers=tech_read_headers)
    assert res.status_code == 403

    # 3. Admin lists accounts WITHOUT X-CSRF-Token on GET (real browser behavior) -> 200 OK
    res = client.get("/api/staff/accounts", headers=admin_read_headers)
    assert res.status_code == 200
    accounts = res.json()
    assert len(accounts) >= 2
    assert any(a["identifier"] == "root_admin" for a in accounts)

    # 4a. Access key shorter than 12 characters -> 422 Unprocessable Entity
    res = client.post(
        "/api/staff/accounts",
        headers=admin_headers,
        json={
            "identifier": "short_key_tech",
            "display_name": "Short Key Tech",
            "access_key": "short12345",
            "role": "technician",
        },
    )
    assert res.status_code == 422

    # 4b. Duplicate access key already in use by another staff account -> 409 Conflict
    res = client.post(
        "/api/staff/accounts",
        headers=admin_headers,
        json={
            "identifier": "dup_key_tech",
            "display_name": "Dup Key Tech",
            "access_key": "TechSecret123!",
            "role": "technician",
        },
    )
    assert res.status_code == 409

    # 4c. Admin provisions a new technician account with valid >=12-char unique key -> 201 Created
    res = client.post(
        "/api/staff/accounts",
        headers=admin_headers,
        json={
            "identifier": "new_junior_tech",
            "display_name": "Junior Tech",
            "access_key": "NewPass12345!",
            "role": "technician",
        },
    )
    assert res.status_code == 201
    new_account = res.json()
    assert new_account["identifier"] == "new_junior_tech"
    assert new_account["role"] == "technician"
    assert new_account["is_active"] is True
    new_account_id = new_account["id"]

    # 5. Duplicate identifier -> 409 Conflict
    res = client.post(
        "/api/staff/accounts",
        headers=admin_headers,
        json={
            "identifier": "NEW_JUNIOR_TECH",
            "display_name": "Junior Tech Duplicate",
            "access_key": "AnotherPass123!",
            "role": "technician",
        },
    )
    assert res.status_code == 409

    # 6. Admin cannot deactivate their own account -> 400 Bad Request
    res = client.patch(
        f"/api/staff/accounts/{admin.id}/toggle-active",
        headers=admin_headers,
    )
    assert res.status_code == 400

    # 7a. Deactivating a technician with an unresolved assigned issue -> 409 Conflict
    wp = WaterPoint(name="Test Dispenser", location="Test Corridor", is_active=True)
    db.add(wp)
    db.commit()
    db.refresh(wp)
    assigned_report = IssueReport(
        water_point_id=wp.id,
        description="Tap not working",
        status=ReportStatus.REPORTED_UNAVAILABLE.value,
        assigned_staff_id=new_account_id,
    )
    db.add(assigned_report)
    db.commit()
    db.refresh(assigned_report)

    res = client.patch(
        f"/api/staff/accounts/{new_account_id}/toggle-active",
        headers=admin_headers,
    )
    assert res.status_code == 409

    # 7b. Admin unclaims the report, then deactivation succeeds -> 200 OK
    unclaim_res = client.post(
        f"/api/reports/{assigned_report.id}/unclaim",
        headers=admin_headers,
    )
    assert unclaim_res.status_code == 200
    assert unclaim_res.json()["assigned_staff_id"] is None

    res = client.patch(
        f"/api/staff/accounts/{new_account_id}/toggle-active",
        headers=admin_headers,
    )
    assert res.status_code == 200
    assert res.json()["is_active"] is False

    # 8. Deactivated technician attempts login -> 401 Unauthorized
    login_res = client.post(
        "/api/staff/login",
        json={
            "identifier": "new_junior_tech",
            "access_key": "NewPass12345!",
        },
    )
    assert login_res.status_code == 401
