from fastapi.testclient import TestClient
from app.core.config import settings
from app.models.water_point import WaterPoint
from app.models.report import IssueReport, ReportConfirmation, ReportStatus


def test_confirmations_storage_cap_and_threshold_flag(client: TestClient, db, monkeypatch):
    """
    BL-2.8: Verify that stored confirmation rows are capped at CONFIRMATIONS_MAX_STORED_PER_REPORT (5),
    while the report counter continues to increment and the API returns confirmations_capped=True.
    """
    monkeypatch.setattr(settings, "REPORT_RATE_LIMIT_ENABLED", False)

    wp = WaterPoint(name="Station Alpha", location="Ground Floor East")
    db.add(wp)
    db.commit()
    db.refresh(wp)

    report = IssueReport(
        water_point_id=wp.id,
        description="Low water pressure",
        status=ReportStatus.REPORTED_UNAVAILABLE.value,
        confirmation_count=0,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    # 1. First 4 confirmations from distinct participants
    for i in range(1, 5):
        cookie = {settings.PARTICIPANT_COOKIE_NAME: f"participant_token_cap_test_{i:02d}_1234567890123"}
        res = client.post(
            f"/api/reports/{report.id}/confirm",
            cookies=cookie,
            headers={"Origin": "http://localhost:5173"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["confirmation_count"] == i
        assert data["confirmations_capped"] is False

    # Stored rows in DB should be 4
    assert db.query(ReportConfirmation).filter_by(report_id=report.id).count() == 4

    # 2. 5th confirmation reaches the threshold
    cookie_5 = {settings.PARTICIPANT_COOKIE_NAME: "participant_token_cap_test_05_1234567890123"}
    res_5 = client.post(
        f"/api/reports/{report.id}/confirm",
        cookies=cookie_5,
        headers={"Origin": "http://localhost:5173"},
    )
    assert res_5.status_code == 200
    assert res_5.json()["confirmation_count"] == 5
    assert res_5.json()["confirmations_capped"] is True
    assert db.query(ReportConfirmation).filter_by(report_id=report.id).count() == 5

    # 3. 6th confirmation from 6th distinct participant increments count but caps DB storage at 5
    cookie_6 = {settings.PARTICIPANT_COOKIE_NAME: "participant_token_cap_test_06_1234567890123"}
    res_6 = client.post(
        f"/api/reports/{report.id}/confirm",
        cookies=cookie_6,
        headers={"Origin": "http://localhost:5173"},
    )
    assert res_6.status_code == 200
    data_6 = res_6.json()
    assert data_6["confirmation_count"] == 6
    assert data_6["confirmations_capped"] is True

    # Critical check: rows in report_confirmations remains capped at 5!
    assert db.query(ReportConfirmation).filter_by(report_id=report.id).count() == 5

    # Public report endpoint also reflects capped flag
    res_pub = client.get(f"/api/reports?water_point_id={wp.id}")
    assert res_pub.status_code == 200
    pub_reports = res_pub.json()
    assert len(pub_reports) == 1
    assert pub_reports[0]["confirmation_count"] == 6
    assert pub_reports[0]["confirmations_capped"] is True
