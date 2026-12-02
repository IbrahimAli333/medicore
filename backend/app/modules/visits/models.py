from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.enums import CareSetting
from app.models.tenant import TenantScopedMixin


class Visit(TenantScopedMixin, Base):
    __tablename__ = "visits"
    __table_args__ = (
        Index("ix_visits_service_status", "service_type", "status"),
        Index("ix_visits_acuity_arrived", "acuity", "admitted_at"),
        Index("ix_visits_hospital_admitted_created", "hospital_id", "admitted_at", "created_at"),
        Index(
            "ix_visits_hospital_status_admitted_created",
            "hospital_id",
            "status",
            "admitted_at",
            "created_at",
        ),
        Index("ix_visits_hospital_patient_admitted", "hospital_id", "patient_id", "admitted_at"),
        Index(
            "ix_visits_hospital_doctor_status_admitted",
            "hospital_id",
            "attending_doctor_id",
            "status",
            "admitted_at",
        ),
        Index(
            "ix_visits_hospital_department_status_admitted",
            "hospital_id",
            "department_id",
            "status",
            "admitted_at",
        ),
        Index(
            "uq_visits_hospital_appointment_not_null",
            "hospital_id",
            "appointment_id",
            unique=True,
            postgresql_where=text("appointment_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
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
    attending_doctor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    assigned_nurse_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    care_setting: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default=CareSetting.ambulator.value,
        index=True,
    )
    visit_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    service_type: Mapped[str] = mapped_column(String(50), nullable=False, default="consultation", index=True)
    reason_for_visit: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="scheduled", index=True)
    acuity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    admitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    triaged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    discharged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    vitals_captured_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    temperature_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    heart_rate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    systolic_bp: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    diastolic_bp: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    spo2: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    respiratory_rate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    pain_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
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

    patient = relationship("Patient", back_populates="visits")
    appointment = relationship("Appointment")
    attending_doctor = relationship("User", foreign_keys=[attending_doctor_id], back_populates="attending_visits")
    assigned_nurse = relationship("User", foreign_keys=[assigned_nurse_id])
    department = relationship("Department", back_populates="visits")
