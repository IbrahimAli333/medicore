import json
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.models.enums import UserRole
from app.models.patient import Patient
from app.models.user import User
from app.modules.appointments.models import Appointment
from app.modules.appointments.repository import AppointmentRepository
from app.modules.appointments.schemas import (
    AppointmentCreate,
    AppointmentProviderRead,
    AppointmentSlotRead,
    AppointmentUpdate,
)
from app.modules.common.validation import reject_null_updates
from app.modules.departments.repository import DepartmentRepository
from app.modules.notifications.events import record_appointment_change
from app.services.access_control import can_access_appointment, can_access_patient, deny_access, require_active_staff_profile_for_user
from app.services.audit import record_audit_log


DEFAULT_SLOT_DURATION_MINUTES = 30
MAX_APPOINTMENT_DURATION_MINUTES = 240
SLOT_STEP_MINUTES = 30
WORKDAY_START_HOUR = 8
WORKDAY_END_HOUR = 18


def appointment_duration_minutes(notes: Optional[str], default: int = DEFAULT_SLOT_DURATION_MINUTES) -> int:
    if not notes:
        return default
    try:
        parsed = json.loads(notes)
    except (TypeError, json.JSONDecodeError):
        return default
    if not isinstance(parsed, dict):
        return default
    value = parsed.get("durationMinutes")
    if not isinstance(value, int):
        return default
    if value < 5 or value > MAX_APPOINTMENT_DURATION_MINUTES:
        return default
    return value


def _normalize_to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _overlaps(start: datetime, end: datetime, other_start: datetime, other_end: datetime) -> bool:
    start_utc = _normalize_to_utc(start)
    end_utc = _normalize_to_utc(end)
    other_start_utc = _normalize_to_utc(other_start)
    other_end_utc = _normalize_to_utc(other_end)
    return start_utc < other_end_utc and other_start_utc < end_utc


def _status_value(value: object) -> str:
    return str(value.value) if hasattr(value, "value") else str(value)


