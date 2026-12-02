from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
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


class MedicationCatalog(TenantScopedMixin, Base):
    __tablename__ = "pharmacy_medication_catalog"
    __table_args__ = (
        UniqueConstraint("hospital_id", "code", name="uq_pharmacy_medication_catalog_hospital_code"),
        Index("ix_pharmacy_medication_catalog_active_name", "is_active", "name"),
        Index("ix_pharmacy_medication_catalog_class_active", "therapeutic_class", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    generic_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    brand_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    rxnorm_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    form: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    strength: Mapped[str] = mapped_column(String(80), nullable=False)
    route: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    therapeutic_class: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    interaction_group: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    allergy_terms: Mapped[Optional[list[str]]] = mapped_column(JSONB, nullable=True)
    controlled_substance: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    controlled_schedule: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)
    high_alert: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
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

    orders = relationship("MedicationOrder", back_populates="medication")


class MedicationOrder(TenantScopedMixin, Base):
    __tablename__ = "pharmacy_medication_orders"
    __table_args__ = (
        UniqueConstraint("hospital_id", "order_number", name="uq_pharmacy_medication_orders_hospital_order_number"),
        Index("ix_pharmacy_medication_orders_patient_status", "patient_id", "status"),
        Index("ix_pharmacy_medication_orders_visit_status", "visit_id", "status"),
        Index("ix_pharmacy_medication_orders_admission_status", "admission_id", "status"),
        Index("ix_pharmacy_medication_orders_provider_status", "prescribing_provider_id", "status"),
        Index("ix_pharmacy_medication_orders_medication_status", "medication_id", "status"),
        Index("ix_pharmacy_medication_orders_due_status", "next_due_at", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    visit_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("visits.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    admission_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inpatient_admissions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    prescribing_provider_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    medication_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pharmacy_medication_catalog.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    medication_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    medication_name: Mapped[str] = mapped_column(String(255), nullable=False)
    generic_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="ordered", index=True)
    priority: Mapped[str] = mapped_column(String(50), nullable=False, default="routine", index=True)
    dose: Mapped[str] = mapped_column(String(80), nullable=False)
    dose_unit: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    route: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    frequency: Mapped[str] = mapped_column(String(120), nullable=False)
    quantity: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    days_supply: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    refills_allowed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    refills_remaining: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    diagnosis: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    controlled_substance: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    controlled_schedule: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)
    high_alert: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    has_warnings: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    ordered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    start_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    next_due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    verified_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    dispensing_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    dispensing_started_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    dispensed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    dispensed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    administered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    administered_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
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
    admission = relationship("InpatientAdmission")
    prescribing_provider = relationship("User", foreign_keys=[prescribing_provider_id])
    department = relationship("Department")
    medication = relationship("MedicationCatalog", back_populates="orders")
    verified_by = relationship("User", foreign_keys=[verified_by_id])
    dispensing_started_by = relationship("User", foreign_keys=[dispensing_started_by_id])
    dispensed_by = relationship("User", foreign_keys=[dispensed_by_id])
    administered_by = relationship("User", foreign_keys=[administered_by_id])
    warnings = relationship(
        "MedicationOrderWarning",
        back_populates="order",
        cascade="all, delete-orphan",
        foreign_keys="MedicationOrderWarning.order_id",
    )
    dispenses = relationship("MedicationDispense", back_populates="order", cascade="all, delete-orphan")
    administrations = relationship("MedicationAdministration", back_populates="order", cascade="all, delete-orphan")
    audit_events = relationship(
        "PharmacyAuditEvent",
        back_populates="order",
        foreign_keys="PharmacyAuditEvent.order_id",
    )


class MedicationOrderWarning(TenantScopedMixin, Base):
    __tablename__ = "pharmacy_medication_warnings"
    __table_args__ = (
        Index("ix_pharmacy_medication_warnings_order_ack", "order_id", "acknowledged_at"),
        Index("ix_pharmacy_medication_warnings_patient_type", "patient_id", "warning_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pharmacy_medication_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    warning_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(50), nullable=False, default="warning", index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    related_medication_order_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pharmacy_medication_orders.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    acknowledged_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    order = relationship("MedicationOrder", foreign_keys=[order_id], back_populates="warnings")
    related_medication_order = relationship("MedicationOrder", foreign_keys=[related_medication_order_id])
    patient = relationship("Patient")
    acknowledged_by = relationship("User", foreign_keys=[acknowledged_by_id])


class MedicationDispense(TenantScopedMixin, Base):
    __tablename__ = "pharmacy_medication_dispenses"
    __table_args__ = (
        UniqueConstraint("order_id", "fill_number", name="uq_pharmacy_dispenses_order_fill"),
        Index("ix_pharmacy_medication_dispenses_order_status", "order_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pharmacy_medication_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    fill_number: Mapped[int] = mapped_column(Integer, nullable=False, default=0, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="dispensed", index=True)
    quantity_dispensed: Mapped[str] = mapped_column(String(80), nullable=False)
    days_supply: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    lot_number: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    expiration_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    dispensed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    dispensed_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    order = relationship("MedicationOrder", back_populates="dispenses")
    dispensed_by = relationship("User", foreign_keys=[dispensed_by_id])


class MedicationAdministration(TenantScopedMixin, Base):
    __tablename__ = "pharmacy_medication_administrations"
    __table_args__ = (
        Index("ix_pharmacy_medication_administrations_order_status", "order_id", "status"),
        Index("ix_pharmacy_medication_administrations_patient_time", "patient_id", "administered_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pharmacy_medication_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="administered", index=True)
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    administered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    administered_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    dose_given: Mapped[str] = mapped_column(String(80), nullable=False)
    route: Mapped[str] = mapped_column(String(80), nullable=False)
    site: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    patient_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    order = relationship("MedicationOrder", back_populates="administrations")
    patient = relationship("Patient")
    administered_by = relationship("User", foreign_keys=[administered_by_id])


class PharmacyAuditEvent(TenantScopedMixin, Base):
    __tablename__ = "pharmacy_audit_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "actor_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_pharmacy_audit_events_actor_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_tenant_pharmacy_audit_events_patient_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "order_id"],
            ["pharmacy_medication_orders.hospital_id", "pharmacy_medication_orders.id"],
            name="fk_tenant_pharmacy_audit_events_order_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "medication_id"],
            ["pharmacy_medication_catalog.hospital_id", "pharmacy_medication_catalog.id"],
            name="fk_tenant_pharmacy_audit_events_medication_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "warning_id"],
            ["pharmacy_medication_warnings.hospital_id", "pharmacy_medication_warnings.id"],
            name="fk_tenant_pharmacy_audit_events_warning_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "dispense_id"],
            ["pharmacy_medication_dispenses.hospital_id", "pharmacy_medication_dispenses.id"],
            name="fk_tenant_pharmacy_audit_events_dispense_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "administration_id"],
            ["pharmacy_medication_administrations.hospital_id", "pharmacy_medication_administrations.id"],
            name="fk_tenant_pharmacy_audit_events_administration_id",
        ),
        Index("ix_pharmacy_audit_events_entity", "entity_type", "entity_id"),
        Index("ix_pharmacy_audit_events_order_created", "order_id", "created_at"),
        Index("ix_pharmacy_audit_events_patient_created", "patient_id", "created_at"),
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
    order_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pharmacy_medication_orders.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    medication_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pharmacy_medication_catalog.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    warning_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pharmacy_medication_warnings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    dispense_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pharmacy_medication_dispenses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    administration_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pharmacy_medication_administrations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    actor = relationship("User", foreign_keys=[actor_id])
    patient = relationship("Patient", foreign_keys=[patient_id])
    order = relationship("MedicationOrder", back_populates="audit_events", foreign_keys=[order_id])
    medication = relationship("MedicationCatalog", foreign_keys=[medication_id])
    warning = relationship("MedicationOrderWarning", foreign_keys=[warning_id])
    dispense = relationship("MedicationDispense", foreign_keys=[dispense_id])
    administration = relationship("MedicationAdministration", foreign_keys=[administration_id])
