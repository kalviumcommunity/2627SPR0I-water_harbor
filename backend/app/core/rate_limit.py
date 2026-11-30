"""
Configurable in-memory IP rate limiting for anonymous student report submission
and staff authentication protection.

Note on Architecture:
The rate limiter uses an in-memory sliding window keyed by client IP or action key.
For multi-instance / scaled production deployments, replace this in-memory store
with a distributed store such as Redis or a PostgreSQL-backed token bucket.
"""
import logging
import math
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Deque, Dict, Optional, Tuple

from fastapi import HTTPException, Request, status
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.participant import get_or_issue_participant
from app.db.session import SessionLocal
from app.models.rate_limit import RateLimitCounter

logger = logging.getLogger(__name__)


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


class PostgresRateLimiter:
    """
    BL-2.1: PostgreSQL-backed distributed rate limiter.
    Uses atomic upsert (INSERT ... ON CONFLICT DO UPDATE) on rate_limit_counters table.
    Enforces fail-open policy for public reporting and fail-closed policy for staff authentication.
    """

    def __init__(self, fail_open: bool = True, cleanup_interval_seconds: int = 300) -> None:
        self.fail_open = fail_open
        self.cleanup_interval = cleanup_interval_seconds
        self._last_cleanup = 0.0
        self._lock = threading.Lock()

    def check_and_record(
        self,
        key: str,
        max_requests: int,
        window_seconds: int,
        now: Optional[float] = None,
        db: Optional[Session] = None,
    ) -> Tuple[bool, int]:
        current_time = time.time() if now is None else now
        window_start_epoch = math.floor(current_time / window_seconds) * window_seconds
        window_start = datetime.fromtimestamp(window_start_epoch, tz=timezone.utc)
        retry_after = max(1, math.ceil(window_start_epoch + window_seconds - current_time))

        session_to_close: Optional[Session] = None
        session = db
        if session is None:
            try:
                session = SessionLocal()
                session_to_close = session
            except Exception as e:
                logger.warning("Failed to acquire DB session for rate limiter: %s", e)
                if self.fail_open:
                    return True, 0
                return False, retry_after

        try:
            # Periodic background cleanup of expired counter windows
            with self._lock:
                if current_time - self._last_cleanup > self.cleanup_interval:
                    self._purge_expired(session, current_time - (window_seconds * 10))
                    self._last_cleanup = current_time

            dialect_name = session.bind.dialect.name if session.bind else "postgresql"
            if dialect_name == "sqlite":
                stmt = (
                    sqlite_insert(RateLimitCounter)
                    .values(key=key, window_start=window_start, count=1)
                    .on_conflict_do_update(
                        index_elements=["key", "window_start"],
                        set_={"count": RateLimitCounter.count + 1},
                    )
                    .returning(RateLimitCounter.count)
                )
            else:
                stmt = (
                    pg_insert(RateLimitCounter)
                    .values(key=key, window_start=window_start, count=1)
                    .on_conflict_do_update(
                        index_elements=["key", "window_start"],
                        set_={"count": RateLimitCounter.count + 1},
                    )
                    .returning(RateLimitCounter.count)
                )

            result = session.execute(stmt)
            count = result.scalar_one()
            session.commit()

            if count > max_requests:
                return False, retry_after
            return True, 0

        except Exception as e:
            logger.warning("PostgresRateLimiter check_and_record error for key %s: %s", key, e)
            try:
                session.rollback()
            except Exception:
                pass

            if self.fail_open:
                return True, 0
            return False, retry_after

        finally:
            if session_to_close is not None:
                try:
                    session_to_close.close()
                except Exception:
                    pass

    def _purge_expired(self, session: Session, cutoff_epoch: float) -> None:
        try:
            cutoff = datetime.fromtimestamp(cutoff_epoch, tz=timezone.utc)
            session.execute(
                delete(RateLimitCounter).where(RateLimitCounter.window_start < cutoff)
            )
            session.commit()
        except Exception as e:
            logger.warning("Failed to purge expired rate limit counters: %s", e)
            try:
                session.rollback()
            except Exception:
                pass

    def reset(self) -> None:
        """Clear all rate limit counters in the database."""
        try:
            with SessionLocal() as session:
                session.execute(delete(RateLimitCounter))
                session.commit()
        except Exception as e:
            logger.warning("Failed to reset rate limit counters: %s", e)


class SlidingWindowRateLimiter:
    """
    In-memory fallback sliding window rate limiter keyed by identifier.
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
        with self._lock:
            self._buckets.clear()


class ReportMultiTierRateLimiter:
    """Wrapper coordinating multi-tier report rate limiters and providing reset."""
    def __init__(self):
        self.participant_limiter = PostgresRateLimiter(fail_open=True)
        self.ip_limiter = PostgresRateLimiter(fail_open=True)

    def reset(self) -> None:
        self.participant_limiter.reset()
        self.ip_limiter.reset()


report_rate_limiter = ReportMultiTierRateLimiter()
report_participant_rate_limiter = report_rate_limiter.participant_limiter
report_ip_rate_limiter = report_rate_limiter.ip_limiter
staff_login_rate_limiter = PostgresRateLimiter(fail_open=False)
confirmation_rate_limiter = PostgresRateLimiter(fail_open=True)


def enforce_confirmation_rate_limit(request: Request) -> None:
    """
    FastAPI dependency limiting anonymous "I've noticed this too" confirmations
    per client IP. Distributed via PostgresRateLimiter (fail-open).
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
    Distributed via PostgresRateLimiter with fail-open resiliency.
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
    Distributed via PostgresRateLimiter with fail-closed security.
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
