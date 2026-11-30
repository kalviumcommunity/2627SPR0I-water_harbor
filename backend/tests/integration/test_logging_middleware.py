import json
import logging
import pytest
from fastapi.testclient import TestClient


def test_logging_middleware_attaches_request_id(client: TestClient):
    # Auto-generate request ID
    res = client.get("/health")
    assert res.status_code == 200
    req_id = res.headers.get("X-Request-ID")
    assert req_id is not None
    assert len(req_id) >= 8


def test_logging_middleware_propagates_client_request_id(client: TestClient):
    custom_id = "test-custom-req-id-12345"
    res = client.get("/health", headers={"X-Request-ID": custom_id})
    assert res.status_code == 200
    assert res.headers.get("X-Request-ID") == custom_id


def test_logging_middleware_emits_structured_json(client: TestClient, caplog: pytest.LogCaptureFixture):
    with caplog.at_level(logging.INFO, logger="water_harbor.access"):
        res = client.get("/health", headers={"X-Request-ID": "struct-log-test-999"})
        assert res.status_code == 200

    matching = [rec for rec in caplog.records if rec.name == "water_harbor.access"]
    assert len(matching) >= 1
    last_log = matching[-1].message
    data = json.loads(last_log)

    assert data["request_id"] == "struct-log-test-999"
    assert data["method"] == "GET"
    assert data["path"] == "/health"
    assert data["status_code"] == 200
    assert "duration_ms" in data
    assert "client_ip" in data
    assert "timestamp" in data

    # Ensure no credential or authorization values leaked in logs
    for key in ("password", "access_key", "authorization", "csrf"):
        assert key not in data
