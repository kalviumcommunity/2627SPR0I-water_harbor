# pyrefly: ignore[missing-import]
from sqlalchemy.orm import Session

from app.cli.seed_presentation_demo import (
    CAMPUS_BLOCKS,
    CAMPUS_FACILITIES,
    main as demo_seed_main,
    seed_presentation_demo,
)
from app.core.security import authenticate_staff
from app.models import CampusLocation, IssueReport, ReportStatus, StaffAccount, WaterPoint


def test_seed_presentation_demo_creates_exact_campus_inventory_and_is_idempotent(db: Session):
    """Seeding creates 6 blocks (x2 floors), 6 facilities, 18 demo water points, 5 reports, and demo.admin."""
    demo_key = "UnitTestDemoKey#2026"

    first = seed_presentation_demo(
        db,
        staff_identifier="demo.admin",
        staff_display_name="Demo Admin",
        staff_role="admin",
        staff_access_key=demo_key,
    )

    # 6 blocks + 12 floors + 6 facilities = 24 locations
    assert len(first["inventory"]["created_locations"]) == 24
    assert len(first["inventory"]["created_water_points"]) == 18
    assert len(first["created_reports"]) == 5
    assert first["staff_status"] == "created"
    assert first["staff_identifier"] == "demo.admin"

    # Verify exact block names
    block_names = {
        loc.name
        for loc in db.query(CampusLocation)
        .filter(CampusLocation.location_type == "block")
        .all()
    }
    assert block_names == set(CAMPUS_BLOCKS)

    # Verify exact facility names
    facility_names = {
        loc.name
        for loc in db.query(CampusLocation)
        .filter(CampusLocation.location_type == "facility")
        .all()
    }
    assert facility_names == set(CAMPUS_FACILITIES)

    # Verify 12 floors (Floor 1 & Floor 2 under each block, none under facilities)
    floors = (
        db.query(CampusLocation)
        .filter(CampusLocation.location_type == "floor")
        .all()
    )
    assert len(floors) == 12
    assert {f.name for f in floors} == {"Floor 1", "Floor 2"}

    # Verify all 18 water points have clean names without [Demo] suffix
    water_points = db.query(WaterPoint).all()
    assert len(water_points) == 18
    assert all("[Demo]" not in wp.name for wp in water_points)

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
    staff = db.query(StaffAccount).filter(StaffAccount.identifier == "demo.admin").first()
    assert staff is not None
    assert staff.access_key_hash.startswith("$argon2id$")
    assert demo_key not in staff.access_key_hash
    authed = authenticate_staff(db, access_key=demo_key, identifier="demo.admin")
    assert authed is not None and authed.id == staff.id

    # Second run must be completely idempotent (0 duplicates)
    second = seed_presentation_demo(
        db,
        staff_identifier="demo.admin",
        staff_display_name="Demo Admin",
        staff_role="admin",
        staff_access_key=demo_key,
    )
    assert len(second["inventory"]["created_locations"]) == 0
    assert len(second["inventory"]["created_water_points"]) == 0
    assert len(second["created_reports"]) == 0
    assert second["staff_status"] == "unchanged"
    assert db.query(WaterPoint).count() == 18
    assert db.query(IssueReport).count() == 5
    assert db.query(StaffAccount).count() == 1


