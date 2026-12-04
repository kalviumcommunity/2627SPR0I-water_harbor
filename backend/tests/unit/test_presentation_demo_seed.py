from sqlalchemy.orm import Session

from app.cli.seed_presentation_demo import main as demo_seed_main
from app.cli.seed_presentation_demo import seed_presentation_demo
from app.core.security import authenticate_staff
from app.models import CampusLocation, IssueReport, ReportStatus, StaffAccount, WaterPoint


def test_seed_presentation_demo_creates_expected_demo_data_and_is_idempotent(db: Session):
    """Seeding creates 3 blocks, floors, 7 demo water points, 5 reports, and 1 hashed demo staff account."""
    demo_key = "UnitTestDemoKey#2026"

    first = seed_presentation_demo(
        db,
        staff_identifier="demo-staff",
        staff_display_name="Demo Facilities Staff",
        staff_role="admin",
        staff_access_key=demo_key,
    )

    assert len(first["inventory"]["created_locations"]) == 10  # 3 blocks + 7 floors
    assert len(first["inventory"]["created_water_points"]) == 7
    assert len(first["created_reports"]) == 5
    assert first["staff_status"] == "created"
    assert first["staff_identifier"] == "demo-staff"

    # Verify the 3 required campus blocks exist
    block_names = {
        loc.name
        for loc in db.query(CampusLocation)
        .filter(CampusLocation.location_type == "block")
        .all()
    }
    assert block_names == {"Main Block", "Library Block", "Food Court"}

    # Verify all seeded water points are clearly labeled [Demo]
    water_points = db.query(WaterPoint).all()
    assert len(water_points) == 7
    assert all("[Demo]" in wp.name for wp in water_points)

    # Verify report status variety (3 unresolved, 2 resolved)
    unresolved = (
        db.query(IssueReport)
        .filter(IssueReport.status == ReportStatus.REPORTED_UNAVAILABLE.value)
        .all()
    )
    resolved = (
        db.query(IssueReport)
        .filter(IssueReport.status == ReportStatus.STAFF_CONFIRMED_RESOLVED.value)
        .all()
    )
    assert len(unresolved) == 3
    assert len(resolved) == 2

    # Verify staff account is hashed with Argon2id (never plaintext) and authenticates
    staff = db.query(StaffAccount).filter(StaffAccount.identifier == "demo-staff").first()
    assert staff is not None
    assert staff.access_key_hash.startswith("$argon2id$")
    assert demo_key not in staff.access_key_hash
    authed = authenticate_staff(db, access_key=demo_key, identifier="demo-staff")
    assert authed is not None and authed.id == staff.id

    # Second run must be completely idempotent (0 duplicates)
    second = seed_presentation_demo(
        db,
        staff_identifier="demo-staff",
        staff_display_name="Demo Facilities Staff",
        staff_role="admin",
        staff_access_key=demo_key,
    )
    assert len(second["inventory"]["created_locations"]) == 0
    assert len(second["inventory"]["created_water_points"]) == 0
    assert len(second["created_reports"]) == 0
    assert second["staff_status"] == "skipped"
    assert db.query(WaterPoint).count() == 7
    assert db.query(IssueReport).count() == 5
    assert db.query(StaffAccount).count() == 1


def test_seed_presentation_demo_preserves_existing_records_and_resolved_state(db: Session):
    """Seeder never deletes existing records and never re-breaks a resolved demo report."""
    existing_wp = WaterPoint(
        name="Pre-Existing Campus Station",
        location="South Wing Courtyard",
        building="South Wing",
    )
    db.add(existing_wp)
    db.commit()

    seed_presentation_demo(db, staff_access_key=None)

    # Existing record preserved alongside demo records
    assert db.query(WaterPoint).filter(WaterPoint.name == "Pre-Existing Campus Station").count() == 1
    assert db.query(WaterPoint).count() == 8
    assert db.query(StaffAccount).count() == 0

    # Resolve one demo report and re-run seeder: must not duplicate or reopen it
    active_demo = (
        db.query(IssueReport)
        .filter(IssueReport.status == ReportStatus.REPORTED_UNAVAILABLE.value)
        .first()
    )
    assert active_demo is not None
    active_demo.status = ReportStatus.STAFF_CONFIRMED_RESOLVED.value
    db.commit()

    rerun = seed_presentation_demo(db, staff_access_key=None)
    assert len(rerun["created_reports"]) == 0
    assert db.query(IssueReport).count() == 5


def test_seed_presentation_demo_cli_noop_when_disabled(monkeypatch):
    """CLI exits 0 without seeding when ENABLE_PRESENTATION_DEMO_SEED is not true."""
    monkeypatch.delenv("ENABLE_PRESENTATION_DEMO_SEED", raising=False)
    assert demo_seed_main([]) == 0
