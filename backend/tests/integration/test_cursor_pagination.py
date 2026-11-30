from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.models.report import IssueReport, ReportStatus
from app.models.water_point import WaterPoint


def test_cursor_pagination_envelope(client: TestClient, db: Session):
    wp = WaterPoint(name="Cursor WP 1", location="Engineering Hall", is_active=True)
    db.add(wp)
    db.commit()
    db.refresh(wp)

    now = datetime.now(timezone.utc)
    created_ids = []
    # Create 7 reports with decreasing timestamps
    for i in range(7):
        rep = IssueReport(
            water_point_id=wp.id,
            description=f"Issue report {i}",
            status=ReportStatus.STAFF_CONFIRMED_RESOLVED.value,
            reported_at=now - timedelta(minutes=i * 10),
        )
        db.add(rep)
        db.commit()
        db.refresh(rep)
        created_ids.append(rep.id)

    # Page 1 (limit 3, envelope)
    res1 = client.get(f"/api/reports?water_point_id={wp.id}&limit=3&envelope=true")
    assert res1.status_code == 200
    p1 = res1.json()
    assert len(p1["items"]) == 3
    assert p1["has_more"] is True
    assert p1["next_cursor"] is not None
    assert [r["id"] for r in p1["items"]] == created_ids[:3]

    # Page 2 (limit 3, cursor from page 1)
    res2 = client.get(
        f"/api/reports?water_point_id={wp.id}&limit=3&envelope=true&cursor={p1['next_cursor']}"
    )
    assert res2.status_code == 200
    p2 = res2.json()
    assert len(p2["items"]) == 3
    assert p2["has_more"] is True
    assert p2["next_cursor"] is not None
    assert [r["id"] for r in p2["items"]] == created_ids[3:6]

    # Page 3 (limit 3, cursor from page 2)
    res3 = client.get(
        f"/api/reports?water_point_id={wp.id}&limit=3&envelope=true&cursor={p2['next_cursor']}"
    )
    assert res3.status_code == 200
    p3 = res3.json()
    assert len(p3["items"]) == 1
    assert p3["has_more"] is False
    assert p3["next_cursor"] is None
    assert [r["id"] for r in p3["items"]] == [created_ids[6]]


def test_cursor_pagination_headers_and_tiebreaker(client: TestClient, db: Session):
    wp = WaterPoint(name="Cursor WP Tie", location="Science Wing", is_active=True)
    db.add(wp)
    db.commit()
    db.refresh(wp)

    fixed_time = datetime(2026, 11, 30, 8, 0, 0, tzinfo=timezone.utc)
    rep1 = IssueReport(
        water_point_id=wp.id,
        description="Same time 1",
        status=ReportStatus.STAFF_CONFIRMED_RESOLVED.value,
        reported_at=fixed_time,
    )
    rep2 = IssueReport(
        water_point_id=wp.id,
        description="Same time 2",
        status=ReportStatus.STAFF_CONFIRMED_RESOLVED.value,
        reported_at=fixed_time,
    )
    db.add_all([rep1, rep2])
    db.commit()
    db.refresh(rep1)
    db.refresh(rep2)

    # Expect order by ID desc when timestamps match
    first_id = max(rep1.id, rep2.id)
    second_id = min(rep1.id, rep2.id)

    # Page 1 with limit 1 without envelope: returns list, headers contain next cursor
    res1 = client.get(f"/api/reports?water_point_id={wp.id}&limit=1")
    assert res1.status_code == 200
    items1 = res1.json()
    assert isinstance(items1, list)
    assert len(items1) == 1
    assert items1[0]["id"] == first_id
    assert res1.headers.get("X-Has-More") == "true"
    cursor = res1.headers.get("X-Next-Cursor")
    assert cursor is not None

    # Page 2 using cursor
    res2 = client.get(f"/api/reports?water_point_id={wp.id}&limit=1&cursor={cursor}")
    assert res2.status_code == 200
    items2 = res2.json()
    assert isinstance(items2, list)
    assert len(items2) == 1
    assert items2[0]["id"] == second_id
    assert res2.headers.get("X-Has-More") == "false"


def test_backward_compatible_offset_pagination(client: TestClient, db: Session):
    wp = WaterPoint(name="Cursor Offset WP", location="Library", is_active=True)
    db.add(wp)
    db.commit()
    db.refresh(wp)

    for i in range(4):
        db.add(
            IssueReport(
                water_point_id=wp.id,
                description=f"Offset item {i}",
                status=ReportStatus.STAFF_CONFIRMED_RESOLVED.value,
            )
        )
    db.commit()

    res = client.get(f"/api/reports?water_point_id={wp.id}&skip=1&limit=2")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) == 2


def test_invalid_cursor_returns_400(client: TestClient):
    res = client.get("/api/reports?cursor=invalid_cursor_value")
    assert res.status_code == 400
    assert "Invalid cursor format" in res.json()["detail"]
