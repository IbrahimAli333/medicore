from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import CareSetting


class AppointmentStatus(str, Enum):
    scheduled = "scheduled"
    confirmed = "confirmed"
    checked_in = "checked_in"
    in_progress = "in_progress"
    completed = "completed"
    no_show = "no_show"
    cancelled = "cancelled"


class AppointmentBase(BaseModel):
    patient_id: UUID
    doctor_id: UUID
    department_id: Optional[UUID] = None
    care_setting: CareSetting = CareSetting.ambulator
    appointment_datetime: datetime
    status: AppointmentStatus = AppointmentStatus.scheduled
    notes: Optional[str] = None


class AppointmentCreate(AppointmentBase):
    pass


class AppointmentUpdate(BaseModel):
    doctor_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    care_setting: Optional[CareSetting] = None
    appointment_datetime: Optional[datetime] = None
    status: Optional[AppointmentStatus] = None
    notes: Optional[str] = None


class AppointmentPatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str
    first_name: str
    middle_name: Optional[str] = None
    last_name: str


class AppointmentUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    role: str


class AppointmentDepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    care_setting: CareSetting


class AppointmentProviderRead(BaseModel):
    id: UUID
    full_name: str
    role: str
    department_id: Optional[UUID] = None
    department_name: Optional[str] = None
    title: Optional[str] = None
    specialization: Optional[str] = None


class AppointmentSlotRead(BaseModel):
    start: datetime
    duration_minutes: int
    available: bool
    unavailable_reason: Optional[str] = None


class AppointmentConflictError(BaseModel):
    detail: str = Field(..., examples=["Doctor already has an overlapping appointment"])


class AppointmentRead(AppointmentBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[AppointmentPatientRead] = None
    doctor: Optional[AppointmentUserRead] = None
    department: Optional[AppointmentDepartmentRead] = None
