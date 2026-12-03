import enum
from datetime import datetime
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from app.db.base import Base

if TYPE_CHECKING:
    from app.models.issue_event import IssueEvent
    from app.models.staff_account import StaffAccount
    from app.models.water_point import WaterPoint


class ReportStatus(str, enum.Enum):
    REPORTED_UNAVAILABLE = "reported_unavailable"
    STAFF_CONFIRMED_RESOLVED = "staff_confirmed_resolved"


class ReportSource(str, enum.Enum):
    WEB = "web"
    WHATSAPP = "whatsapp"


class IssueReport(Base):
    __tablename__ = "issue_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    water_point_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("water_points.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=ReportStatus.REPORTED_UNAVAILABLE.value,
        index=True,
    )
    reported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    resolved_by: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    resolution_notes: Mapped[Optional[str]] = mapped_column(
        String(300),
        nullable=True,
    )

    # Phase B: staff assignment (claiming) and resolver attribution
    assigned_staff_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("staff_accounts.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    assigned_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    resolved_by_staff_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("staff_accounts.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    # Phase B: anonymous "I've noticed this too" confirmations (denormalised counter,
    # incremented atomically in the same transaction as the confirmation insert)
    confirmation_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    # Phase B: optional photo reference (object-storage key, never a user-supplied name)
    photo_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    photo_content_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # BL-5.8: Public facilities notes & description moderation
    public_note: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_description_redacted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )

    # Submission channel & external webhook deduplication (e.g. Meta WhatsApp wamid)
    source: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ReportSource.WEB.value,
        server_default=text("'web'"),
        index=True,
    )
    external_message_id: Mapped[Optional[str]] = mapped_column(
        String(128),
        nullable=True,
    )

    # Relationships
    water_point: Mapped["WaterPoint"] = relationship(
        "WaterPoint",
        back_populates="reports",
    )
    assigned_staff: Mapped[Optional["StaffAccount"]] = relationship(
        "StaffAccount",
        foreign_keys=[assigned_staff_id],
    )
    resolved_by_staff: Mapped[Optional["StaffAccount"]] = relationship(
        "StaffAccount",
        foreign_keys=[resolved_by_staff_id],
    )
    confirmations: Mapped[List["ReportConfirmation"]] = relationship(
        "ReportConfirmation",
        back_populates="report",
    )
    events: Mapped[List["IssueEvent"]] = relationship(
        "IssueEvent",
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="IssueEvent.created_at.desc()",
    )

    # Constraints and Indexes:
    # BL-3.1 & BL-3.6: Performance indexes and relational check constraints
    __table_args__ = (
        CheckConstraint(
            "status IN ('reported_unavailable', 'staff_confirmed_resolved')",
            name="ck_issue_reports_status",
        ),
        CheckConstraint(
            "source IN ('web', 'whatsapp')",
            name="ck_issue_reports_source",
        ),
        UniqueConstraint(
            "external_message_id",
            name="uq_issue_reports_external_message_id",
        ),
        Index(
            "uq_active_report_per_water_point",
            "water_point_id",
            unique=True,
            postgresql_where=text("status = 'reported_unavailable'"),
        ),
        Index(
            "ix_issue_reports_water_point_reported",
            "water_point_id",
            "reported_at",
        ),
        Index(
            "ix_issue_reports_status_reported",
            "status",
            "reported_at",
        ),
        Index(
            "ix_issue_reports_assigned_staff_status",
            "assigned_staff_id",
            "status",
        ),
        Index(
            "ix_issue_reports_unresolved_queue",
            "reported_at",
            postgresql_where=text("status = 'reported_unavailable'"),
        ),
    )


class ReportConfirmation(Base):
    """
    Anonymous confirmation that another student has noticed the same issue.

    ``participant_hash`` is an HMAC-SHA256 digest of a random, server-issued
    participant token held in an HttpOnly cookie. No IP address, user agent,
    device fingerprint or other personal data is stored.
    """

    __tablename__ = "report_confirmations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    report_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("issue_reports.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    participant_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    report: Mapped["IssueReport"] = relationship(
        "IssueReport",
        back_populates="confirmations",
    )

    __table_args__ = (
        UniqueConstraint(
            "report_id",
            "participant_hash",
            name="uq_report_confirmation_participant",
        ),
    )