def test_seed_presentation_demo_replaces_only_legacy_demo_and_preserves_user_records(db: Session):
    """Seeder removes obsolete legacy demo records while preserving real/user-created records."""
    # Pre-existing real user water point
    real_wp = WaterPoint(
        name="Real Campus Station",
        location="South Courtyard",
        building="South Wing",
    )
    db.add(real_wp)

    # Obsolete legacy demo block + floor + water point + demo report
    legacy_block = CampusLocation(
        name="Main Block",
        location_type="block",
        description="[Demo] Central academic building",
    )
    db.add(legacy_block)
    db.flush()

    legacy_floor = CampusLocation(
        name="Ground Floor",
        location_type="floor",
        parent_id=legacy_block.id,
        description="[Demo] Main Block Ground Floor",
    )
    db.add(legacy_floor)
    db.flush()

    legacy_wp = WaterPoint(
        name="Main Block Ground Cooler [Demo]",
        location="Near Main Lobby",
        building="Main Block",
        campus_location_id=legacy_floor.id,
    )
    db.add(legacy_wp)
    db.flush()

    legacy_rep = IssueReport(
        water_point_id=legacy_wp.id,
        description="[Demo] Old demo issue",
        status=ReportStatus.REPORTED_UNAVAILABLE.value,
    )
    db.add(legacy_rep)
    db.commit()

    result = seed_presentation_demo(db, staff_access_key=None)

    assert result["cleanup"]["removed_water_points"] == 1
    assert result["cleanup"]["removed_locations"] == 2
    assert result["cleanup"]["removed_reports"] == 1

    # Real user record is preserved alongside the 18 new demo water points
    assert db.query(WaterPoint).filter(WaterPoint.name == "Real Campus Station").count() == 1
    assert db.query(WaterPoint).filter(WaterPoint.name == "Main Block Ground Cooler [Demo]").count() == 0
    assert db.query(WaterPoint).count() == 19
    assert db.query(StaffAccount).count() == 0

    # Resolving a demo report and re-running seeder must not re-create or reopen it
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


def test_seed_presentation_demo_team_staff_idempotent_and_safe_update(db: Session):
    """Provisions priya, raushan, ashwin alongside demo.admin; updates mismatched key/role; preserves sessions on restart."""
    admin_key = "AdminTestKey#2026"
    priya_key = "PriyaTestKey#2026"
    raushan_key = "RaushanTestKey#2026"
    ashwin_key = "AshwinTestKey#2026"

    # Pre-existing unrelated staff account + existing priya with wrong role/old key
    unrelated = StaffAccount(
        identifier="facilities-lead",
        display_name="Facilities Lead",
        role="admin",
        access_key_hash=authenticate_staff.__globals__["hash_access_key"]("UnrelatedKey#2026"),
        is_active=True,
    )
    existing_priya = StaffAccount(
        identifier="priya",
        display_name="Priya Old",
        role="technician",
        access_key_hash=authenticate_staff.__globals__["hash_access_key"]("OldPriyaKey#2025"),
        is_active=True,
    )
    db.add_all([unrelated, existing_priya])
    db.commit()

    first = seed_presentation_demo(
        db,
        staff_identifier="demo.admin",
        staff_display_name="Demo Admin",
        staff_role="admin",
        staff_access_key=admin_key,
        team_staff_keys={
            "priya": priya_key,
            "raushan": raushan_key,
            "ashwin": ashwin_key,
        },
    )
    assert first["staff_status"] == "created"
    assert first["team_staff_statuses"] == {
        "priya": "updated",
        "raushan": "created",
        "ashwin": "created",
    }

    # Verify all 3 team accounts + demo.admin + unrelated account exist and authenticate
    priya = db.query(StaffAccount).filter(StaffAccount.identifier == "priya").first()
    raushan = db.query(StaffAccount).filter(StaffAccount.identifier == "raushan").first()
    ashwin = db.query(StaffAccount).filter(StaffAccount.identifier == "ashwin").first()
    assert priya is not None and priya.role == "admin" and priya.display_name == "Priya"
    assert raushan is not None and raushan.role == "technician" and raushan.display_name == "Raushan"
    assert ashwin is not None and ashwin.role == "technician" and ashwin.display_name == "Ashwin"
    assert db.query(StaffAccount).filter(StaffAccount.identifier == "facilities-lead").count() == 1

    assert authenticate_staff(db, access_key=priya_key, identifier="priya").id == priya.id
    assert authenticate_staff(db, access_key=raushan_key, identifier="raushan").id == raushan.id
    assert authenticate_staff(db, access_key=ashwin_key, identifier="ashwin").id == ashwin.id

    # Capture session_version and hashes before simulated restart
    sv_before = (priya.session_version, raushan.session_version, ashwin.session_version)
    hashes_before = (priya.access_key_hash, raushan.access_key_hash, ashwin.access_key_hash)

    # Simulated backend restart with same env vars: must NOT rotate keys or invalidate sessions
    second = seed_presentation_demo(
        db,
        staff_identifier="demo.admin",
        staff_display_name="Demo Admin",
        staff_role="admin",
        staff_access_key=admin_key,
        team_staff_keys={
            "priya": priya_key,
            "raushan": raushan_key,
            "ashwin": ashwin_key,
        },
    )
    assert second["staff_status"] == "unchanged"
    assert second["team_staff_statuses"] == {
        "priya": "unchanged",
        "raushan": "unchanged",
        "ashwin": "unchanged",
    }
    db.refresh(priya)
    db.refresh(raushan)
    db.refresh(ashwin)
    assert (priya.session_version, raushan.session_version, ashwin.session_version) == sv_before
    assert (priya.access_key_hash, raushan.access_key_hash, ashwin.access_key_hash) == hashes_before


