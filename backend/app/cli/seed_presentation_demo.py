"""
Isolated, opt-in, idempotent presentation demo data seeder for Water Harbor.

This module is strictly separated from ``app.db.seed`` (which remains a no-op for
normal production deployments) and from ``e2e/seed.py`` (which is test-only).

Behavior:
- Runs only when ``ENABLE_PRESENTATION_DEMO_SEED=true`` (or ``--force`` CLI flag).
- Safely removes ONLY obsolete demo records created by an earlier presentation
  seeder revision (never touches real or user-created records).
- Idempotently creates the exact campus structure:
    * 6 blocks (Block 1 .. Block 6), each with Floor 1 and Floor 2
    * 6 standalone campus facilities (Canteen, Library, Sports Ground,
      Auditorium, Administration Office, Devdan Hall)
    * 18 clearly labeled ``[Demo]`` water points (12 block/floor + 6 facility)
    * 5 sample ``[Demo]`` issue reports spanning unresolved and resolved states
- Optionally provisions one clearly labeled presentation demo admin account
  (default identifier: ``demo.admin``) using Argon2id hashing when
  ``DEMO_STAFF_ACCESS_KEY`` is configured (>= 12 chars).
- Never logs or persists plaintext credentials.

Usage (from ``backend/``):
    python -m app.cli.seed_presentation_demo
    python -m app.cli.seed_presentation_demo --force
"""
import argparse
import os
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.cli.init_campus_inventory import initialize_campus_inventory
from app.cli.provision_staff import MIN_KEY_LENGTH, provision_staff_account
from app.core.security import hash_access_key, is_access_key_in_use, verify_access_key
from app.db.session import SessionLocal
from app.models.campus_location import CampusLocation
from app.models.issue_event import IssueEvent
from app.models.report import IssueReport, ReportConfirmation, ReportSource, ReportStatus
from app.models.staff_account import StaffAccount
from app.models.water_point import WaterPoint

# Exact obsolete demo records from the earlier seed revision that should be
# replaced safely without ever deleting real or user-created records.
_LEGACY_DEMO_WATER_POINT_NAMES = (
    "Main Block Ground Cooler [Demo]",
    "Main Block 1F Bottle Filler [Demo]",
    "Main Block 2F Purifier [Demo]",
    "Library Ground Dispenser [Demo]",
    "Library 1F Bottle Filler [Demo]",
    "Food Court Central Cooler [Demo]",
    "Food Court Mezzanine Fountain [Demo]",
)
_LEGACY_DEMO_BLOCK_NAMES = (
    "Main Block",
    "Library Block",
    "Food Court",
)

CAMPUS_BLOCKS = (
    "Block 1",
    "Block 2",
    "Block 3",
    "Block 4",
    "Block 5",
    "Block 6",
)
BLOCK_FLOORS = ("Floor 1", "Floor 2")
CAMPUS_FACILITIES = (
    "Canteen",
    "Library",
    "Sports Ground",
    "Auditorium",
    "Administration Office",
    "Devdan Hall",
)


def _build_demo_manifest() -> Dict[str, Any]:
    campus_locations: List[Dict[str, Any]] = []
    water_points: List[Dict[str, Any]] = []

    for block_name in CAMPUS_BLOCKS:
        campus_locations.append(
            {
                "name": block_name,
                "location_type": "block",
                "description": f"[Demo] {block_name}",
                "floors": [
                    {"name": floor_name, "description": f"[Demo] {block_name} {floor_name}"}
                    for floor_name in BLOCK_FLOORS
                ],
            }
        )
        for floor_name in BLOCK_FLOORS:
            water_points.append(
                {
                    "name": f"{block_name} - {floor_name} Water Point",
                    "location": f"{block_name}, {floor_name}",
                    "type": "dispenser",
                    "location_path": [block_name, floor_name],
                }
            )

    for facility_name in CAMPUS_FACILITIES:
        campus_locations.append(
            {
                "name": facility_name,
                "location_type": "facility",
                "description": f"[Demo] {facility_name}",
            }
        )
        water_points.append(
            {
                "name": f"{facility_name} Water Point",
                "location": facility_name,
                "type": "dispenser",
                "location_path": [facility_name],
            }
        )

    return {
        "campus_locations": campus_locations,
        "water_points": water_points,
    }


DEMO_INVENTORY_MANIFEST: Dict[str, Any] = _build_demo_manifest()

