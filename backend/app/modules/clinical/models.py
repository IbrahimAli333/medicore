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


class ClinicalNote(TenantScopedMixin, Base):
    __tablename__ = "clinical_notes"
    __table_args__ = (
        UniqueConstraint("hospital_id", "note_number", name="uq_clinical_notes_hospital_number"),
        Index("ix_clinical_notes_patient_status", "patient_id", "status"),
        Index("ix_clinical_notes_visit_type", "visit_id", "note_type"),
        Index("ix_clinical_notes_admission_type", "admission_id", "note_type"),
        Index("ix_clinical_notes_author_status", "author_id", "status"),
        Index("ix_clinical_notes_signed_status", "signed_at", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    note_number: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    visit_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("visits.id", ondelete="SET NULL"), nullable=True, index=True)
    admission_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_admissions.id", ondelete="SET NULL"), nullable=True, index=True)
    ward_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_wards.id", ondelete="SET NULL"), nullable=True, index=True)
    bed_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_beds.id", ondelete="SET NULL"), nullable=True, index=True)
    author_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    author_staff_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True, index=True)
    note_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft", index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    subjective: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    objective: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assessment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    plan: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_critical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    attachments_json: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSONB, nullable=True)
    references_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    signed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    signed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    amended_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    amended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    archived_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    patient = relationship("Patient")
    visit = relationship("Visit")
    admission = relationship("InpatientAdmission")
    ward = relationship("InpatientWard")
    bed = relationship("InpatientBed")
    author = relationship("User", foreign_keys=[author_id])
    author_staff_profile = relationship("StaffProfile")
    signed_by = relationship("User", foreign_keys=[signed_by_id])
    amended_by = relationship("User", foreign_keys=[amended_by_id])
    archived_by = relationship("User", foreign_keys=[archived_by_id])
    addenda = relationship("ClinicalNoteAddendum", back_populates="note", cascade="all, delete-orphan", order_by="ClinicalNoteAddendum.created_at")
    revisions = relationship("ClinicalNoteRevision", back_populates="note", cascade="all, delete-orphan", order_by="ClinicalNoteRevision.created_at")


