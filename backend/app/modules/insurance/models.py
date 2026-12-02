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


class InsuranceProvider(TenantScopedMixin, Base):
    __tablename__ = "insurance_providers"
    __table_args__ = (
        UniqueConstraint("hospital_id", "name", name="uq_insurance_providers_hospital_name"),
        UniqueConstraint("hospital_id", "payer_id", name="uq_insurance_providers_hospital_payer_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    payer_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    edi_endpoint: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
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

    policies = relationship("PatientInsurancePolicy", back_populates="provider")
    claims = relationship("InsuranceClaim", back_populates="provider")


class PatientInsurancePolicy(TenantScopedMixin, Base):
    __tablename__ = "patient_insurance_policies"
    __table_args__ = (
        Index("ix_patient_insurance_policies_patient_status", "patient_id", "status"),
        Index("ix_patient_insurance_policies_provider_status", "provider_id", "status"),
        Index("ix_patient_insurance_policies_patient_primary", "patient_id", "is_primary"),
        Index(
            "ix_patient_insurance_policies_hospital_status_created",
            "hospital_id",
            "status",
            "created_at",
        ),
        Index(
            "ix_patient_insurance_policies_hospital_patient_created",
            "hospital_id",
            "patient_id",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("insurance_providers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    plan_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    policy_number: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    group_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    subscriber_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    subscriber_relationship: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    coverage_start: Mapped[date] = mapped_column(Date, nullable=False)
    coverage_end: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active", index=True)
    eligibility_status: Mapped[str] = mapped_column(String(50), nullable=False, default="not_checked", index=True)
    eligibility_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    eligibility_reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    eligibility_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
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
    provider = relationship("InsuranceProvider", back_populates="policies")
    claims = relationship("InsuranceClaim", back_populates="policy")
    authorizations = relationship("InsuranceAuthorization", back_populates="policy")


class InsuranceAuthorization(TenantScopedMixin, Base):
    __tablename__ = "insurance_authorizations"
    __table_args__ = (
        Index("ix_insurance_authorizations_patient_status", "patient_id", "status"),
        Index("ix_insurance_authorizations_policy_status", "policy_id", "status"),
        Index(
            "ix_insurance_authorizations_hospital_status_created",
            "hospital_id",
            "status",
            "created_at",
        ),
        Index(
            "ix_insurance_authorizations_hospital_patient_created",
            "hospital_id",
            "patient_id",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    policy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patient_insurance_policies.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    appointment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("appointments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    visit_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("visits.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    authorization_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    service_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending", index=True)
    requested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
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

    policy = relationship("PatientInsurancePolicy", back_populates="authorizations")
    patient = relationship("Patient")
    appointment = relationship("Appointment")
    visit = relationship("Visit")
    claims = relationship("InsuranceClaim", back_populates="authorization")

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


class InsuranceClaim(TenantScopedMixin, Base):
    __tablename__ = "insurance_claims"
    __table_args__ = (
        UniqueConstraint("hospital_id", "claim_number", name="uq_insurance_claims_hospital_claim_number"),
        Index("ix_insurance_claims_patient_status", "patient_id", "status"),
        Index("ix_insurance_claims_provider_status", "provider_id", "status"),
        Index("ix_insurance_claims_visit_status", "visit_id", "status"),
        Index("ix_insurance_claims_appointment_status", "appointment_id", "status"),
        Index("ix_insurance_claims_hospital_status_created", "hospital_id", "status", "created_at"),
        Index(
            "ix_insurance_claims_hospital_patient_created",
            "hospital_id",
            "patient_id",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    claim_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    policy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patient_insurance_policies.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("insurance_providers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    appointment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("appointments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    visit_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("visits.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    authorization_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("insurance_authorizations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending", index=True)
    service_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    diagnosis_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    procedure_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    billed_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    allowed_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    payer_paid_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    patient_responsibility_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    deductible_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    copay_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    coinsurance_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    denial_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    adjudicated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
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
    policy = relationship("PatientInsurancePolicy", back_populates="claims")
    provider = relationship("InsuranceProvider", back_populates="claims")
    appointment = relationship("Appointment")
    visit = relationship("Visit")
    authorization = relationship("InsuranceAuthorization", back_populates="claims")
    audit_events = relationship(
        "InsuranceAuditEvent",
        back_populates="claim",
        foreign_keys="InsuranceAuditEvent.claim_id",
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

    @property
    def appointment_reference(self) -> Optional[str]:
        """Display-only appointment reference that never exposes the internal UUID."""
        appointment_at = self.appointment.appointment_datetime if self.appointment is not None else None
        patient_mrn = self.patient.medical_record_number if self.patient is not None else None
        if appointment_at is None or not patient_mrn:
            return None
        return f"APT-{appointment_at:%Y%m%d}-{patient_mrn}"


class InsuranceAuditEvent(TenantScopedMixin, Base):
    __tablename__ = "insurance_audit_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "actor_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_insurance_audit_events_actor_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_tenant_insurance_audit_events_patient_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "claim_id"],
            ["insurance_claims.hospital_id", "insurance_claims.id"],
            name="fk_tenant_insurance_audit_events_claim_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "policy_id"],
            ["patient_insurance_policies.hospital_id", "patient_insurance_policies.id"],
            name="fk_tenant_insurance_audit_events_policy_id",
        ),
        Index("ix_insurance_audit_events_entity", "entity_type", "entity_id"),
        Index("ix_insurance_audit_events_patient_created", "patient_id", "created_at"),
        Index("ix_insurance_audit_events_claim_created", "claim_id", "created_at"),
        Index("ix_insurance_audit_events_hospital_created", "hospital_id", "created_at"),
        Index(
            "ix_insurance_audit_events_hospital_entity_created",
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
    claim_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("insurance_claims.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    policy_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patient_insurance_policies.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    actor = relationship("User", foreign_keys=[actor_id])
    patient = relationship("Patient", foreign_keys=[patient_id])
    claim = relationship("InsuranceClaim", back_populates="audit_events", foreign_keys=[claim_id])
    policy = relationship("PatientInsurancePolicy", foreign_keys=[policy_id])
