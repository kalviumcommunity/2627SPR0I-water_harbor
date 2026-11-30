import concurrent.futures
import time
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock
import pytest
from sqlalchemy import select
from app.core.rate_limit import PostgresRateLimiter
from app.models.rate_limit import RateLimitCounter


@pytest.fixture(autouse=True)
def clean_rate_limit_table(db):
    db.query(RateLimitCounter).delete()
    db.commit()
    yield
    db.query(RateLimitCounter).delete()
    db.commit()


def test_postgres_rate_limiter_basic_and_threshold(db):
    limiter = PostgresRateLimiter(fail_open=True)
    key = "test_key_basic"

    # Allow up to 3 requests in a 60 second window
    allowed1, retry1 = limiter.check_and_record(key, max_requests=3, window_seconds=60, db=db)
    assert allowed1 is True
    assert retry1 == 0

    allowed2, retry2 = limiter.check_and_record(key, max_requests=3, window_seconds=60, db=db)
    assert allowed2 is True
    assert retry2 == 0

    allowed3, retry3 = limiter.check_and_record(key, max_requests=3, window_seconds=60, db=db)
    assert allowed3 is True
    assert retry3 == 0

    # 4th request exceeds threshold
    allowed4, retry4 = limiter.check_and_record(key, max_requests=3, window_seconds=60, db=db)
    assert allowed4 is False
    assert retry4 > 0

    # Verify counter in database is 4
    row = db.query(RateLimitCounter).filter_by(key=key).first()
    assert row is not None
    assert row.count == 4


def test_postgres_rate_limiter_atomic_concurrency():
    limiter = PostgresRateLimiter(fail_open=True)
    key = "test_key_concurrency"
    num_threads = 10

    def worker():
        # Each thread uses SessionLocal internally
        return limiter.check_and_record(key, max_requests=100, window_seconds=60)

    with concurrent.futures.ThreadPoolExecutor(max_workers=num_threads) as executor:
        results = list(executor.map(lambda _: worker(), range(num_threads)))

    assert all(allowed for allowed, _ in results)

    # Check that atomic upsert counted all 10 hits without race conditions
    limiter_verify = PostgresRateLimiter()
    from app.db.session import SessionLocal
    with SessionLocal() as session:
        row = session.query(RateLimitCounter).filter_by(key=key).first()
        assert row is not None
        assert row.count == num_threads


def test_postgres_rate_limiter_fail_open_on_db_error():
    limiter = PostgresRateLimiter(fail_open=True)
    mock_db = MagicMock()
    mock_db.execute.side_effect = Exception("Database connection failure")

    allowed, retry_after = limiter.check_and_record("fail_open_key", max_requests=5, window_seconds=60, db=mock_db)
    assert allowed is True
    assert retry_after == 0


def test_postgres_rate_limiter_fail_closed_on_db_error():
    limiter = PostgresRateLimiter(fail_open=False)
    mock_db = MagicMock()
    mock_db.execute.side_effect = Exception("Database connection failure")

    allowed, retry_after = limiter.check_and_record("fail_closed_key", max_requests=5, window_seconds=60, db=mock_db)
    assert allowed is False
    assert retry_after > 0


def test_postgres_rate_limiter_purge_expired(db):
    limiter = PostgresRateLimiter()
    old_time = datetime.now(timezone.utc) - timedelta(hours=2)
    old_entry = RateLimitCounter(key="old_expired_key", window_start=old_time, count=10)
    db.add(old_entry)
    db.commit()

    assert db.query(RateLimitCounter).filter_by(key="old_expired_key").count() == 1

    # Trigger purge
    limiter._purge_expired(db, cutoff_epoch=(datetime.now(timezone.utc) - timedelta(hours=1)).timestamp())

    assert db.query(RateLimitCounter).filter_by(key="old_expired_key").count() == 0
