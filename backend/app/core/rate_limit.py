"""
Configurable in-memory IP rate limiting for anonymous student report submission
and staff authentication protection.

Note on Architecture:
The rate limiter uses an in-memory sliding window keyed by client IP or action key.
For multi-instance / scaled production deployments, replace this in-memory store
with a distributed store such as Redis or a PostgreSQL-backed token bucket.
"""
import math
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple

from fastapi import HTTPException, Request, status

from app.core.config import settings
from app.core.participant import get_or_issue_participant


def get_client_ip(request: Request) -> str:
    """
    Resolve client IP safely respecting TRUSTED_PROXY_COUNT.
    If TRUSTED_PROXY_COUNT is 0 (default), all forwarded headers (X-Forwarded-For)
    are ignored and the direct socket peer IP is returned, preventing header spoofing.
    If TRUSTED_PROXY_COUNT > 0, the client IP is derived from the X-Forwarded-For
    header taking only that many trusted proxy hops from the right.
    """
    client_host = request.client.host if request.client and request.client.host else "unknown"

    proxy_count = getattr(settings, "TRUSTED_PROXY_COUNT", 0)
    if proxy_count > 0:
        forwarded_for = request.headers.get("X-Forwarded-For", "")
        if forwarded_for:
            hops = [hop.strip() for hop in forwarded_for.split(",") if hop.strip()]
            if hops:
                target_idx = -min(proxy_count, len(hops))
                return hops[target_idx]

    trusted_proxies = set(getattr(settings, "TRUSTED_PROXY_IPS", []))
    if client_host in trusted_proxies:
        forwarded_for = request.headers.get("X-Forwarded-For", "")
        if forwarded_for:
            hops = [hop.strip() for hop in forwarded_for.split(",") if hop.strip()]
            for hop in reversed(hops):
                if hop not in trusted_proxies:
                    return hop
            if hops:
                return hops[0]

    return client_host


class SlidingWindowRateLimiter:
    """
    Thread-safe sliding window rate limiter keyed by identifier.
    Periodically purges inactive buckets to prevent unbounded memory growth.
    """

    def __init__(self, cleanup_interval_seconds: int = 300) -> None:
        self._lock = threading.Lock()
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._cleanup_interval = cleanup_interval_seconds
        self._last_cleanup = time.monotonic()

    def check_and_record(
        self,
        key: str,
        max_requests: int,
        window_seconds: int,
        now: float = None,
    ) -> Tuple[bool, int]:
        current_time = time.monotonic() if now is None else now
        cutoff = current_time - window_seconds

        with self._lock:
            # Periodic cleanup of idle keys to prevent memory leak
            if current_time - self._last_cleanup > self._cleanup_interval:
                self._purge_stale_buckets(current_time)
                self._last_cleanup = current_time

            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= max_requests:
                oldest = bucket[0]
                retry_after = max(1, math.ceil(oldest + window_seconds - current_time))
                return False, retry_after

            bucket.append(current_time)
            return True, 0

    def _purge_stale_buckets(self, current_time: float) -> None:
        """Purge buckets that have no entries in the last 10 minutes."""
        stale_cutoff = current_time - 600
        keys_to_remove = []
        for key, bucket in self._buckets.items():
            while bucket and bucket[0] <= stale_cutoff:
                bucket.popleft()
            if not bucket:
                keys_to_remove.append(key)
        for key in keys_to_remove:
            del self._buckets[key]

    def reset(self) -> None:
        """Clear all recorded rate-limit state."""
        with self._lock:
            self._buckets.clear()


class ReportMultiTierRateLimiter:
    """Wrapper coordinating multi-tier report rate limiters and providing reset."""
    def __init__(self):
        self.participant_limiter = SlidingWindowRateLimiter()
        self.ip_limiter = SlidingWindowRateLimiter()

    def reset(self) -> None:
        self.participant_limiter.reset()
        self.ip_limiter.reset()


report_rate_limiter = ReportMultiTierRateLimiter()
report_participant_rate_limiter = report_rate_limiter.participant_limiter
report_ip_rate_limiter = report_rate_limiter.ip_limiter
staff_login_rate_limiter = SlidingWindowRateLimiter()
confirmation_rate_limiter = SlidingWindowRateLimiter()


def enforce_confirmation_rate_limit(request: Request) -> None:
    """
    FastAPI dependency limiting anonymous "I've noticed this too" confirmations
    per client IP. The IP is used only as an in-memory key and is never stored.
    """
    if not settings.REPORT_RATE_LIMIT_ENABLED:
        return

    client_ip = get_client_ip(request)
    allowed, retry_after = confirmation_rate_limiter.check_and_record(
        key=f"confirm:{client_ip}",
        max_requests=settings.CONFIRMATION_RATE_LIMIT_MAX_REQUESTS,
        window_seconds=settings.CONFIRMATION_RATE_LIMIT_WINDOW_SECONDS,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many confirmations from this connection. Please wait before trying again.",
            headers={"Retry-After": str(retry_after)},
        )


def enforce_report_rate_limit(request: Request) -> None:
    """
    BL-1.3b: Multi-tier rate limiting for report submissions:
    1. Per-participant cookie limit (prevents individual runaway submissions).
    2. Generous per-IP limit (allows multiple students behind campus NAT without blocking each other).
    """
    if not settings.REPORT_RATE_LIMIT_ENABLED:
        return

    # 1. Enforce Per-Participant Cookie Limit
    token, is_new = get_or_issue_participant(request)
    request.state.participant_token = token
    request.state.participant_is_new = is_new

    participant_limit = getattr(
        settings, "REPORT_PARTICIPANT_MAX_REQUESTS", settings.REPORT_RATE_LIMIT_MAX_REQUESTS
    )
    participant_window = getattr(
        settings, "REPORT_PARTICIPANT_WINDOW_SECONDS", settings.REPORT_RATE_LIMIT_WINDOW_SECONDS
    )

    allowed, retry_after = report_participant_rate_limiter.check_and_record(
        key=f"report_part:{token}",
        max_requests=participant_limit,
        window_seconds=participant_window,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many issue reports submitted from this browser. Please wait before trying again.",
            headers={"Retry-After": str(retry_after)},
        )

    # 2. Enforce Generous Per-IP Limit (for campus Wi-Fi / NAT)
    client_ip = get_client_ip(request)
    ip_limit = getattr(settings, "REPORT_IP_MAX_REQUESTS", 50)
    ip_window = getattr(settings, "REPORT_IP_WINDOW_SECONDS", 60)

    allowed_ip, retry_after_ip = report_ip_rate_limiter.check_and_record(
        key=f"report_ip:{client_ip}",
        max_requests=ip_limit,
        window_seconds=ip_window,
    )
    if not allowed_ip:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many issue reports submitted from this connection. Please wait before trying again.",
            headers={"Retry-After": str(retry_after_ip)},
        )


def enforce_login_rate_limit(request: Request) -> None:
    """
    Protect staff login against brute-force key attempts.
    Configurable via LOGIN_RATE_LIMIT_MAX_REQUESTS and LOGIN_RATE_LIMIT_WINDOW_SECONDS.
    """
    client_ip = get_client_ip(request)
    allowed, retry_after = staff_login_rate_limiter.check_and_record(
        key=f"login:{client_ip}",
        max_requests=settings.LOGIN_RATE_LIMIT_MAX_REQUESTS,
        window_seconds=settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many staff login attempts from this connection. Please wait before trying again.",
            headers={"Retry-After": str(retry_after)},
        )
