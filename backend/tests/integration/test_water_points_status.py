from fastapi.testclient import TestClient
from app.models.water_point import WaterPoint
from app.models.report import IssueReport, ReportStatus


def test_water_point_sql_computed_status(client: TestClient, db):
    """
    BL-1.1: Verify SQL DISTINCT ON computation of current_status in GET /api/water-points.
    """
    wp1 = WaterPoint(name="Clean Station", location="North Wing", is_active=True)
    wp2 = WaterPoint(name="Broken Station", location="South Wing", is_active=True)
    wp3 = WaterPoint(name="Repaired Station", location="West Wing", is_active=True)
    db.add_all([wp1, wp2, wp3])
    db.commit()
    for w in (wp1, wp2, wp3):
        db.refresh(w)

    # wp1: No reports -> no_recent_report (PRD: never "working" or "operational")
    # wp2: Unresolved report -> reported_unavailable
    rep2 = IssueReport(
        water_point_id=wp2.id,
        description="Water is cloudy",
        status=ReportStatus.REPORTED_UNAVAILABLE.value,
    )
    # wp3: Resolved report -> staff_confirmed_resolved
    rep3 = IssueReport(
        water_point_id=wp3.id,
        description="Filter replaced",
        status=ReportStatus.STAFF_CONFIRMED_RESOLVED.value,
    )
    db.add_all([rep2, rep3])
    db.commit()
    db.refresh(rep2)
    db.refresh(rep3)

    res = client.get("/api/water-points")
    assert res.status_code == 200
    items = {item["id"]: item for item in res.json()}

    assert items[wp1.id]["current_status"] == "no_recent_report"
    assert items[wp1.id]["active_report_id"] is None

    assert items[wp2.id]["current_status"] == "reported_unavailable"
    assert items[wp2.id]["active_report_id"] == rep2.id

    assert items[wp3.id]["current_status"] == "staff_confirmed_resolved"
    assert items[wp3.id]["active_report_id"] is None

    # Verify single item GET endpoint also returns current_status
    res_single = client.get(f"/api/water-points/{wp2.id}")
    assert res_single.status_code == 200
    assert res_single.json()["current_status"] == "reported_unavailable"
    assert res_single.json()["active_report_id"] == rep2.id
