from datetime import date, datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import CareSetting


class VisitStatus(str, Enum):
    scheduled = "scheduled"
    checked_in = "checked_in"
    triaged = "triaged"
    with_provider = "with_provider"
    ready_for_discharge = "ready_for_discharge"
    active = "active"
    completed = "completed"
    left_without_being_seen = "left_without_being_seen"
    cancelled = "cancelled"


class VisitType(str, Enum):
    outpatient = "outpatient"
    inpatient = "inpatient"
    emergency = "emergency"
    telehealth = "telehealth"


class VisitServiceType(str, Enum):
    consultation = "consultation"
    follow_up = "follow_up"
    procedure = "procedure"
    lab = "lab"
    imaging = "imaging"
    telehealth = "telehealth"


class VisitBase(BaseModel):
    patient_id: UUID
    appointment_id: Optional[UUID] = None
    attending_doctor_id: Optional[UUID] = None
    assigned_nurse_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    care_setting: CareSetting = CareSetting.ambulator
    visit_type: VisitType = VisitType.outpatient
    service_type: VisitServiceType = VisitServiceType.consultation
    reason_for_visit: str = Field(min_length=1)
    status: VisitStatus = VisitStatus.scheduled
    acuity: Optional[int] = Field(default=None, ge=1, le=5)
    admitted_at: Optional[datetime] = None
    triaged_at: Optional[datetime] = None
    seen_at: Optional[datetime] = None
    discharged_at: Optional[datetime] = None
    vitals_captured_at: Optional[datetime] = None
    temperature_c: Optional[float] = Field(default=None, ge=25, le=45)
    heart_rate: Optional[int] = Field(default=None, ge=0, le=300)
    systolic_bp: Optional[int] = Field(default=None, ge=0, le=300)
    diastolic_bp: Optional[int] = Field(default=None, ge=0, le=200)
    spo2: Optional[int] = Field(default=None, ge=0, le=100)
    respiratory_rate: Optional[int] = Field(default=None, ge=0, le=80)
    pain_score: Optional[int] = Field(default=None, ge=0, le=10)
    notes: Optional[str] = None

    @model_validator(mode="after")
    def validate_discharge_after_admission(self) -> "VisitBase":
        if self.admitted_at and self.discharged_at and self.discharged_at < self.admitted_at:
            raise ValueError("discharged_at cannot be before admitted_at")
        return self


class VisitCreate(VisitBase):
    pass


class VisitUpdate(BaseModel):
    appointment_id: Optional[UUID] = None
    attending_doctor_id: Optional[UUID] = None
    assigned_nurse_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    care_setting: Optional[CareSetting] = None
    visit_type: Optional[VisitType] = None
    service_type: Optional[VisitServiceType] = None
    reason_for_visit: Optional[str] = Field(default=None, min_length=1)
    status: Optional[VisitStatus] = None
    acuity: Optional[int] = Field(default=None, ge=1, le=5)
    admitted_at: Optional[datetime] = None
    triaged_at: Optional[datetime] = None
    seen_at: Optional[datetime] = None
    discharged_at: Optional[datetime] = None
    vitals_captured_at: Optional[datetime] = None
    temperature_c: Optional[float] = Field(default=None, ge=25, le=45)
    heart_rate: Optional[int] = Field(default=None, ge=0, le=300)
    systolic_bp: Optional[int] = Field(default=None, ge=0, le=300)
    diastolic_bp: Optional[int] = Field(default=None, ge=0, le=200)
    spo2: Optional[int] = Field(default=None, ge=0, le=100)
    respiratory_rate: Optional[int] = Field(default=None, ge=0, le=80)
    pain_score: Optional[int] = Field(default=None, ge=0, le=10)
    notes: Optional[str] = None


class VisitAssignProvider(BaseModel):
    attending_doctor_id: UUID
    assigned_nurse_id: Optional[UUID] = None


class VisitPatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str
    first_name: str
    middle_name: Optional[str] = None
    last_name: str
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None


class VisitUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    role: str


class VisitDepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    care_setting: CareSetting


class VisitRead(VisitBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[VisitPatientRead] = None
    attending_doctor: Optional[VisitUserRead] = None
    assigned_nurse: Optional[VisitUserRead] = None
    department: Optional[VisitDepartmentRead] = None