class AppointmentService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = AppointmentRepository(db)

    def list_appointments(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        patient_id: Optional[UUID],
        doctor_id: Optional[UUID],
        department_id: Optional[UUID],
        status_filter: Optional[str],
        starts_at: Optional[datetime],
        ends_at: Optional[datetime],
        current_user: User,
    ) -> list[Appointment]:
        return self.repository.list(
            skip=skip,
            limit=limit,
            q=q,
            patient_id=patient_id,
            doctor_id=doctor_id,
            department_id=department_id,
            status=status_filter,
            starts_at=starts_at,
            ends_at=ends_at,
            current_user=current_user,
        )

    def list_scheduling_providers(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        department_id: Optional[UUID],
    ) -> list[AppointmentProviderRead]:
        rows = self.repository.list_scheduling_providers(
            skip=skip,
            limit=limit,
            q=q,
            department_id=department_id,
        )
        return [
            AppointmentProviderRead(
                id=user.id,
                full_name=user.full_name,
                role=UserRole.doctor.value,
                department_id=staff.department_id,
                department_name=department.name if department else None,
                title=staff.title,
                specialization=staff.specialization,
            )
            for user, staff, department in rows
        ]

    def available_slots(
        self,
        *,
        doctor_id: UUID,
        department_id: Optional[UUID],
        appointment_date: date,
        duration_minutes: int,
        timezone_offset_minutes: int,
    ) -> list[AppointmentSlotRead]:
        self._validate_doctor(doctor_id)
        self._validate_department(department_id)

        slot_tz = timezone(timedelta(minutes=-timezone_offset_minutes))
        day_start = datetime.combine(appointment_date, time(WORKDAY_START_HOUR), tzinfo=slot_tz)
        day_end = datetime.combine(appointment_date, time(WORKDAY_END_HOUR), tzinfo=slot_tz)
        query_start = _normalize_to_utc(day_start - timedelta(minutes=MAX_APPOINTMENT_DURATION_MINUTES))
        query_end = _normalize_to_utc(day_end)
        appointments = self.repository.list_provider_appointments_between(
            doctor_id=doctor_id,
            starts_at=query_start,
            ends_at=query_end,
        )

        now = datetime.now(timezone.utc)
        slots: list[AppointmentSlotRead] = []
        cursor = day_start
        while cursor + timedelta(minutes=duration_minutes) <= day_end:
            slot_end = cursor + timedelta(minutes=duration_minutes)
            available = _normalize_to_utc(slot_end) > now
            reason = "out_of_hours" if not available else None
            if available:
                for appointment in appointments:
                    booked_start = appointment.appointment_datetime
                    booked_end = booked_start + timedelta(minutes=appointment_duration_minutes(appointment.notes))
                    if _overlaps(cursor, slot_end, booked_start, booked_end):
                        available = False
                        reason = "booked"
                        break
            slots.append(
                AppointmentSlotRead(
                    start=cursor,
                    duration_minutes=duration_minutes,
                    available=available,
                    unavailable_reason=reason,
                )
            )
            cursor += timedelta(minutes=SLOT_STEP_MINUTES)
        return slots

    def get_appointment(
        self,
        appointment_id: UUID,
        current_user: Optional[User] = None,
        request: Optional[Request] = None,
    ) -> Appointment:
        appointment = self.repository.get(appointment_id)
        if not appointment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
        if current_user and not can_access_appointment(self.db, current_user, appointment):
            deny_access(
                self.db,
                current_user,
                request,
                reason="appointment_scope_denied",
                entity_type="appointment",
                entity_id=appointment.id,
            )
        return appointment

    def _validate_patient(self, patient_id: UUID) -> None:
        if not self.db.get(Patient, patient_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    def _validate_doctor(self, doctor_id: UUID) -> None:
        require_active_staff_profile_for_user(
            self.db,
            doctor_id,
            label="Doctor",
            roles={UserRole.doctor},
        )

    def _validate_department(self, department_id: Optional[UUID]):
        if not department_id:
            return None
        department = DepartmentRepository(self.db).get(department_id)
        if not department:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
        return department

    def _ensure_provider_available(
        self,
        *,
        doctor_id: UUID,
        appointment_datetime: datetime,
        notes: Optional[str],
        status_value: str,
        appointment_id: Optional[UUID] = None,
    ) -> None:
        if status_value in {"cancelled", "no_show"}:
            return
        duration = appointment_duration_minutes(notes)
        starts_at = appointment_datetime
        ends_at = starts_at + timedelta(minutes=duration)
        candidates = self.repository.list_provider_appointments_between(
            doctor_id=doctor_id,
            starts_at=_normalize_to_utc(starts_at - timedelta(minutes=MAX_APPOINTMENT_DURATION_MINUTES)),
            ends_at=_normalize_to_utc(ends_at),
        )
        for existing in candidates:
            if appointment_id is not None and existing.id == appointment_id:
                continue
            existing_start = existing.appointment_datetime
            existing_end = existing_start + timedelta(minutes=appointment_duration_minutes(existing.notes))
            if _overlaps(starts_at, ends_at, existing_start, existing_end):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Doctor already has an overlapping appointment",
                )

    def create_appointment(self, payload: AppointmentCreate, actor_id: UUID, request: Request) -> Appointment:
        patient = self.db.get(Patient, payload.patient_id)
        if not patient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        actor = self.db.get(User, actor_id)
        if actor and not can_access_patient(self.db, actor, patient):
            deny_access(
                self.db,
                actor,
                request,
                reason="patient_scope_denied",
                entity_type="patient",
                entity_id=patient.id,
            )
        self._validate_doctor(payload.doctor_id)
        department = self._validate_department(payload.department_id)
        if department and "care_setting" not in payload.model_fields_set:
            payload = payload.model_copy(update={"care_setting": department.care_setting})
        self._ensure_provider_available(
            doctor_id=payload.doctor_id,
            appointment_datetime=payload.appointment_datetime,
            notes=payload.notes,
            status_value=_status_value(payload.status),
        )
        appointment = self.repository.create(payload, actor_id)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="create_appointment",
            entity_type="appointment",
            entity_id=appointment.id,
            request=request,
            details={"patient_id": str(appointment.patient_id), "status": appointment.status},
        )
        record_appointment_change(self.db, appointment=appointment, actor_id=actor_id, action="created")
        return appointment

    def update_appointment(
        self,
        appointment_id: UUID,
        payload: AppointmentUpdate,
        actor_id: UUID,
        request: Request,
    ) -> Appointment:
        actor = self.db.get(User, actor_id)
        appointment = self.get_appointment(appointment_id, actor, request)
        reject_null_updates(payload, {"doctor_id", "appointment_datetime", "status"})
        if payload.doctor_id:
            self._validate_doctor(payload.doctor_id)
        if payload.department_id:
            department = self._validate_department(payload.department_id)
            if department and "care_setting" not in payload.model_fields_set:
                payload = payload.model_copy(update={"care_setting": department.care_setting})
        next_doctor_id = payload.doctor_id or appointment.doctor_id
        next_datetime = payload.appointment_datetime or appointment.appointment_datetime
        next_notes = payload.notes if "notes" in payload.model_fields_set else appointment.notes
        next_status = _status_value(payload.status) if payload.status else appointment.status
        self._ensure_provider_available(
            doctor_id=next_doctor_id,
            appointment_datetime=next_datetime,
            notes=next_notes,
            status_value=next_status,
            appointment_id=appointment.id,
        )
        appointment = self.repository.update(appointment, payload, actor_id)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="update_appointment",
            entity_type="appointment",
            entity_id=appointment.id,
            request=request,
            details={"status": appointment.status},
        )
        record_appointment_change(self.db, appointment=appointment, actor_id=actor_id, action="updated")
        return appointment

    def delete_appointment(self, appointment_id: UUID, actor_id: UUID, request: Request) -> None:
        actor = self.db.get(User, actor_id)
        appointment = self.get_appointment(appointment_id, actor, request)
        entity_id = appointment.id
        record_appointment_change(self.db, appointment=appointment, actor_id=actor_id, action="deleted")
        self.repository.delete(appointment)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="delete_appointment",
            entity_type="appointment",
            entity_id=entity_id,
            request=request,
        )
