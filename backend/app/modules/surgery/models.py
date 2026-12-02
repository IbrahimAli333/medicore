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


class ORRoom(TenantScopedMixin, Base):
    __tablename__ = "or_rooms"
    __table_args__ = (
        UniqueConstraint("department_id", "room_number", name="uq_or_rooms_department_number"),
        Index("ix_or_rooms_department_status", "department_id", "status"),
        Index("ix_or_rooms_type_status", "room_type", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    stock_location_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_stock_locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    room_number: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    room_type: Mapped[str] = mapped_column(String(50), nullable=False, default="operating_room", index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="available", index=True)
    turnover_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    out_of_service_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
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

    department = relationship("Department")
    stock_location = relationship("InventoryStockLocation")
    cases = relationship("SurgicalCase", back_populates="room")


class SurgicalCase(TenantScopedMixin, Base):
    __tablename__ = "surgical_cases"
    __table_args__ = (
        UniqueConstraint("hospital_id", "case_number", name="uq_surgical_cases_hospital_number"),
        Index("ix_surgical_cases_patient_status", "patient_id", "status"),
        Index("ix_surgical_cases_department_status", "department_id", "status"),
        Index("ix_surgical_cases_room_status", "room_id", "status"),
        Index("ix_surgical_cases_schedule_window", "scheduled_start_at", "scheduled_end_at"),
        Index("ix_surgical_cases_priority_status", "priority", "status"),
        Index("ix_surgical_cases_team", "surgeon_id", "anesthesiologist_id", "status"),
        Index("ix_surgical_cases_pacu_status", "pacu_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_number: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    visit_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("visits.id", ondelete="SET NULL"), nullable=True, index=True)
    admission_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inpatient_admissions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    ed_encounter_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ed_encounters.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    room_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("or_rooms.id", ondelete="SET NULL"), nullable=True, index=True)
    case_type: Mapped[str] = mapped_column(String(40), nullable=False, default="elective", index=True)
    procedure_type: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    surgical_specialty: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(40), nullable=False, default="routine", index=True)
    diagnosis: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="requested", index=True)
    pre_op_status: Mapped[str] = mapped_column(String(50), nullable=False, default="not_started", index=True)
    post_op_status: Mapped[str] = mapped_column(String(50), nullable=False, default="not_started", index=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    scheduled_start_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    scheduled_end_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    estimated_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    turnover_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    patient_arrival_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    procedure_start_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    procedure_end_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    surgeon_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    assistant_surgeon_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    anesthesiologist_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    scrub_nurse_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    circulating_nurse_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    or_technician_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    intra_op_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    procedure_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    anesthesia_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    post_op_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pacu_bay: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    pacu_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    pacu_assigned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    pacu_discharged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    destination_department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    destination: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    transferred_to_inpatient_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    inpatient_admission_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inpatient_admissions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    patient = relationship("Patient")
    visit = relationship("Visit")
    admission = relationship("InpatientAdmission", foreign_keys=[admission_id])
    inpatient_admission = relationship("InpatientAdmission", foreign_keys=[inpatient_admission_id])
    ed_encounter = relationship("EDEncounter")
    department = relationship("Department", foreign_keys=[department_id])
    destination_department = relationship("Department", foreign_keys=[destination_department_id])
    room = relationship("ORRoom", back_populates="cases")
    surgeon = relationship("User", foreign_keys=[surgeon_id])
    assistant_surgeon = relationship("User", foreign_keys=[assistant_surgeon_id])
    anesthesiologist = relationship("User", foreign_keys=[anesthesiologist_id])
    scrub_nurse = relationship("User", foreign_keys=[scrub_nurse_id])
    circulating_nurse = relationship("User", foreign_keys=[circulating_nurse_id])
    or_technician = relationship("User", foreign_keys=[or_technician_id])
    checklist = relationship("SurgicalChecklist", back_populates="case", uselist=False, cascade="all, delete-orphan")
    supply_usages = relationship("SurgicalSupplyUsage", back_populates="case", cascade="all, delete-orphan")
    anesthesia_events = relationship("AnesthesiaEvent", back_populates="case", cascade="all, delete-orphan")
    complications = relationship("SurgicalComplication", back_populates="case", cascade="all, delete-orphan")


class SurgicalChecklist(TenantScopedMixin, Base):
    __tablename__ = "surgical_checklists"
    __table_args__ = (
        UniqueConstraint("case_id", name="uq_surgical_checklists_case"),
        Index("ix_surgical_checklists_case_complete", "case_id", "completed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("surgical_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    consent_signed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    labs_complete: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    imaging_complete: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    anesthesia_clearance: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    blood_availability: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allergies_reviewed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    medication_holds: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    npo_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    completed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    case = relationship("SurgicalCase", back_populates="checklist")
    completed_by = relationship("User", foreign_keys=[completed_by_id])


class SurgicalSupplyUsage(TenantScopedMixin, Base):
    __tablename__ = "surgical_supply_usages"
    __table_args__ = (
        Index("ix_surgical_supply_usage_case_time", "case_id", "used_at"),
        Index("ix_surgical_supply_usage_item_time", "item_id", "used_at"),
        Index("ix_surgical_supply_usage_implant", "is_implant", "implant_serial_number"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("surgical_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inventory_items.id", ondelete="RESTRICT"), nullable=False, index=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    location_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inventory_stock_locations.id", ondelete="SET NULL"), nullable=True, index=True)
    stock_lot_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inventory_stock_lots.id", ondelete="SET NULL"), nullable=True, index=True)
    movement_ids: Mapped[Optional[list[str]]] = mapped_column(JSONB, nullable=True)
    surgical_kit_code: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    is_implant: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    implant_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    implant_serial_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    implant_lot_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    implant_manufacturer: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    device_issue: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    used_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    case = relationship("SurgicalCase", back_populates="supply_usages")
    patient = relationship("Patient")
    item = relationship("InventoryItem")
    location = relationship("InventoryStockLocation")
    stock_lot = relationship("InventoryStockLot")
    used_by = relationship("User")


class AnesthesiaEvent(TenantScopedMixin, Base):
    __tablename__ = "anesthesia_events"
    __table_args__ = (
        Index("ix_anesthesia_events_case_time", "case_id", "event_time"),
        Index("ix_anesthesia_events_type_time", "event_type", "event_time"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("surgical_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    medication: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    vitals_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    recorded_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    case = relationship("SurgicalCase", back_populates="anesthesia_events")
    recorded_by = relationship("User")


class SurgicalComplication(TenantScopedMixin, Base):
    __tablename__ = "surgical_complications"
    __table_args__ = (
        Index("ix_surgical_complications_case_severity", "case_id", "severity"),
        Index("ix_surgical_complications_time", "occurred_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("surgical_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    complication_type: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(40), nullable=False, default="moderate", index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recorded_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    case = relationship("SurgicalCase", back_populates="complications")
    recorded_by = relationship("User")


class SurgeryAuditEvent(TenantScopedMixin, Base):
    __tablename__ = "surgery_audit_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "actor_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_surgery_audit_events_actor_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "case_id"],
            ["surgical_cases.hospital_id", "surgical_cases.id"],
            name="fk_tenant_surgery_audit_events_case_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_tenant_surgery_audit_events_patient_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "department_id"],
            ["departments.hospital_id", "departments.id"],
            name="fk_tenant_surgery_audit_events_department_id",
        ),
        Index("ix_surgery_audit_events_entity", "entity_type", "entity_id"),
        Index("ix_surgery_audit_events_case_time", "case_id", "created_at"),
        Index("ix_surgery_audit_events_patient_time", "patient_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    case_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("surgical_cases.id", ondelete="SET NULL"), nullable=True, index=True)
    patient_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="SET NULL"), nullable=True, index=True)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    actor = relationship("User", foreign_keys=[actor_id])
    case = relationship("SurgicalCase", foreign_keys=[case_id])
    patient = relationship("Patient", foreign_keys=[patient_id])
    department = relationship("Department", foreign_keys=[department_id])
