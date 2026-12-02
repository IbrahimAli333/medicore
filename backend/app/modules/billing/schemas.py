from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class InvoiceStatus(str, Enum):
    draft = "draft"
    issued = "issued"
    partially_paid = "partially_paid"
    paid = "paid"
    voided = "voided"
    refunded = "refunded"


class LineItemStatus(str, Enum):
    active = "active"
    voided = "voided"


class PaymentStatus(str, Enum):
    posted = "posted"
    voided = "voided"
    partially_refunded = "partially_refunded"
    refunded = "refunded"


class PaymentMethod(str, Enum):
    cash = "cash"
    card = "card"
    bank_transfer = "bank_transfer"
    check = "check"
    insurance_remittance = "insurance_remittance"
    other = "other"


class CatalogItemType(str, Enum):
    service = "service"
    implant = "implant"
    medication = "medication"
    supply = "supply"
    other = "other"


class TariffPlanState(str, Enum):
    draft = "draft"
    active = "active"
    retired = "retired"


class TariffRateState(str, Enum):
    draft = "draft"
    published = "published"
    retired = "retired"


class BillingPatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str
    first_name: str
    middle_name: Optional[str] = None
    last_name: str


class BillingAuditActorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    full_name: str


class BillingVisitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    visit_type: str
    service_type: str
    status: str
    reason_for_visit: str
    admitted_at: Optional[datetime] = None


class BillingClaimRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_number: str
    status: str
    billed_amount: Decimal
    payer_paid_amount: Decimal
    patient_responsibility_amount: Decimal


def billing_line_item_amount_error(
    *,
    quantity: Decimal,
    unit_price: Decimal,
    insurance_responsibility_amount: Decimal,
    patient_responsibility_amount: Decimal,
) -> Optional[str]:
    total_amount = quantity * unit_price
    if total_amount <= 0:
        return "line item total_amount must be greater than zero"
    if insurance_responsibility_amount < 0 or patient_responsibility_amount < 0:
        return "responsibility amounts cannot be negative"
    responsibility_total = insurance_responsibility_amount + patient_responsibility_amount
    if responsibility_total > total_amount:
        return "insurance and patient responsibility cannot exceed line item total_amount"
    return None


def billing_invoice_date_error(issue_date: date, due_date: Optional[date]) -> Optional[str]:
    if due_date and due_date < issue_date:
        return "due_date cannot be before issue_date"
    return None


class BillingLineItemBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    visit_id: UUID
    service_date: date
    service_catalog_item_id: UUID
    tariff_plan_id: UUID
    quantity: Decimal = Field(default=Decimal("1.00"), gt=0)
    insurance_responsibility_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    patient_responsibility_amount: Decimal = Field(default=Decimal("0.00"), ge=0)


class BillingLineItemCreate(BillingLineItemBase):
    pass


class BillingLineItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_date: Optional[date] = None
    service_catalog_item_id: Optional[UUID] = None
    tariff_plan_id: Optional[UUID] = None
    quantity: Optional[Decimal] = Field(default=None, gt=0)
    insurance_responsibility_amount: Optional[Decimal] = Field(default=None, ge=0)
    patient_responsibility_amount: Optional[Decimal] = Field(default=None, ge=0)
    status: Optional[LineItemStatus] = None

    @model_validator(mode="after")
    def validate_partial_amounts(self) -> "BillingLineItemUpdate":
        for field_name in (
            "service_date",
            "service_catalog_item_id",
            "tariff_plan_id",
            "quantity",
            "insurance_responsibility_amount",
            "patient_responsibility_amount",
        ):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")
        return self


class BillingLineItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    invoice_id: UUID
    visit_id: UUID
    service_date: date
    service_catalog_item_id: Optional[UUID] = None
    tariff_plan_id: Optional[UUID] = None
    tariff_rate_id: Optional[UUID] = None
    service_code: str
    cpt_code: Optional[str] = None
    description: str
    revenue_category: Optional[str] = None
    catalog_code_snapshot: Optional[str] = None
    catalog_name_snapshot: Optional[str] = None
    tariff_code_snapshot: Optional[str] = None
    tariff_version_snapshot: Optional[int] = None
    tariff_effective_from_snapshot: Optional[datetime] = None
    quantity: Decimal
    unit_price: Decimal
    total_amount: Decimal
    insurance_responsibility_amount: Decimal
    patient_responsibility_amount: Decimal
    status: LineItemStatus
    is_void: bool
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class ServiceCatalogItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    revenue_category: str = Field(min_length=1, max_length=100)
    item_type: CatalogItemType = CatalogItemType.service
    is_active: bool = True


class ServiceCatalogItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Optional[str] = Field(default=None, min_length=1, max_length=50)
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None
    revenue_category: Optional[str] = Field(default=None, min_length=1, max_length=100)
    item_type: Optional[CatalogItemType] = None
    is_active: Optional[bool] = None


class ServiceCatalogItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    description: Optional[str] = None
    revenue_category: str
    item_type: CatalogItemType
    is_active: bool
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class TariffPlanCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=255)
    currency: str = Field(default="AZN", min_length=3, max_length=3, pattern=r"^[A-Z]{3}$")


class TariffPlanUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Optional[str] = Field(default=None, min_length=1, max_length=50)
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3, pattern=r"^[A-Z]{3}$")


class TariffPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    currency: str
    state: TariffPlanState
    activated_at: Optional[datetime] = None
    activated_by_id: Optional[UUID] = None
    retired_at: Optional[datetime] = None
    retired_by_id: Optional[UUID] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class TariffRateCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tariff_plan_id: UUID
    catalog_item_id: UUID
    effective_from: datetime
    effective_to: Optional[datetime] = None
    unit_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)

    @model_validator(mode="after")
    def validate_window(self) -> "TariffRateCreate":
        if self.effective_to is not None and self.effective_to <= self.effective_from:
            raise ValueError("effective_to must be after effective_from")
        return self


class TariffRateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None
    unit_price: Optional[Decimal] = Field(default=None, gt=0, max_digits=12, decimal_places=2)


class TariffRateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tariff_plan_id: UUID
    catalog_item_id: UUID
    version: int
    effective_from: datetime
    effective_to: Optional[datetime] = None
    unit_price: Decimal
    state: TariffRateState
    published_at: Optional[datetime] = None
    published_by_id: Optional[UUID] = None
    retired_at: Optional[datetime] = None
    retired_by_id: Optional[UUID] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class PriceResolutionRead(BaseModel):
    catalog_item_id: UUID
    tariff_plan_id: UUID
    tariff_rate_id: UUID
    catalog_code: str
    catalog_name: str
    revenue_category: str
    tariff_code: str
    tariff_name: str
    tariff_version: int
    tariff_effective_from: datetime
    tariff_effective_to: Optional[datetime] = None
    currency: str
    unit_price: Decimal


class BillingInvoiceCreate(BaseModel):
    patient_id: UUID
    visit_id: UUID
    appointment_id: Optional[UUID] = None
    insurance_claim_id: Optional[UUID] = None
    status: InvoiceStatus = InvoiceStatus.draft
    issue_date: date = Field(default_factory=date.today)
    due_date: Optional[date] = None
    notes: Optional[str] = None
    line_items: list[BillingLineItemCreate] = Field(default_factory=list, min_length=1)

    @model_validator(mode="after")
    def validate_invoice_dates(self) -> "BillingInvoiceCreate":
        error = billing_invoice_date_error(self.issue_date, self.due_date)
        if error:
            raise ValueError(error)
        return self


class BillingInvoiceFromVisitCreate(BaseModel):
    insurance_claim_id: Optional[UUID] = None
    due_date: Optional[date] = None
    notes: Optional[str] = None
    line_items: list[BillingLineItemCreate] = Field(default_factory=list, min_length=1)


class BillingInvoiceUpdate(BaseModel):
    insurance_claim_id: Optional[UUID] = None
    status: Optional[InvoiceStatus] = None
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    notes: Optional[str] = None


class BillingPaymentCreate(BaseModel):
    amount: Decimal = Field(gt=0)
    payment_method: PaymentMethod
    payment_reference: Optional[str] = Field(default=None, max_length=100)
    paid_at: Optional[datetime] = None
    notes: Optional[str] = None


class BillingPaymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    invoice_id: UUID
    patient_id: UUID
    amount: Decimal
    refunded_amount: Decimal
    payment_method: PaymentMethod
    payment_reference: Optional[str] = None
    status: PaymentStatus
    paid_at: datetime
    voided_at: Optional[datetime] = None
    voided_by_id: Optional[UUID] = None
    notes: Optional[str] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class BillingPaymentRefund(BaseModel):
    amount: Decimal = Field(gt=0)
    notes: Optional[str] = None


class BillingVoidRequest(BaseModel):
    reason: Optional[str] = None


class BillingInvoiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    invoice_number: str
    patient_id: UUID
    visit_id: UUID
    visit_reference: Optional[str] = None
    appointment_id: Optional[UUID] = None
    insurance_claim_id: Optional[UUID] = None
    status: InvoiceStatus
    issue_date: date
    due_date: Optional[date] = None
    subtotal_amount: Decimal
    insurance_responsibility_amount: Decimal
    patient_responsibility_amount: Decimal
    paid_amount: Decimal
    refunded_amount: Decimal
    balance_amount: Decimal
    notes: Optional[str] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[BillingPatientRead] = None
    visit: Optional[BillingVisitRead] = None
    insurance_claim: Optional[BillingClaimRead] = None
    line_items: list[BillingLineItemRead] = Field(default_factory=list)
    payments: list[BillingPaymentRead] = Field(default_factory=list)


class BillingAuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: Optional[UUID] = None
    actor: Optional[BillingAuditActorRead] = None
    entity_type: str
    entity_id: Optional[str] = None
    action: str
    patient_id: Optional[UUID] = None
    invoice_id: Optional[UUID] = None
    payment_id: Optional[UUID] = None
    details: Optional[dict[str, Any]] = None
    created_at: datetime


class BillingDashboardRead(BaseModel):
    invoice_count: int
    outstanding_balance: Decimal
    patient_balance: Decimal
    insurance_responsibility: Decimal
    payments_collected: Decimal
    refunds_issued: Decimal
    draft_invoices: int
    issued_invoices: int
    partially_paid_invoices: int
    paid_invoices: int
    voided_invoices: int
    refunded_invoices: int
    recent_invoices: list[BillingInvoiceRead]


class ClaimBillingSummaryRead(BaseModel):
    claim_id: UUID
    invoice_count: int
    subtotal_amount: Decimal
    insurance_responsibility_amount: Decimal
    patient_responsibility_amount: Decimal
    paid_amount: Decimal
    refunded_amount: Decimal
    balance_amount: Decimal
    invoices: list[BillingInvoiceRead]
