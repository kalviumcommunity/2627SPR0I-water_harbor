from fastapi.testclient import TestClient
from app.core.security import hash_access_key
from app.models.staff_account import StaffAccount
from app.models.water_point import WaterPoint
from app.models.report import IssueReport, ReportStatus


def test_technician_role_restrictions(client: TestClient, db):
    """
    BL-2.6b: Technicians cannot mutate campus infrastructure (water points, campus locations)
    and must receive 403 Forbidden, while still being able to claim and resolve reports.
    """
    # Create technician account
    tech = StaffAccount(
        identifier="field-tech-joe",
        display_name="Joe Technician",
        access_key_hash=hash_access_key("technician-secret-key-2026"),
        role="technician",
        is_active=True,
    )
    # Create existing water point
    wp = WaterPoint(name="Old Cooler", location="Building A Ground")
    db.add_all([tech, wp])
    db.commit()
    db.refresh(tech)
    db.refresh(wp)

    # Login as technician
    res_login = client.post("/api/staff/login", json={"access_key": "technician-secret-key-2026"})
    assert res_login.status_code == 200
    csrf_token = res_login.json()["csrf_token"]
    assert res_login.json()["staff"]["role"] == "technician"
    headers = {"X-CSRF-Token": csrf_token}

    # 1. Technician attempts to create campus location -> 403 Forbidden
    res_loc_create = client.post(
        "/api/campus-locations",
        json={"name": "New Tech Wing", "location_type": "block"},
        headers=headers,
    )
    assert res_loc_create.status_code == 403
    assert "Administrative role required" in res_loc_create.json()["detail"]

    # 2. Technician attempts to create water point -> 403 Forbidden
    res_wp_create = client.post(
        "/api/water-points",
        json={"name": "New Station", "location": "Floor 2"},
        headers=headers,
    )
    assert res_wp_create.status_code == 403
    assert "Administrative role required" in res_wp_create.json()["detail"]

    # 3. Technician attempts to update water point -> 403 Forbidden
    res_wp_update = client.patch(
        f"/api/water-points/{wp.id}",
        json={"name": "Hacked Station"},
        headers=headers,
    )
    assert res_wp_update.status_code == 403
    assert "Administrative role required" in res_wp_update.json()["detail"]

    # 4. Technician CAN claim and resolve an issue report
    report = IssueReport(
        water_point_id=wp.id,
        description="Fountain leaking badly",
        status=ReportStatus.REPORTED_UNAVAILABLE.value,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    # Claim report
    res_claim = client.post(f"/api/reports/{report.id}/claim", headers=headers)
    assert res_claim.status_code == 200
    assert res_claim.json()["assigned_staff_id"] == tech.id

    # Resolve report
    res_resolve = client.post(
        f"/api/reports/{report.id}/resolve",
        json={"resolution_notes": "Tightened pipe fitting."},
        headers=headers,
    )
    assert res_resolve.status_code == 200
    assert res_resolve.json()["status"] == ReportStatus.STAFF_CONFIRMED_RESOLVED.value


def test_admin_role_allowed_infrastructure_mutations(client: TestClient, db):
    """
    BL-2.6b: Administrators can create and update campus locations and water points.
    """
    admin = StaffAccount(
        identifier="facilities-director",
        display_name="Director Smith",
        access_key_hash=hash_access_key("admin-director-key-2026"),
        role="admin",
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)

    res_login = client.post("/api/staff/login", json={"access_key": "admin-director-key-2026"})
    assert res_login.status_code == 200
    csrf_token = res_login.json()["csrf_token"]
    assert res_login.json()["staff"]["role"] == "admin"
    headers = {"X-CSRF-Token": csrf_token}

    # Admin creates campus location -> 201 Created
    res_loc = client.post(
        "/api/campus-locations",
        json={"name": "Engineering Quad", "location_type": "block"},
        headers=headers,
    )
    assert res_loc.status_code == 201
    loc_id = res_loc.json()["id"]

    # Admin creates water point -> 201 Created
    res_wp = client.post(
        "/api/water-points",
        json={"name": "Quad Station 1", "location": "Engineering Quad East", "campus_location_id": loc_id},
        headers=headers,
    )
    assert res_wp.status_code == 201
    wp_id = res_wp.json()["id"]

    # Admin updates water point -> 200 OK
    res_wp_update = client.patch(
        f"/api/water-points/{wp_id}",
        json={"name": "Quad Station 1 (Renamed)"},
        headers=headers,
    )
    assert res_wp_update.status_code == 200
    assert res_wp_update.json()["name"] == "Quad Station 1 (Renamed)"
