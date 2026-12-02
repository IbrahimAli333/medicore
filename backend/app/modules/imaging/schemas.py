from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ImagingModality(str, Enum):
    xray = "XRAY"
    ct = "CT"
    mri = "MRI"
    ultrasound = "Ultrasound"
    mammography = "Mammography"
    nuclear_medicine = "Nuclear medicine"


class ImagingPriority(str, Enum):
    stat = "stat"
    urgent = "urgent"
    routine = "routine"


class ImagingOrderStatus(str, Enum):
    ordered = "ordered"
    scheduled = "scheduled"
    checked_in = "checked_in"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"


class ImagingReportStatus(str, Enum):
    draft = "draft"
    final = "final"
    amended = "amended"


class CriticalFindingSeverity(str, Enum):
    critical = "critical"
    urgent = "urgent"


class ImagingModalityCatalogBase(BaseModel):
    code: ImagingModality
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = Field(default=None, max_length=255)
    is_active: bool = True


class ImagingModalityCatalogCreate(ImagingModalityCatalogBase):
    pass


class ImagingModalityCatalogUpdate(BaseModel):
    code: Optional[ImagingModality] = None
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    description: Optional[str] = Field(default=None, max_length=255)
    is_active: Optional[bool] = None


class ImagingModalityCatalogRead(ImagingModalityCatalogBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class ImagingPatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str
    first_name: str
    middle_name: Optional[str] = None
    last_name: str
    date_of_birth: date
    gender: Optional[str] = None


class ImagingUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    role: str


class ImagingDepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str


class ImagingVisitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: str
    visit_type: str
    admitted_at: Optional[datetime] = None


class ImagingReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: UUID
    status: ImagingReportStatus
    radiologist_id: Optional[UUID] = None
    technique: Optional[str] = None
    findings: Optional[str] = None
    impression: Optional[str] = None
    recommendation: Optional[str] = None
    dictated_at: Optional[datetime] = None
    finalized_at: Optional[datetime] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    radiologist: Optional[ImagingUserRead] = None


class ImagingCriticalFindingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: UUID
    report_id: Optional[UUID] = None
    patient_id: UUID
    severity: CriticalFindingSeverity
    finding: str
    notified_to: str
    notification_method: str
    read_back_confirmed: bool
    communicated_at: datetime
    communicated_by_id: UUID
    acknowledged_at: Optional[datetime] = None
    acknowledged_by_id: Optional[UUID] = None
    notes: Optional[str] = None
    communicated_by: Optional[ImagingUserRead] = None
    acknowledged_by: Optional[ImagingUserRead] = None


class ImagingOrderCreate(BaseModel):
    patient_id: UUID
    visit_id: Optional[UUID] = None
    ordering_provider_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    modality_code: ImagingModality
    priority: ImagingPriority = ImagingPriority.routine
    body_part: str = Field(min_length=1, max_length=120)
    study_description: str = Field(min_length=1, max_length=255)
    clinical_indication: Optional[str] = None
    ordered_at: Optional[datetime] = None


class ImagingOrderUpdate(BaseModel):
    ordering_provider_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    assigned_radiologist_id: Optional[UUID] = None
    technologist_id: Optional[UUID] = None
    priority: Optional[ImagingPriority] = None
    body_part: Optional[str] = Field(default=None, min_length=1, max_length=120)
    study_description: Optional[str] = Field(default=None, min_length=1, max_length=255)
    clinical_indication: Optional[str] = None


class ImagingOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_number: str
    patient_id: UUID
    visit_id: Optional[UUID] = None
    ordering_provider_id: UUID
    department_id: Optional[UUID] = None
    modality_id: Optional[UUID] = None
    modality_code: ImagingModality
    modality_name: str
    assigned_radiologist_id: Optional[UUID] = None
    technologist_id: Optional[UUID] = None
    status: ImagingOrderStatus
    priority: ImagingPriority
    body_part: str
    study_description: str
    clinical_indication: Optional[str] = None
    has_critical_finding: bool
    ordered_at: datetime
    scheduled_start_at: Optional[datetime] = None
    scheduled_end_at: Optional[datetime] = None
    checked_in_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    cancel_reason: Optional[str] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[ImagingPatientRead] = None
    visit: Optional[ImagingVisitRead] = None
    ordering_provider: Optional[ImagingUserRead] = None
    department: Optional[ImagingDepartmentRead] = None
    modality: Optional[ImagingModalityCatalogRead] = None
    assigned_radiologist: Optional[ImagingUserRead] = None
    technologist: Optional[ImagingUserRead] = None
    report: Optional[ImagingReportRead] = None
    critical_findings: list[ImagingCriticalFindingRead] = Field(default_factory=list)


class ImagingSchedule(BaseModel):
    scheduled_start_at: datetime
    scheduled_end_at: Optional[datetime] = None
    assigned_radiologist_id: Optional[UUID] = None
    technologist_id: Optional[UUID] = None

    @model_validator(mode="after")
    def validate_window(self) -> "ImagingSchedule":
        if self.scheduled_end_at and self.scheduled_end_at <= self.scheduled_start_at:
            raise ValueError("scheduled_end_at must be after scheduled_start_at")
        return self


class ImagingCheckIn(BaseModel):
    checked_in_at: Optional[datetime] = None


class ImagingStart(BaseModel):
    started_at: Optional[datetime] = None
    technologist_id: Optional[UUID] = None


class ImagingComplete(BaseModel):
    completed_at: Optional[datetime] = None


class ImagingReportEntry(BaseModel):
    radiologist_id: Optional[UUID] = None
    technique: Optional[str] = None
    findings: str = Field(min_length=1)
    impression: str = Field(min_length=1)
    recommendation: Optional[str] = None


class ImagingCriticalFindingCreate(BaseModel):
    severity: CriticalFindingSeverity = CriticalFindingSeverity.critical
    finding: str = Field(min_length=1)
    notified_to: str = Field(min_length=1, max_length=255)
    notification_method: str = Field(default="phone", min_length=1, max_length=50)
    read_back_confirmed: bool = False
    notes: Optional[str] = None


class ImagingCriticalFindingAcknowledge(BaseModel):
    notes: Optional[str] = None


class ImagingCancelOrder(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class ImagingCriticalFindingSummary(BaseModel):
    finding_id: UUID
    order_id: UUID
    order_number: str
    patient_id: UUID
    patient_name: str
    patient_mrn: str
    modality_code: ImagingModality
    body_part: str
    severity: CriticalFindingSeverity
    finding: str
    notified_to: str
    communicated_at: datetime
    acknowledged: bool
    acknowledged_at: Optional[datetime] = None
    radiologist_name: Optional[str] = None
    ordering_provider_name: str


class ImagingDashboardRead(BaseModel):
    orders_open: int
    scheduled_today: int
    checked_in: int
    in_progress: int
    awaiting_report: int
    completed_today: int
    critical_open: int
    avg_turnaround_minutes: int
    pipeline: list[dict[str, Any]]


class ImagingAuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: Optional[UUID] = None
    entity_type: str
    entity_id: Optional[str] = None
    action: str
    patient_id: Optional[UUID] = None
    order_id: Optional[UUID] = None
    report_id: Optional[UUID] = None
    critical_finding_id: Optional[UUID] = None
    details: Optional[dict[str, Any]] = None
    created_at: datetime