DEMO_SAMPLE_REPORTS: List[Dict[str, Any]] = [
    {
        "water_point_name": "Block 1 - Floor 1 Water Point",
        "description": "Water not dispensing from station.",
        "status": ReportStatus.REPORTED_UNAVAILABLE.value,
        "hours_ago": 3,
        "assign_to_demo_staff": False,
        "public_note": None,
    },
    {
        "water_point_name": "Block 3 - Floor 2 Water Point",
        "description": "Low water pressure reported by students.",
        "status": ReportStatus.REPORTED_UNAVAILABLE.value,
        "hours_ago": 5,
        "assign_to_demo_staff": False,
        "public_note": None,
    },
    {
        "water_point_name": "Library Water Point",
        "description": "Filter service light is blinking and flow is slow.",
        "status": ReportStatus.REPORTED_UNAVAILABLE.value,
        "hours_ago": 2,
        "assign_to_demo_staff": True,
        "public_note": "Facilities team notified; filter inspection scheduled.",
    },
    {
        "water_point_name": "Block 2 - Floor 1 Water Point",
        "description": "Tap valve was leaking continuously.",
        "status": ReportStatus.STAFF_CONFIRMED_RESOLVED.value,
        "hours_ago": 18,
        "resolved_hours_ago": 12,
        "resolution_notes": "Replaced valve seal and confirmed normal operation.",
    },
    {
        "water_point_name": "Canteen Water Point",
        "description": "Water supply temporarily stopped during lunch rush.",
        "status": ReportStatus.STAFF_CONFIRMED_RESOLVED.value,
        "hours_ago": 26,
        "resolved_hours_ago": 19,
        "resolution_notes": "Restored inlet supply line and verified flow.",
    },
]


def _is_truthy(value: Optional[str]) -> bool:
    if value is None:
        return False
    return value.strip().lower() in ("1", "true", "yes", "on")


def cleanup_legacy_demo_records(db: Session) -> Dict[str, int]:
    """
    Remove ONLY the exact legacy demo records from the earlier seed revision.
    Never deletes real or user-created water points, reports, or locations.
    """
    removed_reports = 0
    removed_water_points = 0
    removed_locations = 0

    legacy_wp_names_lower = {name.lower() for name in _LEGACY_DEMO_WATER_POINT_NAMES}
    legacy_wps = (
        db.query(WaterPoint)
        .filter(func.lower(WaterPoint.name).in_(legacy_wp_names_lower))
        .all()
    )

    for wp in legacy_wps:
        reports = db.query(IssueReport).filter(IssueReport.water_point_id == wp.id).all()
        # Safety check: if any non-demo report exists on this water point, preserve it.
        if any(not (r.description or "").startswith("[Demo]") for r in reports):
            continue

        report_ids = [r.id for r in reports]
        if report_ids:
            db.query(ReportConfirmation).filter(
                ReportConfirmation.report_id.in_(report_ids)
            ).delete(synchronize_session=False)
            db.query(IssueEvent).filter(IssueEvent.report_id.in_(report_ids)).delete(
                synchronize_session=False
            )
            removed_reports += (
                db.query(IssueReport)
                .filter(IssueReport.id.in_(report_ids))
                .delete(synchronize_session=False)
            )

        db.delete(wp)
        removed_water_points += 1

    db.flush()

    legacy_block_names_lower = {name.lower() for name in _LEGACY_DEMO_BLOCK_NAMES}
    legacy_blocks = (
        db.query(CampusLocation)
        .filter(
            func.lower(CampusLocation.name).in_(legacy_block_names_lower),
            CampusLocation.location_type == "block",
            CampusLocation.description.like("[Demo]%"),
        )
        .all()
    )

    for block in legacy_blocks:
        children = (
            db.query(CampusLocation)
            .filter(CampusLocation.parent_id == block.id)
            .all()
        )
        can_delete_block = True
        for child in children:
            wp_count = (
                db.query(WaterPoint)
                .filter(WaterPoint.campus_location_id == child.id)
                .count()
            )
            sub_count = (
                db.query(CampusLocation)
                .filter(CampusLocation.parent_id == child.id)
                .count()
            )
            if wp_count == 0 and sub_count == 0 and (child.description or "").startswith("[Demo]"):
                db.delete(child)
                removed_locations += 1
            else:
                can_delete_block = False

        db.flush()
        block_wp_count = (
            db.query(WaterPoint)
            .filter(WaterPoint.campus_location_id == block.id)
            .count()
        )
        if can_delete_block and block_wp_count == 0:
            db.delete(block)
            removed_locations += 1

    db.commit()
    return {
        "removed_reports": removed_reports,
        "removed_water_points": removed_water_points,
        "removed_locations": removed_locations,
    }


