import logging
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from app.database import get_db
from app.main import app


def test_health_liveness_endpoint(client: TestClient):
    """GET /health returns healthy liveness state."""
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "healthy"}


def test_health_db_connected(client: TestClient):
    """GET /health/db succeeds when database is operational."""
    res = client.get("/health/db")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"


def test_health_db_operational_error_sanitization(caplog):
    """
    BL-1.6: When database connectivity encounters OperationalError,
    the endpoint returns HTTP 503 with a generic message and NO internal exception text.
    The error is logged server-side.
    """
    sensitive_detail = "FATAL: password authentication failed for user 'gowrish' (internal secret connection string)"

    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise OperationalError("SELECT 1", {}, Exception(sensitive_detail))

    def broken_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = broken_db
    try:
        with caplog.at_level(logging.ERROR):
            with TestClient(app) as test_client:
                res = test_client.get("/health/db")
                assert res.status_code == 503
                data = res.json()
                # Must return generic message
                assert data["detail"] == "Database connectivity check failed"
                # Internal exception details must NEVER leak in response body
                assert sensitive_detail not in str(data)
                assert "password" not in str(data).lower()
                assert "SELECT 1" not in str(data)

                # Server-side log must capture the error
                assert any("Database operational error during health check" in record.message for record in caplog.records)
    finally:
        app.dependency_overrides.clear()


def test_ready_endpoint_success(client: TestClient):
    """GET /ready succeeds when database is reachable and migrations match head."""
    res = client.get("/ready")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ready"
    assert data["database"] == "connected"
    assert data["migration"] == "up-to-date"
    assert data["revision"] is not None


def test_ready_endpoint_database_failure():
    """GET /ready returns 503 when database connectivity fails."""
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise Exception("Connection refused")

    def broken_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = broken_db
    try:
        with TestClient(app) as test_client:
            res = test_client.get("/ready")
            assert res.status_code == 503
            assert "Database connectivity check failed" in res.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_ready_endpoint_migration_mismatch_failure(monkeypatch):
    """GET /ready returns 503 when database migration revision does not match head."""
    from app.routers import health

    # Simulate database being on an older revision
    monkeypatch.setattr(
        health,
        "check_database_migration_head",
        lambda db: (False, "outdated_rev_123", "expected_head_456"),
    )

    with TestClient(app) as test_client:
        res = test_client.get("/ready")
        assert res.status_code == 503
        data = res.json()
        assert "Database migration not ready" in data["detail"]
        assert "outdated_rev_123" in data["detail"]
        assert "expected_head_456" in data["detail"]
