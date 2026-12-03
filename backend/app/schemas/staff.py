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


class StaffAccountAdminView(BaseModel):
    id: int
    identifier: str
    display_name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


MIN_STAFF_ACCESS_KEY_LENGTH = 12


class StaffAccountCreate(BaseModel):
    identifier: str = Field(..., min_length=2, max_length=100)
    display_name: str = Field(..., min_length=2, max_length=100)
    access_key: str = Field(..., min_length=MIN_STAFF_ACCESS_KEY_LENGTH, max_length=256)
    role: str = Field("technician", pattern="^(admin|technician)$")

    @field_validator("identifier")
    @classmethod
    def clean_identifier(cls, v: str) -> str:
        trimmed = v.strip().lower()
        if not trimmed:
            raise ValueError("Identifier cannot be empty")
        return trimmed

    @field_validator("access_key")
    @classmethod
    def validate_new_access_key(cls, v: str) -> str:
        if not v or len(v.strip()) < MIN_STAFF_ACCESS_KEY_LENGTH:
            raise ValueError(
                f"Access key must be at least {MIN_STAFF_ACCESS_KEY_LENGTH} characters long"
            )
        if v != v.strip():
            raise ValueError("Access key must not have leading or trailing whitespace")
        return v

