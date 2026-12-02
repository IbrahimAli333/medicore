from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PolicyStatus(str, Enum):
    active = "active"
    inactive = "inactive"
    expired = "expired"
    pending_verification = "pending_verification"


class EligibilityStatus(str, Enum):
    not_checked = "not_checked"
    eligible = "eligible"
    ineligible = "ineligible"
    pending = "pending"
    error = "error"


class AuthorizationStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    denied = "denied"
    expired = "expired"
    cancelled = "cancelled"


class ClaimStatus(str, Enum):
    pending = "pending"
    submitted = "submitted"
    denied = "denied"
    approved = "approved"
    partially_approved = "partially_approved"


def policy_coverage_date_error(coverage_start: date, coverage_end: Optional[date]) -> Optional[str]:
    if coverage_end and coverage_end < coverage_start:
        return "coverage_end cannot be before coverage_start"
    return None


def insurance_claim_money_error(
    *,
    billed_amount: Decimal,
    allowed_amount: Decimal,
    payer_paid_amount: Decimal,
    patient_responsibility_amount: Decimal,
    deductible_amount: Decimal,
    copay_amount: Decimal,
    coinsurance_amount: Decimal,
) -> Optional[str]:
    if billed_amount <= 0:
        return "billed_amount must be greater than zero"
    if (
        allowed_amount < 0
        or payer_paid_amount < 0
        or patient_responsibility_amount < 0
        or deductible_amount < 0
        or copay_amount < 0
        or coinsurance_amount < 0
    ):
        return "claim money amounts cannot be negative"
    if allowed_amount > billed_amount:
        return "allowed_amount cannot exceed billed_amount"
    if payer_paid_amount > allowed_amount:
        return "payer_paid_amount cannot exceed allowed_amount"
    patient_component_total = deductible_amount + copay_amount + coinsurance_amount
    if patient_component_total > billed_amount:
        return "patient responsibility components cannot exceed billed_amount"
    effective_patient_responsibility = (
        patient_component_total if patient_component_total > 0 else patient_responsibility_amount
    )
    if effective_patient_responsibility > billed_amount:
        return "patient_responsibility_amount cannot exceed billed_amount"
    if payer_paid_amount + effective_patient_responsibility > billed_amount:
        return "payer paid and patient responsibility cannot exceed billed_amount"
    return None


