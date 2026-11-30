import pytest
from sqlalchemy.orm import Session
from tests.concurrency_harness import ConcurrencyHarness


def test_concurrency_harness_session_execution(concurrency_harness: ConcurrencyHarness):
    def worker(worker_idx: int, session: Session):
        assert session is not None
        return worker_idx * 10

    results = concurrency_harness.run_parallel(worker, num_workers=4)
    assert len(results) == 4
    for i, res in enumerate(results):
        assert res.is_success
        assert res.value == i * 10


def test_concurrency_harness_error_capture(concurrency_harness: ConcurrencyHarness):
    def worker_with_error(worker_idx: int, session: Session):
        if worker_idx == 2:
            raise ValueError("Injected worker failure")
        return worker_idx

    results = concurrency_harness.run_parallel(worker_with_error, num_workers=4)
    assert len(results) == 4
    assert results[0].is_success and results[0].value == 0
    assert results[1].is_success and results[1].value == 1
    assert not results[2].is_success and isinstance(results[2].error, ValueError)
    assert results[3].is_success and results[3].value == 3
