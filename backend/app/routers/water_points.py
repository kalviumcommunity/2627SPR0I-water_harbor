import hashlib
from typing import List, Optional, Union
from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy.orm import Session
from app.core.security import (
    get_optional_staff_session,
    require_admin_staff,
    require_staff_session_with_csrf,
)
from app.db.session import get_db
from app.models.staff_account import StaffAccount
from app.models.water_point import WaterPointType
from app.schemas.campus_location import OptionItem
from app.schemas.water_point import WaterPointCreate, WaterPointResponse, WaterPointUpdate
from app.services.water_point_service import water_point_service

router = APIRouter(prefix="/water-points", tags=["Water Points"])

WATER_POINT_TYPE_LABELS = {
    WaterPointType.WATER_COOLER.value: "Water Cooler",
    WaterPointType.BOTTLE_FILLER.value: "Bottle Filler",
    WaterPointType.DRINKING_FOUNTAIN.value: "Drinking Fountain",
    WaterPointType.PURIFIER.value: "Purifier",
    WaterPointType.DISPENSER.value: "Dispenser",
    WaterPointType.TAP.value: "Tap",
    WaterPointType.OTHER.value: "Other",
}


def compute_water_points_etag(water_points: list) -> str:
    """Compute a deterministic hash-based ETag for a collection of water points."""
    raw_parts = []
    for wp in water_points:
        t = (
            wp.updated_at.isoformat()
            if getattr(wp, "updated_at", None)
            else (wp.created_at.isoformat() if getattr(wp, "created_at", None) else "")
        )
        status_val = getattr(wp, "current_status", "")
        raw_parts.append(f"{wp.id}:{t}:{wp.is_active}:{status_val}")
    h = hashlib.sha256(";".join(raw_parts).encode("utf-8")).hexdigest()[:16]
    return f'"{h}"'


def matches_etag(if_none_match: Optional[str], etag: str) -> bool:
    if not if_none_match:
        return False
    clean_etag = etag.strip().strip('"')
    for candidate in if_none_match.split(","):
        tag = candidate.strip()
        if tag == "*":
            return True
        clean_tag = tag.strip('"')
        if clean_tag.startswith("W/"):
            clean_tag = clean_tag[2:].strip('"')
        if clean_tag == clean_etag or tag == etag:
            return True
    return False


@router.get("/types", response_model=List[OptionItem])
def list_water_point_types():
    """Return supported water-point category options."""
    return [OptionItem(value=k, label=v) for k, v in WATER_POINT_TYPE_LABELS.items()]


@router.get("", response_model=List[WaterPointResponse])
def list_water_points(
    response: Response,
    skip: int = Query(0, ge=0, description="Offset for pagination"),
    limit: int = Query(100, ge=1, le=500, description="Limit for pagination"),
    include_inactive: bool = Query(False, description="Include deactivated water points (staff only)"),
    campus_location_id: Optional[int] = Query(
        None, gt=0, description="Filter by campus location node (includes descendants)"
    ),
    water_point_type: Optional[str] = Query(
        None, alias="type", description="Filter by water-point category/type"
    ),
    if_none_match: Optional[str] = Header(None, alias="If-None-Match"),
    staff: Optional[StaffAccount] = Depends(get_optional_staff_session),
    db: Session = Depends(get_db),
):
    """
    List campus water points with ETag and 304 Not Modified caching support.
    Inactive records are visible only to authenticated staff.
    """
    water_points = water_point_service.list_water_points(
        db,
        skip=skip,
        limit=limit,
        include_inactive=bool(include_inactive and staff is not None),
        campus_location_id=campus_location_id,
        water_point_type=water_point_type,
    )
    etag = compute_water_points_etag(water_points)
    response.headers["ETag"] = etag

    if matches_etag(if_none_match, etag):
        return Response(status_code=status.HTTP_304_NOT_MODIFIED)

    return water_points


@router.post("", response_model=WaterPointResponse, status_code=status.HTTP_201_CREATED)
def create_water_point(
    water_point_in: WaterPointCreate,
    _staff: StaffAccount = Depends(require_admin_staff),
    db: Session = Depends(get_db),
):
    """Create a new campus water point (admin role + CSRF required)."""
    return water_point_service.create_water_point(db, water_point_in)


@router.get("/{id}", response_model=WaterPointResponse)
def get_water_point(
    id: int,
    response: Response,
    if_none_match: Optional[str] = Header(None, alias="If-None-Match"),
    staff: Optional[StaffAccount] = Depends(get_optional_staff_session),
    db: Session = Depends(get_db),
):
    """Retrieve details of a single campus water point by ID with ETag support."""
    wp = water_point_service.get_water_point_or_404(
        db, water_point_id=id, include_inactive=staff is not None
    )
    etag = compute_water_points_etag([wp])
    response.headers["ETag"] = etag

    if matches_etag(if_none_match, etag):
        return Response(status_code=status.HTTP_304_NOT_MODIFIED)

    return wp


@router.patch("/{id}", response_model=WaterPointResponse)
def update_water_point(
    id: int,
    water_point_in: WaterPointUpdate,
    _staff: StaffAccount = Depends(require_admin_staff),
    db: Session = Depends(get_db),
):
    """Edit or activate/deactivate a campus water point (admin role + CSRF required)."""
    return water_point_service.update_water_point(db, water_point_id=id, data=water_point_in)
