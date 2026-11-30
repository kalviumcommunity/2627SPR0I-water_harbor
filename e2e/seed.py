"""
Idempotent test database seeding script for Playwright E2E tests (BL-4.3).
Provisions staff accounts via provision_staff_account and seeds baseline
campus locations and water points.
"""
import os
import sys
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(backend_dir))

from app.cli.provision_staff import provision_staff_account
from app.db.session import SessionLocal
from app.models.campus_location import CampusLocation
from app.models.report import IssueReport, ReportStatus
from app.models.staff_account import StaffAccount
from app.models.water_point import WaterPoint, WaterPointType


def seed_e2e_data():
    identifier = os.getenv("E2E_STAFF_IDENTIFIER", "admin").strip().lower()
    plain_key = os.getenv("E2E_STAFF_KEY", "admin12345678")

    db = SessionLocal()
    try:
        # 1. Staff Account
        existing_staff = db.query(StaffAccount).filter(StaffAccount.identifier == identifier).first()
        if not existing_staff:
            provision_staff_account(
                db=db,
                identifier=identifier,
                display_name="E2E Administrator",
                plain_key=plain_key,
                role="admin",
                is_active=True,
            )
            print(f"Created staff account '{identifier}' with admin role")
        else:
            print(f"Staff account '{identifier}' already exists")

        # 2. Campus Locations
        loc_eng = db.query(CampusLocation).filter(CampusLocation.code == "ENG").first()
        if not loc_eng:
            loc_eng = CampusLocation(
                name="Engineering Block",
                code="ENG",
                location_type="building",
                is_active=True,
            )
            db.add(loc_eng)
            db.flush()
            print("Created campus location 'Engineering Block'")

        loc_lib = db.query(CampusLocation).filter(CampusLocation.code == "LIB").first()
        if not loc_lib:
            loc_lib = CampusLocation(
                name="Central Library",
                code="LIB",
                location_type="building",
                is_active=True,
            )
            db.add(loc_lib)
            db.flush()
            print("Created campus location 'Central Library'")

        # 3. Water Points
        wp_eng = db.query(WaterPoint).filter(WaterPoint.name == "Engineering Water Point 1").first()
        if not wp_eng:
            wp_eng = WaterPoint(
                name="Engineering Water Point 1",
                location="Floor 1 Lobby",
                building="Engineering Block",
                type=WaterPointType.BOTTLE_FILLER.value,
                campus_location_id=loc_eng.id,
                is_active=True,
            )
            db.add(wp_eng)
            db.flush()
            print("Created water point 'Engineering Water Point 1'")

        wp_lib = db.query(WaterPoint).filter(WaterPoint.name == "Library Hydration Station 1F").first()
        if not wp_lib:
            wp_lib = WaterPoint(
                name="Library Hydration Station 1F",
                location="North Wing, near study area 102",
                building="Central Library",
                type=WaterPointType.WATER_COOLER.value,
                campus_location_id=loc_lib.id,
                is_active=True,
            )
            db.add(wp_lib)
            db.flush()
            print("Created water point 'Library Hydration Station 1F'")

        wp_sci = db.query(WaterPoint).filter(WaterPoint.name == "Science Complex Station").first()
        if not wp_sci:
            wp_sci = WaterPoint(
                name="Science Complex Station",
                location="Ground Floor Foyer",
                building="Science Complex",
                type=WaterPointType.DRINKING_FOUNTAIN.value,
                campus_location_id=None,
                is_active=True,
            )
            db.add(wp_sci)
            db.flush()
            print("Created water point 'Science Complex Station'")

        # 4. Baseline Issue Reports
        rep_lib = db.query(IssueReport).filter(IssueReport.water_point_id == wp_lib.id).first()
        if not rep_lib:
            rep_lib = IssueReport(
                water_point_id=wp_lib.id,
                description="Water pressure is low and dispenser runs warm",
                status=ReportStatus.REPORTED_UNAVAILABLE.value,
            )
            db.add(rep_lib)
            print("Created active issue report for Library Hydration Station 1F")

        rep_sci = db.query(IssueReport).filter(IssueReport.water_point_id == wp_sci.id).first()
        if not rep_sci:
            rep_sci = IssueReport(
                water_point_id=wp_sci.id,
                description="Filter cartridge replaced and flow verified",
                status=ReportStatus.STAFF_CONFIRMED_RESOLVED.value,
                resolved_by="facilities-lead",
            )
            db.add(rep_sci)
            print("Created resolved issue report for Science Complex Station")

        db.commit()
        print("E2E database seeding completed successfully")
    except Exception as e:
        db.rollback()
        print(f"Error during E2E database seeding: {e}", file=sys.stderr)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_e2e_data()
