from __future__ import annotations

import secrets
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.patient import Patient
from app.modules.appointments.models import Appointment
from app.modules.billing.models import (
    BillingInvoice,
    BillingLineItem,
    BillingPayment,
    ServiceCatalogItem,
    TariffPlan,
    TariffRate,
)
from app.modules.billing.repository import BillingRepository
from app.modules.billing.schemas import (
    BillingDashboardRead,
    BillingInvoiceCreate,
    BillingInvoiceFromVisitCreate,
    BillingInvoiceUpdate,
    BillingLineItemCreate,
    BillingLineItemUpdate,
    BillingPaymentCreate,
    BillingPaymentRefund,
    BillingVoidRequest,
    ClaimBillingSummaryRead,
    PriceResolutionRead,
    ServiceCatalogItemCreate,
    ServiceCatalogItemUpdate,
    TariffPlanCreate,
    TariffPlanUpdate,
    TariffRateCreate,
    TariffRateUpdate,
    InvoiceStatus,
    PaymentMethod,
    PaymentStatus,
    billing_invoice_date_error,
    billing_line_item_amount_error,
)
from app.modules.insurance.models import InsuranceClaim
from app.modules.notifications.events import record_billing_update
from app.modules.visits.models import Visit
from app.services.audit import record_audit_log


def _invoice_status_value(status_value: InvoiceStatus | str) -> str:
    return status_value.value if hasattr(status_value, "value") else str(status_value)


def reject_direct_invoice_status_update(status_value: InvoiceStatus | str | None, *, allow_draft: bool = False) -> None:
    if status_value is None:
        return
    if allow_draft and _invoice_status_value(status_value) == InvoiceStatus.draft.value:
        return
    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail="Use billing workflow endpoints to change invoice status",
    )


def _payment_totals(invoice: BillingInvoice) -> tuple[Decimal, Decimal, Decimal]:
    """Net amounts received from the patient and from the insurer, plus total refunded."""
    patient_paid = insurance_paid = refunded = Decimal("0.00")
    for payment in invoice.payments:
        if payment.status == PaymentStatus.voided.value:
            continue
        refunded += payment.refunded_amount
        net = payment.amount - payment.refunded_amount
        if payment.payment_method == PaymentMethod.insurance_remittance.value:
            insurance_paid += net
        else:
            patient_paid += net
    return patient_paid, insurance_paid, refunded


