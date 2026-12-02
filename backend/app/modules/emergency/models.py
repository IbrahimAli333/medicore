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

# Single source of truth for ED timing targets. Used both as column defaults
# for acuity levels and as the fallback for encounters that have no acuity
# level attached (see emergency/repository.py timer breach detection).
DEFAULT_TARGET_TRIAGE_MINUTES = 10
DEFAULT_TARGET_PROVIDER_MINUTES = 60
DEFAULT_ESCALATION_MINUTES = 90


class EDAcuityLevel(TenantScopedMixin, Base):
    __tablename__ = "ed_acuity_levels"
    __table_args__ = (
        UniqueConstraint("hospital_id", "system", "level", name="uq_ed_acuity_levels_hospital_system_level"),
        Index("ix_ed_acuity_levels_active_system", "is_active", "system"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    system: Mapped[str] = mapped_column(String(40), nullable=False, default="ESI", index=True)
    level: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    color_token: Mapped[str] = mapped_column(String(40), nullable=False, default="neutral")
    target_triage_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=DEFAULT_TARGET_TRIAGE_MINUTES
    )
    target_provider_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=DEFAULT_TARGET_PROVIDER_MINUTES
    )
    escalation_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=DEFAULT_ESCALATION_MINUTES
    )
    is_critical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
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


