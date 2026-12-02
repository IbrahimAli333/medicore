from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, Enum, String, false, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, object_session, relationship

from app.db.session import Base, get_session_tenant
from app.models.enums import UserRole

if TYPE_CHECKING:
    from app.models.audit_log import AuditLog
    from app.models.hospital import UserHospitalMembership
    from app.models.patient import Patient
    from app.modules.appointments.models import Appointment
    from app.modules.staff.models import StaffProfile
    from app.modules.visits.models import Visit


def enum_values(enum_cls: type[UserRole]) -> list[str]:
    return [item.value for item in enum_cls]


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role", values_callable=enum_values),
        nullable=False,
        default=UserRole.receptionist,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Set when someone other than the user chose the password (new account or
    # admin reset). Only the account owner's own password change clears it.
    must_change_password: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=false(),
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    assigned_patients: Mapped[list[Patient]] = relationship(
        back_populates="primary_doctor",
        foreign_keys="Patient.primary_doctor_id",
    )
    created_patients: Mapped[list[Patient]] = relationship(
        back_populates="created_by",
        foreign_keys="Patient.created_by_id",
    )
    audit_logs: Mapped[list[AuditLog]] = relationship(back_populates="actor")
    staff_profiles: Mapped[list[StaffProfile]] = relationship(
        back_populates="user",
        foreign_keys="StaffProfile.user_id",
    )
    attending_visits: Mapped[list[Visit]] = relationship(
        back_populates="attending_doctor",
        foreign_keys="Visit.attending_doctor_id",
    )
    doctor_appointments: Mapped[list[Appointment]] = relationship(
        back_populates="doctor",
        foreign_keys="Appointment.doctor_id",
    )
    hospital_memberships: Mapped[list[UserHospitalMembership]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )

    @property
    def staff_profile(self) -> Optional[StaffProfile]:
        """Return this user's staff profile for the active tenant when one exists."""
        session = object_session(self)
        hospital_id = get_session_tenant(session) if session is not None else None
        if hospital_id is not None:
            for profile in self.staff_profiles:
                if profile.hospital_id == hospital_id:
                    return profile

        active_profiles = [
            profile
            for profile in self.staff_profiles
            if profile.is_active and profile.status == "active"
        ]
        if len(active_profiles) == 1:
            return active_profiles[0]
        return self.staff_profiles[0] if self.staff_profiles else None

    @staff_profile.setter
    def staff_profile(self, value: Optional[StaffProfile]) -> None:
        self.staff_profiles = [] if value is None else [value]
