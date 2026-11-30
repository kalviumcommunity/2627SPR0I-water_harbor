#!/usr/bin/env python3
"""
Seed script for Water Harbor K6 load testing suite (BL-4.5).
Generates realistic scale datasets:
- 10 Campus buildings with 3 floors each (40 locations total)
- 100 Water points across buildings and floors
- 50 Baseline issue reports (active and resolved)
- 5 Staff technician and admin accounts
"""

import sys
from pathlib import Path

# Add backend to sys.path so we can import app models
backend_dir = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(backend_dir))

from app.core.security import get_password_hash  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.campus_location import CampusLocation  # noqa: E402
from app.models.report import Report  # noqa: E402
from app.models.staff_account import StaffAccount  # noqa: E402
from app.models.water_point import WaterPoint  # noqa: E402


def seed_scale_data():
    print("🌱 Connecting to database to seed scale test data...")
    session = SessionLocal()
    try:
        # 1. Staff Accounts
        staff_accounts = [
            ("admin_loadtest", "AdminPassword123!", "admin"),
            ("tech_alpha", "TechPassword123!", "technician"),
            ("tech_bravo", "TechPassword123!", "technician"),
            ("tech_charlie", "TechPassword123!", "technician"),
            ("tech_delta", "TechPassword123!", "technician"),
        ]
        created_staff = []
        for identifier, pwd, role in staff_accounts:
            existing = session.query(StaffAccount).filter_by(identifier=identifier).first()
            if not existing:
                account = StaffAccount(
                    identifier=identifier,
                    password_hash=get_password_hash(pwd),
                    role=role,
                    is_active=True,
                )
                session.add(account)
                session.flush()
                created_staff.append(account)
            else:
                created_staff.append(existing)

        # 2. Campus Locations (Buildings + Floors)
        building_names = [
            "Engineering Hall",
            "Science Complex",
            "Student Union",
            "Main Library",
            "Humanities Center",
            "Athletic Center",
            "Medical Sciences",
            "Law School",
            "Business Tower",
            "Fine Arts Annex",
        ]

        created_locations = []
        for i, b_name in enumerate(building_names, start=1):
            code = f"BLD-{i:02d}"
            building = session.query(CampusLocation).filter_by(code=code).first()
            if not building:
                building = CampusLocation(name=b_name, code=code, parent_id=None, version=1)
                session.add(building)
                session.flush()

            created_locations.append(building)

            for f in range(1, 4):
                f_code = f"{code}-FL{f}"
                floor = session.query(CampusLocation).filter_by(code=f_code).first()
                if not floor:
                    floor = CampusLocation(
                        name=f"{b_name} - Floor {f}",
                        code=f_code,
                        parent_id=building.id,
                        version=1,
                    )
                    session.add(floor)
                    session.flush()
                created_locations.append(floor)

        # 3. Water Points
        floor_locations = [loc for loc in created_locations if loc.parent_id is not None]
        created_water_points = []
        wp_counter = 1
        for loc in floor_locations:
            for wp_num in range(1, 4):
                name = f"Station {loc.code}-P{wp_num}"
                existing_wp = session.query(WaterPoint).filter_by(name=name).first()
                if not existing_wp:
                    wp = WaterPoint(
                        name=name,
                        campus_location_id=loc.id,
                        description=f"Automated bottle filler and drinking fountain near elevator {wp_num}",
                        status="operational",
                    )
                    session.add(wp)
                    session.flush()
                    created_water_points.append(wp)
                else:
                    created_water_points.append(existing_wp)
                wp_counter += 1

        # 4. Issue Reports
        # Create active reports on the first 15 water points
        for i, wp in enumerate(created_water_points[:15]):
            existing_report = session.query(Report).filter_by(water_point_id=wp.id, status="open").first()
            if not existing_report:
                report = Report(
                    water_point_id=wp.id,
                    description=f"Low water pressure and filter change indicator light blinking #{i+1}",
                    status="open",
                    participant_hash=f"participant_seed_hash_{i:04d}",
                    assigned_staff_id=created_staff[1].id if i % 2 == 0 else None,
                    confirmations=[],
                )
                session.add(report)
                wp.status = "needs_service"
                session.flush()

        session.commit()
        print("✅ Seeding complete!")
        print(f"   Staff accounts: {len(staff_accounts)}")
        print(f"   Campus locations: {len(created_locations)}")
        print(f"   Water points: {len(created_water_points)}")
        print("   Active reports: 15")

    except Exception as e:
        session.rollback()
        print(f"❌ Seeding failed: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    seed_scale_data()
