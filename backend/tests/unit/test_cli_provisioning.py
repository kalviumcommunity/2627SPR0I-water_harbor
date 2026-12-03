"""
Tests for interactive team staff provisioning (Priya, Raushan, Ashwin) and
idempotent campus inventory initialization CLI.
"""
import pytest
from sqlalchemy.orm import Session

from app.cli.init_campus_inventory import (
    initialize_campus_inventory,
    load_inventory_manifest,
)
from app.cli.provision_staff import (
    DEFAULT_TEAM_MEMBERS,
    _parse_role_overrides,
    provision_team_accounts,
)
from app.models.campus_location import CampusLocation
from app.models.staff_account import StaffAccount
from app.models.water_point import WaterPoint


def test_provision_team_accounts_priya_raushan_ashwin_idempotent(db: Session):
    """
    Verify team provisioning creates Priya, Raushan, and Ashwin with configurable
    roles and non-hardcoded keys, and skips existing accounts on re-run.
    """
    test_keys = {
        "priya": "Priya-Test-Key-2026!",
        "raushan": "Raushan-Test-Key-2026!",
        "ashwin": "Ashwin-Test-Key-2026!",
    }
    overrides = _parse_role_overrides(["priya=admin", "raushan=technician", "ashwin=technician"])

    first = provision_team_accounts(
        db,
        members=DEFAULT_TEAM_MEMBERS,
        role_overrides=overrides,
        key_reader=lambda ident, _name: test_keys[ident],
    )
    assert len(first["created"]) == 3
    assert first["skipped"] == []

    accounts = {a.identifier: a for a in db.query(StaffAccount).all()}
    assert set(accounts.keys()) == {"priya", "raushan", "ashwin"}
    assert accounts["priya"].display_name == "Priya"
    assert accounts["priya"].role == "admin"
    assert accounts["raushan"].role == "technician"
    assert accounts["ashwin"].role == "technician"

    # Re-running is strictly idempotent and does not prompt or overwrite
    def fail_if_called(_ident, _name):
        raise AssertionError("key_reader should not be called for existing accounts")

    second = provision_team_accounts(
        db,
        members=DEFAULT_TEAM_MEMBERS,
        role_overrides={"priya": "technician"},
        key_reader=fail_if_called,
    )
    assert second["created"] == []
    assert second["skipped"] == ["priya", "raushan", "ashwin"]
    # Existing role was preserved, not overwritten
    db.refresh(accounts["priya"])
    assert accounts["priya"].role == "admin"


def test_provision_team_rejects_duplicate_access_keys(db: Session):
    with pytest.raises(ValueError, match="already in use"):
        provision_team_accounts(
            db,
            members=DEFAULT_TEAM_MEMBERS,
            default_role="technician",
            key_reader=lambda _ident, _name: "Same-Shared-Key-1234!",
        )


def test_campus_inventory_initialization_idempotent_and_dry_run(db: Session):
    """
    Verify idempotent initialization of hierarchical block-floor locations,
    standalone facilities, and water points without duplicating or overwriting.
    """
    manifest = load_inventory_manifest(
        """
        {
          "campus_locations": [
            {
              "name": "Sample Block A",
              "location_type": "block",
              "floors": ["Ground Floor", "1st Floor"]
            },
            {
              "name": "Sample Facility 1",
              "location_type": "facility",
              "description": "Original description"
            }
          ],
          "water_points": [
            {
              "name": "Block A Ground Cooler",
              "location": "Near Main Lobby",
              "type": "water_cooler",
              "location_path": ["Sample Block A", "Ground Floor"]
            },
            {
              "name": "Facility 1 Filler",
              "location": "Entrance Hall",
              "type": "bottle_filler",
              "location_path": ["Sample Facility 1"]
            }
          ]
        }
        """
    )

    # 1. Dry-run previews creations without committing
    preview = initialize_campus_inventory(db, manifest, dry_run=True)
    assert len(preview["created_locations"]) == 4
    assert len(preview["created_water_points"]) == 2
    assert db.query(CampusLocation).count() == 0
    assert db.query(WaterPoint).count() == 0

    # 2. Live run creates all locations and water points
    first = initialize_campus_inventory(db, manifest, dry_run=False)
    assert len(first["created_locations"]) == 4
    assert first["skipped_locations"] == []
    assert len(first["created_water_points"]) == 2
    assert first["skipped_water_points"] == []

    wp = db.query(WaterPoint).filter(WaterPoint.name == "Block A Ground Cooler").first()
    assert wp is not None
    assert wp.building == "Sample Block A"

    # 3. Second run with modified description skips all existing records without overwriting
    manifest_modified = load_inventory_manifest(
        """
        {
          "campus_locations": [
            {
              "name": "Sample Block A",
              "location_type": "block",
              "floors": ["Ground Floor", "1st Floor"]
            },
            {
              "name": "Sample Facility 1",
              "location_type": "facility",
              "description": "Attempted overwrite"
            }
          ],
          "water_points": [
            {
              "name": "Block A Ground Cooler",
              "location": "Attempted overwrite location",
              "type": "tap",
              "location_path": ["Sample Block A", "Ground Floor"]
            }
          ]
        }
        """
    )
    second = initialize_campus_inventory(db, manifest_modified, dry_run=False)
    assert second["created_locations"] == []
    assert len(second["skipped_locations"]) == 4
    assert second["created_water_points"] == []
    assert second["skipped_water_points"] == ["Block A Ground Cooler"]

    facility = db.query(CampusLocation).filter(CampusLocation.name == "Sample Facility 1").first()
    assert facility.description == "Original description"
    db.refresh(wp)
    assert wp.location == "Near Main Lobby"
    assert wp.type == "water_cooler"
