from unittest.mock import Mock
import pytest
from fastapi import HTTPException
from app.core.config import settings
from app.core.rate_limit import (
    enforce_login_rate_limit,
    get_client_ip,
    staff_login_rate_limiter,
)


def make_mock_request(client_host: str, forwarded_for: str = None):
    request = Mock()
    request.client.host = client_host
    headers = {}
    if forwarded_for is not None:
        headers["X-Forwarded-For"] = forwarded_for
    request.headers = headers
    return request


def test_spoofed_headers_ignored_when_trusted_proxy_count_is_zero(monkeypatch):
    """
    BL-1.3a: When TRUSTED_PROXY_COUNT is 0 (default), all X-Forwarded-For headers
    are ignored and the direct socket peer IP is returned.
    """
    monkeypatch.setattr(settings, "TRUSTED_PROXY_COUNT", 0)
    monkeypatch.setattr(settings, "TRUSTED_PROXY_IPS", [])

    req = make_mock_request(
        client_host="192.168.1.100",
        forwarded_for="203.0.113.195, 10.0.0.1, 1.2.3.4",
    )
    resolved_ip = get_client_ip(req)
    assert resolved_ip == "192.168.1.100"


def test_single_trusted_proxy_hop(monkeypatch):
    """
    BL-1.3a: With TRUSTED_PROXY_COUNT=1 (e.g. reverse proxy like Nginx or Render ingress),
    the rightmost IP in X-Forwarded-For is trusted as the client IP, ignoring prepended spoofed IPs.
    """
    monkeypatch.setattr(settings, "TRUSTED_PROXY_COUNT", 1)

    # Clean single hop
    req1 = make_mock_request(
        client_host="10.0.0.2",
        forwarded_for="198.51.100.22",
    )
    assert get_client_ip(req1) == "198.51.100.22"

    # Spoofed multi-hop: attacker injected "fake_ip", reverse proxy appended real IP "198.51.100.22"
    req2 = make_mock_request(
        client_host="10.0.0.2",
        forwarded_for="fake_spoofed_ip, 198.51.100.22",
    )
    assert get_client_ip(req2) == "198.51.100.22"


def test_multi_trusted_proxy_hops(monkeypatch):
    """
    BL-1.3a: With TRUSTED_PROXY_COUNT=2 (e.g. Cloudflare -> Nginx -> FastAPI),
    the IP 2 hops from the right is trusted.
    """
    monkeypatch.setattr(settings, "TRUSTED_PROXY_COUNT", 2)

    req = make_mock_request(
        client_host="127.0.0.1",
        forwarded_for="attacker_spoof_ip, real_client_ip, cloudflare_proxy_ip",
    )
    assert get_client_ip(req) == "real_client_ip"


def test_login_rate_limit_configurable(monkeypatch):
    """
    BL-1.3a: Staff login rate limit respects LOGIN_RATE_LIMIT_MAX_REQUESTS
    and LOGIN_RATE_LIMIT_WINDOW_SECONDS from config.
    """
    monkeypatch.setattr(settings, "LOGIN_RATE_LIMIT_MAX_REQUESTS", 3)
    monkeypatch.setattr(settings, "LOGIN_RATE_LIMIT_WINDOW_SECONDS", 60)
    monkeypatch.setattr(settings, "TRUSTED_PROXY_COUNT", 0)

    staff_login_rate_limiter.reset()
    req = make_mock_request(client_host="10.10.10.10")

    # First 3 attempts succeed
    for _ in range(3):
        enforce_login_rate_limit(req)

    # 4th attempt must be rejected with 429 Too Many Requests
    with pytest.raises(HTTPException) as excinfo:
        enforce_login_rate_limit(req)

    assert excinfo.value.status_code == 429
    assert "Too many staff login attempts" in excinfo.value.detail
    assert "Retry-After" in excinfo.value.headers
