"""
Idempotent campus inventory initialization CLI for Campus WaterPoint Board.

Creates hierarchical ``campus_locations`` (e.g., blocks, block-floor nodes, and
standalone campus facilities) and optional ``water_points`` from a user-supplied
JSON manifest without ever duplicating or overwriting existing records.

Usage (from ``backend/``):
    python -m app.cli.init_campus_inventory --print-template
    python -m app.cli.init_campus_inventory --file /path/to/campus_inventory.json --dry-run
    python -m app.cli.init_campus_inventory --file /path/to/campus_inventory.json
"""
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.campus_location import (
    ALLOWED_PARENT_TYPES,
    CampusLocation,
    CampusLocationType,
)
from app.models.water_point import WaterPoint, WaterPointType
from app.services.campus_location_service import campus_location_service

_VALID_LOCATION_TYPES = {t.value for t in CampusLocationType}
_VALID_WATER_POINT_TYPES = {t.value for t in WaterPointType}
_BUILDING_LIKE_TYPES = (
    CampusLocationType.BUILDING.value,
    CampusLocationType.FACILITY.value,
    CampusLocationType.BLOCK.value,
)

MANIFEST_TEMPLATE: Dict[str, Any] = {
    "campus_locations": [
        {
            "name": "<Block Name>",
            "location_type": "block",
            "floors": [
                {"name": "<Floor 1 Name>"},
                {"name": "<Floor 2 Name>"},
            ],
        },
        {
            "name": "<Facility Name>",
            "location_type": "facility",
        },
    ],
    "water_points": [
        {
            "name": "<Water Point Name>",
            "location": "<Specific location landmark>",
            "type": "water_cooler",
            "location_path": ["<Block Name>", "<Floor 1 Name>"],
        }
    ],
}


