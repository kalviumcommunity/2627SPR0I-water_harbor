import secrets
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.rate_limit import (
    confirmation_rate_limiter,
    report_rate_limiter,
    staff_login_rate_limiter,
)
from app.core.security import hash_access_key
from app.models.report import IssueReport, ReportConfirmation, ReportStatus
from app.models.staff_account import StaffAccount
from app.models.water_point import WaterPoint
from tests.concurrency_harness import ConcurrencyHarness


def test_concurrent_report_filing_race(client: TestClient, db: Session, concurrency_harness: ConcurrencyHarness):
    """
    Scenario 1: 5 simultaneous report filings for the same water point.
    Exactly 1 request must succeed (201 Created), and the other 4 must receive
    409 Conflict. Database must have exactly 1 active report.
    """
    report_rate_limiter.reset()

    wp = WaterPoint(name="Race Dispenser 1", location="Engineering Hall", is_active=True)
    db.add(wp)
    db.commit()
    db.refresh(wp)

    wp_id = wp.id

    def submit_worker(worker_idx: int, worker_client: TestClient):
        token = secrets.token_urlsafe(32)
        return worker_client.post(
            "/api/reports",
            json={"water_point_id": wp_id, "description": f"Concurrent leak test {worker_idx}"},
            headers={"Origin": "http://localhost:5173"},
            cookies={settings.PARTICIPANT_COOKIE_NAME: token},
        )

    results = concurrency_harness.run_parallel_clients(submit_worker, num_workers=5)
    status_codes = [r.value.status_code for r in results if r.is_success]

    # Exactly 1 success (201) and 4 conflicts (409)
    assert status_codes.count(201) == 1, f"Expected exactly one 201, got {status_codes}"
    assert status_codes.count(409) == 4, f"Expected 4 conflicts, got {status_codes}"

    # Verify database state
    active_reports = (
        db.query(IssueReport)
        .filter(
            IssueReport.water_point_id == wp_id,
            IssueReport.status == ReportStatus.REPORTED_UNAVAILABLE.value,
        )
        .all()
    )
    assert len(active_reports) == 1


def test_concurrent_double_resolution_race(client: TestClient, db: Session, concurrency_harness: ConcurrencyHarness):
    """
    Scenario 2: Concurrent double resolutions on the same active report.
    Only 1 technician can succeed (200 OK); the second must receive 409 Conflict.
    """
    wp = WaterPoint(name="Race Dispenser 2", location="Library", is_active=True)
    staff_user = StaffAccount(
        identifier="repair-tech",
        display_name="Field Tech",
        access_key_hash=hash_access_key("tech-passkey-2026"),
        role="technician",
        is_active=True,
    )
    db.add_all([wp, staff_user])
    db.commit()
    db.refresh(wp)
    db.refresh(staff_user)

    rep = IssueReport(
        water_point_id=wp.id,
        description="Filter needs replacement",
        status=ReportStatus.REPORTED_UNAVAILABLE.value,
    )
    db.add(rep)
    db.commit()
    db.refresh(rep)

    rep_id = rep.id

    # Authenticate staff
    staff_login_rate_limiter.reset()
    login_res = client.post(
        "/api/staff/login",
        json={"identifier": "repair-tech", "access_key": "tech-passkey-2026"},
    )
    assert login_res.status_code == 200
    csrf_token = login_res.json()["csrf_token"]
    cookies = dict(client.cookies)

    # First claim the report
    claim_res = client.post(
        f"/api/reports/{rep_id}/claim",
        headers={"X-CSRF-Token": csrf_token},
        cookies=cookies,
    )
    assert claim_res.status_code == 200

    def resolve_worker(worker_idx: int, worker_client: TestClient):
        return worker_client.post(
            f"/api/reports/{rep_id}/resolve",
            json={"resolution_notes": f"Resolved by worker {worker_idx}"},
            headers={"X-CSRF-Token": csrf_token},
        )

    results = concurrency_harness.run_parallel_clients(
        resolve_worker, num_workers=2, cookies=cookies
    )
    status_codes = [r.value.status_code for r in results if r.is_success]

    assert status_codes.count(200) == 1, f"Expected 1 resolve success, got {status_codes}"
    assert status_codes.count(409) == 1, f"Expected 1 resolve conflict, got {status_codes}"

    db.expire_all()
    db_report = db.query(IssueReport).filter(IssueReport.id == rep_id).first()
    assert db_report.status == ReportStatus.STAFF_CONFIRMED_RESOLVED.value
    assert db_report.resolved_at is not None


def test_concurrent_confirmation_races(client: TestClient, db: Session, concurrency_harness: ConcurrencyHarness):
    """
    Scenario 3: Concurrent participant confirmations.
    Multiple distinct participants concurrently confirm a report without losing counts.
    A duplicate confirmation from the same participant receives 409 and does not double-count.
    """
    confirmation_rate_limiter.reset()

    wp = WaterPoint(name="Race Dispenser 3", location="Student Center", is_active=True)
    db.add(wp)
    db.commit()
    db.refresh(wp)

    rep = IssueReport(
        water_point_id=wp.id,
        description="No water dispensing",
        status=ReportStatus.REPORTED_UNAVAILABLE.value,
    )
    db.add(rep)
    db.commit()
    db.refresh(rep)

    rep_id = rep.id

    # 4 distinct participants confirm concurrently
    tokens = [secrets.token_urlsafe(32) for _ in range(4)]

    def confirm_worker(worker_idx: int, worker_client: TestClient):
        return worker_client.post(
            f"/api/reports/{rep_id}/confirm",
            headers={"Origin": "http://localhost:5173"},
            cookies={settings.PARTICIPANT_COOKIE_NAME: tokens[worker_idx]},
        )

    results = concurrency_harness.run_parallel_clients(confirm_worker, num_workers=4)
    status_codes = [r.value.status_code for r in results if r.is_success]
    assert status_codes == [200, 200, 200, 200]

    # Verify confirmation count in database equals 4
    db.expire_all()
    refreshed_rep = db.query(IssueReport).filter(IssueReport.id == rep_id).first()
    assert refreshed_rep.confirmation_count == 4

    # Now verify same participant attempting duplicate confirmation concurrently gets 409
    def dup_worker(worker_idx: int, worker_client: TestClient):
        return worker_client.post(
            f"/api/reports/{rep_id}/confirm",
            headers={"Origin": "http://localhost:5173"},
            cookies={settings.PARTICIPANT_COOKIE_NAME: tokens[0]},
        )

    dup_results = concurrency_harness.run_parallel_clients(dup_worker, num_workers=2)
    dup_codes = [r.value.status_code for r in dup_results if r.is_success]
    assert dup_codes == [409, 409]

    # Confirmation count remains 4
    db.expire_all()
    final_rep = db.query(IssueReport).filter(IssueReport.id == rep_id).first()
    assert final_rep.confirmation_count == 4
