from pathlib import Path

from sqlalchemy.orm import Session

from app.cli.seed_campus_locations import parse_water_points_doc, seed_from_doc
from app.models.campus_location import CampusLocation
from app.models.water_point import WaterPoint


REAL_DOC = Path(__file__).resolve().parents[3] / "docs" / "water_points.md"


def test_seed_locations_is_idempotent_and_preserves_renames(db: Session):
    parsed = parse_water_points_doc(REAL_DOC.read_text(encoding="utf-8"))

    first = seed_from_doc(db, parsed)
    assert first.created == 23
    assert first.skipped == 0
    assert db.query(CampusLocation).count() == 23

    block_one = (
        db.query(CampusLocation)
        .filter(CampusLocation.code == "BLK-1")
        .one()
    )
    block_one.name = "Central Library"
    db.commit()

    second = seed_from_doc(db, parsed)
    assert second.created == 0
    assert db.query(CampusLocation).count() == 23
    db.refresh(block_one)
    assert block_one.name == "Central Library"


def test_dry_run_writes_nothing(db: Session):
    parsed = parse_water_points_doc(REAL_DOC.read_text(encoding="utf-8"))
    result = seed_from_doc(db, parsed, dry_run=True)
    assert result.created == 23
    assert db.query(CampusLocation).count() == 0
    assert db.query(WaterPoint).count() == 0


def test_seed_water_point_uses_floor_or_facility_location(db: Session):
    original = REAL_DOC.read_text(encoding="utf-8")
    text = original.split("## Water Points", 1)[0] + """

## Water Points
| Name | Location detail | Place | Type |
| :--- | :--- | :--- | :--- |
| North Cooler | Near Lab 101 | BLK-1 > Floor 1 | water_cooler |
| Canteen Dispenser | Entrance counter | FAC-CANTEEN | dispenser |
"""
    parsed = parse_water_points_doc(text)
    result = seed_from_doc(db, parsed)
    assert result.created == 25

    north = db.query(WaterPoint).filter(WaterPoint.name == "North Cooler").one()
    floor = db.query(CampusLocation).filter(CampusLocation.id == north.campus_location_id).one()
    assert floor.name == "Floor 1"
    assert north.building == "Block 1"

    canteen = db.query(WaterPoint).filter(WaterPoint.name == "Canteen Dispenser").one()
    facility = db.query(CampusLocation).filter(CampusLocation.id == canteen.campus_location_id).one()
    assert facility.code == "FAC-CANTEEN"
    assert canteen.building == "Canteen"