DEMO_TEAM_STAFF_SPECS = (
    ("priya", "Priya", "admin", "DEMO_STAFF_PRIYA_ACCESS_KEY"),
    ("raushan", "Raushan", "technician", "DEMO_STAFF_RAUSHAN_ACCESS_KEY"),
    ("ashwin", "Ashwin", "technician", "DEMO_STAFF_ASHWIN_ACCESS_KEY"),
)


def ensure_demo_staff_account(
    db: Session,
    identifier: str,
    display_name: str,
    role: str,
    access_key: Optional[str],
) -> Dict[str, Any]:
    """
    Idempotently provision or reconcile a presentation demo staff account using Argon2id.

    - Creates the account when missing and ``access_key`` is configured (>= 12 chars).
    - If the account already exists and the configured ``access_key`` already verifies
      against the stored Argon2id hash (and role/display_name/active match), makes NO
      changes and preserves ``session_version`` so restarts never invalidate sessions.
    - If the account already exists with a different key, role, or inactive state,
      safely updates it without affecting unrelated staff accounts or reports.
    - Never stores or logs plaintext access keys.
    """
    ident = identifier.strip().lower()
    norm_display_name = display_name.strip() or ident
    norm_role = (role or "admin").strip().lower()
    if norm_role not in ("admin", "technician"):
        raise ValueError(f"Invalid role '{role}' for '{ident}'. Must be 'admin' or 'technician'.")

    existing = db.query(StaffAccount).filter(StaffAccount.identifier == ident).first()

    if not access_key or not access_key.strip():
        return {"status": "missing_key", "account": existing}

    trimmed_key = access_key.strip()
    if len(trimmed_key) < MIN_KEY_LENGTH:
        raise ValueError(
            f"Access key for '{ident}' must be at least {MIN_KEY_LENGTH} characters long."
        )

    if existing is None:
        account = provision_staff_account(
            db,
            identifier=ident,
            display_name=norm_display_name,
            plain_key=trimmed_key,
            role=norm_role,
            is_active=True,
        )
        return {"status": "created", "account": account}

    key_matches = verify_access_key(trimmed_key, existing.access_key_hash)
    metadata_matches = (
        existing.role == norm_role
        and existing.display_name == norm_display_name
        and existing.is_active is True
    )
    if key_matches and metadata_matches:
        return {"status": "unchanged", "account": existing}

    if not key_matches:
        if is_access_key_in_use(db, trimmed_key, exclude_id=existing.id):
            raise ValueError(
                f"Access key for '{ident}' is already in use by another staff account."
            )
        existing.access_key_hash = hash_access_key(trimmed_key)
        existing.session_version = (existing.session_version or 1) + 1

    existing.display_name = norm_display_name
    existing.role = norm_role
    existing.is_active = True
    db.commit()
    db.refresh(existing)
    return {"status": "updated", "account": existing}


def strip_demo_suffix_from_water_points(db: Session) -> int:
    """
    In-place rename of the 18 campus water points that previously carried a
    `` [Demo]`` suffix, preserving their IDs, relationships, locations, types,
    and statuses without deleting or recreating records.
    """
    renamed = 0
    for wp_spec in DEMO_INVENTORY_MANIFEST["water_points"]:
        clean_name = wp_spec["name"]
        old_name = f"{clean_name} [Demo]"
        existing_old = (
            db.query(WaterPoint)
            .filter(func.lower(WaterPoint.name) == old_name.lower())
            .first()
        )
        if existing_old is None:
            continue

        existing_clean = (
            db.query(WaterPoint)
            .filter(
                func.lower(WaterPoint.name) == clean_name.lower(),
                WaterPoint.campus_location_id == existing_old.campus_location_id,
            )
            .first()
        )
        if existing_clean is not None:
            continue

        existing_old.name = clean_name
        renamed += 1

    if renamed:
        db.commit()
    return renamed