class BillingService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = BillingRepository(db)

    def _audit(
        self,
        request: Request,
        *,
        actor_id: Optional[UUID],
        action: str,
        entity_type: str,
        entity_id: Optional[UUID | str],
        patient_id: Optional[UUID] = None,
        invoice_id: Optional[UUID] = None,
        payment_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            request=request,
            details=details,
        )
        self.repository.add_audit_event(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id else None,
            action=action,
            patient_id=patient_id,
            invoice_id=invoice_id,
            payment_id=payment_id,
            details=details,
        )

    @staticmethod
    def _service_at(service_date: date) -> datetime:
        return datetime.combine(service_date, datetime.min.time(), tzinfo=timezone.utc)

    @staticmethod
    def _aware(value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)

    @staticmethod
    def _price_resolution(rate: TariffRate) -> PriceResolutionRead:
        return PriceResolutionRead(
            catalog_item_id=rate.catalog_item_id,
            tariff_plan_id=rate.tariff_plan_id,
            tariff_rate_id=rate.id,
            catalog_code=rate.catalog_item.code,
            catalog_name=rate.catalog_item.name,
            revenue_category=rate.catalog_item.revenue_category,
            tariff_code=rate.tariff_plan.code,
            tariff_name=rate.tariff_plan.name,
            tariff_version=rate.version,
            tariff_effective_from=rate.effective_from,
            tariff_effective_to=rate.effective_to,
            currency=rate.tariff_plan.currency,
            unit_price=rate.unit_price,
        )

    def _resolve_rate(self, catalog_item_id: UUID, tariff_plan_id: UUID, service_date: date) -> TariffRate:
        rates = self.repository.resolve_published_rate(
            tariff_plan_id=tariff_plan_id,
            catalog_item_id=catalog_item_id,
            service_at=self._service_at(service_date),
        )
        if not rates:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="No active published tariff rate is valid for the selected service date",
            )
        if len(rates) != 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ambiguous published tariff rates exist for the selected service date",
            )
        return rates[0]

    def list_catalog_items(self, *, active_only: bool):
        return self.repository.list_catalog_items(active_only=active_only)

    def create_catalog_item(
        self, payload: ServiceCatalogItemCreate, actor_id: UUID, request: Request
    ) -> ServiceCatalogItem:
        code = payload.code.strip().upper()
        if self.repository.get_catalog_item_by_code(code):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Service catalog code already exists")
        item = self.repository.create_catalog_item(
            ServiceCatalogItem(
                code=code,
                name=payload.name.strip(),
                description=payload.description,
                revenue_category=payload.revenue_category.strip(),
                item_type=payload.item_type.value,
                is_active=payload.is_active,
                created_by_id=actor_id,
                updated_by_id=actor_id,
            )
        )
        self._audit(
            request,
            actor_id=actor_id,
            action="create_service_catalog_item",
            entity_type="service_catalog_item",
            entity_id=item.id,
            details={"code": item.code, "item_type": item.item_type},
        )
        return item

    def update_catalog_item(
        self, item_id: UUID, payload: ServiceCatalogItemUpdate, actor_id: UUID, request: Request
    ) -> ServiceCatalogItem:
        item = self.repository.get_catalog_item(item_id)
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service catalog item not found")
        if payload.code is not None:
            code_owner = self.repository.get_catalog_item_by_code(payload.code.strip().upper())
            if code_owner is not None and code_owner.id != item.id:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Service catalog code already exists")
        for field, value in payload.model_dump(exclude_unset=True).items():
            if field == "item_type" and value is not None:
                value = value.value
            if field == "code" and value is not None:
                value = value.strip().upper()
            setattr(item, field, value)
        item.updated_by_id = actor_id
        self.db.add(item)
        self.db.flush()
        self.db.refresh(item)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_service_catalog_item",
            entity_type="service_catalog_item",
            entity_id=item.id,
            details={"code": item.code, "is_active": item.is_active},
        )
        return item

    def list_tariff_plans(self, *, state_filter: Optional[str]):
        return self.repository.list_tariff_plans(state=state_filter)

    def create_tariff_plan(self, payload: TariffPlanCreate, actor_id: UUID, request: Request) -> TariffPlan:
        code = payload.code.strip().upper()
        if self.repository.get_tariff_plan_by_code(code):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tariff plan code already exists")
        plan = self.repository.create_tariff_plan(
            TariffPlan(
                code=code,
                name=payload.name.strip(),
                currency=payload.currency,
                state="draft",
                created_by_id=actor_id,
                updated_by_id=actor_id,
            )
        )
        self._audit(
            request,
            actor_id=actor_id,
            action="create_tariff_plan",
            entity_type="tariff_plan",
            entity_id=plan.id,
            details={"code": plan.code, "currency": plan.currency},
        )
        return plan

    def update_tariff_plan(
        self, plan_id: UUID, payload: TariffPlanUpdate, actor_id: UUID, request: Request
    ) -> TariffPlan:
        plan = self.repository.get_tariff_plan(plan_id)
        if not plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tariff plan not found")
        if plan.state != "draft":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only draft tariff plans can be edited")
        if payload.code is not None:
            code_owner = self.repository.get_tariff_plan_by_code(payload.code.strip().upper())
            if code_owner is not None and code_owner.id != plan.id:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tariff plan code already exists")
        for field, value in payload.model_dump(exclude_unset=True).items():
            if field == "code" and value is not None:
                value = value.strip().upper()
            setattr(plan, field, value)
        plan.updated_by_id = actor_id
        self.db.add(plan)
        self.db.flush()
        self.db.refresh(plan)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_tariff_plan",
            entity_type="tariff_plan",
            entity_id=plan.id,
            details={"code": plan.code},
        )
        return plan

    def activate_tariff_plan(self, plan_id: UUID, actor_id: UUID, request: Request) -> TariffPlan:
        plan = self.repository.get_tariff_plan(plan_id)
        if not plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tariff plan not found")
        if plan.state != "draft":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only draft tariff plans can be activated")
        plan.state = "active"
        plan.activated_at = datetime.now(timezone.utc)
        plan.activated_by_id = actor_id
        plan.updated_by_id = actor_id
        self.db.add(plan)
        self.db.flush()
        self.db.refresh(plan)
        self._audit(
            request,
            actor_id=actor_id,
            action="activate_tariff_plan",
            entity_type="tariff_plan",
            entity_id=plan.id,
            details={"code": plan.code},
        )
        return plan

    def retire_tariff_plan(self, plan_id: UUID, actor_id: UUID, request: Request) -> TariffPlan:
        plan = self.repository.get_tariff_plan(plan_id)
        if not plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tariff plan not found")
        if plan.state == "retired":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tariff plan is already retired")
        plan.state = "retired"
        plan.retired_at = datetime.now(timezone.utc)
        plan.retired_by_id = actor_id
        plan.updated_by_id = actor_id
        self.db.add(plan)
        self.db.flush()
        self.db.refresh(plan)
        self._audit(
            request,
            actor_id=actor_id,
            action="retire_tariff_plan",
            entity_type="tariff_plan",
            entity_id=plan.id,
            details={"code": plan.code},
        )
        return plan

    def list_tariff_rates(
        self,
        *,
        tariff_plan_id: Optional[UUID],
        catalog_item_id: Optional[UUID],
        state_filter: Optional[str],
    ):
        return self.repository.list_tariff_rates(
            tariff_plan_id=tariff_plan_id, catalog_item_id=catalog_item_id, state=state_filter
        )

    def create_tariff_rate(self, payload: TariffRateCreate, actor_id: UUID, request: Request) -> TariffRate:
        plan = self.repository.get_tariff_plan(payload.tariff_plan_id)
        item = self.repository.get_catalog_item(payload.catalog_item_id)
        if not plan or not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tariff plan or catalog item not found")
        if plan.state == "retired":
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Retired tariff plans cannot receive rates")
        rate = self.repository.create_tariff_rate(
            TariffRate(
                tariff_plan_id=plan.id,
                catalog_item_id=item.id,
                version=self.repository.next_tariff_rate_version(plan.id, item.id),
                effective_from=self._aware(payload.effective_from),
                effective_to=self._aware(payload.effective_to) if payload.effective_to else None,
                unit_price=payload.unit_price,
                state="draft",
                created_by_id=actor_id,
                updated_by_id=actor_id,
            )
        )
        self._audit(
            request,
            actor_id=actor_id,
            action="create_tariff_rate_draft",
            entity_type="tariff_rate",
            entity_id=rate.id,
            details={"version": rate.version, "plan_id": str(plan.id), "catalog_item_id": str(item.id)},
        )
        return rate

    def update_tariff_rate(
        self, rate_id: UUID, payload: TariffRateUpdate, actor_id: UUID, request: Request
    ) -> TariffRate:
        rate = self.repository.get_tariff_rate(rate_id)
        if not rate:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tariff rate not found")
        if rate.state != "draft":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Published or retired tariff rates are immutable; create a new version",
            )
        values = payload.model_dump(exclude_unset=True)
        for field in ("effective_from", "effective_to"):
            if values.get(field) is not None:
                values[field] = self._aware(values[field])
        effective_from = values.get("effective_from", rate.effective_from)
        effective_to = values.get("effective_to", rate.effective_to)
        if effective_to is not None and effective_to <= effective_from:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="effective_to must be after effective_from")
        for field, value in values.items():
            setattr(rate, field, value)
        rate.updated_by_id = actor_id
        self.db.add(rate)
        self.db.flush()
        rate = self.repository.get_tariff_rate(rate.id) or rate
        self._audit(
            request,
            actor_id=actor_id,
            action="update_tariff_rate_draft",
            entity_type="tariff_rate",
            entity_id=rate.id,
            details={"version": rate.version},
        )
        return rate

    @staticmethod
    def _windows_overlap(
        left_start: datetime,
        left_end: Optional[datetime],
        right_start: datetime,
        right_end: Optional[datetime],
    ) -> bool:
        return (left_end is None or right_start < left_end) and (right_end is None or left_start < right_end)

    def publish_tariff_rate(self, rate_id: UUID, actor_id: UUID, request: Request) -> TariffRate:
        rate = self.repository.get_tariff_rate(rate_id)
        if not rate:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tariff rate not found")
        if rate.state != "draft":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only draft tariff rates can be published")
        if rate.tariff_plan.state != "active" or not rate.catalog_item.is_active:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Tariff plan and catalog item must be active before publication",
            )
        superseded_id: Optional[str] = None
        for current in self.repository.published_rates_for_pair(rate.tariff_plan_id, rate.catalog_item_id):
            if not self._windows_overlap(
                current.effective_from, current.effective_to, rate.effective_from, rate.effective_to
            ):
                continue
            if current.effective_to is None and current.effective_from < rate.effective_from:
                self.db.execute(text("set local app.billing_tariff_lifecycle = 'on'"))
                current.effective_to = rate.effective_from
                current.updated_by_id = actor_id
                self.db.add(current)
                self.db.flush([current])
                superseded_id = str(current.id)
                continue
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Published tariff rate windows cannot overlap",
            )
        rate.state = "published"
        rate.published_at = datetime.now(timezone.utc)
        rate.published_by_id = actor_id
        rate.updated_by_id = actor_id
        self.db.add(rate)
        self.db.flush()
        self.db.execute(text("set local app.billing_tariff_lifecycle = 'off'"))
        rate = self.repository.get_tariff_rate(rate.id) or rate
        self._audit(
            request,
            actor_id=actor_id,
            action="publish_tariff_rate",
            entity_type="tariff_rate",
            entity_id=rate.id,
            details={"version": rate.version, "superseded_rate_id": superseded_id},
        )
        return rate

    def retire_tariff_rate(self, rate_id: UUID, actor_id: UUID, request: Request) -> TariffRate:
        rate = self.repository.get_tariff_rate(rate_id)
        if not rate:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tariff rate not found")
        if rate.state != "published":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only published tariff rates can be retired")
        self.db.execute(text("set local app.billing_tariff_lifecycle = 'on'"))
        rate.state = "retired"
        rate.retired_at = datetime.now(timezone.utc)
        rate.retired_by_id = actor_id
        rate.updated_by_id = actor_id
        self.db.add(rate)
        self.db.flush()
        self.db.execute(text("set local app.billing_tariff_lifecycle = 'off'"))
        rate = self.repository.get_tariff_rate(rate.id) or rate
        self._audit(
            request,
            actor_id=actor_id,
            action="retire_tariff_rate",
            entity_type="tariff_rate",
            entity_id=rate.id,
            details={"version": rate.version},
        )
        return rate

    def resolve_price(
        self,
        *,
        catalog_item_id: UUID,
        tariff_plan_id: UUID,
        service_date: date,
        actor_id: UUID,
        request: Request,
    ) -> PriceResolutionRead:
        rate = self._resolve_rate(catalog_item_id, tariff_plan_id, service_date)
        result = self._price_resolution(rate)
        self._audit(
            request,
            actor_id=actor_id,
            action="resolve_billing_price",
            entity_type="tariff_rate",
            entity_id=rate.id,
            details={
                "catalog_item_id": str(catalog_item_id),
                "tariff_plan_id": str(tariff_plan_id),
                "service_date": service_date.isoformat(),
            },
        )
        return result

    def list_price_options(self, *, service_date: date) -> list[PriceResolutionRead]:
        rates = self.repository.list_effective_rates(service_at=self._service_at(service_date))
        seen: set[tuple[UUID, UUID]] = set()
        options: list[PriceResolutionRead] = []
        for rate in rates:
            key = (rate.tariff_plan_id, rate.catalog_item_id)
            if key in seen:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Ambiguous published tariff rates exist for the selected service date",
                )
            seen.add(key)
            options.append(self._price_resolution(rate))
        return options

    def list_invoices(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        patient_id: Optional[UUID],
        visit_id: Optional[UUID],
        insurance_claim_id: Optional[UUID],
        status_filter: Optional[str],
        has_balance: Optional[bool],
    ):
        return self.repository.list_invoices(
            skip=skip,
            limit=limit,
            q=q,
            patient_id=patient_id,
            visit_id=visit_id,
            insurance_claim_id=insurance_claim_id,
            status=status_filter,
            has_balance=has_balance,
        )

    def get_invoice(self, invoice_id: UUID) -> BillingInvoice:
        invoice = self.repository.get_invoice(invoice_id)
        if not invoice:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
        return invoice

    def _validate_patient(self, patient_id: UUID) -> Patient:
        patient = self.db.get(Patient, patient_id)
        if not patient or getattr(patient, "is_deleted", False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        return patient

    def _validate_visit(self, visit_id: UUID) -> Visit:
        visit = self.db.get(Visit, visit_id)
        if not visit:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found")
        return visit

    def _validate_claim(self, claim_id: Optional[UUID], patient_id: UUID, visit_id: UUID) -> Optional[InsuranceClaim]:
        if not claim_id:
            return None
        claim = self.db.get(InsuranceClaim, claim_id)
        if not claim:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insurance claim not found")
        if claim.patient_id != patient_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Insurance claim does not belong to this patient",
            )
        if claim.visit_id and claim.visit_id != visit_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Insurance claim is linked to a different visit",
            )
        return claim

    def _validate_appointment(self, appointment_id: Optional[UUID], patient_id: UUID) -> None:
        if not appointment_id:
            return
        appointment = self.db.get(Appointment, appointment_id)
        if not appointment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
        if appointment.patient_id != patient_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Appointment does not belong to this patient",
            )

    def _generate_invoice_number(self) -> str:
        today = datetime.now(timezone.utc)
        for _ in range(10):
            invoice_number = f"INV-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"
            if not self.repository.get_invoice_by_number(invoice_number):
                return invoice_number
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate invoice number")

    @staticmethod
    def _line_total(payload: BillingLineItem | Any) -> Decimal:
        quantity = getattr(payload, "quantity", None) or Decimal("1.00")
        unit_price = getattr(payload, "unit_price", None) or Decimal("0.00")
        return quantity * unit_price

    @staticmethod
    def _line_patient_responsibility(total: Decimal, insurance: Decimal, explicit_patient: Decimal) -> Decimal:
        if explicit_patient > 0:
            return explicit_patient
        calculated = total - insurance
        return calculated if calculated > 0 else Decimal("0.00")

    @staticmethod
    def _validate_line_item_amounts(
        *,
        total: Decimal,
        quantity: Decimal,
        unit_price: Decimal,
        insurance_responsibility_amount: Decimal,
        patient_responsibility_amount: Decimal,
    ) -> None:
        error = billing_line_item_amount_error(
            quantity=quantity,
            unit_price=unit_price,
            insurance_responsibility_amount=insurance_responsibility_amount,
            patient_responsibility_amount=patient_responsibility_amount,
        )
        if error:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=error)
        if total <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="line item total_amount must be greater than zero",
            )

    @staticmethod
    def _validate_invoice_dates(issue_date: date, due_date: Optional[date]) -> None:
        error = billing_invoice_date_error(issue_date, due_date)
        if error:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=error)

    @classmethod
    def _validate_invoice_update_dates(cls, invoice: BillingInvoice, payload: BillingInvoiceUpdate) -> None:
        if "issue_date" in payload.model_fields_set and payload.issue_date is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="issue_date cannot be null",
            )
        issue_date = payload.issue_date or invoice.issue_date
        due_date = payload.due_date if "due_date" in payload.model_fields_set else invoice.due_date
        cls._validate_invoice_dates(issue_date, due_date)

    def _build_line_item(
        self,
        *,
        invoice_id: UUID,
        payload: BillingLineItemCreate,
        actor_id: Optional[UUID],
    ) -> BillingLineItem:
        rate = self._resolve_rate(payload.service_catalog_item_id, payload.tariff_plan_id, payload.service_date)
        total = payload.quantity * rate.unit_price
        patient_responsibility = self._line_patient_responsibility(
            total,
            payload.insurance_responsibility_amount,
            payload.patient_responsibility_amount,
        )
        self._validate_line_item_amounts(
            total=total,
            quantity=payload.quantity,
            unit_price=rate.unit_price,
            insurance_responsibility_amount=payload.insurance_responsibility_amount,
            patient_responsibility_amount=patient_responsibility,
        )
        return BillingLineItem(
            invoice_id=invoice_id,
            visit_id=payload.visit_id,
            service_date=payload.service_date,
            service_code=rate.catalog_item.code,
            cpt_code=None,
            description=rate.catalog_item.name,
            revenue_category=rate.catalog_item.revenue_category,
            service_catalog_item_id=rate.catalog_item_id,
            tariff_plan_id=rate.tariff_plan_id,
            tariff_rate_id=rate.id,
            catalog_code_snapshot=rate.catalog_item.code,
            catalog_name_snapshot=rate.catalog_item.name,
            tariff_code_snapshot=rate.tariff_plan.code,
            tariff_version_snapshot=rate.version,
            tariff_effective_from_snapshot=rate.effective_from,
            quantity=payload.quantity,
            unit_price=rate.unit_price,
            total_amount=total,
            insurance_responsibility_amount=payload.insurance_responsibility_amount,
            patient_responsibility_amount=patient_responsibility,
            status="active",
            is_void=False,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )

    def _apply_resolved_line_update(
        self,
        line_item: BillingLineItem,
        payload: BillingLineItemUpdate,
    ) -> bool:
        resolution_changed = (
            payload.service_date is not None
            or payload.service_catalog_item_id is not None
            or payload.tariff_plan_id is not None
            or payload.quantity is not None
            or payload.insurance_responsibility_amount is not None
            or payload.patient_responsibility_amount is not None
        )
        if not resolution_changed:
            return False
        service_date = payload.service_date or line_item.service_date
        catalog_item_id = payload.service_catalog_item_id or line_item.service_catalog_item_id
        tariff_plan_id = payload.tariff_plan_id or line_item.tariff_plan_id
        if catalog_item_id is None or tariff_plan_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Legacy line items require catalog and tariff selection before financial updates",
            )
        rate = self._resolve_rate(catalog_item_id, tariff_plan_id, service_date)
        quantity = payload.quantity if payload.quantity is not None else line_item.quantity
        total = quantity * rate.unit_price
        insurance_responsibility = (
            payload.insurance_responsibility_amount
            if payload.insurance_responsibility_amount is not None
            else line_item.insurance_responsibility_amount
        )
        patient_input = (
            payload.patient_responsibility_amount
            if payload.patient_responsibility_amount is not None
            else line_item.patient_responsibility_amount
        )
        patient_responsibility = self._line_patient_responsibility(
            total,
            insurance_responsibility,
            patient_input,
        )
        self._validate_line_item_amounts(
            total=total,
            quantity=quantity,
            unit_price=rate.unit_price,
            insurance_responsibility_amount=insurance_responsibility,
            patient_responsibility_amount=patient_responsibility,
        )
        line_item.service_date = service_date
        line_item.service_catalog_item_id = rate.catalog_item_id
        line_item.tariff_plan_id = rate.tariff_plan_id
        line_item.tariff_rate_id = rate.id
        line_item.service_code = rate.catalog_item.code
        line_item.description = rate.catalog_item.name
        line_item.revenue_category = rate.catalog_item.revenue_category
        line_item.catalog_code_snapshot = rate.catalog_item.code
        line_item.catalog_name_snapshot = rate.catalog_item.name
        line_item.tariff_code_snapshot = rate.tariff_plan.code
        line_item.tariff_version_snapshot = rate.version
        line_item.tariff_effective_from_snapshot = rate.effective_from
        line_item.quantity = quantity
        line_item.unit_price = rate.unit_price
        line_item.total_amount = total
        line_item.insurance_responsibility_amount = insurance_responsibility
        line_item.patient_responsibility_amount = patient_responsibility
        return True

    def _recalculate_invoice(self, invoice: BillingInvoice, actor_id: Optional[UUID]) -> BillingInvoice:
        active_items = [item for item in invoice.line_items if not item.is_void and item.status != "voided"]
        subtotal = sum((item.total_amount for item in active_items), Decimal("0.00"))
        insurance_responsibility = sum(
            (item.insurance_responsibility_amount for item in active_items),
            Decimal("0.00"),
        )
        patient_responsibility = sum(
            (item.patient_responsibility_amount for item in active_items),
            Decimal("0.00"),
        )
        patient_paid, insurance_paid, refunded = _payment_totals(invoice)
        paid = patient_paid + insurance_paid
        # Insurer remittances settle the insurance share, not what the patient owes.
        balance = max(patient_responsibility - patient_paid, Decimal("0.00"))
        insurance_outstanding = max(insurance_responsibility - insurance_paid, Decimal("0.00"))

        invoice.subtotal_amount = subtotal
        invoice.insurance_responsibility_amount = insurance_responsibility
        invoice.patient_responsibility_amount = patient_responsibility
        invoice.paid_amount = paid
        invoice.refunded_amount = refunded
        invoice.balance_amount = balance

        if invoice.status not in {"draft", "voided"}:
            if refunded > 0 and paid == 0:
                invoice.status = "refunded"
            elif balance == 0 and patient_responsibility > 0:
                invoice.status = "paid"
            elif patient_responsibility == 0 and insurance_responsibility > 0 and insurance_outstanding == 0:
                invoice.status = "paid"
            elif paid > 0:
                invoice.status = "partially_paid"
            else:
                invoice.status = "issued"
        invoice.updated_by_id = actor_id
        self.db.add(invoice)
        self.db.flush()
        return self.get_invoice(invoice.id)

    def create_invoice(self, payload: BillingInvoiceCreate, actor_id: UUID, request: Request) -> BillingInvoice:
        reject_direct_invoice_status_update(payload.status, allow_draft=True)
        self._validate_invoice_dates(payload.issue_date, payload.due_date)
        self._validate_patient(payload.patient_id)
        visit = self._validate_visit(payload.visit_id)
        if visit.patient_id != payload.patient_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Visit does not belong to this patient",
            )
        self._validate_appointment(payload.appointment_id, payload.patient_id)
        self._validate_claim(payload.insurance_claim_id, payload.patient_id, payload.visit_id)
        for line in payload.line_items:
            if line.visit_id != payload.visit_id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Line item visit_id must match invoice visit_id",
                )
        invoice = BillingInvoice(
            invoice_number=self._generate_invoice_number(),
            patient_id=payload.patient_id,
            visit_id=payload.visit_id,
            appointment_id=payload.appointment_id,
            insurance_claim_id=payload.insurance_claim_id,
            status=InvoiceStatus.draft.value,
            issue_date=payload.issue_date,
            due_date=payload.due_date,
            notes=payload.notes,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(invoice)
        self.db.flush()
        created_lines = [
            self._build_line_item(invoice_id=invoice.id, payload=line, actor_id=actor_id)
            for line in payload.line_items
        ]
        self.db.add_all(created_lines)
        self.db.flush()
        invoice = self.get_invoice(invoice.id)
        invoice = self._recalculate_invoice(invoice, actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_billing_invoice",
            entity_type="billing_invoice",
            entity_id=invoice.id,
            patient_id=invoice.patient_id,
            invoice_id=invoice.id,
            details={"invoice_number": invoice.invoice_number, "visit_id": str(invoice.visit_id)},
        )
        for line in created_lines:
            self._audit(
                request,
                actor_id=actor_id,
                action="resolve_billing_price",
                entity_type="billing_line_item",
                entity_id=line.id,
                patient_id=invoice.patient_id,
                invoice_id=invoice.id,
                details={
                    "catalog_item_id": str(line.service_catalog_item_id),
                    "tariff_plan_id": str(line.tariff_plan_id),
                    "tariff_rate_id": str(line.tariff_rate_id),
                    "service_date": line.service_date.isoformat(),
                },
            )
        record_billing_update(self.db, invoice=invoice, actor_id=actor_id, action="invoice_created")
        return invoice

    def create_invoice_from_visit(
        self,
        visit_id: UUID,
        payload: BillingInvoiceFromVisitCreate,
        actor_id: UUID,
        request: Request,
    ) -> BillingInvoice:
        visit = self._validate_visit(visit_id)
        invoice_payload = BillingInvoiceCreate(
            patient_id=visit.patient_id,
            visit_id=visit.id,
            appointment_id=visit.appointment_id,
            insurance_claim_id=payload.insurance_claim_id,
            due_date=payload.due_date,
            notes=payload.notes,
            line_items=payload.line_items,
        )
        return self.create_invoice(invoice_payload, actor_id, request)

    def update_invoice(self, invoice_id: UUID, payload: BillingInvoiceUpdate, actor_id: UUID, request: Request) -> BillingInvoice:
        invoice = self.get_invoice(invoice_id)
        reject_direct_invoice_status_update(payload.status)
        if payload.insurance_claim_id:
            self._validate_claim(payload.insurance_claim_id, invoice.patient_id, invoice.visit_id)
        self._validate_invoice_update_dates(invoice, payload)
        invoice = self.repository.update_invoice(invoice, payload, actor_id)
        invoice = self._recalculate_invoice(invoice, actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_billing_invoice",
            entity_type="billing_invoice",
            entity_id=invoice.id,
            patient_id=invoice.patient_id,
            invoice_id=invoice.id,
            details={"status": invoice.status},
        )
        record_billing_update(self.db, invoice=invoice, actor_id=actor_id, action="invoice_updated")
        return invoice

    def issue_invoice(self, invoice_id: UUID, actor_id: UUID, request: Request) -> BillingInvoice:
        invoice = self.get_invoice(invoice_id)
        if invoice.status == "voided":
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Voided invoices cannot be issued")
        issue_date = date.today()
        self._validate_invoice_dates(issue_date, invoice.due_date)
        invoice.status = "issued"
        invoice.issue_date = issue_date
        invoice.updated_by_id = actor_id
        self.db.add(invoice)
        self.db.flush()
        invoice = self._recalculate_invoice(self.get_invoice(invoice.id), actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="issue_billing_invoice",
            entity_type="billing_invoice",
            entity_id=invoice.id,
            patient_id=invoice.patient_id,
            invoice_id=invoice.id,
            details={"invoice_number": invoice.invoice_number},
        )
        record_billing_update(self.db, invoice=invoice, actor_id=actor_id, action="invoice_issued")
        return invoice

    def void_invoice(self, invoice_id: UUID, payload: BillingVoidRequest, actor_id: UUID, request: Request) -> BillingInvoice:
        invoice = self.get_invoice(invoice_id)
        invoice.status = "voided"
        invoice.balance_amount = Decimal("0.00")
        invoice.updated_by_id = actor_id
        self.db.add(invoice)
        self.db.flush()
        invoice = self.get_invoice(invoice.id)
        self._audit(
            request,
            actor_id=actor_id,
            action="void_billing_invoice",
            entity_type="billing_invoice",
            entity_id=invoice.id,
            patient_id=invoice.patient_id,
            invoice_id=invoice.id,
            details={"reason": payload.reason},
        )
        record_billing_update(self.db, invoice=invoice, actor_id=actor_id, action="invoice_voided")
        return invoice

    def create_line_item(
        self,
        invoice_id: UUID,
        payload: BillingLineItemCreate,
        actor_id: UUID,
        request: Request,
    ) -> BillingInvoice:
        invoice = self.get_invoice(invoice_id)
        if invoice.status != "draft":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Line items can only be added to draft invoices",
            )
        if payload.visit_id != invoice.visit_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Line item visit_id must match invoice visit_id",
            )
        line_item = self.repository.create_line_item(
            self._build_line_item(invoice_id=invoice.id, payload=payload, actor_id=actor_id)
        )
        invoice = self._recalculate_invoice(self.get_invoice(invoice_id), actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_billing_line_item",
            entity_type="billing_line_item",
            entity_id=line_item.id,
            patient_id=invoice.patient_id,
            invoice_id=invoice.id,
            details={
                "catalog_item_id": str(line_item.service_catalog_item_id),
                "tariff_plan_id": str(line_item.tariff_plan_id),
                "tariff_rate_id": str(line_item.tariff_rate_id),
            },
        )
        self._audit(
            request,
            actor_id=actor_id,
            action="resolve_billing_price",
            entity_type="billing_line_item",
            entity_id=line_item.id,
            patient_id=invoice.patient_id,
            invoice_id=invoice.id,
            details={
                "catalog_item_id": str(line_item.service_catalog_item_id),
                "tariff_plan_id": str(line_item.tariff_plan_id),
                "tariff_rate_id": str(line_item.tariff_rate_id),
                "service_date": line_item.service_date.isoformat(),
            },
        )
        return invoice

    def update_line_item(
        self,
        line_item_id: UUID,
        payload: BillingLineItemUpdate,
        actor_id: UUID,
        request: Request,
    ) -> BillingInvoice:
        line_item = self.repository.get_line_item(line_item_id)
        if not line_item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Billing line item not found")
        invoice = self.get_invoice(line_item.invoice_id)
        if invoice.status != "draft":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Issued invoice lines cannot be added, removed, or financially modified",
            )
        resolved = self._apply_resolved_line_update(line_item, payload)
        line_item = self.repository.update_line_item(line_item, payload, actor_id)
        if resolved:
            self.db.add(line_item)
            self.db.flush()
        invoice = self._recalculate_invoice(self.get_invoice(line_item.invoice_id), actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_billing_line_item",
            entity_type="billing_line_item",
            entity_id=line_item.id,
            patient_id=invoice.patient_id,
            invoice_id=invoice.id,
            details={
                "status": line_item.status,
                "tariff_rate_id": str(line_item.tariff_rate_id) if line_item.tariff_rate_id else None,
            },
        )
        return invoice

    def list_payments(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        invoice_id: Optional[UUID],
        patient_id: Optional[UUID],
        status_filter: Optional[str],
    ):
        return self.repository.list_payments(
            skip=skip,
            limit=limit,
            q=q,
            invoice_id=invoice_id,
            patient_id=patient_id,
            status=status_filter,
        )

    def record_payment(
        self,
        invoice_id: UUID,
        payload: BillingPaymentCreate,
        actor_id: UUID,
        request: Request,
    ) -> BillingInvoice:
        invoice = self.get_invoice(invoice_id)
        if invoice.status in {"draft", "voided"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Invoice must be issued before payment")
        # Lock the invoice so two desks posting at once cannot both pass the balance check.
        self.db.refresh(invoice, with_for_update=True)
        if payload.payment_method == PaymentMethod.insurance_remittance:
            _, insurance_paid, _ = _payment_totals(invoice)
            if payload.amount > invoice.insurance_responsibility_amount - insurance_paid:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Remittance exceeds the outstanding insurance share",
                )
        elif payload.amount > invoice.balance_amount:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Payment exceeds the outstanding balance",
            )
        payment_payload = payload.model_copy(update={"paid_at": payload.paid_at or datetime.now(timezone.utc)})
        payment = self.repository.create_payment(invoice, payment_payload, actor_id)
        invoice = self._recalculate_invoice(self.get_invoice(invoice_id), actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="record_billing_payment",
            entity_type="billing_payment",
            entity_id=payment.id,
            patient_id=invoice.patient_id,
            invoice_id=invoice.id,
            payment_id=payment.id,
            details={"amount": str(payment.amount), "method": payment.payment_method},
        )
        record_billing_update(self.db, invoice=invoice, actor_id=actor_id, action="payment_recorded")
        return invoice

    def void_payment(self, payment_id: UUID, payload: BillingVoidRequest, actor_id: UUID, request: Request) -> BillingInvoice:
        payment = self.repository.get_payment(payment_id)
        if not payment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")
        if payment.status == PaymentStatus.voided.value:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Payment is already voided")
        payment.status = PaymentStatus.voided.value
        payment.voided_at = datetime.now(timezone.utc)
        payment.voided_by_id = actor_id
        payment.updated_by_id = actor_id
        self.db.add(payment)
        self.db.flush()
        invoice = self._recalculate_invoice(self.get_invoice(payment.invoice_id), actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="void_billing_payment",
            entity_type="billing_payment",
            entity_id=payment.id,
            patient_id=invoice.patient_id,
            invoice_id=invoice.id,
            payment_id=payment.id,
            details={"reason": payload.reason},
        )
        record_billing_update(self.db, invoice=invoice, actor_id=actor_id, action="payment_voided")
        return invoice

    def refund_payment(
        self,
        payment_id: UUID,
        payload: BillingPaymentRefund,
        actor_id: UUID,
        request: Request,
    ) -> BillingInvoice:
        payment = self.repository.get_payment(payment_id)
        if not payment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")
        if payment.status == PaymentStatus.voided.value:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Voided payments cannot be refunded")
        refundable = payment.amount - payment.refunded_amount
        if payload.amount > refundable:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Refund exceeds remaining payment amount")
        payment.refunded_amount += payload.amount
        payment.status = (
            PaymentStatus.refunded.value
            if payment.refunded_amount >= payment.amount
            else PaymentStatus.partially_refunded.value
        )
        payment.notes = payload.notes or payment.notes
        payment.updated_by_id = actor_id
        self.db.add(payment)
        self.db.flush()
        invoice = self._recalculate_invoice(self.get_invoice(payment.invoice_id), actor_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="refund_billing_payment",
            entity_type="billing_payment",
            entity_id=payment.id,
            patient_id=invoice.patient_id,
            invoice_id=invoice.id,
            payment_id=payment.id,
            details={"amount": str(payload.amount)},
        )
        record_billing_update(self.db, invoice=invoice, actor_id=actor_id, action="payment_refunded")
        return invoice

    def list_audit_events(
        self,
        *,
        skip: int,
        limit: int,
        entity_type: Optional[str],
        entity_id: Optional[str],
        patient_id: Optional[UUID],
        invoice_id: Optional[UUID],
        payment_id: Optional[UUID],
    ):
        return self.repository.list_audit_events(
            skip=skip,
            limit=limit,
            entity_type=entity_type,
            entity_id=entity_id,
            patient_id=patient_id,
            invoice_id=invoice_id,
            payment_id=payment_id,
        )

    def dashboard(self) -> BillingDashboardRead:
        return BillingDashboardRead(
            invoice_count=self.repository.count_invoices(),
            outstanding_balance=self.repository.sum_invoice_field("balance_amount"),
            patient_balance=self.repository.sum_invoice_field("patient_responsibility_amount"),
            insurance_responsibility=self.repository.sum_invoice_field("insurance_responsibility_amount"),
            payments_collected=self.repository.sum_invoice_field("paid_amount"),
            refunds_issued=self.repository.sum_invoice_field("refunded_amount"),
            draft_invoices=self.repository.count_invoices("draft"),
            issued_invoices=self.repository.count_invoices("issued"),
            partially_paid_invoices=self.repository.count_invoices("partially_paid"),
            paid_invoices=self.repository.count_invoices("paid"),
            voided_invoices=self.repository.count_invoices("voided"),
            refunded_invoices=self.repository.count_invoices("refunded"),
            recent_invoices=self.repository.list_invoices(
                skip=0,
                limit=5,
                q=None,
                patient_id=None,
                visit_id=None,
                insurance_claim_id=None,
                status=None,
                has_balance=None,
            ),
        )

    def claim_summary(self, claim_id: UUID) -> ClaimBillingSummaryRead:
        claim = self.db.get(InsuranceClaim, claim_id)
        if not claim:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insurance claim not found")
        invoices = self.repository.claim_invoices(claim_id)
        return ClaimBillingSummaryRead(
            claim_id=claim_id,
            invoice_count=len(invoices),
            subtotal_amount=sum((invoice.subtotal_amount for invoice in invoices), Decimal("0.00")),
            insurance_responsibility_amount=sum(
                (invoice.insurance_responsibility_amount for invoice in invoices),
                Decimal("0.00"),
            ),
            patient_responsibility_amount=sum(
                (invoice.patient_responsibility_amount for invoice in invoices),
                Decimal("0.00"),
            ),
            paid_amount=sum((invoice.paid_amount for invoice in invoices), Decimal("0.00")),
            refunded_amount=sum((invoice.refunded_amount for invoice in invoices), Decimal("0.00")),
            balance_amount=sum((invoice.balance_amount for invoice in invoices), Decimal("0.00")),
            invoices=invoices,
        )
