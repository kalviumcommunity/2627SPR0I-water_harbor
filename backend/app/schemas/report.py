from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator


class IssueReportCreate(BaseModel):
    water_point_id: int = Field(..., gt=0, description="Foreign key ID of the water point")
    description: str = Field(..., description="Student description of the issue")

    @field_validator("description")
    @classmethod
    def validate_description(cls, v: str) -> str:
        if v is None or not isinstance(v, str):
            raise ValueError("Description is required and must be a string")
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Description cannot be empty or contain only whitespace")
        if len(trimmed) > 500:
            raise ValueError("Description cannot exceed 500 characters")
        return trimmed


class PublicIssueReportResponse(BaseModel):
    """Publicly accessible report fields without internal staff-only metadata."""
    id: int
    water_point_id: int
    description: str
    status: str
    source: str = "web"
    reported_at: datetime
    resolved_at: Optional[datetime] = None
    confirmation_count: int = 0
    confirmations_capped: bool = False
    public_note: Optional[str] = None
    is_description_redacted: bool = False
    # Internal storage key: used only to expose boolean has_photo publicly
    photo_key: Optional[str] = Field(None, exclude=True)

    model_config = ConfigDict(from_attributes=True)

    def model_post_init(self, __context) -> None:
        if self.confirmation_count >= 5:
            self.confirmations_capped = True
        if self.is_description_redacted and self.__class__ is PublicIssueReportResponse:
            self.description = "[Description hidden by facilities staff]"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def has_photo(self) -> bool:
        return bool(self.photo_key)


class StaffReference(BaseModel):
    id: int
    display_name: str

    model_config = ConfigDict(from_attributes=True)


class IssueEventResponse(BaseModel):
    id: int
    report_id: int
    staff_id: Optional[int] = None
    event_type: str
    details: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StaffIssueReportResponse(PublicIssueReportResponse):
    """Full report representation restricted to authenticated staff sessions."""
    resolved_by: Optional[str] = None
    resolution_notes: Optional[str] = None
    assigned_staff_id: Optional[int] = None
    assigned_staff: Optional[StaffReference] = None
    assigned_at: Optional[datetime] = None
    resolved_by_staff_id: Optional[int] = None
    events: Optional[List[IssueEventResponse]] = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def photo_url(self) -> Optional[str]:
        return f"/api/reports/{self.id}/photo" if self.photo_key else None


# Backward-compatible alias for internal/staff callers
IssueReportResponse = StaffIssueReportResponse


class IssueReportResolve(BaseModel):
    resolution_notes: Optional[str] = Field(None, max_length=300, description="Notes detailing the repair action")

    @field_validator("resolution_notes")
    @classmethod
    def validate_notes(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            trimmed = v.strip()
            return trimmed if trimmed else None
        return None


class ReportModerationUpdate(BaseModel):
    public_note: Optional[str] = Field(None, max_length=500, description="Public advisory note displayed to students")
    is_description_redacted: Optional[bool] = Field(None, description="Hide/unhide student description from public view")


class ConfirmationResponse(BaseModel):
    report_id: int
    confirmation_count: int
    confirmed: bool = True
    confirmations_capped: bool = False

    def model_post_init(self, __context) -> None:
        if self.confirmation_count >= 5:
            self.confirmations_capped = True


class CursorPage(BaseModel):
    """Keyset / cursor pagination response envelope."""
    items: List[PublicIssueReportResponse]
    next_cursor: Optional[str] = None
    has_more: bool = False


PaginatedReportsResponse = CursorPage


class MyConfirmationsResponse(BaseModel):
    report_ids: List[int] = []
