from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import UserRole


class HospitalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    short_name: str
    timezone: str
    country: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserHospitalRead(HospitalRead):
    role: UserRole
    is_default: bool
    membership_is_active: bool
    staff_care_setting: str | None = None
    assigned_modules: list[str] = Field(default_factory=list)