class EDRoom(TenantScopedMixin, Base):
    __tablename__ = "ed_rooms"
    __table_args__ = (
        UniqueConstraint("department_id", "room_number", name="uq_ed_rooms_department_number"),
        Index("ix_ed_rooms_department_status", "department_id", "status"),
        Index("ix_ed_rooms_type_status", "room_type", "status"),
        Index("ix_ed_rooms_capability_status", "trauma_capable", "isolation_capable", "status"),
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
    room_type: Mapped[str] = mapped_column(String(50), nullable=False, default="exam_room", index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="available", index=True)
    trauma_capable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    isolation_capable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    telemetry_capable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    hallway: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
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
    encounters = relationship("EDEncounter", back_populates="room", foreign_keys="EDEncounter.room_id")


class EDEncounter(TenantScopedMixin, Base):
    __tablename__ = "ed_encounters"
    __table_args__ = (
        UniqueConstraint("hospital_id", "encounter_number", name="uq_ed_encounters_hospital_number"),
        Index("ix_ed_encounters_patient_status", "patient_id", "status"),
        Index("ix_ed_encounters_visit_status", "visit_id", "status"),
        Index("ix_ed_encounters_department_status", "department_id", "status"),
        Index("ix_ed_encounters_arrival_status", "arrived_at", "status"),
        Index("ix_ed_encounters_acuity_status", "acuity_score", "status"),
        Index("ix_ed_encounters_room_status", "room_id", "status"),
        Index("ix_ed_encounters_provider_status", "assigned_provider_id", "status"),
        Index("ix_ed_encounters_flags", "trauma_flag", "sepsis_flag", "stroke_flag", "infectious_isolation"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    encounter_number: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    visit_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("visits.id", ondelete="SET NULL"), nullable=True, index=True)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    arrival_mode: Mapped[str] = mapped_column(String(40), nullable=False, default="walk_in", index=True)
    ambulance_unit: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="waiting_triage", index=True)
    acuity_level_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ed_acuity_levels.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    acuity_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    chief_complaint: Mapped[str] = mapped_column(Text, nullable=False)
    triage_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    trauma_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    infectious_isolation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    sepsis_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    stroke_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    room_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("ed_rooms.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_provider_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    triage_nurse_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    primary_nurse_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    disposition: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    disposition_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    inpatient_admission_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inpatient_admissions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    destination_department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    destination: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    arrived_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    triage_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    triaged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    provider_assigned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    provider_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    first_lab_ordered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    first_imaging_ordered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    disposition_decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    discharged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    admitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    transferred_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    last_staff_contact_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    patient = relationship("Patient")
    visit = relationship("Visit")
    department = relationship("Department", foreign_keys=[department_id])
    destination_department = relationship("Department", foreign_keys=[destination_department_id])
    acuity_level = relationship("EDAcuityLevel")
    room = relationship("EDRoom", back_populates="encounters", foreign_keys=[room_id])
    assigned_provider = relationship("User", foreign_keys=[assigned_provider_id])
    triage_nurse = relationship("User", foreign_keys=[triage_nurse_id])
    primary_nurse = relationship("User", foreign_keys=[primary_nurse_id])
    inpatient_admission = relationship("InpatientAdmission")
    room_assignments = relationship("EDRoomAssignment", back_populates="encounter", cascade="all, delete-orphan")
    escalations = relationship("EDEscalationEvent", back_populates="encounter", cascade="all, delete-orphan")


class EDRoomAssignment(TenantScopedMixin, Base):
    __tablename__ = "ed_room_assignments"
    __table_args__ = (
        Index("ix_ed_room_assignments_encounter_active", "encounter_id", "is_active"),
        Index("ix_ed_room_assignments_room_time", "room_id", "assigned_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    encounter_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ed_encounters.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    room_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ed_rooms.id", ondelete="RESTRICT"), nullable=False, index=True)
    previous_room_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("ed_rooms.id", ondelete="SET NULL"), nullable=True, index=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assigned_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    released_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    encounter = relationship("EDEncounter", back_populates="room_assignments")
    patient = relationship("Patient")
    room = relationship("EDRoom", foreign_keys=[room_id])
    previous_room = relationship("EDRoom", foreign_keys=[previous_room_id])
    assigned_by = relationship("User")


class EDSupplyUsage(TenantScopedMixin, Base):
    __tablename__ = "ed_supply_usages"
    __table_args__ = (
        Index("ix_ed_supply_usage_encounter_time", "encounter_id", "used_at"),
        Index("ix_ed_supply_usage_item_time", "item_id", "used_at"),
        Index("ix_ed_supply_usage_location_time", "location_id", "used_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    encounter_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ed_encounters.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inventory_items.id", ondelete="RESTRICT"), nullable=False, index=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    location_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inventory_stock_locations.id", ondelete="SET NULL"), nullable=True, index=True)
    stock_lot_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inventory_stock_lots.id", ondelete="SET NULL"), nullable=True, index=True)
    movement_ids: Mapped[Optional[list[str]]] = mapped_column(JSONB, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    used_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    encounter = relationship("EDEncounter")
    patient = relationship("Patient")
    item = relationship("InventoryItem")
    location = relationship("InventoryStockLocation")
    stock_lot = relationship("InventoryStockLot")
    used_by = relationship("User")


class EDEscalationEvent(TenantScopedMixin, Base):
    __tablename__ = "ed_escalation_events"
    __table_args__ = (
        UniqueConstraint("hospital_id", "dedupe_key", name="uq_ed_escalation_events_hospital_dedupe"),
        Index("ix_ed_escalations_encounter_status", "encounter_id", "status"),
        Index("ix_ed_escalations_type_status", "alert_type", "status"),
        Index("ix_ed_escalations_priority_created", "priority", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    encounter_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("ed_encounters.id", ondelete="CASCADE"), nullable=True, index=True)
    patient_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="SET NULL"), nullable=True, index=True)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    alert_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="warning", index=True)
    threshold_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    observed_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="open", index=True)
    dedupe_key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    resolved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    encounter = relationship("EDEncounter", back_populates="escalations")
    patient = relationship("Patient")
    department = relationship("Department")
    resolved_by = relationship("User", foreign_keys=[resolved_by_id])
    created_by = relationship("User", foreign_keys=[created_by_id])


class EDAuditEvent(TenantScopedMixin, Base):
    __tablename__ = "ed_audit_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "actor_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_ed_audit_events_actor_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "encounter_id"],
            ["ed_encounters.hospital_id", "ed_encounters.id"],
            name="fk_tenant_ed_audit_events_encounter_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_tenant_ed_audit_events_patient_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "department_id"],
            ["departments.hospital_id", "departments.id"],
            name="fk_tenant_ed_audit_events_department_id",
        ),
        Index("ix_ed_audit_events_entity", "entity_type", "entity_id"),
        Index("ix_ed_audit_events_encounter_time", "encounter_id", "created_at"),
        Index("ix_ed_audit_events_patient_time", "patient_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    encounter_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("ed_encounters.id", ondelete="SET NULL"), nullable=True, index=True)
    patient_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="SET NULL"), nullable=True, index=True)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    actor = relationship("User", foreign_keys=[actor_id])
    encounter = relationship("EDEncounter", foreign_keys=[encounter_id])
    patient = relationship("Patient", foreign_keys=[patient_id])
    department = relationship("Department", foreign_keys=[department_id])
