import pytest
from fastapi.testclient import TestClient
from app.core.config import settings
from app.core.rate_limit import report_rate_limiter
from app.models.water_point import WaterPoint


@pytest.fixture(autouse=True)
def reset_limiters():
    report_rate_limiter.reset()
    yield
    report_rate_limiter.reset()


def test_two_cookies_behind_one_ip_not_blocked(client: TestClient, db, monkeypatch):
    """
    BL-1.3b: Test that multi-tier rate limiting enforces per-participant limits
    without blocking other participants sharing the same IP address (e.g. campus Wi-Fi/NAT).
    """
    # Create multiple water points so reports don't trigger duplicate active report rules
    water_points = []
    for i in range(10):
        wp = WaterPoint(name=f"Station {i}", location=f"Wing {i}")
        db.add(wp)
    db.commit()
    for wp in water_points:
        db.refresh(wp)

    # Configure per-participant limit to 2, and shared IP limit to 10
    monkeypatch.setattr(settings, "REPORT_RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(settings, "REPORT_PARTICIPANT_MAX_REQUESTS", 2)
    monkeypatch.setattr(settings, "REPORT_PARTICIPANT_WINDOW_SECONDS", 60)
    monkeypatch.setattr(settings, "REPORT_IP_MAX_REQUESTS", 10)
    monkeypatch.setattr(settings, "REPORT_IP_WINDOW_SECONDS", 60)

    cookie_a = {"wh_participant": "participant_token_alpha_12345678901234567890"}
    cookie_b = {"wh_participant": "participant_token_bravo_12345678901234567890"}

    # Participant A submits report 1 -> 201
    res_a1 = client.post("/api/reports", json={"water_point_id": 1, "description": "Leak on 1"}, cookies=cookie_a)
    assert res_a1.status_code == 201

    # Participant A submits report 2 -> 201
    res_a2 = client.post("/api/reports", json={"water_point_id": 2, "description": "Leak on 2"}, cookies=cookie_a)
    assert res_a2.status_code == 201

    # Participant A submits report 3 -> 429 (Participant limit reached)
    res_a3 = client.post("/api/reports", json={"water_point_id": 3, "description": "Leak on 3"}, cookies=cookie_a)
    assert res_a3.status_code == 429
    assert "browser" in res_a3.json()["detail"].lower()

    # Participant B (SAME IP address!) submits report 1 -> 201 (NOT blocked by Participant A!)
    res_b1 = client.post("/api/reports", json={"water_point_id": 4, "description": "Leak on 4"}, cookies=cookie_b)
    assert res_b1.status_code == 201, f"Participant B was unexpectedly blocked: {res_b1.text}"

    # Participant B submits report 2 -> 201
    res_b2 = client.post("/api/reports", json={"water_point_id": 5, "description": "Leak on 5"}, cookies=cookie_b)
    assert res_b2.status_code == 201

    # Participant B submits report 3 -> 429 (Participant B limit reached)
    res_b3 = client.post("/api/reports", json={"water_point_id": 6, "description": "Leak on 6"}, cookies=cookie_b)
    assert res_b3.status_code == 429
    assert "browser" in res_b3.json()["detail"].lower()