def _date_order_value(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def insurance_authorization_date_error(
    requested_at: Optional[datetime],
    approved_at: Optional[datetime],
    expires_at: Optional[datetime],
) -> Optional[str]:
    requested_order = _date_order_value(requested_at) if requested_at else None
    approved_order = _date_order_value(approved_at) if approved_at else None
    expires_order = _date_order_value(expires_at) if expires_at else None
    if requested_order and approved_order and approved_order < requested_order:
        return "approved_at cannot be before requested_at"
    if approved_order and expires_order and expires_order < approved_order:
        return "expires_at cannot be before approved_at"
    if requested_order and expires_order and expires_order < requested_order:
        return "expires_at cannot be before requested_at"
    return None


class InsurancePatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str
    first_name: str
    middle_name: Optional[str] = None
    last_name: str


class InsuranceAuditActorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    full_name: str


class InsuranceProviderBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    payer_id: Optional[str] = Field(default=None, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=50)
    email: Optional[str] = Field(default=None, max_length=255)
    address: Optional[str] = None
    edi_endpoint: Optional[str] = Field(default=None, max_length=512)
    is_active: bool = True


class InsuranceProviderCreate(InsuranceProviderBase):
    pass


class InsuranceProviderUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    payer_id: Optional[str] = Field(default=None, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=50)
    email: Optional[str] = Field(default=None, max_length=255)
    address: Optional[str] = None
    edi_endpoint: Optional[str] = Field(default=None, max_length=512)
    is_active: Optional[bool] = None


class InsuranceProviderRead(InsuranceProviderBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class PatientInsurancePolicyBase(BaseModel):
    patient_id: UUID
    provider_id: UUID
    plan_name: str = Field(min_length=1, max_length=255)
    policy_number: str = Field(min_length=1, max_length=100)
    group_number: Optional[str] = Field(default=None, max_length=100)
    subscriber_name: Optional[str] = Field(default=None, max_length=255)
    subscriber_relationship: Optional[str] = Field(default=None, max_length=50)
    coverage_start: date
    coverage_end: Optional[date] = None
    is_primary: bool = True
    status: PolicyStatus = PolicyStatus.active

    @model_validator(mode="after")
    def validate_coverage_dates(self) -> "PatientInsurancePolicyBase":
        error = policy_coverage_date_error(self.coverage_start, self.coverage_end)
        if error:
            raise ValueError(error)
        return self


class PatientInsurancePolicyCreate(PatientInsurancePolicyBase):
    pass


class PatientInsurancePolicyUpdate(BaseModel):
    provider_id: Optional[UUID] = None
    plan_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    policy_number: Optional[str] = Field(default=None, min_length=1, max_length=100)
    group_number: Optional[str] = Field(default=None, max_length=100)
    subscriber_name: Optional[str] = Field(default=None, max_length=255)
    subscriber_relationship: Optional[str] = Field(default=None, max_length=50)
    coverage_start: Optional[date] = None
    coverage_end: Optional[date] = None
    is_primary: Optional[bool] = None
    status: Optional[PolicyStatus] = None

    @model_validator(mode="after")
    def validate_partial_coverage_dates(self) -> "PatientInsurancePolicyUpdate":
        if self.coverage_start is not None and self.coverage_end is not None:
            error = policy_coverage_date_error(self.coverage_start, self.coverage_end)
            if error:
                raise ValueError(error)
        return self


class PatientInsurancePolicyRead(PatientInsurancePolicyBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    eligibility_status: EligibilityStatus
    eligibility_checked_at: Optional[datetime] = None
    eligibility_reference: Optional[str] = None
    eligibility_notes: Optional[str] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[InsurancePatientRead] = None
    provider: Optional[InsuranceProviderRead] = None


class EligibilityVerificationRead(BaseModel):
    policy_id: UUID
    status: EligibilityStatus
    checked_at: datetime
    reference: str
    notes: Optional[str] = None


class InsuranceAuthorizationBase(BaseModel):
    policy_id: UUID
    patient_id: UUID
    appointment_id: Optional[UUID] = None
    visit_id: Optional[UUID] = None
    authorization_number: Optional[str] = Field(default=None, max_length=100)
    service_type: str = Field(min_length=1, max_length=100)
    status: AuthorizationStatus = AuthorizationStatus.pending
    requested_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    notes: Optional[str] = None


class InsuranceAuthorizationCreate(InsuranceAuthorizationBase):
    @model_validator(mode="after")
    def validate_authorization_dates(self) -> "InsuranceAuthorizationCreate":
        error = insurance_authorization_date_error(
            self.requested_at,
            self.approved_at,
            self.expires_at,
        )
        if error:
            raise ValueError(error)
        return self


class InsuranceAuthorizationUpdate(BaseModel):
    authorization_number: Optional[str] = Field(default=None, max_length=100)
    service_type: Optional[str] = Field(default=None, min_length=1, max_length=100)
    status: Optional[AuthorizationStatus] = None
    requested_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    notes: Optional[str] = None

    @model_validator(mode="after")
    def validate_authorization_dates(self) -> "InsuranceAuthorizationUpdate":
        error = insurance_authorization_date_error(
            self.requested_at,
            self.approved_at,
            self.expires_at,
        )
        if error:
            raise ValueError(error)
        return self


class InsuranceAuthorizationRead(InsuranceAuthorizationBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    visit_reference: Optional[str] = None
    patient: Optional[InsurancePatientRead] = None
    policy: Optional[PatientInsurancePolicyRead] = None


class InsuranceClaimBase(BaseModel):
    patient_id: UUID
    policy_id: UUID
    provider_id: Optional[UUID] = None
    appointment_id: Optional[UUID] = None
    visit_id: Optional[UUID] = None
    authorization_id: Optional[UUID] = None
    status: ClaimStatus = ClaimStatus.pending
    service_date: Optional[date] = None
    diagnosis_code: Optional[str] = Field(default=None, max_length=50)
    procedure_code: Optional[str] = Field(default=None, max_length=50)
    billed_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    allowed_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    payer_paid_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    patient_responsibility_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    deductible_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    copay_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    coinsurance_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    denial_reason: Optional[str] = None
    submitted_at: Optional[datetime] = None
    adjudicated_at: Optional[datetime] = None
    notes: Optional[str] = None


class InsuranceClaimCreate(InsuranceClaimBase):
    @model_validator(mode="after")
    def validate_money_invariants(self) -> "InsuranceClaimCreate":
        error = insurance_claim_money_error(
            billed_amount=self.billed_amount,
            allowed_amount=self.allowed_amount,
            payer_paid_amount=self.payer_paid_amount,
            patient_responsibility_amount=self.patient_responsibility_amount,
            deductible_amount=self.deductible_amount,
            copay_amount=self.copay_amount,
            coinsurance_amount=self.coinsurance_amount,
        )
        if error:
            raise ValueError(error)
        return self


class InsuranceClaimUpdate(BaseModel):
    policy_id: Optional[UUID] = None
    provider_id: Optional[UUID] = None
    appointment_id: Optional[UUID] = None
    visit_id: Optional[UUID] = None
    authorization_id: Optional[UUID] = None
    status: Optional[ClaimStatus] = None
    service_date: Optional[date] = None
    diagnosis_code: Optional[str] = Field(default=None, max_length=50)
    procedure_code: Optional[str] = Field(default=None, max_length=50)
    billed_amount: Optional[Decimal] = Field(default=None, ge=0)
    allowed_amount: Optional[Decimal] = Field(default=None, ge=0)
    payer_paid_amount: Optional[Decimal] = Field(default=None, ge=0)
    patient_responsibility_amount: Optional[Decimal] = Field(default=None, ge=0)
    deductible_amount: Optional[Decimal] = Field(default=None, ge=0)
    copay_amount: Optional[Decimal] = Field(default=None, ge=0)
    coinsurance_amount: Optional[Decimal] = Field(default=None, ge=0)
    denial_reason: Optional[str] = None
    submitted_at: Optional[datetime] = None
    adjudicated_at: Optional[datetime] = None
    notes: Optional[str] = None

    @model_validator(mode="after")
    def validate_partial_money_invariants(self) -> "InsuranceClaimUpdate":
        for field_name in (
            "billed_amount",
            "allowed_amount",
            "payer_paid_amount",
            "patient_responsibility_amount",
            "deductible_amount",
            "copay_amount",
            "coinsurance_amount",
        ):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")
        if self.billed_amount is not None and self.billed_amount <= 0:
            raise ValueError("billed_amount must be greater than zero")
        if (
            self.billed_amount is not None
            and self.allowed_amount is not None
            and self.allowed_amount > self.billed_amount
        ):
            raise ValueError("allowed_amount cannot exceed billed_amount")
        if (
            self.allowed_amount is not None
            and self.payer_paid_amount is not None
            and self.payer_paid_amount > self.allowed_amount
        ):
            raise ValueError("payer_paid_amount cannot exceed allowed_amount")
        if self.billed_amount is not None:
            patient_component_total = sum(
                (
                    self.deductible_amount or Decimal("0.00"),
                    self.copay_amount or Decimal("0.00"),
                    self.coinsurance_amount or Decimal("0.00"),
                ),
                Decimal("0.00"),
            )
            if patient_component_total > self.billed_amount:
                raise ValueError("patient responsibility components cannot exceed billed_amount")
            patient_responsibility = (
                patient_component_total
                if patient_component_total > 0
                else (self.patient_responsibility_amount or Decimal("0.00"))
            )
            payer_paid_amount = self.payer_paid_amount or Decimal("0.00")
            if patient_responsibility > self.billed_amount:
                raise ValueError("patient_responsibility_amount cannot exceed billed_amount")
            if payer_paid_amount + patient_responsibility > self.billed_amount:
                raise ValueError("payer paid and patient responsibility cannot exceed billed_amount")
        return self


class ClaimStatusUpdate(BaseModel):
    status: ClaimStatus
    denial_reason: Optional[str] = None
    notes: Optional[str] = None
    allowed_amount: Optional[Decimal] = Field(default=None, ge=0)
    payer_paid_amount: Optional[Decimal] = Field(default=None, ge=0)
    deductible_amount: Optional[Decimal] = Field(default=None, ge=0)
    copay_amount: Optional[Decimal] = Field(default=None, ge=0)
    coinsurance_amount: Optional[Decimal] = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_partial_money_invariants(self) -> "ClaimStatusUpdate":
        if (
            self.allowed_amount is not None
            and self.payer_paid_amount is not None
            and self.payer_paid_amount > self.allowed_amount
        ):
            raise ValueError("payer_paid_amount cannot exceed allowed_amount")
        return self


class InsuranceClaimRead(InsuranceClaimBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_number: str
    appointment_reference: Optional[str] = None
    visit_reference: Optional[str] = None
    provider_id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[InsurancePatientRead] = None
    policy: Optional[PatientInsurancePolicyRead] = None
    provider: Optional[InsuranceProviderRead] = None
    authorization: Optional[InsuranceAuthorizationRead] = None


class InsuranceAuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: Optional[UUID] = None
    actor: Optional[InsuranceAuditActorRead] = None
    entity_type: str
    entity_id: Optional[str] = None
    action: str
    patient_id: Optional[UUID] = None
    claim_id: Optional[UUID] = None
    policy_id: Optional[UUID] = None
    details: Optional[dict[str, Any]] = None
    created_at: datetime


class ClaimStatusBreakdown(BaseModel):
    status: ClaimStatus
    count: int


class InsuranceDashboardRead(BaseModel):
    total_claims: int
    pending_claims: int
    submitted_claims: int
    approved_claims: int
    denied_claims: int
    partially_approved_claims: int
    total_billed_amount: Decimal
    total_allowed_amount: Decimal
    total_payer_paid_amount: Decimal
    total_patient_responsibility_amount: Decimal
    active_policies: int
    active_providers: int
    status_breakdown: list[ClaimStatusBreakdown]
    recent_claims: list[InsuranceClaimRead]
