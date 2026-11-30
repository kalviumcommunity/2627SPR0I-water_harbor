import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.core.security import create_staff_session_token, hash_access_key
from app.models.report import IssueReport, ReportStatus
from app.models.staff_account import StaffAccount
from app.models.water_point import WaterPoint


def test_staff_queue_assigned_filters(client: TestClient, db: Session):
    # Create two staff accounts
    staff_a = StaffAccount(
        identifier="tech_a",
        display_name="Technician Alice",
        access_key_hash=hash_access_key("pass-alice-123"),
        role="technician",
        is_active=True,
    )
    staff_b = StaffAccount(
        identifier="tech_b",
        display_name="Technician Bob",
        access_key_hash=hash_access_key("pass-bob-123"),
        role="technician",
        is_active=True,
    )
    db.add_all([staff_a, staff_b])
    db.commit()
    db.refresh(staff_a)
    db.refresh(staff_b)

    # Create 3 water points (due to uq_active_report_per_water_point constraint)
    wp1 = WaterPoint(name="Queue Station 1", location="Tech Wing 1", is_active=True)
    wp2 = WaterPoint(name="Queue Station 2", location="Tech Wing 2", is_active=True)
    wp3 = WaterPoint(name="Queue Station 3", location="Tech Wing 3", is_active=True)
    db.add_all([wp1, wp2, wp3])
    db.commit()
    db.refresh(wp1)
    db.refresh(wp2)
    db.refresh(wp3)

    # Create 3 reports: assigned to A, assigned to B, unassigned
    rep_a = IssueReport(
        water_point_id=wp1.id,
        description="Issue for Alice",
        status=ReportStatus.REPORTED_UNAVAILABLE.value,
        assigned_staff_id=staff_a.id,
    )
    rep_b = IssueReport(
        water_point_id=wp2.id,
        description="Issue for Bob",
        status=ReportStatus.REPORTED_UNAVAILABLE.value,
        assigned_staff_id=staff_b.id,
    )
    rep_u = IssueReport(
        water_point_id=wp3.id,
        description="Issue unassigned",
        status=ReportStatus.REPORTED_UNAVAILABLE.value,
        assigned_staff_id=None,
    )
    db.add_all([rep_a, rep_b, rep_u])
    db.commit()
    db.refresh(rep_a)
    db.refresh(rep_b)
    db.refresh(rep_u)

    # Auth as Alice via /api/staff/login
    from app.core.rate_limit import staff_login_rate_limiter
    staff_login_rate_limiter.reset()
    login_res = client.post("/api/staff/login", json={"identifier": "tech_a", "access_key": "pass-alice-123"})
    assert login_res.status_code == 200

    # 1. Filter assigned=me -> should only return rep_a
    res_me = client.get("/api/staff/reports?assigned=me")
    assert res_me.status_code == 200
    ids_me = [r["id"] for r in res_me.json()]
    assert rep_a.id in ids_me
    assert rep_b.id not in ids_me
    assert rep_u.id not in ids_me

    # 2. Filter assigned=unassigned -> should only return rep_u
    res_unassigned = client.get("/api/staff/reports?assigned=unassigned")
    assert res_unassigned.status_code == 200
    ids_unassigned = [r["id"] for r in res_unassigned.json()]
    assert rep_u.id in ids_unassigned
    assert rep_a.id not in ids_unassigned
    assert rep_b.id not in ids_unassigned

    # 3. Filter assigned=<staff_b.id> -> should only return rep_b
    res_b = client.get(f"/api/staff/reports?assigned={staff_b.id}")
    assert res_b.status_code == 200
    ids_b = [r["id"] for r in res_b.json()]
    assert rep_b.id in ids_b
    assert rep_a.id not in ids_b
    assert rep_u.id not in ids_b

    # 4. Filter assigned=invalid -> 400
    res_invalid = client.get("/api/staff/reports?assigned=nonexistent")
    assert res_invalid.status_code == 400

    # 5. Default unfiltered -> all 3
    res_all = client.get("/api/staff/reports")
    assert res_all.status_code == 200
    ids_all = [r["id"] for r in res_all.json()]
    assert rep_a.id in ids_all
    assert rep_b.id in ids_all
    assert rep_u.id in ids_all
