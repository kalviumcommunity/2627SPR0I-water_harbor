import base64
from datetime import datetime, timezone
from typing import List, Optional, Tuple
from sqlalchemy import and_, or_, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload
from app.core.config import settings
from app.models.issue_event import IssueEvent
from app.models.report import IssueReport, ReportConfirmation, ReportSource, ReportStatus


def encode_cursor(dt: datetime, item_id: int) -> str:
    """Encode (reported_at, id) into a URL-safe cursor string."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    raw = f"{dt.isoformat()}|{item_id}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("utf-8")


def decode_cursor(cursor_str: str) -> Tuple[datetime, int]:
    """Decode URL-safe or plain cursor string into (reported_at, id)."""
    try:
        try:
            raw = base64.urlsafe_b64decode(cursor_str.encode("utf-8")).decode("utf-8")
        except Exception:
            raw = cursor_str

        sep = "|" if "|" in raw else "_"
        dt_str, id_str = raw.rsplit(sep, 1)
        item_id = int(id_str)
        dt = datetime.fromisoformat(dt_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt, item_id
    except Exception as exc:
        raise ValueError(f"Invalid cursor format: {exc}")


class ReportRepository:
    def get_by_id(self, db: Session, report_id: int) -> Optional[IssueReport]:
        """Retrieve an issue report by ID."""
        return (
            db.query(IssueReport)
            .options(joinedload(IssueReport.assigned_staff))
            .filter(IssueReport.id == report_id)
            .first()
        )

    def get_by_external_message_id(
        self, db: Session, external_message_id: str
    ) -> Optional[IssueReport]:
        """Retrieve an issue report by external channel message ID (e.g. Meta wamid)."""
        return (
            db.query(IssueReport)
            .options(joinedload(IssueReport.assigned_staff))
            .filter(IssueReport.external_message_id == external_message_id)
            .first()
        )

    def get_active_by_water_point(
        self, db: Session, water_point_id: int
    ) -> Optional[IssueReport]:
        """Check if there is an active unresolved report for a water point."""
        return (
            db.query(IssueReport)
            .options(joinedload(IssueReport.assigned_staff))
            .filter(
                IssueReport.water_point_id == water_point_id,
                IssueReport.status == ReportStatus.REPORTED_UNAVAILABLE.value,
            )
            .first()
        )

    def get_all(
        self,
        db: Session,
        status_filter: Optional[str] = None,
        water_point_id: Optional[int] = None,
        assigned_staff_id: Optional[int] = None,
        unassigned_only: bool = False,
        skip: int = 0,
        limit: int = 100,
        cursor: Optional[str] = None,
    ) -> List[IssueReport]:
        """
        Retrieve issue reports with optional status, water point, assigned staff,
        unassigned filter, and keyset cursor filtering. Orders by (reported_at desc, id desc).
        """
        query = db.query(IssueReport).options(joinedload(IssueReport.assigned_staff))

        if water_point_id is not None:
            query = query.filter(IssueReport.water_point_id == water_point_id)

        if unassigned_only:
            query = query.filter(IssueReport.assigned_staff_id.is_(None))
        elif assigned_staff_id is not None:
            query = query.filter(IssueReport.assigned_staff_id == assigned_staff_id)

        if status_filter:
            norm = status_filter.strip().lower().replace("-", "_").replace(" ", "_")
            if norm in (ReportStatus.REPORTED_UNAVAILABLE.value, "unavailable", "reported"):
                query = query.filter(IssueReport.status == ReportStatus.REPORTED_UNAVAILABLE.value)
            elif norm in (ReportStatus.STAFF_CONFIRMED_RESOLVED.value, "resolved"):
                query = query.filter(IssueReport.status == ReportStatus.STAFF_CONFIRMED_RESOLVED.value)
            else:
                query = query.filter(IssueReport.status == status_filter.strip())

        if cursor:
            cursor_dt, cursor_id = decode_cursor(cursor)
            query = query.filter(
                or_(
                    IssueReport.reported_at < cursor_dt,
                    and_(
                        IssueReport.reported_at == cursor_dt,
                        IssueReport.id < cursor_id,
                    ),
                )
            )

        query = query.order_by(IssueReport.reported_at.desc(), IssueReport.id.desc())
        if not cursor and skip > 0:
            query = query.offset(skip)

        return query.limit(limit).all()

    def get_all_cursor(
        self,
        db: Session,
        status_filter: Optional[str] = None,
        water_point_id: Optional[int] = None,
        assigned_staff_id: Optional[int] = None,
        unassigned_only: bool = False,
        limit: int = 50,
        cursor: Optional[str] = None,
    ) -> Tuple[List[IssueReport], Optional[str], bool]:
        """
        Keyset pagination ordering by (reported_at desc, id desc).
        Fetches limit + 1 records to determine has_more and next_cursor.
        """
        reports = self.get_all(
            db,
            status_filter=status_filter,
            water_point_id=water_point_id,
            assigned_staff_id=assigned_staff_id,
            unassigned_only=unassigned_only,
            limit=limit + 1,
            cursor=cursor,
        )
        has_more = len(reports) > limit
        items = reports[:limit]
        next_cursor = None
        if has_more and items:
            last_item = items[-1]
            next_cursor = encode_cursor(last_item.reported_at, last_item.id)
        return items, next_cursor, has_more

    def create(
        self,
        db: Session,
        water_point_id: int,
        description: str,
        photo_key: Optional[str] = None,
        photo_content_type: Optional[str] = None,
        source: str = ReportSource.WEB.value,
        external_message_id: Optional[str] = None,
    ) -> IssueReport:
        """Add a new issue report record."""
        new_report = IssueReport(
            water_point_id=water_point_id,
            description=description,
            status=ReportStatus.REPORTED_UNAVAILABLE.value,
            photo_key=photo_key,
            photo_content_type=photo_content_type,
            source=source,
            external_message_id=external_message_id,
        )
        db.add(new_report)
        db.commit()
        db.refresh(new_report)
        return new_report

    def claim_atomic(
        self,
        db: Session,
        report_id: int,
        staff_id: int,
    ) -> bool:
        """
        Atomically claim an unassigned, unresolved report at the database level.
        Returns True if this call claimed the row, False if it was already claimed,
        resolved, or missing.
        """
        now = datetime.now(timezone.utc)
        stmt = (
            update(IssueReport)
            .where(
                IssueReport.id == report_id,
                IssueReport.status == ReportStatus.REPORTED_UNAVAILABLE.value,
                IssueReport.assigned_staff_id.is_(None),
            )
            .values(
                assigned_staff_id=staff_id,
                assigned_at=now,
            )
        )
        result = db.execute(stmt)
        db.commit()
        return (result.rowcount or 0) == 1

    def unclaim_atomic(
        self,
        db: Session,
        report_id: int,
        staff_id: int,
        is_admin: bool = False,
    ) -> bool:
        """
        Atomically unclaim an assigned, unresolved report.
        Technicians can only unclaim their own reports.
        Admins can unclaim any assigned report.
        """
        stmt = (
            update(IssueReport)
            .where(
                IssueReport.id == report_id,
                IssueReport.status == ReportStatus.REPORTED_UNAVAILABLE.value,
                IssueReport.assigned_staff_id.isnot(None),
            )
        )
        if not is_admin:
            stmt = stmt.where(IssueReport.assigned_staff_id == staff_id)

        stmt = stmt.values(
            assigned_staff_id=None,
            assigned_at=None,
        )
        result = db.execute(stmt)
        db.commit()
        return (result.rowcount or 0) == 1

    def create_event(
        self,
        db: Session,
        report_id: int,
        staff_id: Optional[int],
        event_type: str,
        details: Optional[str] = None,
    ) -> IssueEvent:
        """Record an issue lifecycle audit event."""
        event = IssueEvent(
            report_id=report_id,
            staff_id=staff_id,
            event_type=event_type,
            details=details,
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        return event

    def get_events(self, db: Session, report_id: int) -> List[IssueEvent]:
        """Fetch audit events for a report, ordered chronologically."""
        return (
            db.query(IssueEvent)
            .filter(IssueEvent.report_id == report_id)
            .order_by(IssueEvent.created_at.asc())
            .all()
        )

    def update_moderation(
        self,
        db: Session,
        report_id: int,
        public_note: Optional[str] = None,
        is_description_redacted: Optional[bool] = None,
    ) -> Optional[IssueReport]:
        """Update report moderation status and public advisory note (BL-5.8)."""
        report = self.get_by_id(db, report_id)
        if not report:
            return None
        if public_note is not None:
            report.public_note = public_note.strip() if public_note.strip() else None
        if is_description_redacted is not None:
            report.is_description_redacted = is_description_redacted
        db.commit()
        db.refresh(report)
        return report

    def add_confirmation(
        self,
        db: Session,
        report_id: int,
        participant_hash: str,
    ) -> Tuple[str, int]:
        """
        Atomically record an anonymous participant confirmation and increment
        ``confirmation_count`` only if the report is still active
        (status == 'reported_unavailable').

        Returns (outcome, count) where outcome is one of:
        - "created": confirmation recorded and count incremented in one transaction
        - "duplicate": participant already confirmed this report
        - "inactive": report was concurrently resolved or does not exist
        """
        existing = (
            db.query(ReportConfirmation.id)
            .filter(
                ReportConfirmation.report_id == report_id,
                ReportConfirmation.participant_hash == participant_hash,
            )
            .first()
        )
        if existing:
            report = self.get_by_id(db, report_id)
            return "duplicate", report.confirmation_count if report else 0

        max_stored = getattr(settings, "CONFIRMATIONS_MAX_STORED_PER_REPORT", 5)
        stored_count = (
            db.query(ReportConfirmation)
            .filter(ReportConfirmation.report_id == report_id)
            .count()
        )
        if stored_count < max_stored:
            confirmation = ReportConfirmation(
                report_id=report_id,
                participant_hash=participant_hash,
            )
            db.add(confirmation)
            try:
                db.flush()
            except IntegrityError as exc:
                db.rollback()
                diag = getattr(getattr(exc, "orig", None), "diag", None)
                constraint_name = getattr(diag, "constraint_name", None)
                if constraint_name == "uq_report_confirmation_participant" or (
                    "uq_report_confirmation_participant" in str(getattr(exc, "orig", exc))
                ):
                    report = self.get_by_id(db, report_id)
                    return "duplicate", report.confirmation_count if report else 0
                raise

        stmt = (
            update(IssueReport)
            .where(
                IssueReport.id == report_id,
                IssueReport.status == ReportStatus.REPORTED_UNAVAILABLE.value,
            )
            .values(confirmation_count=IssueReport.confirmation_count + 1)
            .returning(IssueReport.confirmation_count)
        )
        new_count = db.execute(stmt).scalar_one_or_none()
        if new_count is None:
            db.rollback()
            report = self.get_by_id(db, report_id)
            if report is None:
                return "not_found", 0
            return "inactive", report.confirmation_count

        db.commit()
        return "created", int(new_count)

    def get_confirmed_report_ids(self, db: Session, participant_hash: str) -> List[int]:
        rows = (
            db.query(ReportConfirmation.report_id)
            .filter(ReportConfirmation.participant_hash == participant_hash)
            .all()
        )
        return [r[0] for r in rows]

    def update_status_resolved(
        self,
        db: Session,
        report: IssueReport,
        resolved_by: str,
        resolution_notes: Optional[str] = None,
        resolved_by_staff_id: Optional[int] = None,
    ) -> IssueReport:
        """Mark report status resolved with timestamp, resolver, and optional notes."""
        report.status = ReportStatus.STAFF_CONFIRMED_RESOLVED.value
        report.resolved_at = datetime.now(timezone.utc)
        report.resolved_by = resolved_by.strip() if resolved_by else "facilities_staff"
        report.resolution_notes = resolution_notes.strip() if resolution_notes else None
        if resolved_by_staff_id is not None:
            report.resolved_by_staff_id = resolved_by_staff_id
        db.commit()
        db.refresh(report)
        return report

    def resolve_atomic(
        self,
        db: Session,
        report_id: int,
        resolved_by: str,
        resolution_notes: Optional[str] = None,
        resolved_by_staff_id: Optional[int] = None,
    ) -> Optional[IssueReport]:
        """
        Atomically update an issue report to resolved using a single UPDATE ... WHERE ... RETURNING *.
        Enforces that status != STAFF_CONFIRMED_RESOLVED and, if resolved_by_staff_id is provided,
        assigned_staff_id == resolved_by_staff_id.
        Returns the resolved IssueReport if updated, or None if 0 rows matched.
        """
        now = datetime.now(timezone.utc)
        resolved_by_val = resolved_by.strip() if resolved_by else "facilities_staff"
        notes_val = resolution_notes.strip() if resolution_notes else None

        conditions = [
            IssueReport.id == report_id,
            IssueReport.status != ReportStatus.STAFF_CONFIRMED_RESOLVED.value,
        ]
        if resolved_by_staff_id is not None:
            conditions.append(IssueReport.assigned_staff_id == resolved_by_staff_id)

        values = {
            "status": ReportStatus.STAFF_CONFIRMED_RESOLVED.value,
            "resolved_at": now,
            "resolved_by": resolved_by_val,
            "resolution_notes": notes_val,
        }
        if resolved_by_staff_id is not None:
            values["resolved_by_staff_id"] = resolved_by_staff_id

        stmt = (
            update(IssueReport)
            .where(*conditions)
            .values(**values)
            .returning(IssueReport.id)
        )
        res = db.execute(stmt)
        updated_id = res.scalar_one_or_none()
        if updated_id is not None:
            db.commit()
            return (
                db.query(IssueReport)
                .options(joinedload(IssueReport.assigned_staff))
                .filter(IssueReport.id == report_id)
                .one()
            )
        return None


report_repo = ReportRepository()
