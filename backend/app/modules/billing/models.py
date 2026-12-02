from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.tenant import TenantScopedMixin


class ServiceCatalogItem(TenantScopedMixin, Base):
    __tablename__ = "billing_service_catalog_items"
    __table_args__ = (
        UniqueConstraint("hospital_id", "id", name="uq_billing_service_catalog_items_hospital_identity"),
        UniqueConstraint("hospital_id", "code", name="uq_billing_service_catalog_items_hospital_code"),
        ForeignKeyConstraint(
            ["hospital_id", "created_by_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_billing_service_catalog_items_created_by_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "updated_by_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_billing_service_catalog_items_updated_by_id",
        ),
        Index("ix_billing_service_catalog_items_hospital_active_name", "hospital_id", "is_active", "name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    revenue_category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    item_type: Mapped[str] = mapped_column(String(30), nullable=False, default="service", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    tariff_rates = relationship(
        "TariffRate", back_populates="catalog_item", foreign_keys="TariffRate.catalog_item_id"
    )


class TariffPlan(TenantScopedMixin, Base):
    __tablename__ = "billing_tariff_plans"
    __table_args__ = (
        UniqueConstraint("hospital_id", "id", name="uq_billing_tariff_plans_hospital_identity"),
        UniqueConstraint("hospital_id", "code", name="uq_billing_tariff_plans_hospital_code"),
        *(
            ForeignKeyConstraint(
                ["hospital_id", field],
                ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
                name=f"fk_tenant_billing_tariff_plans_{field}",
            )
            for field in ("activated_by_id", "retired_by_id", "created_by_id", "updated_by_id")
        ),
        Index("ix_billing_tariff_plans_hospital_state_name", "hospital_id", "state", "name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="AZN")
    state: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", index=True)
    activated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    activated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    retired_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    retired_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    rates = relationship("TariffRate", back_populates="tariff_plan", foreign_keys="TariffRate.tariff_plan_id")


class TariffRate(TenantScopedMixin, Base):
    __tablename__ = "billing_tariff_rates"
    __table_args__ = (
        UniqueConstraint("hospital_id", "id", name="uq_billing_tariff_rates_hospital_identity"),
        UniqueConstraint(
            "hospital_id",
            "tariff_plan_id",
            "catalog_item_id",
            "version",
            name="uq_billing_tariff_rates_hospital_plan_item_version",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "tariff_plan_id"],
            ["billing_tariff_plans.hospital_id", "billing_tariff_plans.id"],
            name="fk_tenant_billing_tariff_rates_tariff_plan_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "catalog_item_id"],
            ["billing_service_catalog_items.hospital_id", "billing_service_catalog_items.id"],
            name="fk_tenant_billing_tariff_rates_catalog_item_id",
        ),
        *(
            ForeignKeyConstraint(
                ["hospital_id", field],
                ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
                name=f"fk_tenant_billing_tariff_rates_{field}",
            )
            for field in ("published_by_id", "retired_by_id", "created_by_id", "updated_by_id")
        ),
        Index(
            "ix_billing_tariff_rates_resolution",
            "hospital_id",
            "tariff_plan_id",
            "catalog_item_id",
            "state",
            "effective_from",
            "effective_to",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tariff_plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("billing_tariff_plans.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    catalog_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("billing_service_catalog_items.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(nullable=False)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    effective_to: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    state: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", index=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    published_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    retired_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    retired_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    tariff_plan = relationship("TariffPlan", back_populates="rates", foreign_keys=[tariff_plan_id])
    catalog_item = relationship("ServiceCatalogItem", back_populates="tariff_rates", foreign_keys=[catalog_item_id])


class BillingInvoice(TenantScopedMixin, Base):
    __tablename__ = "billing_invoices"
    __table_args__ = (
        UniqueConstraint("hospital_id", "invoice_number", name="uq_billing_invoices_hospital_invoice_number"),
        Index("ix_billing_invoices_patient_status", "patient_id", "status"),
        Index("ix_billing_invoices_visit_status", "visit_id", "status"),
        Index("ix_billing_invoices_claim_status", "insurance_claim_id", "status"),
        Index("ix_billing_invoices_due_status", "due_date", "status"),
        Index("ix_billing_invoices_hospital_created", "hospital_id", "created_at"),
        Index("ix_billing_invoices_hospital_status_created", "hospital_id", "status", "created_at"),
        Index(
            "ix_billing_invoices_hospital_patient_created",
            "hospital_id",
            "patient_id",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    visit_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("visits.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    appointment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("appointments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    insurance_claim_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("insurance_claims.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft", index=True)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today, index=True)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    insurance_responsibility_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    patient_responsibility_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    refunded_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    balance_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"), index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    patient = relationship("Patient")
    visit = relationship("Visit")
    appointment = relationship("Appointment")
    insurance_claim = relationship("InsuranceClaim")
    line_items = relationship("BillingLineItem", back_populates="invoice", cascade="all, delete-orphan")
    payments = relationship("BillingPayment", back_populates="invoice", cascade="all, delete-orphan")
    audit_events = relationship(
        "BillingAuditEvent",
        back_populates="invoice",
        foreign_keys="BillingAuditEvent.invoice_id",
    )

    @property
    def visit_reference(self) -> Optional[str]:
        """Display-only visit reference that never exposes the internal UUID."""
        if self.visit is None:
            return None
        occurred_at = self.visit.admitted_at or self.visit.created_at
        patient_mrn = self.patient.medical_record_number if self.patient is not None else None
        if occurred_at is None or not patient_mrn:
            return None
        return f"VIS-{occurred_at:%Y%m%d}-{patient_mrn}"


class BillingLineItem(TenantScopedMixin, Base):
    __tablename__ = "billing_line_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "service_catalog_item_id"],
            ["billing_service_catalog_items.hospital_id", "billing_service_catalog_items.id"],
            name="fk_tenant_billing_line_items_service_catalog_item_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "tariff_plan_id"],
            ["billing_tariff_plans.hospital_id", "billing_tariff_plans.id"],
            name="fk_tenant_billing_line_items_tariff_plan_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "tariff_rate_id"],
            ["billing_tariff_rates.hospital_id", "billing_tariff_rates.id"],
            name="fk_tenant_billing_line_items_tariff_rate_id",
        ),
        Index("ix_billing_line_items_invoice_status", "invoice_id", "status"),
        Index("ix_billing_line_items_visit_service", "visit_id", "service_code"),
        Index("ix_billing_line_items_hospital_service_catalog_item_id", "hospital_id", "service_catalog_item_id"),
        Index("ix_billing_line_items_hospital_tariff_plan_id", "hospital_id", "tariff_plan_id"),
        Index("ix_billing_line_items_hospital_tariff_rate_id", "hospital_id", "tariff_rate_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("billing_invoices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    visit_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("visits.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    service_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today, index=True)
    service_code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    cpt_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    revenue_category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    service_catalog_item_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("billing_service_catalog_items.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    tariff_plan_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("billing_tariff_plans.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    tariff_rate_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("billing_tariff_rates.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    catalog_code_snapshot: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    catalog_name_snapshot: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    tariff_code_snapshot: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    tariff_version_snapshot: Mapped[Optional[int]] = mapped_column(nullable=True)
    tariff_effective_from_snapshot: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("1.00"))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    insurance_responsibility_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    patient_responsibility_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active", index=True)
    is_void: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    invoice = relationship("BillingInvoice", back_populates="line_items")
    visit = relationship("Visit")
    service_catalog_item = relationship("ServiceCatalogItem", foreign_keys=[service_catalog_item_id])
    tariff_plan = relationship("TariffPlan", foreign_keys=[tariff_plan_id])
    tariff_rate = relationship("TariffRate", foreign_keys=[tariff_rate_id])


class BillingPayment(TenantScopedMixin, Base):
    __tablename__ = "billing_payments"
    __table_args__ = (
        Index("ix_billing_payments_invoice_status", "invoice_id", "status"),
        Index("ix_billing_payments_patient_paid", "patient_id", "paid_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("billing_invoices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    refunded_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    payment_method: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    payment_reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="posted", index=True)
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    voided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    voided_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    invoice = relationship("BillingInvoice", back_populates="payments")
    patient = relationship("Patient")


class BillingAuditEvent(TenantScopedMixin, Base):
    __tablename__ = "billing_audit_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "actor_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_billing_audit_events_actor_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_tenant_billing_audit_events_patient_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "invoice_id"],
            ["billing_invoices.hospital_id", "billing_invoices.id"],
            name="fk_tenant_billing_audit_events_invoice_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "payment_id"],
            ["billing_payments.hospital_id", "billing_payments.id"],
            name="fk_tenant_billing_audit_events_payment_id",
        ),
        Index("ix_billing_audit_events_entity", "entity_type", "entity_id"),
        Index("ix_billing_audit_events_invoice_created", "invoice_id", "created_at"),
        Index("ix_billing_audit_events_patient_created", "patient_id", "created_at"),
        Index("ix_billing_audit_events_hospital_created", "hospital_id", "created_at"),
        Index(
            "ix_billing_audit_events_hospital_entity_created",
            "hospital_id",
            "entity_type",
            "entity_id",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    patient_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    invoice_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("billing_invoices.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    payment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("billing_payments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    actor = relationship("User", foreign_keys=[actor_id])
    patient = relationship("Patient", foreign_keys=[patient_id])
    invoice = relationship("BillingInvoice", back_populates="audit_events", foreign_keys=[invoice_id])
    payment = relationship("BillingPayment", foreign_keys=[payment_id])
