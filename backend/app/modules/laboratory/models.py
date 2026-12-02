from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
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


class LabTestCatalog(TenantScopedMixin, Base):
    __tablename__ = "lab_test_catalog"
    __table_args__ = (
        UniqueConstraint("hospital_id", "code", name="uq_lab_test_catalog_hospital_code"),
        Index("ix_lab_test_catalog_panel_active", "panel_code", "is_active"),
        Index("ix_lab_test_catalog_specimen_active", "specimen_type", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    loinc: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    panel_code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    panel_name: Mapped[str] = mapped_column(String(255), nullable=False)
    specimen_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    default_container: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    unit: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    reference_low: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4), nullable=True)
    reference_high: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4), nullable=True)
    critical_low: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4), nullable=True)
    critical_high: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4), nullable=True)
    reference_text: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    turnaround_minutes: Mapped[int] = mapped_column(nullable=False, default=60)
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

    order_tests = relationship("LabOrderTest", back_populates="catalog_test")


class LabOrder(TenantScopedMixin, Base):
    __tablename__ = "lab_orders"
    __table_args__ = (
        UniqueConstraint("hospital_id", "order_number", name="uq_lab_orders_hospital_order_number"),
        Index("ix_lab_orders_patient_status", "patient_id", "status"),
        Index("ix_lab_orders_visit_status", "visit_id", "status"),
        Index("ix_lab_orders_provider_status", "ordering_provider_id", "status"),
        Index("ix_lab_orders_department_status", "department_id", "status"),
        Index("ix_lab_orders_priority_requested", "priority", "requested_at"),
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
    ordering_provider_id: Mapped[uuid.UUID] = mapped_column(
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
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="requested", index=True)
    priority: Mapped[str] = mapped_column(String(50), nullable=False, default="routine", index=True)
    panel_code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    panel_name: Mapped[str] = mapped_column(String(255), nullable=False)
    clinical_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    has_critical_result: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    collected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    reported_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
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
    ordering_provider = relationship("User", foreign_keys=[ordering_provider_id])
    department = relationship("Department")
    tests = relationship("LabOrderTest", back_populates="order", cascade="all, delete-orphan", order_by="LabOrderTest.sort_order")
    specimens = relationship("LabSpecimen", back_populates="order", cascade="all, delete-orphan")
    results = relationship("LabResult", back_populates="order", cascade="all, delete-orphan")
    audit_events = relationship(
        "LabAuditEvent",
        back_populates="order",
        foreign_keys="LabAuditEvent.order_id",
    )

    @property
    def specimen(self) -> Optional["LabSpecimen"]:
        return self.specimens[0] if self.specimens else None


class LabOrderTest(TenantScopedMixin, Base):
    __tablename__ = "lab_order_tests"
    __table_args__ = (
        UniqueConstraint("order_id", "test_code", name="uq_lab_order_tests_order_code"),
        Index("ix_lab_order_tests_order_sort", "order_id", "sort_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lab_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    catalog_test_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lab_test_catalog.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    test_code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    test_name: Mapped[str] = mapped_column(String(255), nullable=False)
    loinc: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    unit: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    reference_low: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4), nullable=True)
    reference_high: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4), nullable=True)
    critical_low: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4), nullable=True)
    critical_high: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4), nullable=True)
    reference_text: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sort_order: Mapped[int] = mapped_column(nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    order = relationship("LabOrder", back_populates="tests")
    catalog_test = relationship("LabTestCatalog", back_populates="order_tests")
    result = relationship("LabResult", back_populates="order_test", uselist=False, cascade="all, delete-orphan")


class LabSpecimen(TenantScopedMixin, Base):
    __tablename__ = "lab_specimens"
    __table_args__ = (
        UniqueConstraint("hospital_id", "accession_number", name="uq_lab_specimens_hospital_accession_number"),
        Index("ix_lab_specimens_order_status", "order_id", "status"),
        Index("ix_lab_specimens_accession_status", "accession_number", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lab_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    accession_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    specimen_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    container: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    source: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    collected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    collected_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    received_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    received_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="ordered", index=True)
    conditions: Mapped[Optional[list[str]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    order = relationship("LabOrder", back_populates="specimens")
    collected_by = relationship("User", foreign_keys=[collected_by_id])
    received_by = relationship("User", foreign_keys=[received_by_id])


class LabResult(TenantScopedMixin, Base):
    __tablename__ = "lab_results"
    __table_args__ = (
        UniqueConstraint("order_test_id", name="uq_lab_results_order_test"),
        Index("ix_lab_results_order_flag", "order_id", "flag"),
        Index("ix_lab_results_verified", "verified_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lab_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    order_test_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lab_order_tests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    value: Mapped[str] = mapped_column(String(255), nullable=False)
    flag: Mapped[str] = mapped_column(String(50), nullable=False, default="pending", index=True)
    methodology: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    entered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    entered_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    verified_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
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

    order = relationship("LabOrder", back_populates="results")
    order_test = relationship("LabOrderTest", back_populates="result")
    entered_by = relationship("User", foreign_keys=[entered_by_id])
    verified_by = relationship("User", foreign_keys=[verified_by_id])
    critical_acknowledgement = relationship(
        "LabCriticalAcknowledgement",
        back_populates="result",
        uselist=False,
        cascade="all, delete-orphan",
    )


class LabCriticalAcknowledgement(TenantScopedMixin, Base):
    __tablename__ = "lab_critical_acknowledgements"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    result_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lab_results.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    acknowledged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    acknowledged_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    notified_to: Mapped[str] = mapped_column(String(255), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    result = relationship("LabResult", back_populates="critical_acknowledgement")
    acknowledged_by = relationship("User")


class LabAuditEvent(TenantScopedMixin, Base):
    __tablename__ = "lab_audit_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "actor_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_lab_audit_events_actor_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_tenant_lab_audit_events_patient_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "order_id"],
            ["lab_orders.hospital_id", "lab_orders.id"],
            name="fk_tenant_lab_audit_events_order_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "specimen_id"],
            ["lab_specimens.hospital_id", "lab_specimens.id"],
            name="fk_tenant_lab_audit_events_specimen_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "result_id"],
            ["lab_results.hospital_id", "lab_results.id"],
            name="fk_tenant_lab_audit_events_result_id",
        ),
        Index("ix_lab_audit_events_entity", "entity_type", "entity_id"),
        Index("ix_lab_audit_events_order_created", "order_id", "created_at"),
        Index("ix_lab_audit_events_patient_created", "patient_id", "created_at"),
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
        ForeignKey("lab_orders.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    specimen_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lab_specimens.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    result_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lab_results.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    actor = relationship("User", foreign_keys=[actor_id])
    patient = relationship("Patient", foreign_keys=[patient_id])
    order = relationship("LabOrder", back_populates="audit_events", foreign_keys=[order_id])
    specimen = relationship("LabSpecimen", foreign_keys=[specimen_id])
    result = relationship("LabResult", foreign_keys=[result_id])
