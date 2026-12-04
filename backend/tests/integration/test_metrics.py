from fastapi.testclient import TestClient
from app.core.metrics import metrics_registry


def test_prometheus_metrics_endpoint(client: TestClient):
    # Perform requests to generate traffic
    res_health = client.get("/health")
    assert res_health.status_code == 200

    res_root = client.get("/")
    assert res_root.status_code == 200

    # Retrieve metrics
    res_metrics = client.get("/metrics")
    assert res_metrics.status_code == 200
    assert "text/plain" in res_metrics.headers.get("content-type", "")

    body = res_metrics.text

    # Verify Prometheus metric declarations
    assert "# HELP http_requests_total" in body
    assert "# TYPE http_requests_total counter" in body
    assert 'path="/health"' in body
    assert 'path="/"' in body

    # Verify duration metrics
    assert "# HELP http_request_duration_seconds" in body
    assert "http_request_duration_seconds_sum" in body
    assert "http_request_duration_seconds_count" in body

    # Verify rate limit metrics
    assert "# HELP http_rate_limit_exceeded_total" in body
    assert "http_rate_limit_exceeded_total" in body

    # Verify database connection pool gauges
    assert "# HELP db_pool_size" in body
    assert "db_pool_size" in body
    assert "# HELP db_pool_checked_in_connections" in body
    assert "db_pool_checked_in_connections" in body
    assert "# HELP db_pool_checked_out_connections" in body
    assert "db_pool_checked_out_connections" in body
    assert "# HELP db_pool_overflow" in body
    assert "db_pool_overflow" in body


def test_rate_limit_rejection_metrics(client: TestClient):
    # Record a rate limit metric
    metrics_registry.record_rate_limit("report_test_limiter")

    res = client.get("/metrics")
    assert res.status_code == 200
    assert 'http_rate_limit_exceeded_total{limiter="report_test_limiter"}' in res.text


def test_metrics_endpoint_returns_404_when_disabled(client: TestClient, monkeypatch):
    from app import main as app_main

    monkeypatch.setattr(app_main.settings, "ENABLE_METRICS", False)
    res = client.get("/metrics")
    assert res.status_code == 404


def test_metrics_disabled_by_default_in_production_and_can_be_explicitly_enabled():
    from app.core.config import Settings

    prod_default = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        SESSION_SECRET_KEY="S" * 48,
        PARTICIPANT_HASH_SECRET="P" * 48,
    )
    assert prod_default.ENABLE_METRICS is False

    prod_enabled = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        SESSION_SECRET_KEY="S" * 48,
        PARTICIPANT_HASH_SECRET="P" * 48,
        ENABLE_METRICS=True,
    )
    assert prod_enabled.ENABLE_METRICS is True

    dev_default = Settings(_env_file=None, ENVIRONMENT="development")
    assert dev_default.ENABLE_METRICS is True
