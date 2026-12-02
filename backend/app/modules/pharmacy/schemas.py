from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MedicationOrderStatus(str, Enum):
    ordered = "ordered"
    verified = "verified"
    dispensing = "dispensing"
    dispensed = "dispensed"
    administered = "administered"
    cancelled = "cancelled"
    expired = "expired"


class MedicationPriority(str, Enum):
    stat = "stat"
    urgent = "urgent"
    routine = "routine"


class MedicationWarningType(str, Enum):
    interaction = "interaction"
    allergy = "allergy"
    controlled_substance = "controlled_substance"


class MedicationWarningSeverity(str, Enum):
    info = "info"
    warning = "warning"
    critical = "critical"


class MedicationAdministrationStatus(str, Enum):
    administered = "administered"
    held = "held"
    refused = "refused"
    missed = "missed"


class MedicationCatalogBase(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    generic_name: Optional[str] = Field(default=None, max_length=255)
    brand_name: Optional[str] = Field(default=None, max_length=255)
    rxnorm_code: Optional[str] = Field(default=None, max_length=64)
    form: str = Field(min_length=1, max_length=80)
    strength: str = Field(min_length=1, max_length=80)
    route: str = Field(min_length=1, max_length=80)
    therapeutic_class: Optional[str] = Field(default=None, max_length=120)
    interaction_group: Optional[str] = Field(default=None, max_length=120)
    allergy_terms: list[str] = Field(default_factory=list)
    controlled_substance: bool = False
    controlled_schedule: Optional[str] = Field(default=None, max_length=20)
    high_alert: bool = False
    is_active: bool = True


class MedicationCatalogCreate(MedicationCatalogBase):
    pass


class MedicationCatalogUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=1, max_length=64)
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    generic_name: Optional[str] = Field(default=None, max_length=255)
    brand_name: Optional[str] = Field(default=None, max_length=255)
    rxnorm_code: Optional[str] = Field(default=None, max_length=64)
    form: Optional[str] = Field(default=None, min_length=1, max_length=80)
    strength: Optional[str] = Field(default=None, min_length=1, max_length=80)
    route: Optional[str] = Field(default=None, min_length=1, max_length=80)
    therapeutic_class: Optional[str] = Field(default=None, max_length=120)
    interaction_group: Optional[str] = Field(default=None, max_length=120)
    allergy_terms: Optional[list[str]] = None
    controlled_substance: Optional[bool] = None
    controlled_schedule: Optional[str] = Field(default=None, max_length=20)
    high_alert: Optional[bool] = None
    is_active: Optional[bool] = None