def test_seed_presentation_demo_strips_demo_suffix_in_place_preserving_ids_and_reports(db: Session):
    """Existing water points with [Demo] suffix are renamed in place without changing IDs or reports."""
    seed_presentation_demo(db, staff_access_key=None)
    target = db.query(WaterPoint).filter(WaterPoint.name == "Block 1 - Floor 1 Water Point").first()
    assert target is not None
    original_id = target.id
    original_report_ids = [r.id for r in db.query(IssueReport).filter(IssueReport.water_point_id == original_id).all()]
    assert len(original_report_ids) == 1

    # Simulate pre-existing [Demo] suffixed name in DB
    target.name = "Block 1 - Floor 1 Water Point [Demo]"
    db.commit()

    rerun = seed_presentation_demo(db, staff_access_key=None)
    assert rerun["renamed_water_points"] == 1
    assert len(rerun["inventory"]["created_water_points"]) == 0
    assert db.query(WaterPoint).count() == 18

    updated = db.query(WaterPoint).filter(WaterPoint.id == original_id).first()
    assert updated is not None
    assert updated.name == "Block 1 - Floor 1 Water Point"
    after_report_ids = [r.id for r in db.query(IssueReport).filter(IssueReport.water_point_id == original_id).all()]
    assert after_report_ids == original_report_ids


def test_seed_presentation_demo_strips_demo_prefix_from_seeded_reports_preserving_real_reports(db: Session):
    """In-place cleanup removes [Demo] prefix from ONLY known seeded reports and preserves real reports."""
    first = seed_presentation_demo(db, staff_access_key=None)
    assert len(first["created_reports"]) == 5

    # Re-introduce [Demo] prefix onto one seeded report and add a real student report
    seeded_wp = db.query(WaterPoint).filter(WaterPoint.name == "Block 1 - Floor 1 Water Point").first()
    other_wp = db.query(WaterPoint).filter(WaterPoint.name == "Devdan Hall Water Point").first()
    assert seeded_wp is not None and other_wp is not None

    seeded_report = (
        db.query(IssueReport)
        .filter(IssueReport.water_point_id == seeded_wp.id)
        .first()
    )
    assert seeded_report is not None
    orig_id = seeded_report.id
    orig_reported_at = seeded_report.reported_at
    seeded_report.description = "[Demo] Water not dispensing from station."

    real_student_report = IssueReport(
        water_point_id=other_wp.id,
        description="[Demo] Student custom note should stay untouched",
        status=ReportStatus.REPORTED_UNAVAILABLE.value,
    )
    db.add(real_student_report)
    db.commit()

    rerun = seed_presentation_demo(db, staff_access_key=None)
    assert rerun["cleaned_reports"] == 1
    assert db.query(IssueReport).count() == 6

    db.refresh(seeded_report)
    db.refresh(real_student_report)
    assert seeded_report.id == orig_id
    assert seeded_report.reported_at == orig_reported_at
    assert seeded_report.description == "Water not dispensing from station."
    assert real_student_report.description == "[Demo] Student custom note should stay untouched"


def test_seed_presentation_demo_cli_noop_when_disabled(monkeypatch):
    """CLI exits 0 without seeding when ENABLE_PRESENTATION_DEMO_SEED is not true."""
    monkeypatch.delenv("ENABLE_PRESENTATION_DEMO_SEED", raising=False)
    assert demo_seed_main([]) == 0
