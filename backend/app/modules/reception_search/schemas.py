from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ReceptionRecordKind(str, Enum):
    patient = "patient"
    visit = "visit"
    inpatient_admission = "inpatient_admission"
    invoice = "invoice"


class ReceptionBillingSummary(BaseModel):
    invoice_id: Optional[UUID] = None
    invoice_number: Optional[str] = None
    invoice_status: Optional[str] = None
    subtotal_amount: Optional[Decimal] = None
    paid_amount: Optional[Decimal] = None
    refunded_amount: Optional[Decimal] = None
    balance_amount: Optional[Decimal] = None
    has_balance: Optional[bool] = None


class ReceptionInsuranceSummary(BaseModel):
    provider_name: Optional[str] = None
    policy_id: Optional[UUID] = None
    policy_number: Optional[str] = None
    policy_status: Optional[str] = None
    eligibility_status: Optional[str] = None
    authorization_id: Optional[UUID] = None
    authorization_number: Optional[str] = None
    authorization_status: Optional[str] = None
    claim_id: Optional[UUID] = None
    claim_number: Optional[str] = None
    claim_status: Optional[str] = None


class ReceptionSearchRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    patient_id: UUID
    patient_mrn: str
    patient_display_name: str
    patient_gender: Optional[str] = None
    patient_dob: Optional[date] = None

    record_kind: ReceptionRecordKind
    record_id: UUID
    record_number: Optional[str] = None
    entry_date: datetime

    department_id: Optional[UUID] = None
    department_name: Optional[str] = None
    doctor_id: Optional[UUID] = None
    doctor_name: Optional[str] = None
    care_setting: Optional[str] = None
    visit_type: Optional[str] = None
    status: Optional[str] = None

    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    invoice_id: Optional[UUID] = None
    claim_id: Optional[UUID] = None
    claim_number: Optional[str] = None

    billing_summary: Optional[ReceptionBillingSummary] = None
    insurance_summary: Optional[ReceptionInsuranceSummary] = None
