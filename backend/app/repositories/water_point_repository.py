from typing import List, Optional, Set
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from app.models.water_point import WaterPoint
from app.models.report import IssueReport, ReportStatus
from app.schemas.water_point import WaterPointCreate


class WaterPointRepository:
    def get_by_id(self, db: Session, water_point_id: int) -> Optional[WaterPoint]:
        """Retrieve a single water point by ID with current status attached."""
        wp = db.query(WaterPoint).filter(WaterPoint.id == water_point_id).first()
        if not wp:
            return None
        self._attach_current_status(db, [wp])
        return wp

    def get_all(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        include_inactive: bool = False,
        campus_location_ids: Optional[List[int]] = None,
        active_location_ids: Optional[Set[int]] = None,
        water_point_type: Optional[str] = None,
    ) -> List[WaterPoint]:
        """List water points with pagination, optional filters, and SQL-computed current status."""
        query = db.query(WaterPoint)
        if not include_inactive:
            query = query.filter(WaterPoint.is_active.is_(True))
            if active_location_ids is not None:
                if active_location_ids:
                    query = query.filter(
                        or_(
                            WaterPoint.campus_location_id.is_(None),
                            WaterPoint.campus_location_id.in_(active_location_ids),
                        )
                    )
                else:
                    query = query.filter(WaterPoint.campus_location_id.is_(None))
        if campus_location_ids is not None:
            if not campus_location_ids:
                return []
            query = query.filter(WaterPoint.campus_location_id.in_(campus_location_ids))
        if water_point_type:
            query = query.filter(WaterPoint.type == water_point_type)
        items = query.order_by(WaterPoint.id.asc()).offset(skip).limit(limit).all()
        self._attach_current_status(db, items)
        return items

    def _attach_current_status(self, db: Session, items: List[WaterPoint]) -> None:
        """
        BL-1.1: Compute water point current_status via SQL DISTINCT ON in PostgreSQL.
        Extracts the latest report per station to eliminate client-side derivation.
        """
        if not items:
            return
        wp_ids = [wp.id for wp in items]

        if db.bind and "postgres" in db.bind.dialect.name:
            stmt = (
                select(
                    IssueReport.water_point_id,
                    IssueReport.id.label("report_id"),
                    IssueReport.status.label("report_status"),
                )
                .distinct(IssueReport.water_point_id)
                .where(IssueReport.water_point_id.in_(wp_ids))
                .order_by(IssueReport.water_point_id, IssueReport.reported_at.desc())
            )
            rows = db.execute(stmt).all()
        else:
            stmt = (
                select(
                    IssueReport.water_point_id,
                    func.max(IssueReport.id).label("report_id"),
                    IssueReport.status.label("report_status"),
                )
                .where(IssueReport.water_point_id.in_(wp_ids))
                .group_by(IssueReport.water_point_id)
            )
            rows = db.execute(stmt).all()

        status_map = {r.water_point_id: (r.report_status, r.report_id) for r in rows}
        for wp in items:
            info = status_map.get(wp.id)
            if info:
                rep_status, rep_id = info
                if rep_status == ReportStatus.REPORTED_UNAVAILABLE.value:
                    wp.current_status = "reported_unavailable"
                    wp.active_report_id = rep_id
                elif rep_status == ReportStatus.STAFF_CONFIRMED_RESOLVED.value:
                    wp.current_status = "staff_confirmed_resolved"
                    wp.active_report_id = None
                else:
                    wp.current_status = "no_recent_report"
                    wp.active_report_id = None
            else:
                wp.current_status = "no_recent_report"
                wp.active_report_id = None

    def create(
        self,
        db: Session,
        water_point_in: WaterPointCreate,
        building: Optional[str] = None,
        override_building: bool = False,
    ) -> WaterPoint:
        """Create a new campus water point."""
        resolved_building = building if override_building else (
            building if building is not None else water_point_in.building
        )
        db_obj = WaterPoint(
            name=water_point_in.name,
            location=water_point_in.location,
            building=resolved_building,
            type=water_point_in.type,
            campus_location_id=water_point_in.campus_location_id,
            is_active=True,
        )
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj


water_point_repo = WaterPointRepository()
