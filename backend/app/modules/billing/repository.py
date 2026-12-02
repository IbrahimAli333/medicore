from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.patient import Patient
from app.modules.billing.models import (
    BillingAuditEvent,
    BillingInvoice,
    BillingLineItem,
    BillingPayment,
    ServiceCatalogItem,
    TariffPlan,
    TariffRate,
)
from app.modules.billing.schemas import BillingInvoiceUpdate, BillingLineItemUpdate, BillingPaymentCreate
from app.modules.insurance.models import InsuranceClaim
from app.modules.visits.models import Visit


class BillingRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_invoice(self, invoice_id: UUID) -> Optional[BillingInvoice]:
        return self.db.scalar(
            select(BillingInvoice)
            .options(
                selectinload(BillingInvoice.patient),
                selectinload(BillingInvoice.visit),
                selectinload(BillingInvoice.insurance_claim),
                selectinload(BillingInvoice.line_items),
                selectinload(BillingInvoice.payments),
            )
            .where(BillingInvoice.id == invoice_id)
        )

    def list_catalog_items(self, *, active_only: bool) -> list[ServiceCatalogItem]:
        statement = select(ServiceCatalogItem)
        if active_only:
            statement = statement.where(ServiceCatalogItem.is_active.is_(True))
        return list(self.db.scalars(statement.order_by(ServiceCatalogItem.name, ServiceCatalogItem.code)).all())

    def get_catalog_item(self, catalog_item_id: UUID) -> Optional[ServiceCatalogItem]:
        return self.db.get(ServiceCatalogItem, catalog_item_id)

    def get_catalog_item_by_code(self, code: str) -> Optional[ServiceCatalogItem]:
        return self.db.scalar(select(ServiceCatalogItem).where(ServiceCatalogItem.code == code))

    def create_catalog_item(self, item: ServiceCatalogItem) -> ServiceCatalogItem:
        self.db.add(item)
        self.db.flush()
        self.db.refresh(item)
        return item

    def list_tariff_plans(self, *, state: Optional[str]) -> list[TariffPlan]:
        statement = select(TariffPlan)
        if state:
            statement = statement.where(TariffPlan.state == state)
        return list(self.db.scalars(statement.order_by(TariffPlan.name, TariffPlan.code)).all())

    def get_tariff_plan(self, tariff_plan_id: UUID) -> Optional[TariffPlan]:
        return self.db.get(TariffPlan, tariff_plan_id)

    def get_tariff_plan_by_code(self, code: str) -> Optional[TariffPlan]:
        return self.db.scalar(select(TariffPlan).where(TariffPlan.code == code))

    def create_tariff_plan(self, plan: TariffPlan) -> TariffPlan:
        self.db.add(plan)
        self.db.flush()
        self.db.refresh(plan)
        return plan

    def list_tariff_rates(
        self,
        *,
        tariff_plan_id: Optional[UUID],
        catalog_item_id: Optional[UUID],
        state: Optional[str],
    ) -> list[TariffRate]:
        statement = select(TariffRate).options(
            selectinload(TariffRate.tariff_plan), selectinload(TariffRate.catalog_item)
        )
        if tariff_plan_id:
            statement = statement.where(TariffRate.tariff_plan_id == tariff_plan_id)
        if catalog_item_id:
            statement = statement.where(TariffRate.catalog_item_id == catalog_item_id)
        if state:
            statement = statement.where(TariffRate.state == state)
        return list(
            self.db.scalars(
                statement.order_by(
                    TariffRate.tariff_plan_id,
                    TariffRate.catalog_item_id,
                    TariffRate.effective_from.desc(),
                )
            ).all()
        )

    def get_tariff_rate(self, tariff_rate_id: UUID) -> Optional[TariffRate]:
        return self.db.scalar(
            select(TariffRate)
            .options(selectinload(TariffRate.tariff_plan), selectinload(TariffRate.catalog_item))
            .where(TariffRate.id == tariff_rate_id)
        )

    def next_tariff_rate_version(self, tariff_plan_id: UUID, catalog_item_id: UUID) -> int:
        current = self.db.scalar(
            select(func.max(TariffRate.version)).where(
                TariffRate.tariff_plan_id == tariff_plan_id,
                TariffRate.catalog_item_id == catalog_item_id,
            )
        )
        return int(current or 0) + 1

    def create_tariff_rate(self, rate: TariffRate) -> TariffRate:
        self.db.add(rate)
        self.db.flush()
        return self.get_tariff_rate(rate.id) or rate

    def published_rates_for_pair(self, tariff_plan_id: UUID, catalog_item_id: UUID) -> list[TariffRate]:
        return list(
            self.db.scalars(
                select(TariffRate)
                .where(
                    TariffRate.tariff_plan_id == tariff_plan_id,
                    TariffRate.catalog_item_id == catalog_item_id,
                    TariffRate.state == "published",
                )
                .order_by(TariffRate.effective_from)
            ).all()
        )

    def resolve_published_rate(
        self,
        *,
        tariff_plan_id: UUID,
        catalog_item_id: UUID,
        service_at: datetime,
    ) -> list[TariffRate]:
        return list(
            self.db.scalars(
                select(TariffRate)
                .options(selectinload(TariffRate.tariff_plan), selectinload(TariffRate.catalog_item))
                .join(TariffRate.tariff_plan)
                .join(TariffRate.catalog_item)
                .where(
                    TariffRate.tariff_plan_id == tariff_plan_id,
                    TariffRate.catalog_item_id == catalog_item_id,
                    TariffRate.state == "published",
                    TariffRate.effective_from <= service_at,
                    or_(TariffRate.effective_to.is_(None), TariffRate.effective_to > service_at),
                    TariffPlan.state == "active",
                    ServiceCatalogItem.is_active.is_(True),
                )
                .order_by(TariffRate.effective_from.desc())
            ).all()
        )

    def list_effective_rates(self, *, service_at: datetime) -> list[TariffRate]:
        return list(
            self.db.scalars(
                select(TariffRate)
                .options(selectinload(TariffRate.tariff_plan), selectinload(TariffRate.catalog_item))
                .join(TariffRate.tariff_plan)
                .join(TariffRate.catalog_item)
                .where(
                    TariffRate.state == "published",
                    TariffRate.effective_from <= service_at,
                    or_(TariffRate.effective_to.is_(None), TariffRate.effective_to > service_at),
                    TariffPlan.state == "active",
                    ServiceCatalogItem.is_active.is_(True),
                )
                .order_by(ServiceCatalogItem.name, TariffPlan.name)
            ).all()
        )

    def get_invoice_by_number(self, invoice_number: str) -> Optional[BillingInvoice]:
        return self.db.scalar(select(BillingInvoice).where(BillingInvoice.invoice_number == invoice_number))

    def list_invoices(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        patient_id: Optional[UUID],
        visit_id: Optional[UUID],
        insurance_claim_id: Optional[UUID],
        status: Optional[str],
        has_balance: Optional[bool],
    ) -> list[BillingInvoice]:
        statement = select(BillingInvoice).options(
            selectinload(BillingInvoice.patient),
            selectinload(BillingInvoice.visit),
            selectinload(BillingInvoice.insurance_claim),
            selectinload(BillingInvoice.line_items),
            selectinload(BillingInvoice.payments),
        )
        if patient_id:
            statement = statement.where(BillingInvoice.patient_id == patient_id)
        if visit_id:
            statement = statement.where(BillingInvoice.visit_id == visit_id)
        if insurance_claim_id:
            statement = statement.where(BillingInvoice.insurance_claim_id == insurance_claim_id)
        if status:
            statement = statement.where(BillingInvoice.status == status)
        if has_balance is not None:
            statement = statement.where(BillingInvoice.balance_amount > 0 if has_balance else BillingInvoice.balance_amount <= 0)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.join(BillingInvoice.patient).outerjoin(BillingInvoice.insurance_claim)
            statement = statement.where(
                or_(
                    BillingInvoice.invoice_number.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.last_name.ilike(search),
                    InsuranceClaim.claim_number.ilike(search),
                )
            )
        statement = statement.order_by(BillingInvoice.created_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).unique().all())

    def create_invoice(self, invoice: BillingInvoice) -> BillingInvoice:
        self.db.add(invoice)
        self.db.flush()
        return self.get_invoice(invoice.id) or invoice

    def update_invoice(self, invoice: BillingInvoice, payload: BillingInvoiceUpdate, actor_id: Optional[UUID]) -> BillingInvoice:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(invoice, field, value)
        invoice.updated_by_id = actor_id
        self.db.add(invoice)
        self.db.flush()
        return self.get_invoice(invoice.id) or invoice

    def create_line_item(self, line_item: BillingLineItem) -> BillingLineItem:
        self.db.add(line_item)
        self.db.flush()
        self.db.refresh(line_item)
        return line_item

    def get_line_item(self, line_item_id: UUID) -> Optional[BillingLineItem]:
        return self.db.get(BillingLineItem, line_item_id)

    def update_line_item(
        self,
        line_item: BillingLineItem,
        payload: BillingLineItemUpdate,
        actor_id: Optional[UUID],
    ) -> BillingLineItem:
        for field, value in payload.model_dump(exclude_unset=True).items():
            if field in {"service_catalog_item_id", "tariff_plan_id", "service_date"}:
                continue
            if field == "status" and value == "voided":
                line_item.is_void = True
            setattr(line_item, field, value)
        line_item.updated_by_id = actor_id
        self.db.add(line_item)
        self.db.flush()
        self.db.refresh(line_item)
        return line_item

    def get_payment(self, payment_id: UUID) -> Optional[BillingPayment]:
        return self.db.get(BillingPayment, payment_id)

    def list_payments(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        invoice_id: Optional[UUID],
        patient_id: Optional[UUID],
        status: Optional[str],
    ) -> list[BillingPayment]:
        statement = select(BillingPayment).options(selectinload(BillingPayment.invoice), selectinload(BillingPayment.patient))
        if invoice_id:
            statement = statement.where(BillingPayment.invoice_id == invoice_id)
        if patient_id:
            statement = statement.where(BillingPayment.patient_id == patient_id)
        if status:
            statement = statement.where(BillingPayment.status == status)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.join(BillingPayment.invoice)
            statement = statement.where(
                or_(
                    BillingPayment.payment_reference.ilike(search),
                    BillingPayment.payment_method.ilike(search),
                    BillingInvoice.invoice_number.ilike(search),
                )
            )
        statement = statement.order_by(BillingPayment.paid_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).unique().all())

    def create_payment(
        self,
        invoice: BillingInvoice,
        payload: BillingPaymentCreate,
        actor_id: Optional[UUID],
    ) -> BillingPayment:
        payment = BillingPayment(
            invoice_id=invoice.id,
            patient_id=invoice.patient_id,
            amount=payload.amount,
            payment_method=payload.payment_method.value,
            payment_reference=payload.payment_reference,
            paid_at=payload.paid_at,
            notes=payload.notes,
            status="posted",
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(payment)
        self.db.flush()
        self.db.refresh(payment)
        # The invoice may already have an eagerly loaded empty payments
        # collection. Expire it so the following invoice recalculation sees
        # this newly inserted payment instead of stale identity-map state.
        self.db.expire(invoice, ["payments"])
        return payment

    def add_audit_event(
        self,
        *,
        actor_id: Optional[UUID],
        entity_type: str,
        entity_id: Optional[str],
        action: str,
        patient_id: Optional[UUID] = None,
        invoice_id: Optional[UUID] = None,
        payment_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> BillingAuditEvent:
        event = BillingAuditEvent(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            patient_id=patient_id,
            invoice_id=invoice_id,
            payment_id=payment_id,
            details=details,
        )
        self.db.add(event)
        self.db.flush()
        self.db.refresh(event)
        return event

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
    ) -> list[BillingAuditEvent]:
        statement = select(BillingAuditEvent).options(selectinload(BillingAuditEvent.actor))
        if entity_type:
            statement = statement.where(BillingAuditEvent.entity_type == entity_type)
        if entity_id:
            statement = statement.where(BillingAuditEvent.entity_id == entity_id)
        if patient_id:
            statement = statement.where(BillingAuditEvent.patient_id == patient_id)
        if invoice_id:
            statement = statement.where(BillingAuditEvent.invoice_id == invoice_id)
        if payment_id:
            statement = statement.where(BillingAuditEvent.payment_id == payment_id)
        statement = statement.order_by(BillingAuditEvent.created_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def count_invoices(self, status: Optional[str] = None) -> int:
        statement = select(func.count(BillingInvoice.id))
        if status:
            statement = statement.where(BillingInvoice.status == status)
        return int(self.db.scalar(statement) or 0)

    def sum_invoice_field(self, field_name: str) -> Decimal:
        field = getattr(BillingInvoice, field_name)
        return self.db.scalar(select(func.coalesce(func.sum(field), Decimal("0.00")))) or Decimal("0.00")

    def sum_payment_field(self, field_name: str) -> Decimal:
        field = getattr(BillingPayment, field_name)
        return self.db.scalar(select(func.coalesce(func.sum(field), Decimal("0.00")))) or Decimal("0.00")

    def claim_invoices(self, claim_id: UUID) -> list[BillingInvoice]:
        return self.list_invoices(
            skip=0,
            limit=200,
            q=None,
            patient_id=None,
            visit_id=None,
            insurance_claim_id=claim_id,
            status=None,
            has_balance=None,
        )
