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
from app.models.enums import CareSetting
from app.models.tenant import TenantScopedMixin


class InpatientWard(TenantScopedMixin, Base):
    __tablename__ = "inpatient_wards"
    __table_args__ = (
        UniqueConstraint("hospital_id", "code", name="uq_inpatient_wards_hospital_code"),
        Index("ix_inpatient_wards_department_active", "department_id", "is_active"),
        Index("ix_inpatient_wards_care_icu", "care_setting", "is_icu"),
        Index("ix_inpatient_wards_status_active", "status", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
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
    care_setting: Mapped[str] = mapped_column(String(50), nullable=False, default=CareSetting.ward.value, index=True)
    floor: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    specialty: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    gender_restriction: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, index=True)
    is_icu: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    isolation_capable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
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
    rooms = relationship("InpatientRoom", back_populates="ward", cascade="all, delete-orphan")
    beds = relationship("InpatientBed", back_populates="ward", cascade="all, delete-orphan")


class InpatientRoom(TenantScopedMixin, Base):
    __tablename__ = "inpatient_rooms"
    __table_args__ = (
        UniqueConstraint("ward_id", "room_number", name="uq_inpatient_rooms_ward_number"),
        Index("ix_inpatient_rooms_ward_status", "ward_id", "status"),
        Index("ix_inpatient_rooms_type_status", "room_type", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ward_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inpatient_wards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    room_number: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    room_type: Mapped[str] = mapped_column(String(50), nullable=False, default="standard", index=True)
    gender_restriction: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, index=True)
    is_icu: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    isolation_capable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active", index=True)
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

    ward = relationship("InpatientWard", back_populates="rooms")
    beds = relationship("InpatientBed", back_populates="room", cascade="all, delete-orphan")


class InpatientBed(TenantScopedMixin, Base):
    __tablename__ = "inpatient_beds"
    __table_args__ = (
        UniqueConstraint("room_id", "bed_number", name="uq_inpatient_beds_room_number"),
        Index("ix_inpatient_beds_ward_status", "ward_id", "status"),
        Index("ix_inpatient_beds_room_status", "room_id", "status"),
        Index("ix_inpatient_beds_icu_isolation", "is_icu", "isolation"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ward_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inpatient_wards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    room_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inpatient_rooms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    bed_number: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    label: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    bed_type: Mapped[str] = mapped_column(String(50), nullable=False, default="standard", index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="available", index=True)
    gender_restriction: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, index=True)
    is_icu: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    isolation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    out_of_service_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_cleaned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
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

    ward = relationship("InpatientWard", back_populates="beds")
    room = relationship("InpatientRoom", back_populates="beds")
    assignments = relationship("InpatientBedAssignment", back_populates="bed")


class InpatientAdmission(TenantScopedMixin, Base):
    __tablename__ = "inpatient_admissions"
    __table_args__ = (
        UniqueConstraint("hospital_id", "admission_number", name="uq_inpatient_admissions_hospital_number"),
        Index("ix_inpatient_admissions_patient_status", "patient_id", "status"),
        Index("ix_inpatient_admissions_current_ward_status", "current_ward_id", "status"),
        Index("ix_inpatient_admissions_department_status", "department_id", "status"),
        Index("ix_inpatient_admissions_physician_status", "attending_physician_id", "status"),
        Index("ix_inpatient_admissions_nurse_status", "primary_nurse_id", "status"),
        Index("ix_inpatient_admissions_dates", "admitted_at", "discharged_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    admission_number: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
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
    appointment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("appointments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    current_ward_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inpatient_wards.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    current_room_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inpatient_rooms.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    current_bed_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inpatient_beds.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    attending_physician_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    primary_nurse_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    admission_reason: Mapped[str] = mapped_column(Text, nullable=False)
    admission_source: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending", index=True)
    isolation_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    is_icu: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    discharge_ready_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    expected_discharge_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    admitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    discharged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    discharge_disposition: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    discharge_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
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
    department = relationship("Department")
    current_ward = relationship("InpatientWard", foreign_keys=[current_ward_id])
    current_room = relationship("InpatientRoom", foreign_keys=[current_room_id])
    current_bed = relationship("InpatientBed", foreign_keys=[current_bed_id])
    attending_physician = relationship("User", foreign_keys=[attending_physician_id])
    primary_nurse = relationship("User", foreign_keys=[primary_nurse_id])
    bed_assignments = relationship(
        "InpatientBedAssignment",
        back_populates="admission",
        cascade="all, delete-orphan",
        order_by="InpatientBedAssignment.started_at",
    )
    movements = relationship(
        "InpatientMovement",
        back_populates="admission",
        cascade="all, delete-orphan",
        order_by="InpatientMovement.occurred_at",
    )
    care_team_assignments = relationship(
        "InpatientCareTeamAssignment",
        back_populates="admission",
        cascade="all, delete-orphan",
    )
    transfer_requests = relationship("InpatientTransferRequest", back_populates="admission", cascade="all, delete-orphan")
    tasks = relationship("InpatientTask", back_populates="admission", cascade="all, delete-orphan")
    vitals = relationship("InpatientVitalSign", back_populates="admission", cascade="all, delete-orphan")
    supply_usages = relationship("InpatientSupplyUsage", back_populates="admission", cascade="all, delete-orphan")


class InpatientBedAssignment(TenantScopedMixin, Base):
    __tablename__ = "inpatient_bed_assignments"
    __table_args__ = (
        Index("ix_inpatient_bed_assignments_admission_active", "admission_id", "is_active"),
        Index("ix_inpatient_bed_assignments_bed_active", "bed_id", "is_active"),
        Index("ix_inpatient_bed_assignments_patient_time", "patient_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    admission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inpatient_admissions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    ward_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_wards.id", ondelete="RESTRICT"), nullable=False, index=True)
    room_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_rooms.id", ondelete="RESTRICT"), nullable=False, index=True)
    bed_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_beds.id", ondelete="RESTRICT"), nullable=False, index=True)
    assignment_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    initiated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    admission = relationship("InpatientAdmission", back_populates="bed_assignments")
    patient = relationship("Patient")
    ward = relationship("InpatientWard")
    room = relationship("InpatientRoom")
    bed = relationship("InpatientBed", back_populates="assignments")
    initiated_by = relationship("User")


class InpatientMovement(TenantScopedMixin, Base):
    __tablename__ = "inpatient_movements"
    __table_args__ = (
        Index("ix_inpatient_movements_admission_time", "admission_id", "occurred_at"),
        Index("ix_inpatient_movements_patient_time", "patient_id", "occurred_at"),
        Index("ix_inpatient_movements_type_time", "movement_type", "occurred_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    admission_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_admissions.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    movement_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    from_ward_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_wards.id", ondelete="SET NULL"), nullable=True, index=True)
    from_room_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_rooms.id", ondelete="SET NULL"), nullable=True, index=True)
    from_bed_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_beds.id", ondelete="SET NULL"), nullable=True, index=True)
    to_ward_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_wards.id", ondelete="SET NULL"), nullable=True, index=True)
    to_room_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_rooms.id", ondelete="SET NULL"), nullable=True, index=True)
    to_bed_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_beds.id", ondelete="SET NULL"), nullable=True, index=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    initiated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    admission = relationship("InpatientAdmission", back_populates="movements")
    patient = relationship("Patient")
    from_ward = relationship("InpatientWard", foreign_keys=[from_ward_id])
    from_room = relationship("InpatientRoom", foreign_keys=[from_room_id])
    from_bed = relationship("InpatientBed", foreign_keys=[from_bed_id])
    to_ward = relationship("InpatientWard", foreign_keys=[to_ward_id])
    to_room = relationship("InpatientRoom", foreign_keys=[to_room_id])
    to_bed = relationship("InpatientBed", foreign_keys=[to_bed_id])
    initiated_by = relationship("User")


class InpatientCareTeamAssignment(TenantScopedMixin, Base):
    __tablename__ = "inpatient_care_team_assignments"
    __table_args__ = (
        Index("ix_inpatient_care_team_admission_active", "admission_id", "is_active"),
        Index("ix_inpatient_care_team_staff_active", "staff_profile_id", "is_active"),
        Index("ix_inpatient_care_team_user_active", "user_id", "is_active"),
        Index("ix_inpatient_care_team_shift", "shift_start_at", "shift_end_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    admission_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_admissions.id", ondelete="CASCADE"), nullable=False, index=True)
    staff_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    role: Mapped[str] = mapped_column(String(80), nullable=False, default="nurse", index=True)
    shift_start_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    shift_end_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    assigned_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    admission = relationship("InpatientAdmission", back_populates="care_team_assignments")
    staff_profile = relationship("StaffProfile")
    user = relationship("User", foreign_keys=[user_id])
    assigned_by = relationship("User", foreign_keys=[assigned_by_id])


class InpatientTransferRequest(TenantScopedMixin, Base):
    __tablename__ = "inpatient_transfer_requests"
    __table_args__ = (
        Index("ix_inpatient_transfer_requests_status_created", "status", "created_at"),
        Index("ix_inpatient_transfer_requests_admission_status", "admission_id", "status"),
        Index("ix_inpatient_transfer_requests_target_ward", "requested_ward_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    admission_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_admissions.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    from_ward_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_wards.id", ondelete="SET NULL"), nullable=True, index=True)
    from_room_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_rooms.id", ondelete="SET NULL"), nullable=True, index=True)
    from_bed_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_beds.id", ondelete="SET NULL"), nullable=True, index=True)
    requested_ward_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_wards.id", ondelete="SET NULL"), nullable=True, index=True)
    requested_room_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_rooms.id", ondelete="SET NULL"), nullable=True, index=True)
    requested_bed_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_beds.id", ondelete="SET NULL"), nullable=True, index=True)
    priority: Mapped[str] = mapped_column(String(50), nullable=False, default="routine", index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending", index=True)
    requested_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    completed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    cancelled_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    admission = relationship("InpatientAdmission", back_populates="transfer_requests")
    patient = relationship("Patient")
    from_ward = relationship("InpatientWard", foreign_keys=[from_ward_id])
    from_room = relationship("InpatientRoom", foreign_keys=[from_room_id])
    from_bed = relationship("InpatientBed", foreign_keys=[from_bed_id])
    requested_ward = relationship("InpatientWard", foreign_keys=[requested_ward_id])
    requested_room = relationship("InpatientRoom", foreign_keys=[requested_room_id])
    requested_bed = relationship("InpatientBed", foreign_keys=[requested_bed_id])
    requested_by = relationship("User", foreign_keys=[requested_by_id])
    completed_by = relationship("User", foreign_keys=[completed_by_id])
    cancelled_by = relationship("User", foreign_keys=[cancelled_by_id])


class InpatientTask(TenantScopedMixin, Base):
    __tablename__ = "inpatient_tasks"
    __table_args__ = (
        Index("ix_inpatient_tasks_admission_status", "admission_id", "status"),
        Index("ix_inpatient_tasks_assignee_status", "assigned_to_id", "status"),
        Index("ix_inpatient_tasks_due_status", "due_at", "status"),
        Index("ix_inpatient_tasks_type_status", "task_type", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    admission_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_admissions.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    assigned_to_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_staff_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("staff_profiles.id", ondelete="SET NULL"), nullable=True, index=True)
    task_type: Mapped[str] = mapped_column(String(80), nullable=False, default="task", index=True)
    priority: Mapped[str] = mapped_column(String(50), nullable=False, default="routine", index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="open", index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    completed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    admission = relationship("InpatientAdmission", back_populates="tasks")
    patient = relationship("Patient")
    assigned_to = relationship("User", foreign_keys=[assigned_to_id])
    assigned_staff_profile = relationship("StaffProfile")
    completed_by = relationship("User", foreign_keys=[completed_by_id])


class InpatientVitalSign(TenantScopedMixin, Base):
    __tablename__ = "inpatient_vital_signs"
    __table_args__ = (
        Index("ix_inpatient_vitals_admission_time", "admission_id", "recorded_at"),
        Index("ix_inpatient_vitals_patient_time", "patient_id", "recorded_at"),
        Index("ix_inpatient_vitals_critical_time", "is_critical", "recorded_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    admission_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_admissions.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    recorded_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    temperature_c: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    heart_rate: Mapped[Optional[int]] = mapped_column(nullable=True)
    systolic_bp: Mapped[Optional[int]] = mapped_column(nullable=True)
    diastolic_bp: Mapped[Optional[int]] = mapped_column(nullable=True)
    respiratory_rate: Mapped[Optional[int]] = mapped_column(nullable=True)
    oxygen_saturation: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    pain_score: Mapped[Optional[int]] = mapped_column(nullable=True)
    is_critical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    admission = relationship("InpatientAdmission", back_populates="vitals")
    patient = relationship("Patient")
    recorded_by = relationship("User")


class InpatientSupplyUsage(TenantScopedMixin, Base):
    __tablename__ = "inpatient_supply_usages"
    __table_args__ = (
        Index("ix_inpatient_supply_usage_admission_time", "admission_id", "used_at"),
        Index("ix_inpatient_supply_usage_item_time", "item_id", "used_at"),
        Index("ix_inpatient_supply_usage_ward_time", "ward_id", "used_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    admission_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_admissions.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    ward_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_wards.id", ondelete="SET NULL"), nullable=True, index=True)
    stock_location_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inventory_stock_locations.id", ondelete="SET NULL"), nullable=True, index=True)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inventory_items.id", ondelete="RESTRICT"), nullable=False, index=True)
    stock_lot_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inventory_stock_lots.id", ondelete="SET NULL"), nullable=True, index=True)
    movement_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inventory_stock_movements.id", ondelete="SET NULL"), nullable=True, index=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    used_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    admission = relationship("InpatientAdmission", back_populates="supply_usages")
    patient = relationship("Patient")
    ward = relationship("InpatientWard")
    stock_location = relationship("InventoryStockLocation")
    item = relationship("InventoryItem")
    stock_lot = relationship("InventoryStockLot")
    movement = relationship("InventoryStockMovement")
    used_by = relationship("User")


class InpatientAuditEvent(TenantScopedMixin, Base):
    __tablename__ = "inpatient_audit_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["hospital_id", "actor_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_inpatient_audit_events_actor_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "admission_id"],
            ["inpatient_admissions.hospital_id", "inpatient_admissions.id"],
            name="fk_tenant_inpatient_audit_events_admission_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_tenant_inpatient_audit_events_patient_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "ward_id"],
            ["inpatient_wards.hospital_id", "inpatient_wards.id"],
            name="fk_tenant_inpatient_audit_events_ward_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "bed_id"],
            ["inpatient_beds.hospital_id", "inpatient_beds.id"],
            name="fk_tenant_inpatient_audit_events_bed_id",
        ),
        Index("ix_inpatient_audit_events_entity", "entity_type", "entity_id"),
        Index("ix_inpatient_audit_events_admission_time", "admission_id", "created_at"),
        Index("ix_inpatient_audit_events_patient_time", "patient_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    admission_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_admissions.id", ondelete="SET NULL"), nullable=True, index=True)
    patient_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="SET NULL"), nullable=True, index=True)
    ward_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_wards.id", ondelete="SET NULL"), nullable=True, index=True)
    bed_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inpatient_beds.id", ondelete="SET NULL"), nullable=True, index=True)
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    actor = relationship("User", foreign_keys=[actor_id])
    admission = relationship("InpatientAdmission", foreign_keys=[admission_id])
    patient = relationship("Patient", foreign_keys=[patient_id])
    ward = relationship("InpatientWard", foreign_keys=[ward_id])
    bed = relationship("InpatientBed", foreign_keys=[bed_id])