def _normalize_name(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string.")
    return value.strip()


def _validate_parent_rule(location_type: str, parent_type: Optional[str], name: str) -> None:
    child_enum = CampusLocationType(location_type)
    parent_enum = CampusLocationType(parent_type) if parent_type else None
    allowed = ALLOWED_PARENT_TYPES.get(child_enum, set())
    if parent_enum not in allowed:
        raise ValueError(
            f"Location '{name}' of type '{location_type}' cannot have parent type '{parent_type}'."
        )


def _find_existing_location(
    db: Session,
    name: str,
    location_type: str,
    parent_id: Optional[int],
) -> Optional[CampusLocation]:
    query = db.query(CampusLocation).filter(
        func.lower(CampusLocation.name) == name.lower(),
        CampusLocation.location_type == location_type,
    )
    if parent_id is None:
        query = query.filter(CampusLocation.parent_id.is_(None))
    else:
        query = query.filter(CampusLocation.parent_id == parent_id)
    return query.first()


def _find_existing_water_point(
    db: Session,
    name: str,
    location: str,
    campus_location_id: Optional[int],
) -> Optional[WaterPoint]:
    query = db.query(WaterPoint).filter(func.lower(WaterPoint.name) == name.lower())
    if campus_location_id is not None:
        query = query.filter(WaterPoint.campus_location_id == campus_location_id)
    else:
        query = query.filter(
            WaterPoint.campus_location_id.is_(None),
            func.lower(WaterPoint.location) == location.lower(),
        )
    return query.first()


def _flatten_location_entries(
    raw_locations: List[Dict[str, Any]],
) -> List[Tuple[Tuple[str, ...], str, Optional[str]]]:
    """
    Convert nested or flat location definitions into an ordered list of
    ``(path_tuple, location_type, description)`` where parents always precede children.

    Supports both:
    - Nested blocks/buildings/facilities with ``floors`` or ``children`` lists
    - Flat entries with an explicit ``parent_path`` (list of ancestor names)
    """
    flattened: List[Tuple[Tuple[str, ...], str, Optional[str]]] = []
    seen_paths = set()

    def _visit(
        entry: Dict[str, Any],
        inherited_parent_path: Tuple[str, ...] = (),
        forced_type: Optional[str] = None,
    ) -> None:
        if not isinstance(entry, dict):
            raise ValueError("Each campus_locations item must be a JSON object.")

        name = _normalize_name(entry.get("name"), "campus_locations[].name")
        loc_type = (forced_type or entry.get("location_type") or "").strip().lower()
        if loc_type not in _VALID_LOCATION_TYPES:
            raise ValueError(
                f"Invalid location_type '{loc_type}' for '{name}'. "
                f"Allowed: {sorted(_VALID_LOCATION_TYPES)}."
            )

        raw_parent_path = entry.get("parent_path")
        if raw_parent_path is not None:
            if not isinstance(raw_parent_path, list) or not all(
                isinstance(p, str) and p.strip() for p in raw_parent_path
            ):
                raise ValueError(
                    f"parent_path for '{name}' must be a list of non-empty strings."
                )
            parent_path = tuple(p.strip() for p in raw_parent_path)
        else:
            parent_path = inherited_parent_path

        full_path = parent_path + (name,)
        key = tuple(p.lower() for p in full_path)
        if key in seen_paths:
            raise ValueError(f"Duplicate campus location path in manifest: {' > '.join(full_path)}")
        seen_paths.add(key)

        desc = entry.get("description")
        description = desc.strip() if isinstance(desc, str) and desc.strip() else None
        flattened.append((full_path, loc_type, description))

        for floor in entry.get("floors") or []:
            if isinstance(floor, str):
                _visit({"name": floor}, inherited_parent_path=full_path, forced_type="floor")
            else:
                _visit(floor, inherited_parent_path=full_path, forced_type="floor")

        for child in entry.get("children") or []:
            _visit(child, inherited_parent_path=full_path)

    for item in raw_locations:
        _visit(item)

    return flattened


def load_inventory_manifest(raw_text: str) -> Dict[str, Any]:
    """Parse and validate a JSON campus inventory manifest."""
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON manifest: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError("Manifest root must be a JSON object.")

    raw_locations = data.get("campus_locations", [])
    raw_water_points = data.get("water_points", [])
    if not isinstance(raw_locations, list):
        raise ValueError("'campus_locations' must be a JSON array.")
    if not isinstance(raw_water_points, list):
        raise ValueError("'water_points' must be a JSON array.")
    if not raw_locations and not raw_water_points:
        raise ValueError(
            "Manifest must contain at least one entry in 'campus_locations' or 'water_points'."
        )

    return {
        "campus_locations": raw_locations,
        "water_points": raw_water_points,
    }


def initialize_campus_inventory(
    db: Session,
    manifest: Dict[str, Any],
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Idempotently initialize campus locations and water points from ``manifest``.

    Existing records are never modified or overwritten; only missing records are
    inserted. When ``dry_run=True``, all database writes are rolled back and a
    preview summary is returned.
    """
    flattened_locations = _flatten_location_entries(manifest.get("campus_locations", []))

    created_locations: List[str] = []
    skipped_locations: List[str] = []
    created_water_points: List[str] = []
    skipped_water_points: List[str] = []

    # Map normalized path tuple -> CampusLocation (both pre-existing and newly created)
    path_to_location: Dict[Tuple[str, ...], CampusLocation] = {}

    # Pre-index existing locations in DB by their full normalized path
    existing_all = db.query(CampusLocation).all()
    existing_by_id = {loc.id: loc for loc in existing_all}
    for loc in existing_all:
        parts: List[str] = []
        cursor: Optional[CampusLocation] = loc
        seen = set()
        while cursor is not None and cursor.id not in seen:
            seen.add(cursor.id)
            parts.insert(0, cursor.name.strip().lower())
            cursor = existing_by_id.get(cursor.parent_id) if cursor.parent_id else None
        path_to_location[tuple(parts)] = loc

    for full_path, loc_type, description in flattened_locations:
        name = full_path[-1]
        parent_path_norm = tuple(p.lower() for p in full_path[:-1])
        parent_loc: Optional[CampusLocation] = None
        if parent_path_norm:
            parent_loc = path_to_location.get(parent_path_norm)
            if parent_loc is None:
                raise ValueError(
                    f"Parent location path '{' > '.join(full_path[:-1])}' not found for '{name}'."
                )

        _validate_parent_rule(
            loc_type,
            parent_loc.location_type if parent_loc else None,
            name,
        )

        existing = _find_existing_location(
            db,
            name=name,
            location_type=loc_type,
            parent_id=parent_loc.id if parent_loc else None,
        )
        display_path = " > ".join(full_path)
        norm_path = tuple(p.lower() for p in full_path)

        if existing is not None:
            path_to_location[norm_path] = existing
            skipped_locations.append(display_path)
            continue

        loc_obj = CampusLocation(
            name=name,
            location_type=loc_type,
            parent_id=parent_loc.id if parent_loc else None,
            description=description,
            is_active=True,
        )
        db.add(loc_obj)
        db.flush()
        path_to_location[norm_path] = loc_obj
        created_locations.append(display_path)

    # Refresh location path lookup for deriving building labels on water points
    path_lookup = campus_location_service.build_path_lookup(db)

    for wp_entry in manifest.get("water_points", []):
        if not isinstance(wp_entry, dict):
            raise ValueError("Each water_points item must be a JSON object.")

        name = _normalize_name(wp_entry.get("name"), "water_points[].name")
        location_desc = _normalize_name(wp_entry.get("location"), "water_points[].location")

        raw_type = wp_entry.get("type")
        wp_type: Optional[str] = None
        if raw_type is not None and str(raw_type).strip():
            wp_type = str(raw_type).strip().lower()
            if wp_type not in _VALID_WATER_POINT_TYPES:
                raise ValueError(
                    f"Invalid water point type '{wp_type}' for '{name}'. "
                    f"Allowed: {sorted(_VALID_WATER_POINT_TYPES)}."
                )

        campus_location_id: Optional[int] = None
        derived_building: Optional[str] = None
        raw_loc_path = wp_entry.get("location_path")
        if raw_loc_path is not None:
            if not isinstance(raw_loc_path, list) or not raw_loc_path:
                raise ValueError(
                    f"location_path for water point '{name}' must be a non-empty list of names."
                )
            norm_wp_path = tuple(str(p).strip().lower() for p in raw_loc_path)
            linked = path_to_location.get(norm_wp_path)
            if linked is None:
                raise ValueError(
                    f"location_path '{' > '.join(map(str, raw_loc_path))}' not found "
                    f"for water point '{name}'."
                )
            campus_location_id = linked.id
            for item in reversed(path_lookup.get(linked.id, [])):
                if item["location_type"] in _BUILDING_LIKE_TYPES:
                    derived_building = item["name"][:100]
                    break
        else:
            raw_bldg = wp_entry.get("building")
            if isinstance(raw_bldg, str) and raw_bldg.strip():
                derived_building = raw_bldg.strip()[:100]

        existing_wp = _find_existing_water_point(
            db,
            name=name,
            location=location_desc,
            campus_location_id=campus_location_id,
        )
        if existing_wp is not None:
            skipped_water_points.append(name)
            continue

        wp_obj = WaterPoint(
            name=name,
            location=location_desc,
            building=derived_building,
            type=wp_type,
            campus_location_id=campus_location_id,
            is_active=True,
        )
        db.add(wp_obj)
        db.flush()
        created_water_points.append(name)

    if dry_run:
        db.rollback()
    else:
        db.commit()

    return {
        "dry_run": dry_run,
        "created_locations": created_locations,
        "skipped_locations": skipped_locations,
        "created_water_points": created_water_points,
        "skipped_water_points": skipped_water_points,
    }


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Idempotently initialize Water Harbor campus locations and water points."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--file",
        type=Path,
        help="Path to a JSON campus inventory manifest file",
    )
    source.add_argument(
        "--stdin",
        action="store_true",
        help="Read the JSON campus inventory manifest from stdin",
    )
    source.add_argument(
        "--print-template",
        action="store_true",
        help="Print an example JSON manifest template and exit",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and preview creations/skips without committing to PostgreSQL",
    )

    args = parser.parse_args(argv)
    if args.print_template:
        print(json.dumps(MANIFEST_TEMPLATE, indent=2))
        return 0

    try:
        if args.stdin:
            raw_text = sys.stdin.read()
        else:
            if not args.file.exists():
                raise ValueError(f"Manifest file not found: {args.file}")
            raw_text = args.file.read_text(encoding="utf-8")

        manifest = load_inventory_manifest(raw_text)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    db = SessionLocal()
    try:
        result = initialize_campus_inventory(db, manifest, dry_run=args.dry_run)
        prefix = "[DRY RUN] " if args.dry_run else ""
        print(
            f"{prefix}Campus locations: "
            f"{len(result['created_locations'])} created, "
            f"{len(result['skipped_locations'])} skipped."
        )
        print(
            f"{prefix}Water points: "
            f"{len(result['created_water_points'])} created, "
            f"{len(result['skipped_water_points'])} skipped."
        )
        return 0
    except ValueError as exc:
        db.rollback()
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
