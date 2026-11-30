import concurrent.futures
import threading
import pytest
from fastapi.testclient import TestClient
from app.database import get_db
from app.main import app
from tests.conftest import TestingSessionLocal


def test_concurrent_resolve_race_condition(
    client: TestClient, db, active_staff, staff_auth
):
    """
    Race test verifying atomic resolve concurrency protection:
    Two concurrent requests attempting to resolve the same claimed report.
    Exactly one request must succeed (200 OK) and the other must receive
    a 409 Conflict.
    """
    # 1. Create a water point
    wp_res = client.post(
        "/api/water-points",
        json={"name": "Science Block Level 1", "location": "West Hallway"},
        headers=staff_auth["headers"],
    )
    assert wp_res.status_code == 201
    wp_id = wp_res.json()["id"]

    # 2. Student submits report
    rep_res = client.post(
        "/api/reports",
        json={"water_point_id": wp_id, "description": "Filter replacement needed"},
    )
    assert rep_res.status_code == 201
    report_id = rep_res.json()["id"]

    # 3. Staff claims the report
    claim_res = client.post(
        f"/api/reports/{report_id}/claim",
        headers=staff_auth["headers"],
    )
    assert claim_res.status_code == 200

    # Ensure each concurrent request gets its own DB session
    def session_override():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = session_override

    barrier = threading.Barrier(2)

    def attempt_resolve(notes: str):
        barrier.wait()
        with TestClient(app, cookies=client.cookies) as local_client:
            return local_client.post(
                f"/api/reports/{report_id}/resolve",
                headers=staff_auth["headers"],
                json={"resolution_notes": notes},
            )

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        f1 = executor.submit(attempt_resolve, "Resolved by worker 1")
        f2 = executor.submit(attempt_resolve, "Resolved by worker 2")
        res1 = f1.result()
        res2 = f2.result()

    status_codes = sorted([res1.status_code, res2.status_code])
    assert status_codes == [200, 409], f"Expected [200, 409] but got {status_codes}. Details: res1={res1.text}, res2={res2.text}"
