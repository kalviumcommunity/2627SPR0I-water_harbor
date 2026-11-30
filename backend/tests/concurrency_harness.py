import threading
from typing import Any, Callable, Dict, List, Optional
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from tests.conftest import TestingSessionLocal


class ConcurrencyWorkerResult:
    """Encapsulates the result or exception of an individual concurrent worker."""

    def __init__(self, index: int, value: Any = None, error: Optional[Exception] = None):
        self.index = index
        self.value = value
        self.error = error

    @property
    def is_success(self) -> bool:
        return self.error is None

    def __repr__(self) -> str:
        if self.is_success:
            return f"<Worker {self.index}: Success value={self.value!r}>"
        return f"<Worker {self.index}: Error {type(self.error).__name__}('{self.error}')>"


class ConcurrencyHarness:
    """
    BL-4.2 PostgreSQL concurrency test harness.
    Coordinates parallel workers with synchronized barriers, independent database
    sessions, and result aggregation for race condition testing.
    """

    def __init__(self, session_factory=TestingSessionLocal):
        self.session_factory = session_factory

    def run_parallel(
        self,
        worker_fn: Callable[[int, Session], Any],
        num_workers: int = 5,
        timeout: float = 10.0,
    ) -> List[ConcurrencyWorkerResult]:
        """
        Execute worker_fn across num_workers parallel threads.
        Workers synchronize on a barrier before starting to maximize race condition probability.
        Each worker receives its own isolated database Session.
        """
        barrier = threading.Barrier(num_workers)
        results: List[ConcurrencyWorkerResult] = []
        lock = threading.Lock()

        def _target(worker_idx: int):
            db = self.session_factory()
            try:
                barrier.wait(timeout=timeout)
                res = worker_fn(worker_idx, db)
                with lock:
                    results.append(ConcurrencyWorkerResult(worker_idx, value=res))
            except Exception as exc:
                with lock:
                    results.append(ConcurrencyWorkerResult(worker_idx, error=exc))
            finally:
                db.close()

        threads = [
            threading.Thread(target=_target, args=(i,), daemon=True)
            for i in range(num_workers)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=timeout)

        results.sort(key=lambda r: r.index)
        return results

    def run_parallel_clients(
        self,
        client_fn: Callable[[int, TestClient], Any],
        num_workers: int = 5,
        cookies: Optional[Dict[str, str]] = None,
        timeout: float = 10.0,
    ) -> List[ConcurrencyWorkerResult]:
        """
        Execute client_fn across num_workers TestClients in parallel, synchronized on barrier.
        Ensures each request receives an isolated database session.
        """
        from app.database import get_db
        from app.main import app

        def concurrent_get_db():
            session = self.session_factory()
            try:
                yield session
            finally:
                session.close()

        old_override = app.dependency_overrides.get(get_db)
        app.dependency_overrides[get_db] = concurrent_get_db
        try:
            barrier = threading.Barrier(num_workers)
            results: List[ConcurrencyWorkerResult] = []
            lock = threading.Lock()

            def _target(worker_idx: int):
                try:
                    with TestClient(app, cookies=cookies) as client:
                        barrier.wait(timeout=timeout)
                        res = client_fn(worker_idx, client)
                        with lock:
                            results.append(ConcurrencyWorkerResult(worker_idx, value=res))
                except Exception as exc:
                    with lock:
                        results.append(ConcurrencyWorkerResult(worker_idx, error=exc))

            threads = [
                threading.Thread(target=_target, args=(i,), daemon=True)
                for i in range(num_workers)
            ]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=timeout)

            results.sort(key=lambda r: r.index)
            return results
        finally:
            if old_override is not None:
                app.dependency_overrides[get_db] = old_override
            else:
                app.dependency_overrides.pop(get_db, None)