class ClinicalNoteAddendum(TenantScopedMixin, Base):
    __tablename__ = "clinical_note_addenda"
    __table_args__ = (
        Index("ix_clinical_note_addenda_note_time", "note_id", "created_at"),
        Index("ix_clinical_note_addenda_author_time", "author_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    note_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("clinical_notes.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    signed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    note = relationship("ClinicalNote", back_populates="addenda")
    author = relationship("User")


class ClinicalNoteRevision(TenantScopedMixin, Base):
    __tablename__ = "clinical_note_revisions"
    __table_args__ = (
        Index("ix_clinical_note_revisions_note_time", "note_id", "created_at"),
        Index("ix_clinical_note_revisions_action_time", "action", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    note_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("clinical_notes.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    previous_status: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    new_status: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    snapshot_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    note = relationship("ClinicalNote", back_populates="revisions")
    actor = relationship("User")


class ClinicalOrder(TenantScopedMixin, Base):
    __tablename__ = "clinical_orders"
    __table_args__ = (
        UniqueConstraint("hospital_id", "order_number", name="uq_clinical_orders_hospital_number"),
        Index("ix_clinical_orders_patient_status", "patient_id", "status"),
        Index("ix_clinical_orders_admission_status", "admission_id", "status"),
        Index("ix_clinical_orders_visit_status", "visit_id", "status"),
        Index("ix_clinical_orders_type_status", "order_type", "status"),
        Index("ix_clinical_orders_provider_status", "ordering_provider_id", "status"),
        Index("ix_clinical_orders_due_status", "due_at", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_number: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    visit_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("visits.id", ondelete="SET NULL"), nullable=True, index=True)
    admission_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_admissions.id", ondelete="SET NULL"), nullable=True, index=True)
    ordering_provider_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    order_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="ordered", index=True)
    priority: Mapped[str] = mapped_column(String(40), nullable=False, default="routine", index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    clinical_indication: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    target_department_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_to_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_staff_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True, index=True)
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    acknowledged_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    started_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    completed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    cancelled_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    cancel_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    linked_medication_order_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("pharmacy_medication_orders.id", ondelete="SET NULL"), nullable=True, index=True)
    linked_lab_order_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("lab_orders.id", ondelete="SET NULL"), nullable=True, index=True)
    linked_imaging_order_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("imaging_orders.id", ondelete="SET NULL"), nullable=True, index=True)
    linked_inpatient_task_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_tasks.id", ondelete="SET NULL"), nullable=True, index=True)
    references_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    patient = relationship("Patient")
    visit = relationship("Visit")
    admission = relationship("InpatientAdmission")
    ordering_provider = relationship("User", foreign_keys=[ordering_provider_id])
    target_department = relationship("Department")
    assigned_to = relationship("User", foreign_keys=[assigned_to_id])
    assigned_staff_profile = relationship("StaffProfile", foreign_keys=[assigned_staff_profile_id])
    acknowledged_by = relationship("User", foreign_keys=[acknowledged_by_id])
    started_by = relationship("User", foreign_keys=[started_by_id])
    completed_by = relationship("User", foreign_keys=[completed_by_id])
    cancelled_by = relationship("User", foreign_keys=[cancelled_by_id])
    linked_medication_order = relationship("MedicationOrder")
    linked_lab_order = relationship("LabOrder")
    linked_imaging_order = relationship("ImagingOrder")
    linked_inpatient_task = relationship("InpatientTask")


class ClinicalCarePlan(TenantScopedMixin, Base):
    __tablename__ = "clinical_care_plans"
    __table_args__ = (
        Index("ix_clinical_care_plans_patient_status", "patient_id", "status"),
        Index("ix_clinical_care_plans_admission_status", "admission_id", "status"),
        Index("ix_clinical_care_plans_reassessment", "next_reassessment_at", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    visit_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("visits.id", ondelete="SET NULL"), nullable=True, index=True)
    admission_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_admissions.id", ondelete="SET NULL"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    diagnosis: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="active", index=True)
    assigned_to_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_staff_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True, index=True)
    next_reassessment_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    last_reassessed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    patient = relationship("Patient")
    visit = relationship("Visit")
    admission = relationship("InpatientAdmission")
    assigned_to = relationship("User", foreign_keys=[assigned_to_id])
    assigned_staff_profile = relationship("StaffProfile", foreign_keys=[assigned_staff_profile_id])
    goals = relationship("ClinicalCarePlanGoal", back_populates="care_plan", cascade="all, delete-orphan", order_by="ClinicalCarePlanGoal.created_at")
    interventions = relationship("ClinicalCarePlanIntervention", back_populates="care_plan", cascade="all, delete-orphan", order_by="ClinicalCarePlanIntervention.created_at")
    progress_entries = relationship("ClinicalCarePlanProgress", back_populates="care_plan", cascade="all, delete-orphan", order_by="ClinicalCarePlanProgress.created_at")


class ClinicalCarePlanGoal(TenantScopedMixin, Base):
    __tablename__ = "clinical_care_plan_goals"
    __table_args__ = (
        Index("ix_clinical_care_plan_goals_plan_status", "care_plan_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    care_plan_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("clinical_care_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    target_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="active", index=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    care_plan = relationship("ClinicalCarePlan", back_populates="goals")


class ClinicalCarePlanIntervention(TenantScopedMixin, Base):
    __tablename__ = "clinical_care_plan_interventions"
    __table_args__ = (
        Index("ix_clinical_care_plan_interventions_plan_status", "care_plan_id", "status"),
        Index("ix_clinical_care_plan_interventions_assignee", "assigned_to_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    care_plan_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("clinical_care_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    goal_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("clinical_care_plan_goals.id", ondelete="SET NULL"), nullable=True, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    frequency: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    assigned_to_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="active", index=True)
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    care_plan = relationship("ClinicalCarePlan", back_populates="interventions")
    goal = relationship("ClinicalCarePlanGoal")
    assigned_to = relationship("User", foreign_keys=[assigned_to_id])


class ClinicalCarePlanProgress(TenantScopedMixin, Base):
    __tablename__ = "clinical_care_plan_progress"
    __table_args__ = (
        Index("ix_clinical_care_plan_progress_plan_time", "care_plan_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    care_plan_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("clinical_care_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    goal_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("clinical_care_plan_goals.id", ondelete="SET NULL"), nullable=True, index=True)
    intervention_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("clinical_care_plan_interventions.id", ondelete="SET NULL"), nullable=True, index=True)
    author_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    progress_note: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    care_plan = relationship("ClinicalCarePlan", back_populates="progress_entries")
    goal = relationship("ClinicalCarePlanGoal")
    intervention = relationship("ClinicalCarePlanIntervention")
    author = relationship("User")


class ClinicalDischargeSummary(TenantScopedMixin, Base):
    __tablename__ = "clinical_discharge_summaries"
    __table_args__ = (
        Index("ix_clinical_discharge_summaries_patient_status", "patient_id", "status"),
        Index("ix_clinical_discharge_summaries_admission_status", "admission_id", "status"),
        Index("ix_clinical_discharge_summaries_disposition", "disposition", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    visit_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("visits.id", ondelete="SET NULL"), nullable=True, index=True)
    admission_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_admissions.id", ondelete="SET NULL"), nullable=True, index=True)
    note_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("clinical_notes.id", ondelete="SET NULL"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft", index=True)
    disposition: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    discharge_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    follow_up_plan: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    medication_reconciliation: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSONB, nullable=True)
    prepared_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    signed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    signed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    archived_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    patient = relationship("Patient")
    visit = relationship("Visit")
    admission = relationship("InpatientAdmission")
    note = relationship("ClinicalNote")
    prepared_by = relationship("User", foreign_keys=[prepared_by_id])
    signed_by = relationship("User", foreign_keys=[signed_by_id])


class ClinicalAuditEvent(TenantScopedMixin, Base):
    __tablename__ = "clinical_audit_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "actor_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_clinical_audit_events_actor_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_tenant_clinical_audit_events_patient_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "visit_id"],
            ["visits.hospital_id", "visits.id"],
            name="fk_tenant_clinical_audit_events_visit_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "admission_id"],
            ["inpatient_admissions.hospital_id", "inpatient_admissions.id"],
            name="fk_tenant_clinical_audit_events_admission_id",
        ),
        Index("ix_clinical_audit_events_entity", "entity_type", "entity_id"),
        Index("ix_clinical_audit_events_patient_time", "patient_id", "created_at"),
        Index("ix_clinical_audit_events_admission_time", "admission_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    patient_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="SET NULL"), nullable=True, index=True)
    visit_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("visits.id", ondelete="SET NULL"), nullable=True, index=True)
    admission_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_admissions.id", ondelete="SET NULL"), nullable=True, index=True)
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    actor = relationship("User", foreign_keys=[actor_id])
    patient = relationship("Patient", foreign_keys=[patient_id])
    visit = relationship("Visit", foreign_keys=[visit_id])
    admission = relationship("InpatientAdmission", foreign_keys=[admission_id])
