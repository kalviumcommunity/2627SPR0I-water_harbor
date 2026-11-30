import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.core.rate_limit import staff_login_rate_limiter
from app.core.security import hash_access_key
from app.main import app
from app.models.staff_account import StaffAccount
from tests.concurrency_harness import ConcurrencyHarness


def test_multitab_session_validity_and_concurrency(client: TestClient, db: Session, concurrency_harness: ConcurrencyHarness):
    """
    Scenario 1: Multi-tab session concurrency.
    Two concurrent clients ("Tab 1" and "Tab 2") execute parallel requests
    using the same valid session cookie. Both succeed without race or eviction.
    """
    staff_login_rate_limiter.reset()

    staff = StaffAccount(
        identifier="session-lead",
        display_name="Session Lead",
        access_key_hash=hash_access_key("secure-lead-key-2026"),
        role="technician",
        is_active=True,
    )
    db.add(staff)
    db.commit()
    db.refresh(staff)

    login_res = client.post(
        "/api/staff/login",
        json={"identifier": "session-lead", "access_key": "secure-lead-key-2026"},
    )
    assert login_res.status_code == 200
    cookies = dict(client.cookies)

    def tab_worker(worker_idx: int, worker_client: TestClient):
        return worker_client.get("/api/staff/session")

    results = concurrency_harness.run_parallel_clients(tab_worker, num_workers=4, cookies=cookies)
    status_codes = [r.value.status_code for r in results if r.is_success]
    assert status_codes == [200, 200, 200, 200]
    for r in results:
        assert r.value.json()["authenticated"] is True
        assert r.value.json()["staff"]["id"] == staff.id


def test_multitab_session_revocation_on_logout(client: TestClient, db: Session):
    """
    Scenario 2: Single-tab logout invalidates shared session across all tabs.
    When Tab 1 calls POST /api/staff/logout, Tab 2's request with the same cookie
    is rejected with 401 Unauthorized via the revoked_sessions table blacklist.
    """
    staff_login_rate_limiter.reset()

    staff = StaffAccount(
        identifier="logout-tech",
        display_name="Logout Tech",
        access_key_hash=hash_access_key("logout-key-2026"),
        role="technician",
        is_active=True,
    )
    db.add(staff)
    db.commit()
    db.refresh(staff)

    # Log in
    login_res = client.post(
        "/api/staff/login",
        json={"identifier": "logout-tech", "access_key": "logout-key-2026"},
    )
    assert login_res.status_code == 200
    session_cookies = dict(client.cookies)
    csrf_token = login_res.json()["csrf_token"]

    # Tab 1 and Tab 2 verify authenticated
    with TestClient(app, cookies=session_cookies) as tab1, TestClient(app, cookies=session_cookies) as tab2:
        assert tab1.get("/api/staff/session").status_code == 200
        assert tab2.get("/api/staff/session").status_code == 200

        # Tab 1 logs out
        logout_res = tab1.post(
            "/api/staff/logout",
            headers={"X-CSRF-Token": csrf_token},
        )
        assert logout_res.status_code == 200

        # Tab 2 attempts authenticated request with old session -> 401 Unauthorized
        res_tab2_after = tab2.get("/api/staff/session")
        assert res_tab2_after.status_code == 401


def test_session_lifecycle_across_client_restarts(client: TestClient, db: Session):
    """
    Scenario 3: Session persistence across server worker restarts.
    Stateless JWT validated against database session version & blacklist ensures
    fresh TestClient instances using the same cookies remain fully authenticated.
    """
    staff_login_rate_limiter.reset()

    staff = StaffAccount(
        identifier="restart-tech",
        display_name="Restart Tech",
        access_key_hash=hash_access_key("restart-key-2026"),
        role="admin",
        is_active=True,
    )
    db.add(staff)
    db.commit()
    db.refresh(staff)

    login_res = client.post(
        "/api/staff/login",
        json={"identifier": "restart-tech", "access_key": "restart-key-2026"},
    )
    assert login_res.status_code == 200
    session_cookies = dict(client.cookies)

    # Simulate fresh client process / worker restart with existing cookie
    with TestClient(app, cookies=session_cookies) as new_worker_client:
        session_res = new_worker_client.get("/api/staff/session")
        assert session_res.status_code == 200
        data = session_res.json()
        assert data["authenticated"] is True
        assert data["staff"]["role"] == "admin"
