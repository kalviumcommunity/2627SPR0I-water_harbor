from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_staff_session_token, hash_access_key
from app.models.staff_account import StaffAccount
from app.models.water_point import WaterPoint
from app.routers import reports as reports_router


def test_report_config_reflects_photo_uploads_setting_without_secrets(
    client: TestClient, monkeypatch
):
    monkeypatch.setattr(reports_router.settings, "PHOTO_UPLOADS_ENABLED", False)
    res_disabled = client.get("/api/reports/config")
    assert res_disabled.status_code == 200
    assert res_disabled.json() == {"photo_uploads_enabled": False}

    monkeypatch.setattr(reports_router.settings, "PHOTO_UPLOADS_ENABLED", True)
    res_enabled = client.get("/api/reports/config")
    assert res_enabled.status_code == 200
    assert res_enabled.json() == {"photo_uploads_enabled": True}


def test_text_only_report_succeeds_when_photo_uploads_disabled(
    client: TestClient, db: Session, monkeypatch
):
    monkeypatch.setattr(reports_router.settings, "PHOTO_UPLOADS_ENABLED", False)
    wp = WaterPoint(
        name="Text Only Test Station",
        location="Block 1, Floor 1",
        type="dispenser",
        is_active=True,
    )
    db.add(wp)
    db.commit()
    db.refresh(wp)

    res = client.post(
        "/api/reports",
        json={"water_point_id": wp.id, "description": "No water dispensing"},
    )
    assert res.status_code == 201
    assert res.json()["water_point_id"] == wp.id
    assert res.json()["has_photo"] is False


def test_moderation_error_responses_for_unauthenticated_csrf_and_missing_report(
    client: TestClient, db: Session
):
    wp = WaterPoint(
        name="Mod Error Station",
        location="Block 2, Floor 1",
        type="dispenser",
        is_active=True,
    )
    db.add(wp)
    db.commit()
    db.refresh(wp)

    rep_res = client.post(
        "/api/reports",
        json={"water_point_id": wp.id, "description": "Tap stuck"},
    )
    assert rep_res.status_code == 201
    report_id = rep_res.json()["id"]

    # Unauthenticated -> 401
    unauth = client.patch(
        f"/api/reports/{report_id}/moderation",
        json={"public_note": "Test", "is_description_redacted": False},
    )
    assert unauth.status_code == 401

    staff = StaffAccount(
        identifier="modtester",
        display_name="Mod Tester",
        access_key_hash=hash_access_key("ModTestKey#2026"),
        role="admin",
        is_active=True,
    )
    db.add(staff)
    db.commit()
    db.refresh(staff)

    token, csrf_token, _ = create_staff_session_token(staff)

    # Missing/invalid CSRF -> 403
    bad_csrf = client.patch(
        f"/api/reports/{report_id}/moderation",
        headers={"Cookie": f"wh_staff_session={token}; wh_csrf_token={csrf_token}"},
        json={"public_note": "Test", "is_description_redacted": False},
    )
    assert bad_csrf.status_code == 403

    # Non-existent report with valid auth + CSRF -> 404
    not_found = client.patch(
        "/api/reports/999999/moderation",
        headers={
            "Cookie": f"wh_staff_session={token}; wh_csrf_token={csrf_token}",
            "X-CSRF-Token": csrf_token,
        },
        json={"public_note": "Test", "is_description_redacted": False},
    )
    assert not_found.status_code == 404
