from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class LabPriority(str, Enum):
    stat = "stat"
    urgent = "urgent"
    routine = "routine"


class LabOrderStatus(str, Enum):
    requested = "requested"
    collected = "collected"
    in_lab = "in_lab"
    processing = "processing"
    result_pending = "result_pending"
    resulted = "resulted"
    cancelled = "cancelled"


class SpecimenStatus(str, Enum):
    ordered = "ordered"
    collected = "collected"
    in_transit = "in_transit"
    received = "received"
    processing = "processing"
    stored = "stored"
    discarded = "discarded"


class SpecimenType(str, Enum):
    blood = "blood"
    serum = "serum"
    plasma = "plasma"
    urine = "urine"
    csf = "csf"
    tissue = "tissue"
    swab = "swab"
    stool = "stool"
    other = "other"


class ResultFlag(str, Enum):
    normal = "normal"
    low = "low"
    high = "high"
    critical_low = "critical_low"
    critical_high = "critical_high"
    abnormal = "abnormal"
    pending = "pending"


class LabTestCatalogBase(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=255)
    loinc: Optional[str] = Field(default=None, max_length=50)
    panel_code: str = Field(min_length=1, max_length=50)
    panel_name: str = Field(min_length=1, max_length=255)
    specimen_type: SpecimenType
    default_container: Optional[str] = Field(default=None, max_length=100)
    unit: Optional[str] = Field(default=None, max_length=50)
    reference_low: Optional[Decimal] = None
    reference_high: Optional[Decimal] = None
    critical_low: Optional[Decimal] = None
    critical_high: Optional[Decimal] = None
    reference_text: Optional[str] = Field(default=None, max_length=255)
    turnaround_minutes: int = Field(default=60, ge=0)
    is_active: bool = True


class LabTestCatalogCreate(LabTestCatalogBase):
    pass


class LabTestCatalogUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=1, max_length=50)
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    loinc: Optional[str] = Field(default=None, max_length=50)
    panel_code: Optional[str] = Field(default=None, min_length=1, max_length=50)
    panel_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    specimen_type: Optional[SpecimenType] = None
    default_container: Optional[str] = Field(default=None, max_length=100)
    unit: Optional[str] = Field(default=None, max_length=50)
    reference_low: Optional[Decimal] = None
    reference_high: Optional[Decimal] = None
    critical_low: Optional[Decimal] = None
    critical_high: Optional[Decimal] = None
    reference_text: Optional[str] = Field(default=None, max_length=255)
    turnaround_minutes: Optional[int] = Field(default=None, ge=0)
    is_active: Optional[bool] = None


