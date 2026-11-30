from fastapi.testclient import TestClient
from app.core.config import settings
from app.models.staff_account import StaffAccount
from app.models.revoked_session import RevokedSession


def test_session_revocation_on_logout(client: TestClient, active_staff: StaffAccount, db):
    """
    BL-2.5: Verify that explicit staff logout revokes the session token,
    preventing any subsequent requests using a copied or preserved cookie.
    """
    # 1. Login and capture session cookies
    login_res = client.post(
        "/api/staff/login",
        json={"access_key": "test-secure-passkey-2026"},
    )
    assert login_res.status_code == 200
    csrf_token = login_res.json()["csrf_token"]
    assert settings.STAFF_SESSION_COOKIE_NAME in client.cookies
    copied_session_cookie = client.cookies[settings.STAFF_SESSION_COOKIE_NAME]

    # 2. Verify active session works
    session_res = client.get("/api/staff/session")
    assert session_res.status_code == 200
    assert session_res.json()["authenticated"] is True
    assert session_res.json()["staff"]["identifier"] == active_staff.identifier

    # 3. Explicit logout with CSRF token
    logout_res = client.post(
        "/api/staff/logout",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert logout_res.status_code == 200
    assert logout_res.json()["message"] == "Signed out successfully."

    # Verify that revoked_sessions contains the entry
    revoked_count = db.query(RevokedSession).filter_by(staff_id=active_staff.id).count()
    assert revoked_count == 1

    # 4. Attempt to access authenticated endpoint using the copied session cookie
    fresh_client = TestClient(client.app, cookies={settings.STAFF_SESSION_COOKIE_NAME: copied_session_cookie})
    blocked_res = fresh_client.get("/api/staff/session")
    assert blocked_res.status_code == 401
    assert "revoked" in blocked_res.json()["detail"].lower()


def test_independent_sessions_remain_valid(client: TestClient, active_staff: StaffAccount, db):
    """
    BL-2.5: Verify that revoking one session (e.g. logging out on device A)
    does not invalidate a separate active session for the same staff account on device B.
    """
    # Device A login
    client_a = TestClient(client.app)
    res_a = client_a.post("/api/staff/login", json={"access_key": "test-secure-passkey-2026"})
    assert res_a.status_code == 200
    csrf_a = res_a.json()["csrf_token"]

    # Device B login
    client_b = TestClient(client.app)
    res_b = client_b.post("/api/staff/login", json={"access_key": "test-secure-passkey-2026"})
    assert res_b.status_code == 200

    # Device A logs out
    logout_a = client_a.post("/api/staff/logout", headers={"X-CSRF-Token": csrf_a})
    assert logout_a.status_code == 200

    # Device A session is revoked
    assert client_a.get("/api/staff/session").status_code == 401

    # Device B session is STILL valid
    check_b = client_b.get("/api/staff/session")
    assert check_b.status_code == 200
    assert check_b.json()["authenticated"] is True