def strip_demo_prefix_from_seeded_reports(db: Session) -> int:
    """
    In-place removal of ``[Demo] `` prefixes from ONLY the 5 known presentation
    seed reports (descriptions, public advisories, and resolution notes).

    Preserves report IDs, statuses, timestamps, assignments, photos, and history.
    Never modifies real or student-submitted reports.
    """
    updated = 0
    for spec in DEMO_SAMPLE_REPORTS:
        wp = (
            db.query(WaterPoint)
            .filter(func.lower(WaterPoint.name) == spec["water_point_name"].lower())
            .first()
        )
        if wp is None:
            continue

        prefixed_desc = f"[Demo] {spec['description']}"
        prefixed_note = (
            f"[Demo] {spec['public_note']}" if spec.get("public_note") else None
        )
        prefixed_res = (
            f"[Demo] {spec['resolution_notes']}" if spec.get("resolution_notes") else None
        )

        candidates = (
            db.query(IssueReport)
            .filter(
                IssueReport.water_point_id == wp.id,
                IssueReport.description.in_([prefixed_desc, spec["description"]]),
            )
            .all()
        )

        for report in candidates:
            changed = False
            if report.description == prefixed_desc:
                report.description = spec["description"]
                changed = True
            if prefixed_note and report.public_note == prefixed_note:
                report.public_note = spec["public_note"]
                changed = True
            if prefixed_res and report.resolution_notes == prefixed_res:
                report.resolution_notes = spec["resolution_notes"]
                changed = True
            if changed:
                updated += 1

    if updated:
        db.commit()
    return updated