class LabTestCatalogRead(LabTestCatalogBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class LabPatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str
    first_name: str
    middle_name: Optional[str] = None
    last_name: str
    date_of_birth: date
    gender: Optional[str] = None


class LabUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    role: str


class LabDepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str


class LabVisitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: str
    visit_type: str
    admitted_at: Optional[datetime] = None


class LabOrderTestCreate(BaseModel):
    catalog_test_id: Optional[UUID] = None
    test_code: Optional[str] = Field(default=None, min_length=1, max_length=50)
    test_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    loinc: Optional[str] = Field(default=None, max_length=50)
    unit: Optional[str] = Field(default=None, max_length=50)
    reference_low: Optional[Decimal] = None
    reference_high: Optional[Decimal] = None
    critical_low: Optional[Decimal] = None
    critical_high: Optional[Decimal] = None
    reference_text: Optional[str] = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def require_catalog_or_inline_test(self) -> "LabOrderTestCreate":
        if self.catalog_test_id:
            return self
        if not self.test_code or not self.test_name:
            raise ValueError("Either catalog_test_id or test_code/test_name is required")
        return self


class LabOrderTestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: UUID
    catalog_test_id: Optional[UUID] = None
    test_code: str
    test_name: str
    loinc: Optional[str] = None
    unit: Optional[str] = None
    reference_low: Optional[Decimal] = None
    reference_high: Optional[Decimal] = None
    critical_low: Optional[Decimal] = None
    critical_high: Optional[Decimal] = None
    reference_text: Optional[str] = None
    sort_order: int
    created_at: datetime


class LabSpecimenRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: UUID
    accession_number: str
    specimen_type: SpecimenType
    container: Optional[str] = None
    source: Optional[str] = None
    collected_at: Optional[datetime] = None
    collected_by_id: Optional[UUID] = None
    received_at: Optional[datetime] = None
    received_by_id: Optional[UUID] = None
    status: SpecimenStatus
    conditions: Optional[list[str]] = None
    created_at: datetime
    updated_at: datetime


class LabCriticalAcknowledgementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    result_id: UUID
    acknowledged_at: datetime
    acknowledged_by_id: UUID
    notified_to: str
    notes: Optional[str] = None
    acknowledged_by: Optional[LabUserRead] = None


class LabResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: UUID
    order_test_id: UUID
    value: str
    flag: ResultFlag
    methodology: Optional[str] = None
    notes: Optional[str] = None
    entered_at: datetime
    entered_by_id: Optional[UUID] = None
    verified_at: Optional[datetime] = None
    verified_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    order_test: Optional[LabOrderTestRead] = None
    entered_by: Optional[LabUserRead] = None
    verified_by: Optional[LabUserRead] = None
    critical_acknowledgement: Optional[LabCriticalAcknowledgementRead] = None


class LabOrderCreate(BaseModel):
    patient_id: UUID
    visit_id: Optional[UUID] = None
    ordering_provider_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    priority: LabPriority = LabPriority.routine
    panel_code: str = Field(min_length=1, max_length=50)
    panel_name: str = Field(min_length=1, max_length=255)
    clinical_note: Optional[str] = None
    requested_at: Optional[datetime] = None
    tests: list[LabOrderTestCreate] = Field(min_length=1)


class LabOrderUpdate(BaseModel):
    ordering_provider_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    priority: Optional[LabPriority] = None
    clinical_note: Optional[str] = None


class LabOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_number: str
    patient_id: UUID
    visit_id: Optional[UUID] = None
    ordering_provider_id: UUID
    department_id: Optional[UUID] = None
    status: LabOrderStatus
    priority: LabPriority
    panel_code: str
    panel_name: str
    clinical_note: Optional[str] = None
    has_critical_result: bool
    requested_at: datetime
    collected_at: Optional[datetime] = None
    reported_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    cancel_reason: Optional[str] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[LabPatientRead] = None
    visit: Optional[LabVisitRead] = None
    ordering_provider: Optional[LabUserRead] = None
    department: Optional[LabDepartmentRead] = None
    tests: list[LabOrderTestRead] = Field(default_factory=list)
    specimen: Optional[LabSpecimenRead] = None
    results: list[LabResultRead] = Field(default_factory=list)


class LabSpecimenCollect(BaseModel):
    specimen_type: SpecimenType = SpecimenType.blood
    container: Optional[str] = Field(default=None, max_length=100)
    source: Optional[str] = Field(default=None, max_length=255)
    collected_at: Optional[datetime] = None
    conditions: list[str] = Field(default_factory=list)


class LabSpecimenReceive(BaseModel):
    received_at: Optional[datetime] = None
    conditions: list[str] = Field(default_factory=list)


class LabResultEntry(BaseModel):
    order_test_id: Optional[UUID] = None
    test_code: Optional[str] = Field(default=None, max_length=50)
    value: str = Field(min_length=1, max_length=255)
    methodology: Optional[str] = Field(default=None, max_length=255)
    notes: Optional[str] = None

    @model_validator(mode="after")
    def require_test_pointer(self) -> "LabResultEntry":
        if not self.order_test_id and not self.test_code:
            raise ValueError("order_test_id or test_code is required")
        return self


class LabResultEntryBatch(BaseModel):
    results: list[LabResultEntry] = Field(min_length=1)


class LabCriticalAcknowledge(BaseModel):
    notified_to: str = Field(min_length=1, max_length=255)
    notes: Optional[str] = None


class LabCancelOrder(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class CriticalResultSummary(BaseModel):
    order_id: UUID
    order_number: str
    patient_id: UUID
    patient_name: str
    patient_mrn: str
    result_id: UUID
    test_code: str
    test_name: str
    value: str
    unit: Optional[str] = None
    flag: ResultFlag
    resulted_at: datetime
    acknowledged: bool
    acknowledged_at: Optional[datetime] = None
    acknowledged_by_name: Optional[str] = None
    ordering_provider_name: str


class LabDashboardRead(BaseModel):
    orders_open: int
    orders_stat: int
    awaiting_collection: int
    awaiting_result: int
    awaiting_verification: int
    critical_unacknowledged: int
    avg_turnaround_minutes: int
    pipeline: list[dict[str, Any]]


class LabAuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: Optional[UUID] = None
    entity_type: str
    entity_id: Optional[str] = None
    action: str
    patient_id: Optional[UUID] = None
    order_id: Optional[UUID] = None
    specimen_id: Optional[UUID] = None
    result_id: Optional[UUID] = None
    details: Optional[dict[str, Any]] = None
    created_at: datetime
