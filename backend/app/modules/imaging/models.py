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
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.tenant import TenantScopedMixin


class ImagingModalityCatalog(TenantScopedMixin, Base):
    __tablename__ = "imaging_modality_catalog"
    __table_args__ = (
        UniqueConstraint("hospital_id", "code", name="uq_imaging_modality_catalog_hospital_code"),
        Index("ix_imaging_modality_catalog_active_code", "is_active", "code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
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

    orders = relationship("ImagingOrder", back_populates="modality")


class ImagingOrder(TenantScopedMixin, Base):
    __tablename__ = "imaging_orders"
    __table_args__ = (
        UniqueConstraint("hospital_id", "order_number", name="uq_imaging_orders_hospital_order_number"),
        Index("ix_imaging_orders_patient_status", "patient_id", "status"),
        Index("ix_imaging_orders_visit_status", "visit_id", "status"),
        Index("ix_imaging_orders_provider_status", "ordering_provider_id", "status"),
        Index("ix_imaging_orders_modality_status", "modality_code", "status"),
        Index("ix_imaging_orders_schedule_status", "scheduled_start_at", "status"),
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
    modality_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("imaging_modality_catalog.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    modality_code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    modality_name: Mapped[str] = mapped_column(String(100), nullable=False)
    assigned_radiologist_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    technologist_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="ordered", index=True)
    priority: Mapped[str] = mapped_column(String(50), nullable=False, default="routine", index=True)
    body_part: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    study_description: Mapped[str] = mapped_column(String(255), nullable=False)
    clinical_indication: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    has_critical_finding: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    ordered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    scheduled_start_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    scheduled_end_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    checked_in_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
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
    modality = relationship("ImagingModalityCatalog", back_populates="orders")
    assigned_radiologist = relationship("User", foreign_keys=[assigned_radiologist_id])
    technologist = relationship("User", foreign_keys=[technologist_id])
    report = relationship("ImagingReport", back_populates="order", uselist=False, cascade="all, delete-orphan")
    critical_findings = relationship(
        "ImagingCriticalFinding",
        back_populates="order",
        cascade="all, delete-orphan",
    )
    audit_events = relationship(
        "ImagingAuditEvent",
        back_populates="order",
        foreign_keys="ImagingAuditEvent.order_id",
    )


class ImagingReport(TenantScopedMixin, Base):
    __tablename__ = "imaging_reports"
    __table_args__ = (
        UniqueConstraint("order_id", name="uq_imaging_reports_order"),
        Index("ix_imaging_reports_radiologist_status", "radiologist_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("imaging_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft", index=True)
    radiologist_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    technique: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    findings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    impression: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recommendation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    dictated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    finalized_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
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

    order = relationship("ImagingOrder", back_populates="report")
    radiologist = relationship("User", foreign_keys=[radiologist_id])
    critical_findings = relationship("ImagingCriticalFinding", back_populates="report")


class ImagingCriticalFinding(TenantScopedMixin, Base):
    __tablename__ = "imaging_critical_findings"
    __table_args__ = (
        Index("ix_imaging_critical_findings_order_ack", "order_id", "acknowledged_at"),
        Index("ix_imaging_critical_findings_patient_ack", "patient_id", "acknowledged_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("imaging_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    report_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("imaging_reports.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    severity: Mapped[str] = mapped_column(String(50), nullable=False, default="critical", index=True)
    finding: Mapped[str] = mapped_column(Text, nullable=False)
    notified_to: Mapped[str] = mapped_column(String(255), nullable=False)
    notification_method: Mapped[str] = mapped_column(String(50), nullable=False, default="phone")
    read_back_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    communicated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    communicated_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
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

    order = relationship("ImagingOrder", back_populates="critical_findings")
    report = relationship("ImagingReport", back_populates="critical_findings")
    patient = relationship("Patient")
    communicated_by = relationship("User", foreign_keys=[communicated_by_id])
    acknowledged_by = relationship("User", foreign_keys=[acknowledged_by_id])


class ImagingAuditEvent(TenantScopedMixin, Base):
    __tablename__ = "imaging_audit_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "actor_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_imaging_audit_events_actor_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_tenant_imaging_audit_events_patient_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "order_id"],
            ["imaging_orders.hospital_id", "imaging_orders.id"],
            name="fk_tenant_imaging_audit_events_order_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "report_id"],
            ["imaging_reports.hospital_id", "imaging_reports.id"],
            name="fk_tenant_imaging_audit_events_report_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "critical_finding_id"],
            ["imaging_critical_findings.hospital_id", "imaging_critical_findings.id"],
            name="fk_tenant_imaging_audit_events_critical_finding_id",
        ),
        Index("ix_imaging_audit_events_entity", "entity_type", "entity_id"),
        Index("ix_imaging_audit_events_order_created", "order_id", "created_at"),
        Index("ix_imaging_audit_events_patient_created", "patient_id", "created_at"),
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
        ForeignKey("imaging_orders.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    report_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("imaging_reports.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    critical_finding_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("imaging_critical_findings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    actor = relationship("User", foreign_keys=[actor_id])
    patient = relationship("Patient", foreign_keys=[patient_id])
    order = relationship("ImagingOrder", back_populates="audit_events", foreign_keys=[order_id])
    report = relationship("ImagingReport", foreign_keys=[report_id])
    critical_finding = relationship("ImagingCriticalFinding", foreign_keys=[critical_finding_id])
