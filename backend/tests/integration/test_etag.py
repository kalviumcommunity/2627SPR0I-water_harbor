import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.models.water_point import WaterPoint


def test_water_points_list_etag_and_304(client: TestClient, db: Session):
    wp = WaterPoint(name="ETag Test Point 1", location="Quad 1", is_active=True)
    db.add(wp)
    db.commit()
    db.refresh(wp)

    # First request: should return 200 with ETag header
    res1 = client.get("/api/water-points")
    assert res1.status_code == 200
    etag = res1.headers.get("ETag")
    assert etag is not None
    assert len(etag) > 0

    # Second request with matching If-None-Match: should return 304 Not Modified
    res2 = client.get("/api/water-points", headers={"If-None-Match": etag})
    assert res2.status_code == 304
    assert res2.text == ""

    # Test weak candidate: W/<etag>
    res_weak = client.get("/api/water-points", headers={"If-None-Match": f"W/{etag}"})
    assert res_weak.status_code == 304

    # Test wildcard candidate: *
    res_wildcard = client.get("/api/water-points", headers={"If-None-Match": "*"})
    assert res_wildcard.status_code == 304

    # Test mismatched If-None-Match: should return 200
    res_mismatch = client.get("/api/water-points", headers={"If-None-Match": '"different-hash-123"'})
    assert res_mismatch.status_code == 200


def test_water_point_detail_etag_and_invalidation(client: TestClient, db: Session):
    wp = WaterPoint(name="ETag Detail Point", location="Quad 2", is_active=True)
    db.add(wp)
    db.commit()
    db.refresh(wp)

    # Initial GET /api/water-points/{id}
    res1 = client.get(f"/api/water-points/{wp.id}")
    assert res1.status_code == 200
    etag1 = res1.headers.get("ETag")
    assert etag1 is not None

    # Matching If-None-Match returns 304
    res2 = client.get(f"/api/water-points/{wp.id}", headers={"If-None-Match": etag1})
    assert res2.status_code == 304

    # Mutate the water point in the database
    wp.name = "ETag Detail Point Renamed"
    db.commit()
    db.refresh(wp)

    # Request with old ETag should now return 200 with new data and new ETag
    res3 = client.get(f"/api/water-points/{wp.id}", headers={"If-None-Match": etag1})
    assert res3.status_code == 200
    etag3 = res3.headers.get("ETag")
    assert etag3 != etag1
    assert res3.json()["name"] == "ETag Detail Point Renamed"