class MedicationCatalogRead(MedicationCatalogBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class PharmacyPatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str
    first_name: str
    middle_name: Optional[str] = None
    last_name: str
    date_of_birth: date
    gender: Optional[str] = None
    allergies: Optional[str] = None


class PharmacyUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    role: str


class PharmacyDepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str


class PharmacyVisitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: str
    visit_type: str
    admitted_at: Optional[datetime] = None


class MedicationWarningRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: UUID
    patient_id: UUID
    warning_type: MedicationWarningType
    severity: MedicationWarningSeverity
    message: str
    related_medication_order_id: Optional[UUID] = None
    acknowledged_at: Optional[datetime] = None
    acknowledged_by_id: Optional[UUID] = None
    notes: Optional[str] = None
    created_at: datetime
    acknowledged_by: Optional[PharmacyUserRead] = None


class MedicationDispenseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: UUID
    fill_number: int
    status: str
    quantity_dispensed: str
    days_supply: Optional[int] = None
    lot_number: Optional[str] = None
    expiration_date: Optional[datetime] = None
    dispensed_at: datetime
    dispensed_by_id: UUID
    notes: Optional[str] = None
    dispensed_by: Optional[PharmacyUserRead] = None


class MedicationAdministrationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: UUID
    patient_id: UUID
    status: MedicationAdministrationStatus
    scheduled_at: Optional[datetime] = None
    administered_at: datetime
    administered_by_id: UUID
    dose_given: str
    route: str
    site: Optional[str] = None
    patient_response: Optional[str] = None
    notes: Optional[str] = None
    administered_by: Optional[PharmacyUserRead] = None


class MedicationOrderCreate(BaseModel):
    patient_id: UUID
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    prescribing_provider_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    medication_id: UUID
    priority: MedicationPriority = MedicationPriority.routine
    dose: str = Field(min_length=1, max_length=80)
    dose_unit: Optional[str] = Field(default=None, max_length=40)
    route: Optional[str] = Field(default=None, max_length=80)
    frequency: str = Field(min_length=1, max_length=120)
    quantity: Optional[str] = Field(default=None, max_length=80)
    days_supply: Optional[int] = Field(default=None, ge=0, le=366)
    refills_allowed: int = Field(default=0, ge=0, le=24)
    instructions: Optional[str] = None
    diagnosis: Optional[str] = Field(default=None, max_length=255)
    ordered_at: Optional[datetime] = None
    start_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    next_due_at: Optional[datetime] = None

    @model_validator(mode="after")
    def validate_dates(self) -> "MedicationOrderCreate":
        if self.expires_at and self.start_at and self.expires_at <= self.start_at:
            raise ValueError("expires_at must be after start_at")
        return self


class MedicationOrderUpdate(BaseModel):
    admission_id: Optional[UUID] = None
    prescribing_provider_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    priority: Optional[MedicationPriority] = None
    dose: Optional[str] = Field(default=None, min_length=1, max_length=80)
    dose_unit: Optional[str] = Field(default=None, max_length=40)
    route: Optional[str] = Field(default=None, min_length=1, max_length=80)
    frequency: Optional[str] = Field(default=None, min_length=1, max_length=120)
    quantity: Optional[str] = Field(default=None, max_length=80)
    days_supply: Optional[int] = Field(default=None, ge=0, le=366)
    refills_allowed: Optional[int] = Field(default=None, ge=0, le=24)
    refills_remaining: Optional[int] = Field(default=None, ge=0, le=24)
    instructions: Optional[str] = None
    diagnosis: Optional[str] = Field(default=None, max_length=255)
    start_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    next_due_at: Optional[datetime] = None


class MedicationOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_number: str
    patient_id: UUID
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    prescribing_provider_id: UUID
    department_id: Optional[UUID] = None
    medication_id: Optional[UUID] = None
    medication_code: str
    medication_name: str
    generic_name: Optional[str] = None
    status: MedicationOrderStatus
    priority: MedicationPriority
    dose: str
    dose_unit: Optional[str] = None
    route: str
    frequency: str
    quantity: Optional[str] = None
    days_supply: Optional[int] = None
    refills_allowed: int
    refills_remaining: int
    instructions: Optional[str] = None
    diagnosis: Optional[str] = None
    controlled_substance: bool
    controlled_schedule: Optional[str] = None
    high_alert: bool
    has_warnings: bool
    ordered_at: datetime
    start_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    next_due_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None
    verified_by_id: Optional[UUID] = None
    dispensing_started_at: Optional[datetime] = None
    dispensing_started_by_id: Optional[UUID] = None
    dispensed_at: Optional[datetime] = None
    dispensed_by_id: Optional[UUID] = None
    administered_at: Optional[datetime] = None
    administered_by_id: Optional[UUID] = None
    cancelled_at: Optional[datetime] = None
    cancel_reason: Optional[str] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[PharmacyPatientRead] = None
    visit: Optional[PharmacyVisitRead] = None
    prescribing_provider: Optional[PharmacyUserRead] = None
    department: Optional[PharmacyDepartmentRead] = None
    medication: Optional[MedicationCatalogRead] = None
    verified_by: Optional[PharmacyUserRead] = None
    dispensing_started_by: Optional[PharmacyUserRead] = None
    dispensed_by: Optional[PharmacyUserRead] = None
    administered_by: Optional[PharmacyUserRead] = None
    warnings: list[MedicationWarningRead] = Field(default_factory=list)
    dispenses: list[MedicationDispenseRead] = Field(default_factory=list)
    administrations: list[MedicationAdministrationRead] = Field(default_factory=list)


class PharmacyVerifyOrder(BaseModel):
    notes: Optional[str] = None


class PharmacyStartDispense(BaseModel):
    notes: Optional[str] = None


class PharmacyDispenseCreate(BaseModel):
    quantity_dispensed: str = Field(min_length=1, max_length=80)
    days_supply: Optional[int] = Field(default=None, ge=0, le=366)
    lot_number: Optional[str] = Field(default=None, max_length=80)
    expiration_date: Optional[datetime] = None
    dispensed_at: Optional[datetime] = None
    notes: Optional[str] = None


class PharmacyAdministrationCreate(BaseModel):
    status: MedicationAdministrationStatus = MedicationAdministrationStatus.administered
    scheduled_at: Optional[datetime] = None
    administered_at: Optional[datetime] = None
    dose_given: Optional[str] = Field(default=None, max_length=80)
    route: Optional[str] = Field(default=None, max_length=80)
    site: Optional[str] = Field(default=None, max_length=120)
    patient_response: Optional[str] = None
    notes: Optional[str] = None


class PharmacyWarningAcknowledge(BaseModel):
    notes: Optional[str] = None


class PharmacyCancelOrder(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class PharmacyWarningSummary(BaseModel):
    warning_id: UUID
    order_id: UUID
    order_number: str
    patient_id: UUID
    patient_name: str
    patient_mrn: str
    medication_name: str
    warning_type: MedicationWarningType
    severity: MedicationWarningSeverity
    message: str
    acknowledged: bool
    acknowledged_at: Optional[datetime] = None
    created_at: datetime


class PharmacyDashboardRead(BaseModel):
    orders_open: int
    ordered: int
    verified: int
    dispensing: int
    dispensed: int
    administered_today: int
    cancelled: int
    expired: int
    warnings_open: int
    controlled_open: int
    refills_available: int
    pipeline: list[dict[str, Any]]


class PharmacyAuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: Optional[UUID] = None
    entity_type: str
    entity_id: Optional[str] = None
    action: str
    patient_id: Optional[UUID] = None
    order_id: Optional[UUID] = None
    medication_id: Optional[UUID] = None
    warning_id: Optional[UUID] = None
    dispense_id: Optional[UUID] = None
    administration_id: Optional[UUID] = None
    details: Optional[dict[str, Any]] = None
    created_at: datetime
