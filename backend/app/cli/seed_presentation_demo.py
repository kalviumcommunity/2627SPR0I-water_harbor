"""
Isolated, opt-in, idempotent presentation demo data seeder for Water Harbor.

This module is strictly separated from ``app.db.seed`` (which remains a no-op for
normal production deployments) and from ``e2e/seed.py`` (which is test-only).

Behavior:
- Runs only when ``ENABLE_PRESENTATION_DEMO_SEED=true`` (or ``--force`` CLI flag).
- Idempotently creates 3 campus locations (Main Block, Library Block, Food Court),
  their floors, 7 clearly labeled ``[Demo]`` water points, and 5 sample ``[Demo]``
  issue reports spanning unresolved (unassigned + claimed) and resolved statuses.
- Optionally provisions one clearly labeled presentation demo staff account using
  Argon2id hashing when ``DEMO_STAFF_ACCESS_KEY`` is configured (>= 12 chars).
- Never deletes, truncates, or overwrites existing database records.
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
from app.db.session import SessionLocal
from app.models.issue_event import IssueEvent
from app.models.report import IssueReport, ReportSource, ReportStatus
from app.models.staff_account import StaffAccount
from app.models.water_point import WaterPoint

DEMO_INVENTORY_MANIFEST: Dict[str, Any] = {
    "campus_locations": [
        {
            "name": "Main Block",
            "location_type": "block",
            "description": "[Demo] Central academic building",
            "floors": [
                {"name": "Ground Floor", "description": "[Demo] Main Block Ground Floor"},
                {"name": "First Floor", "description": "[Demo] Main Block First Floor"},
                {"name": "Second Floor", "description": "[Demo] Main Block Second Floor"},
            ],
        },
        {
            "name": "Library Block",
            "location_type": "block",
            "description": "[Demo] Central campus library",
            "floors": [
                {"name": "Ground Floor", "description": "[Demo] Library Block Ground Floor"},
                {"name": "First Floor", "description": "[Demo] Library Block First Floor"},
            ],
        },
        {
            "name": "Food Court",
            "location_type": "block",
            "description": "[Demo] Student dining and refreshment hub",
            "floors": [
                {"name": "Ground Floor", "description": "[Demo] Food Court Ground Floor"},
                {"name": "First Floor", "description": "[Demo] Food Court Mezzanine Level"},
            ],
        },
    ],
    "water_points": [
        {
            "name": "Main Block Ground Cooler [Demo]",
            "location": "Near Main Lobby & Reception Desk",
            "type": "water_cooler",
            "location_path": ["Main Block", "Ground Floor"],
        },
        {
            "name": "Main Block 1F Bottle Filler [Demo]",
            "location": "East Wing Corridor, Outside Seminar Hall 104",
            "type": "bottle_filler",
            "location_path": ["Main Block", "First Floor"],
        },
        {
            "name": "Main Block 2F Purifier [Demo]",
            "location": "North Stairwell Landing, Near Lab 202",
            "type": "purifier",
            "location_path": ["Main Block", "Second Floor"],
        },
        {
            "name": "Library Ground Dispenser [Demo]",
            "location": "Reading Room Entrance, Left Alcove",
            "type": "dispenser",
            "location_path": ["Library Block", "Ground Floor"],
        },
        {
            "name": "Library 1F Bottle Filler [Demo]",
            "location": "Quiet Study Zone, Near Reference Stacks",
            "type": "bottle_filler",
            "location_path": ["Library Block", "First Floor"],
        },
        {
            "name": "Food Court Central Cooler [Demo]",
            "location": "Main Seating Hall, Beside Billing Counter",
            "type": "water_cooler",
            "location_path": ["Food Court", "Ground Floor"],
        },
        {
            "name": "Food Court Mezzanine Fountain [Demo]",
            "location": "Upper Dining Terrace, Near Elevator",
            "type": "drinking_fountain",
            "location_path": ["Food Court", "First Floor"],
        },
    ],
}

DEMO_SAMPLE_REPORTS: List[Dict[str, Any]] = [
    {
        "water_point_name": "Main Block Ground Cooler [Demo]",
        "description": "[Demo] No water dispensing from the cold tap after morning rush.",
        "status": ReportStatus.REPORTED_UNAVAILABLE.value,
        "hours_ago": 3,
        "assign_to_demo_staff": False,
        "public_note": None,
    },
    {
        "water_point_name": "Library Ground Dispenser [Demo]",
        "description": "[Demo] Filter indicator blinking red and water flow is very slow.",
        "status": ReportStatus.REPORTED_UNAVAILABLE.value,
        "hours_ago": 5,
        "assign_to_demo_staff": True,
        "public_note": "[Demo] Technician inspected cartridge; replacement filter scheduled.",
    },
    {
        "water_point_name": "Food Court Central Cooler [Demo]",
        "description": "[Demo] Water is dispensing warm and the drip tray is overflowing.",
        "status": ReportStatus.REPORTED_UNAVAILABLE.value,
        "hours_ago": 1,
        "assign_to_demo_staff": False,
        "public_note": None,
    },
    {
        "water_point_name": "Main Block 1F Bottle Filler [Demo]",
        "description": "[Demo] Sensor spout was unresponsive when filling bottles.",
        "status": ReportStatus.STAFF_CONFIRMED_RESOLVED.value,
        "hours_ago": 18,
        "resolved_hours_ago": 12,
        "resolution_notes": "[Demo] Replaced infrared sensor module and verified steady flow.",
    },
    {
        "water_point_name": "Food Court Mezzanine Fountain [Demo]",
        "description": "[Demo] Low pressure on drinking fountain nozzle.",
        "status": ReportStatus.STAFF_CONFIRMED_RESOLVED.value,
        "hours_ago": 28,
        "resolved_hours_ago": 20,
        "resolution_notes": "[Demo] Cleaned inlet strainer valve and restored normal pressure.",
    },
]


def _is_truthy(value: Optional[str]) -> bool:
    if value is None:
        return False
    return value.strip().lower() in ("1", "true", "yes", "on")


def ensure_demo_staff_account(
    db: Session,
    identifier: str,
    display_name: str,
    role: str,
    access_key: Optional[str],
) -> Dict[str, Any]:
    """
    Idempotently provision a single presentation demo staff account using Argon2id.
    Never modifies an existing account and never logs the access key.
    """
    ident = identifier.strip().lower()
    existing = db.query(StaffAccount).filter(StaffAccount.identifier == ident).first()
    if existing is not None:
        return {"status": "skipped", "account": existing}

    if not access_key or not access_key.strip():
        return {"status": "missing_key", "account": None}

    trimmed_key = access_key.strip()
    if len(trimmed_key) < MIN_KEY_LENGTH:
        raise ValueError(
            f"DEMO_STAFF_ACCESS_KEY must be at least {MIN_KEY_LENGTH} characters long."
        )

    account = provision_staff_account(
        db,
        identifier=ident,
        display_name=display_name.strip() or "Demo Facilities Staff",
        plain_key=trimmed_key,
        role=role.strip().lower() or "admin",
        is_active=True,
    )
    return {"status": "created", "account": account}


def seed_presentation_demo(
    db: Session,
    *,
    staff_identifier: str = "demo-staff",
    staff_display_name: str = "Demo Facilities Staff",
    staff_role: str = "admin",
    staff_access_key: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Idempotently populate presentation demo locations, water points, sample
    issue reports, and (when ``staff_access_key`` is provided) one demo staff
    account. Existing database records are never deleted or overwritten.
    """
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

        # Idempotency: if a report with this exact demo description already exists
        # for this water point (in any status), never re-insert it.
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

        # Respect the partial unique index uq_active_report_per_water_point:
        # if another active report already exists on this water point, skip.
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
        "inventory": inventory_summary,
        "staff_status": staff_summary["status"],
        "staff_identifier": demo_staff.identifier if demo_staff else None,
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

    staff_identifier = os.getenv("DEMO_STAFF_IDENTIFIER", "demo-staff")
    staff_display_name = os.getenv("DEMO_STAFF_DISPLAY_NAME", "Demo Facilities Staff")
    staff_role = os.getenv("DEMO_STAFF_ROLE", "admin")
    staff_access_key = os.getenv("DEMO_STAFF_ACCESS_KEY")

    db = SessionLocal()
    try:
        result = seed_presentation_demo(
            db,
            staff_identifier=staff_identifier,
            staff_display_name=staff_display_name,
            staff_role=staff_role,
            staff_access_key=staff_access_key,
        )
        inv = result["inventory"]
        print(
            "Presentation demo seed complete: "
            f"locations={len(inv['created_locations'])} created/{len(inv['skipped_locations'])} skipped, "
            f"water_points={len(inv['created_water_points'])} created/{len(inv['skipped_water_points'])} skipped, "
            f"reports={len(result['created_reports'])} created/{len(result['skipped_reports'])} skipped, "
            f"demo_staff={result['staff_status']}."
        )
        if result["staff_status"] == "missing_key":
            print(
                "Note: DEMO_STAFF_ACCESS_KEY is not set; demo staff account was not provisioned."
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