def seed_presentation_demo(
    db: Session,
    *,
    staff_identifier: str = "demo.admin",
    staff_display_name: str = "Demo Admin",
    staff_role: str = "admin",
    staff_access_key: Optional[str] = None,
    team_staff_keys: Optional[Dict[str, Optional[str]]] = None,
) -> Dict[str, Any]:
    """
    Idempotently populate presentation demo locations, water points, sample
    issue reports, and env-configured demo staff accounts. Only obsolete legacy
    demo records are replaced; real or user-created records are never deleted
    or overwritten.
    """
    cleanup_summary = cleanup_legacy_demo_records(db)
    renamed_water_points = strip_demo_suffix_from_water_points(db)
    cleaned_reports = strip_demo_prefix_from_seeded_reports(db)

    inventory_summary = initialize_campus_inventory(
        db, DEMO_INVENTORY_MANIFEST, dry_run=False
    )

    staff_summary = ensure_demo_staff_account(
        db,
        identifier=staff_identifier,
        display_name=staff_display_name,
        role=staff_role,
        access_key=staff_access_key,
    )
    demo_staff: Optional[StaffAccount] = staff_summary["account"]

    team_keys = team_staff_keys or {}
    team_staff_statuses: Dict[str, str] = {}
    for ident, disp_name, role_val, _env_var in DEMO_TEAM_STAFF_SPECS:
        res = ensure_demo_staff_account(
            db,
            identifier=ident,
            display_name=disp_name,
            role=role_val,
            access_key=team_keys.get(ident),
        )
        team_staff_statuses[ident] = res["status"]

    now = datetime.now(timezone.utc)
    created_reports: List[str] = []
    skipped_reports: List[str] = []

    for spec in DEMO_SAMPLE_REPORTS:
        wp = (
            db.query(WaterPoint)
            .filter(func.lower(WaterPoint.name) == spec["water_point_name"].lower())
            .first()
        )
        if wp is None:
            skipped_reports.append(spec["water_point_name"])
            continue

        existing_same_demo = (
            db.query(IssueReport)
            .filter(
                IssueReport.water_point_id == wp.id,
                IssueReport.description == spec["description"],
            )
            .first()
        )
        if existing_same_demo is not None:
            skipped_reports.append(spec["water_point_name"])
            continue

        if spec["status"] == ReportStatus.REPORTED_UNAVAILABLE.value:
            existing_active = (
                db.query(IssueReport)
                .filter(
                    IssueReport.water_point_id == wp.id,
                    IssueReport.status == ReportStatus.REPORTED_UNAVAILABLE.value,
                )
                .first()
            )
            if existing_active is not None:
                skipped_reports.append(spec["water_point_name"])
                continue

        reported_at = now - timedelta(hours=spec["hours_ago"])
        report = IssueReport(
            water_point_id=wp.id,
            description=spec["description"],
            status=spec["status"],
            reported_at=reported_at,
            source=ReportSource.WEB.value,
            public_note=spec.get("public_note"),
        )

        if spec["status"] == ReportStatus.REPORTED_UNAVAILABLE.value:
            if spec.get("assign_to_demo_staff") and demo_staff is not None:
                report.assigned_staff_id = demo_staff.id
                report.assigned_at = reported_at + timedelta(minutes=25)
        else:
            resolved_at = now - timedelta(hours=spec.get("resolved_hours_ago", 2))
            report.resolved_at = resolved_at
            report.resolved_by = (
                demo_staff.display_name if demo_staff is not None else staff_display_name
            )
            report.resolved_by_staff_id = demo_staff.id if demo_staff is not None else None
            report.resolution_notes = spec.get("resolution_notes")

        db.add(report)
        db.flush()

        db.add(
            IssueEvent(
                report_id=report.id,
                staff_id=None,
                event_type="created",
                details="Demo issue report logged for presentation.",
                created_at=reported_at,
            )
        )
        if report.assigned_staff_id is not None and report.assigned_at is not None:
            db.add(
                IssueEvent(
                    report_id=report.id,
                    staff_id=report.assigned_staff_id,
                    event_type="claimed",
                    details="Claimed by demo facilities staff.",
                    created_at=report.assigned_at,
                )
            )
        if report.status == ReportStatus.STAFF_CONFIRMED_RESOLVED.value and report.resolved_at:
            db.add(
                IssueEvent(
                    report_id=report.id,
                    staff_id=report.resolved_by_staff_id,
                    event_type="resolved",
                    details=report.resolution_notes or "Confirmed resolved.",
                    created_at=report.resolved_at,
                )
            )

        created_reports.append(spec["water_point_name"])

    db.commit()

    return {
        "cleanup": cleanup_summary,
        "renamed_water_points": renamed_water_points,
        "cleaned_reports": cleaned_reports,
        "inventory": inventory_summary,
        "staff_status": staff_summary["status"],
        "staff_identifier": demo_staff.identifier if demo_staff else None,
        "team_staff_statuses": team_staff_statuses,
        "created_reports": created_reports,
        "skipped_reports": skipped_reports,
    }


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Idempotently seed presentation demo data for Water Harbor."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Run even if ENABLE_PRESENTATION_DEMO_SEED is not set to true",
    )
    args = parser.parse_args(argv)

    enabled = args.force or _is_truthy(os.getenv("ENABLE_PRESENTATION_DEMO_SEED"))
    if not enabled:
        print(
            "Presentation demo seed skipped (ENABLE_PRESENTATION_DEMO_SEED is not enabled)."
        )
        return 0

    staff_identifier = os.getenv("DEMO_STAFF_IDENTIFIER", "demo.admin")
    staff_display_name = os.getenv("DEMO_STAFF_DISPLAY_NAME", "Demo Admin")
    staff_role = os.getenv("DEMO_STAFF_ROLE", "admin")
    staff_access_key = os.getenv("DEMO_STAFF_ACCESS_KEY")
    team_staff_keys = {
        ident: os.getenv(env_var)
        for ident, _disp, _role, env_var in DEMO_TEAM_STAFF_SPECS
    }

    db = SessionLocal()
    try:
        result = seed_presentation_demo(
            db,
            staff_identifier=staff_identifier,
            staff_display_name=staff_display_name,
            staff_role=staff_role,
            staff_access_key=staff_access_key,
            team_staff_keys=team_staff_keys,
        )
        inv = result["inventory"]
        cln = result["cleanup"]
        team_summary = ", ".join(
            f"{k}={v}" for k, v in result["team_staff_statuses"].items()
        )
        print(
            "Presentation demo seed complete: "
            f"cleaned_legacy(wp={cln['removed_water_points']}, loc={cln['removed_locations']}, rep={cln['removed_reports']}), "
            f"locations={len(inv['created_locations'])} created/{len(inv['skipped_locations'])} skipped, "
            f"water_points={len(inv['created_water_points'])} created/{len(inv['skipped_water_points'])} skipped, "
            f"reports={len(result['created_reports'])} created/{len(result['skipped_reports'])} skipped, "
            f"demo_staff={result['staff_status']}, team_staff=({team_summary})."
        )
        return 0
    except ValueError as exc:
        db.rollback()
        print(f"Presentation demo seed error: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
