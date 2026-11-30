from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class StaffLoginRequest(BaseModel):
    identifier: Optional[str] = Field(None, max_length=100, description="Staff identifier (e.g. staff-1)")
    access_key: str = Field(..., min_length=1, max_length=256, description="Staff access key")

    @field_validator("identifier")
    @classmethod
    def clean_identifier(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        trimmed = v.strip().lower()
        return trimmed or None

    @field_validator("access_key")
    @classmethod
    def validate_access_key(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Access key is required")
        return v


class StaffAccountPublic(BaseModel):
    id: int
    identifier: str
    display_name: str
    role: str = "admin"

    model_config = ConfigDict(from_attributes=True)


class StaffSessionResponse(BaseModel):
    authenticated: bool = True
    staff: StaffAccountPublic
    csrf_token: str
    expires_at: datetime


class StaffLogoutResponse(BaseModel):
    message: str
