from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_session_tenant
from app.models.enums import UserRole
from app.models.hospital import UserHospitalMembership
from app.modules.appointments.models import Appointment
from app.modules.appointments.schemas import AppointmentCreate, AppointmentUpdate
from app.modules.departments.models import Department
from app.modules.staff.models import StaffProfile
from app.models.patient import Patient
from app.models.user import User
from app.services.access_control import filter_appointment_statement


class AppointmentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, appointment_id: UUID) -> Optional[Appointment]:
        return self.db.scalar(
            select(Appointment)
            .options(
                selectinload(Appointment.patient),
                selectinload(Appointment.doctor),
                selectinload(Appointment.department),
            )
            .where(Appointment.id == appointment_id)
        )

    def list(
        self,
        *,
        skip: int = 0,
        limit: int = 100,
        q: Optional[str] = None,
        patient_id: Optional[UUID] = None,
        doctor_id: Optional[UUID] = None,
        department_id: Optional[UUID] = None,
        status: Optional[str] = None,
        starts_at: Optional[datetime] = None,
        ends_at: Optional[datetime] = None,
        current_user: Optional[User] = None,
    ) -> list[Appointment]:
        statement = select(Appointment).options(
            selectinload(Appointment.patient),
            selectinload(Appointment.doctor),
            selectinload(Appointment.department),
        )
        if patient_id:
            statement = statement.where(Appointment.patient_id == patient_id)
        if doctor_id:
            statement = statement.where(Appointment.doctor_id == doctor_id)
        if department_id:
            statement = statement.where(Appointment.department_id == department_id)
        if status:
            statement = statement.where(Appointment.status == status)
        if starts_at:
            statement = statement.where(Appointment.appointment_datetime >= starts_at)
        if ends_at:
            statement = statement.where(Appointment.appointment_datetime <= ends_at)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.join(Appointment.patient).join(Appointment.doctor)
            statement = statement.where(
                or_(
                    Appointment.notes.ilike(search),
                    Appointment.status.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.last_name.ilike(search),
                    User.full_name.ilike(search),
                )
            )
        if current_user is not None:
            statement = filter_appointment_statement(statement, self.db, current_user)
        statement = statement.order_by(Appointment.appointment_datetime).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def list_scheduling_providers(
        self,
        *,
        skip: int = 0,
        limit: int = 100,
        q: Optional[str] = None,
        department_id: Optional[UUID] = None,
    ) -> list[tuple[User, StaffProfile, Optional[Department]]]:
        statement = (
            select(User, StaffProfile, Department)
            .join(StaffProfile, StaffProfile.user_id == User.id)
            .join(
                UserHospitalMembership,
                and_(
                    UserHospitalMembership.user_id == User.id,
                    UserHospitalMembership.hospital_id == StaffProfile.hospital_id,
                ),
            )
            .outerjoin(Department, StaffProfile.department_id == Department.id)
            .where(
                User.is_active.is_(True),
                UserHospitalMembership.is_active.is_(True),
                UserHospitalMembership.role == UserRole.doctor,
                StaffProfile.is_active.is_(True),
                StaffProfile.status == "active",
            )
        )
        hospital_id = get_session_tenant(self.db)
        if hospital_id is not None:
            statement = statement.where(UserHospitalMembership.hospital_id == hospital_id)
        if department_id:
            statement = statement.where(StaffProfile.department_id == department_id)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    User.full_name.ilike(search),
                    StaffProfile.title.ilike(search),
                    StaffProfile.specialization.ilike(search),
                    Department.name.ilike(search),
                )
            )
        statement = statement.order_by(User.full_name).offset(skip).limit(limit)
        return list(self.db.execute(statement).all())

    def list_provider_appointments_between(
        self,
        *,
        doctor_id: UUID,
        starts_at: datetime,
        ends_at: datetime,
    ) -> list[Appointment]:
        statement = (
            select(Appointment)
            .where(
                Appointment.doctor_id == doctor_id,
                Appointment.status.notin_(("cancelled", "no_show")),
                Appointment.appointment_datetime >= starts_at,
                Appointment.appointment_datetime < ends_at,
            )
            .order_by(Appointment.appointment_datetime)
        )
        return list(self.db.scalars(statement).all())

    def create(self, payload: AppointmentCreate, actor_id: Optional[UUID]) -> Appointment:
        appointment = Appointment(**payload.model_dump(), created_by_id=actor_id, updated_by_id=actor_id)
        self.db.add(appointment)
        self.db.flush()
        self.db.refresh(appointment)
        return appointment

    def update(
        self,
        appointment: Appointment,
        payload: AppointmentUpdate,
        actor_id: Optional[UUID],
    ) -> Appointment:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(appointment, field, value)
        appointment.updated_by_id = actor_id
        self.db.add(appointment)
        self.db.flush()
        self.db.refresh(appointment)
        return appointment

    def delete(self, appointment: Appointment) -> None:
        self.db.delete(appointment)
        self.db.flush()
