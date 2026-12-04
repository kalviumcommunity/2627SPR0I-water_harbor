import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.campus_location import CampusLocation
from app.models.water_point import WaterPoint, WaterPointType
from app.services.campus_location_service import campus_location_service


@dataclass
class BlockData:
    name: str
    code: str
    floors: List[str]


@dataclass
class FacilityData:
    name: str
    code: str


@dataclass
class WaterPointData:
    name: str
    location_detail: str
    place: str
    type: str


@dataclass
class ParsedDoc:
    blocks: List[BlockData] = field(default_factory=list)
    facilities: List[FacilityData] = field(default_factory=list)
    water_points: List[WaterPointData] = field(default_factory=list)


@dataclass
class SeedResult:
    created: int
    skipped: int


def _strip_html_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def _get_section(text: str, heading: str) -> str:
    match = re.search(
        rf"^##\s+{re.escape(heading)}\s*$\n(.*?)(?=^##\s+|\Z)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    if not match:
        raise ValueError(f"Required section '## {heading}' is missing.")
    return match.group(1)


def _markdown_table_rows(section: str) -> Iterable[List[str]]:
    for line in section.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        if re.match(r"^\|\s*:?-+", stripped):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if cells and _clean_markdown(cells[0]).lower() not in {
            "category",
            "block",
            "facility",
            "name",
        }:
            yield cells


def _clean_markdown(value: str) -> str:
    value = re.sub(r"^\*\*(.*)\*\*$", r"\1", value.strip())
    value = re.sub(r"`([^`]*)`", r"\1", value)
    return value.strip()


def parse_water_points_doc(text: str) -> ParsedDoc:
    text = text.replace("\r\n", "\n")
    summary = _get_section(text, "Summary")
    academic = _get_section(text, "Academic Blocks")
    facilities_section = _get_section(text, "Campus Facilities")

    summary_counts = {}
    for row in _markdown_table_rows(summary):
        if len(row) != 3:
            raise ValueError(f"Malformed Summary row: {' | '.join(row)}")
        label = _clean_markdown(row[0]).lower()
        count_match = re.search(r"\d+", row[1])
        if not count_match:
            raise ValueError(f"Malformed Summary count row: {' | '.join(row)}")
        if "academic blocks" in label:
            summary_counts["blocks"] = int(count_match.group())
        elif "campus facilities" in label:
            summary_counts["facilities"] = int(count_match.group())
        elif "total locations" in label:
            summary_counts["total"] = int(count_match.group())

    blocks: List[BlockData] = []
    for row in _markdown_table_rows(academic):
        if len(row) != 3:
            raise ValueError(f"Malformed Academic Blocks row: {' | '.join(row)}")
        name = _clean_markdown(row[0])
        code = _clean_markdown(row[1])
        floors = [floor.strip() for floor in row[2].split(",")]
        if not name or not re.match(r"^BLK-\d+$", code):
            raise ValueError(f"Malformed Academic Blocks row: {' | '.join(row)}")
        if not floors or any(not re.match(r"^Floor \d+$", floor) for floor in floors):
            raise ValueError(f"Malformed floor list for {name}: {row[2]}")
        blocks.append(BlockData(name=name, code=code, floors=floors))

    breakdown_match = re.search(
        r"^###\s+Floor Breakdown\s*$\n(.*?)(?=^---$|^##\s+|\Z)",
        academic,
        flags=re.MULTILINE | re.DOTALL,
    )
    if not breakdown_match:
        raise ValueError("Required 'Floor Breakdown' section is missing.")
    breakdown: Dict[str, List[str]] = {}
    current_block = None
    for line in breakdown_match.group(1).splitlines():
        block_match = re.match(r"^-\s+\*\*(.+?)\*\*$", line.strip())
        floor_match = re.match(r"^\s+-\s+(.+?)\s*$", line)
        if block_match:
            current_block = block_match.group(1).strip()
            breakdown[current_block] = []
        elif floor_match and current_block:
            breakdown[current_block].append(floor_match.group(1).strip())

    if len(blocks) != summary_counts.get("blocks", -1):
        raise ValueError(
            f"Summary says {summary_counts.get('blocks')} blocks but Academic Blocks has {len(blocks)}."
        )
    if {block.name for block in blocks} != set(breakdown):
        raise ValueError("Academic Blocks names do not match the Floor Breakdown.")
    for block in blocks:
        if block.floors != breakdown.get(block.name):
            raise ValueError(
                f"Floor mismatch for {block.name}: table={block.floors}, breakdown={breakdown.get(block.name)}"
            )

    facilities: List[FacilityData] = []
    for row in _markdown_table_rows(facilities_section):
        if len(row) != 3:
            raise ValueError(f"Malformed Campus Facilities row: {' | '.join(row)}")
        name = _clean_markdown(row[0])
        code = _clean_markdown(row[1])
        location_type = _clean_markdown(row[2])
        if not name or not re.match(r"^FAC-[A-Z0-9-]+$", code) or location_type != "Facility":
            raise ValueError(f"Malformed Campus Facilities row: {' | '.join(row)}")
        facilities.append(FacilityData(name=name, code=code))

    if len(facilities) != summary_counts.get("facilities", -1):
        raise ValueError(
            f"Summary says {summary_counts.get('facilities')} facilities but Campus Facilities has {len(facilities)}."
        )

    floor_count = sum(len(block.floors) for block in blocks)
    total = floor_count + len(facilities)
    if floor_count != 12:
        raise ValueError(f"Expected 12 floors from the documentation, found {floor_count}.")
    if total != summary_counts.get("total", -1):
        raise ValueError(
            f"Summary total mismatch: expected {summary_counts.get('total')}, calculated {total}."
        )

    water_points: List[WaterPointData] = []
    without_comments = _strip_html_comments(text)
    water_match = re.search(
        r"^##\s+Water Points\s*$\n(.*?)(?=^##\s+|\Z)",
        without_comments,
        flags=re.MULTILINE | re.DOTALL,
    )
    if water_match:
        valid_types = {item.value for item in WaterPointType}
        for row in _markdown_table_rows(water_match.group(1)):
            if len(row) != 4:
                raise ValueError(f"Malformed Water Points row: {' | '.join(row)}")
            name, location_detail, place, type_value = (
                _clean_markdown(cell) for cell in row
            )
            if type_value not in valid_types:
                raise ValueError(
                    f"Invalid water-point type '{type_value}' in row: {' | '.join(row)}"
                )
            if not name or not location_detail or not place:
                raise ValueError(f"Malformed Water Points row: {' | '.join(row)}")
            water_points.append(
                WaterPointData(
                    name=name,
                    location_detail=location_detail,
                    place=place,
                    type=type_value,
                )
            )

    return ParsedDoc(blocks=blocks, facilities=facilities, water_points=water_points)


def _find_sibling(db: Session, parent_id: Optional[int], name: str) -> Optional[CampusLocation]:
    return (
        db.query(CampusLocation)
        .filter(CampusLocation.parent_id == parent_id)
        .filter(func.lower(CampusLocation.name) == name.lower())
        .first()
    )


def seed_from_doc(db: Session, parsed: ParsedDoc, dry_run: bool = False) -> SeedResult:
    created = 0
    skipped = 0
    try:
        campus_location_service._acquire_tree_lock(db)

        block_ids: Dict[str, Optional[int]] = {}
        facility_ids: Dict[str, Optional[int]] = {}
        floor_ids: Dict[str, Optional[int]] = {}

        for position, block in enumerate(parsed.blocks, start=1):
            existing = db.query(CampusLocation).filter(CampusLocation.code == block.code).first()
            if existing is None:
                existing = _find_sibling(db, None, block.name)
            if existing is not None:
                block_ids[block.code] = existing.id
                skipped += 1
            elif dry_run:
                block_ids[block.code] = None
                created += 1
            else:
                existing = CampusLocation(
                    name=block.name,
                    code=block.code,
                    location_type="block",
                    parent_id=None,
                    display_order=position,
                    is_active=True,
                )
                db.add(existing)
                db.flush()
                block_ids[block.code] = existing.id
                created += 1

            for floor_position, floor_name in enumerate(block.floors, start=1):
                parent_id = block_ids[block.code]
                existing_floor = _find_sibling(db, parent_id, floor_name)
                floor_key = f"{block.code}>{floor_name}"
                if existing_floor is not None:
                    floor_ids[floor_key] = existing_floor.id
                    skipped += 1
                elif dry_run:
                    floor_ids[floor_key] = None
                    created += 1
                else:
                    existing_floor = CampusLocation(
                        name=floor_name,
                        code=None,
                        location_type="floor",
                        parent_id=parent_id,
                        display_order=floor_position,
                        is_active=True,
                    )
                    db.add(existing_floor)
                    db.flush()
                    floor_ids[floor_key] = existing_floor.id
                    created += 1

        for position, facility in enumerate(parsed.facilities, start=1):
            existing = db.query(CampusLocation).filter(CampusLocation.code == facility.code).first()
            if existing is None:
                existing = _find_sibling(db, None, facility.name)
            if existing is not None:
                facility_ids[facility.code] = existing.id
                skipped += 1
            elif dry_run:
                facility_ids[facility.code] = None
                created += 1
            else:
                existing = CampusLocation(
                    name=facility.name,
                    code=facility.code,
                    location_type="facility",
                    parent_id=None,
                    display_order=position,
                    is_active=True,
                )
                db.add(existing)
                db.flush()
                facility_ids[facility.code] = existing.id
                created += 1

        for point in parsed.water_points:
            place_parts = [part.strip() for part in point.place.split(">")]
            campus_location_id: Optional[int] = None
            building: Optional[str] = None
            if len(place_parts) == 2:
                block_code = place_parts[0]
                block = next(
                    (item for item in parsed.blocks if item.code == block_code),
                    None,
                )
                if block is None:
                    raise ValueError(
                        f"Water point '{point.name}' references unknown block code '{block_code}'."
                    )
                floor_name = place_parts[1]
                if floor_name not in block.floors:
                    raise ValueError(
                        f"Water point '{point.name}' references unknown floor '{floor_name}' for {block.name}."
                    )
                campus_location_id = floor_ids.get(f"{block_code}>{floor_name}")
                building = block.name
            elif len(place_parts) == 1:
                facility = next(
                    (item for item in parsed.facilities if item.code == place_parts[0]),
                    None,
                )
                if facility is None:
                    raise ValueError(
                        f"Water point '{point.name}' references unknown facility code '{place_parts[0]}'."
                    )
                campus_location_id = facility_ids[facility.code]
                building = facility.name
            else:
                raise ValueError(
                    f"Malformed Place '{point.place}' for water point '{point.name}'."
                )

            existing_point = None
            if campus_location_id is not None:
                existing_point = (
                    db.query(WaterPoint)
                    .filter(WaterPoint.name == point.name)
                    .filter(WaterPoint.campus_location_id == campus_location_id)
                    .first()
                )
            if existing_point is not None:
                skipped += 1
            elif dry_run:
                created += 1
            else:
                db.add(
                    WaterPoint(
                        name=point.name,
                        location=point.location_detail,
                        building=building,
                        type=point.type,
                        campus_location_id=campus_location_id,
                        is_active=True,
                    )
                )
                created += 1

        if dry_run:
            db.rollback()
        else:
            db.commit()
        return SeedResult(created=created, skipped=skipped)
    except Exception:
        db.rollback()
        raise


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Seed campus locations and optional water points from docs/water_points.md."
    )
    default_doc = Path(__file__).resolve().parents[3] / "docs" / "water_points.md"
    parser.add_argument("--doc", dest="doc_path", default=str(default_doc))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    try:
        doc_path = Path(args.doc_path).resolve()
        parsed = parse_water_points_doc(doc_path.read_text(encoding="utf-8"))
        db = SessionLocal()
        try:
            result = seed_from_doc(db, parsed, dry_run=args.dry_run)
        finally:
            db.close()
    except Exception as exc:
        print(f"Seed failed: {exc}", file=sys.stderr)
        return 1

    if not parsed.water_points:
        print("0 water points defined in doc")
    print(f"{result.created} created, {result.skipped} skipped")
    if args.dry_run:
        print("Dry run: no rows were written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
