import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.report import IssueReport, ReportStatus
from app.models.staff_account import StaffAccount
from app.models.water_point import WaterPoint
from app.core.security import create_staff_session_token, hash_access_key


def test_public_advisory_and_moderation_redaction(client: TestClient, db: Session):
    # Setup water point
    wp = WaterPoint(
        name="Science Block Dispenser 3",
        location="Science Complex, 3rd Floor",
        is_active=True,
    )
    db.add(wp)
    db.commit()
    db.refresh(wp)

    # 1. Student reports issue
    resp = client.post(
        "/api/reports",
        json={
            "water_point_id": wp.id,
            "description": "Leaking dirty water and bad smell",
        },
    )
    assert resp.status_code == 201
    report_data = resp.json()
    report_id = report_data["id"]
    assert report_data["public_note"] is None
    assert report_data["is_description_redacted"] is False

    # 2. Public view verifies original description and no note
    resp = client.get("/api/reports")
    assert resp.status_code == 200
    public_reports = resp.json()
    rep = next((r for r in public_reports if r["id"] == report_id), None)
    assert rep is not None
    assert rep["description"] == "Leaking dirty water and bad smell"
    assert rep["public_note"] is None
    assert rep["is_description_redacted"] is False

    # 3. Create staff account and session
    staff = StaffAccount(
        identifier="modstaff",
        display_name="Facilities Supervisor",
        access_key_hash=hash_access_key("SuperSecure123!"),
        role="admin",
        is_active=True,
    )
    db.add(staff)
    db.commit()
    db.refresh(staff)

    token, csrf_token, _ = create_staff_session_token(staff)
    auth_headers = {
        "Cookie": f"wh_staff_session={token}; wh_csrf_token={csrf_token}",
        "X-CSRF-Token": csrf_token,
    }

    # 4. Staff adds public note and redacts description
    mod_resp = client.patch(
        f"/api/reports/{report_id}/moderation",
        headers=auth_headers,
        json={
            "public_note": "Technician dispatched to replace filter at 2 PM",
            "is_description_redacted": True,
        },
    )
    assert mod_resp.status_code == 200
    mod_data = mod_resp.json()
    assert mod_data["public_note"] == "Technician dispatched to replace filter at 2 PM"
    assert mod_data["is_description_redacted"] is True
    # Staff response sees original unmasked description
    assert mod_data["description"] == "Leaking dirty water and bad smell"

    # 5. Public view verifies redacted description and visible public advisory
    pub_resp = client.get("/api/reports")
    assert pub_resp.status_code == 200
    pub_reports = pub_resp.json()
    rep = next((r for r in pub_reports if r["id"] == report_id), None)
    assert rep is not None
    assert rep["public_note"] == "Technician dispatched to replace filter at 2 PM"
    assert rep["is_description_redacted"] is True
    assert rep["description"] == "[Description hidden by facilities staff]"

    # 6. Check report event logged (requires staff authentication)
    events_resp = client.get(f"/api/reports/{report_id}/events", headers=auth_headers)
    assert events_resp.status_code == 200
    events = events_resp.json()
    assert any(e["event_type"] == "moderated" for e in events)

