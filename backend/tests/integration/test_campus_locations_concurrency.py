from fastapi.testclient import TestClient
from app.core.security import hash_access_key
from app.models.staff_account import StaffAccount
from app.models.campus_location import CampusLocation


def test_campus_location_etag_and_matching_if_match(client: TestClient, db):
    """
    BL-2.9: Verify ETag emission and successful optimistic update when If-Match matches.
    """
    admin = StaffAccount(
        identifier="tree-admin",
        display_name="Tree Admin",
        access_key_hash=hash_access_key("tree-admin-pass-2026"),
        role="admin",
        is_active=True,
    )
    loc = CampusLocation(name="Block C", location_type="block", is_active=True)
    db.add_all([admin, loc])
    db.commit()
    db.refresh(admin)
    db.refresh(loc)

    # Login
    login_res = client.post("/api/staff/login", json={"access_key": "tree-admin-pass-2026"})
    csrf = login_res.json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf}

    # GET location returns ETag
    get_res = client.get(f"/api/campus-locations/{loc.id}")
    assert get_res.status_code == 200
    etag = get_res.headers.get("ETag")
    assert etag is not None
    assert get_res.json()["version"] is not None

    # PATCH with matching ETag in If-Match header succeeds
    update_headers = {**headers, "If-Match": etag}
    patch_res = client.patch(
        f"/api/campus-locations/{loc.id}",
        json={"name": "Block C (Renovated)"},
        headers=update_headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["name"] == "Block C (Renovated)"
    new_etag = patch_res.headers.get("ETag")
    assert new_etag is not None


def test_campus_location_stale_if_match_returns_412(client: TestClient, db):
    """
    BL-2.9: Verify that a stale or mismatched If-Match header is rejected with 412 Precondition Failed.
    """
    admin = StaffAccount(
        identifier="tree-admin-2",
        display_name="Tree Admin 2",
        access_key_hash=hash_access_key("tree-admin-pass-2026"),
        role="admin",
        is_active=True,
    )
    loc = CampusLocation(name="Science Block", location_type="block", is_active=True)
    db.add_all([admin, loc])
    db.commit()
    db.refresh(admin)
    db.refresh(loc)

    login_res = client.post("/api/staff/login", json={"access_key": "tree-admin-pass-2026"})
    csrf = login_res.json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf}

    # Stale/bogus If-Match
    stale_headers = {**headers, "If-Match": '"2020-01-01T00:00:00+00:00"'}
    res = client.patch(
        f"/api/campus-locations/{loc.id}",
        json={"name": "Should Fail"},
        headers=stale_headers,
    )
    assert res.status_code == 412
    assert "Precondition failed" in res.json()["detail"]


def test_concurrent_location_edit_race(client: TestClient, db):
    """
    BL-2.9: Simulate two concurrent clients trying to update the same location from the same base snapshot.
    Client 1 succeeds, Client 2 receives 412 Precondition Failed.
    """
    admin = StaffAccount(
        identifier="tree-admin-3",
        display_name="Tree Admin 3",
        access_key_hash=hash_access_key("tree-admin-pass-2026"),
        role="admin",
        is_active=True,
    )
    loc = CampusLocation(name="Library Ground", location_type="floor", is_active=True)
    db.add_all([admin, loc])
    db.commit()
    db.refresh(admin)
    db.refresh(loc)

    login_res = client.post("/api/staff/login", json={"access_key": "tree-admin-pass-2026"})
    csrf = login_res.json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf}

    # Both read the same initial state
    read_res = client.get(f"/api/campus-locations/{loc.id}")
    base_etag = read_res.headers.get("ETag")

    # Client 1 updates first
    c1_res = client.patch(
        f"/api/campus-locations/{loc.id}",
        json={"name": "Library Level 0"},
        headers={**headers, "If-Match": base_etag},
    )
    assert c1_res.status_code == 200

    # Client 2 tries to update using the now-stale base_etag
    c2_res = client.patch(
        f"/api/campus-locations/{loc.id}",
        json={"name": "Library Ground Level"},
        headers={**headers, "If-Match": base_etag},
    )
    assert c2_res.status_code == 412
    assert "Precondition failed" in c2_res.json()["detail"]
