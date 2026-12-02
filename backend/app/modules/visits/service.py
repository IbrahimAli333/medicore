from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.models.enums import CareSetting, UserRole
from app.models.patient import Patient
from app.models.user import User
from app.modules.appointments.models import Appointment
from app.modules.common.validation import reject_null_updates
from app.modules.departments.repository import DepartmentRepository
from app.modules.notifications.events import record_patient_check_in
from app.modules.visits.models import Visit
from app.modules.visits.repository import VisitRepository
from app.modules.visits.schemas import VisitAssignProvider, VisitCreate, VisitUpdate
from app.services.access_control import (
    can_access_patient,
    can_access_visit,
    deny_access,
    get_user_role_in_active_hospital,
    require_active_staff_profile_for_user,
)
from app.services.audit import record_audit_log


VISIT_STATUS_TRANSITIONS = {
    "scheduled": {"checked_in", "triaged", "cancelled"},
    "checked_in": {"triaged", "with_provider", "left_without_being_seen", "cancelled"},
    "triaged": {"with_provider", "ready_for_discharge", "left_without_being_seen", "cancelled"},
    "with_provider": {"ready_for_discharge", "completed", "cancelled"},
    "active": {"ready_for_discharge", "completed", "cancelled"},
    "ready_for_discharge": {"with_provider", "completed", "cancelled"},
    "completed": set(),
    "left_without_being_seen": set(),
    "cancelled": set(),
}


def validate_visit_status_transition(current_status: str, next_status: str) -> None:
    if current_status == next_status:
        return
    if next_status not in VISIT_STATUS_TRANSITIONS.get(current_status, set()):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Visit cannot transition from {current_status} to {next_status}",
        )


class VisitService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = VisitRepository(db)

    def list_visits(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        patient_id: Optional[UUID],
        attending_doctor_id: Optional[UUID],
        department_id: Optional[UUID],
        status_filter: Optional[Sequence[str]],
        visit_type: Optional[str],
        service_type: Optional[str],
        admitted_from: Optional[datetime],
        admitted_to: Optional[datetime],
        current_user: User,
    ) -> list[Visit]:
        return self.repository.list(
            skip=skip,
            limit=limit,
            q=q,
            patient_id=patient_id,
            attending_doctor_id=attending_doctor_id,
            department_id=department_id,
            status=status_filter,
            visit_type=visit_type,
            service_type=service_type,
            admitted_from=admitted_from,
            admitted_to=admitted_to,
            current_user=current_user,
        )

    def get_visit(self, visit_id: UUID, current_user: Optional[User] = None, request: Optional[Request] = None) -> Visit:
        visit = self.repository.get(visit_id)
        if not visit:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found")
        if current_user and not can_access_visit(self.db, current_user, visit):
            deny_access(
                self.db,
                current_user,
                request,
                reason="visit_scope_denied",
                entity_type="visit",
                entity_id=visit.id,
            )
        return visit

    def _validate_patient(self, patient_id: UUID) -> None:
        if not self.db.get(Patient, patient_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    def _validate_appointment(self, appointment_id: Optional[UUID], patient_id: UUID) -> Optional[Appointment]:
        if not appointment_id:
            return None
        appointment = self.db.get(Appointment, appointment_id)
        if not appointment or appointment.patient_id != patient_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
        return appointment

    def _validate_doctor(self, doctor_id: Optional[UUID]) -> None:
        if not doctor_id:
            return
        require_active_staff_profile_for_user(
            self.db,
            doctor_id,
            label="Doctor",
            roles={UserRole.doctor},
        )

    def _validate_nurse(self, nurse_id: Optional[UUID]) -> None:
        if not nurse_id:
            return
        require_active_staff_profile_for_user(
            self.db,
            nurse_id,
            label="Nurse",
            roles={UserRole.nurse},
        )

    def _validate_department(self, department_id: Optional[UUID]):
        if not department_id:
            return None
        department = DepartmentRepository(self.db).get(department_id)
        if not department:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
        return department

    @staticmethod
    def _payload_has_vitals(payload: VisitCreate | VisitUpdate) -> bool:
        vital_fields = {
            "temperature_c",
            "heart_rate",
            "systolic_bp",
            "diastolic_bp",
            "spo2",
            "respiratory_rate",
            "pain_score",
        }
        return any(getattr(payload, field) is not None for field in vital_fields)

    def _stamp_workflow_times(self, payload: VisitCreate | VisitUpdate, visit: Optional[Visit] = None) -> VisitCreate | VisitUpdate:
        now = datetime.now(timezone.utc)
        status_value = payload.status.value if payload.status else (visit.status if visit else None)
        updates = {}

        if status_value in {"triaged", "with_provider"}:
            triaged_at = payload.triaged_at if "triaged_at" in payload.model_fields_set else (visit.triaged_at if visit else None)
            if not triaged_at:
                updates["triaged_at"] = now

        if status_value == "with_provider":
            seen_at = payload.seen_at if "seen_at" in payload.model_fields_set else (visit.seen_at if visit else None)
            if not seen_at:
                updates["seen_at"] = now

        if self._payload_has_vitals(payload):
            vitals_captured_at = (
                payload.vitals_captured_at
                if "vitals_captured_at" in payload.model_fields_set
                else (visit.vitals_captured_at if visit else None)
            )
            if not vitals_captured_at:
                updates["vitals_captured_at"] = now

        return payload.model_copy(update=updates) if updates else payload

    def create_visit(self, payload: VisitCreate, actor_id: UUID, request: Request) -> Visit:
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
        appointment = self._validate_appointment(payload.appointment_id, payload.patient_id)
        if payload.appointment_id and self.repository.get_by_appointment(payload.appointment_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A visit already exists for this appointment",
            )
        if appointment:
            payload = payload.model_copy(
                update={
                    "attending_doctor_id": appointment.doctor_id,
                    "department_id": appointment.department_id,
                    "care_setting": CareSetting(appointment.care_setting),
                }
            )
        self._validate_doctor(payload.attending_doctor_id)
        self._validate_nurse(payload.assigned_nurse_id)
        department = self._validate_department(payload.department_id)
        if department and "care_setting" not in payload.model_fields_set:
            payload = payload.model_copy(update={"care_setting": department.care_setting})
        payload = self._stamp_workflow_times(payload)
        visit = self.repository.create(payload, actor_id)
        if visit.appointment_id:
            appointment = self.db.get(Appointment, visit.appointment_id)
            if appointment:
                appointment.status = "checked_in"
                appointment.updated_by_id = actor_id
                self.db.add(appointment)
                self.db.flush()
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="create_visit",
            entity_type="visit",
            entity_id=visit.id,
            request=request,
            details={"patient_id": str(visit.patient_id), "status": visit.status},
        )
        record_patient_check_in(self.db, visit=visit, actor_id=actor_id)
        return visit

    def update_visit(self, visit_id: UUID, payload: VisitUpdate, actor_id: UUID, request: Request) -> Visit:
        actor = self.db.get(User, actor_id)
        visit = self.get_visit(visit_id, actor, request)
        reject_null_updates(payload, {"attending_doctor_id", "visit_type", "service_type", "reason_for_visit", "status"})
        if payload.appointment_id:
            self._validate_appointment(payload.appointment_id, visit.patient_id)
        if payload.attending_doctor_id:
            self._validate_doctor(payload.attending_doctor_id)
        if payload.assigned_nurse_id:
            self._validate_nurse(payload.assigned_nurse_id)
        if payload.department_id:
            department = self._validate_department(payload.department_id)
            if department and "care_setting" not in payload.model_fields_set:
                payload = payload.model_copy(update={"care_setting": department.care_setting})
        admitted_at = payload.admitted_at if "admitted_at" in payload.model_fields_set else visit.admitted_at
        discharged_at = payload.discharged_at if "discharged_at" in payload.model_fields_set else visit.discharged_at
        if admitted_at and discharged_at and discharged_at < admitted_at:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="discharged_at cannot be before admitted_at",
            )
        if payload.status:
            validate_visit_status_transition(visit.status, payload.status.value)
            if payload.status.value == "completed" and not discharged_at:
                payload = payload.model_copy(update={"discharged_at": datetime.now(timezone.utc)})
        payload = self._stamp_workflow_times(payload, visit)
        visit = self.repository.update(visit, payload, actor_id)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="update_visit",
            entity_type="visit",
            entity_id=visit.id,
            request=request,
            details={"status": visit.status},
        )
        return visit

    def assign_provider(
        self,
        visit_id: UUID,
        payload: VisitAssignProvider,
        actor_id: UUID,
        request: Request,
    ) -> Visit:
        self._validate_doctor(payload.attending_doctor_id)
        self._validate_nurse(payload.assigned_nurse_id)
        visit = self.update_visit(
            visit_id,
            VisitUpdate(
                attending_doctor_id=payload.attending_doctor_id,
                assigned_nurse_id=payload.assigned_nurse_id,
            ),
            actor_id,
            request,
        )
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="assign_visit_provider",
            entity_type="visit",
            entity_id=visit.id,
            request=request,
            details={
                "attending_doctor_id": str(visit.attending_doctor_id) if visit.attending_doctor_id else None,
                "assigned_nurse_id": str(visit.assigned_nurse_id) if visit.assigned_nurse_id else None,
            },
        )
        return visit

    def take_visit(self, visit_id: UUID, actor_id: UUID, request: Request) -> Visit:
        actor = self.db.get(User, actor_id)
        if not actor or get_user_role_in_active_hospital(self.db, actor_id) != UserRole.doctor:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only doctors can take a visit")
        self._validate_doctor(actor_id)
        visit = self.update_visit(
            visit_id,
            VisitUpdate(attending_doctor_id=actor_id, status="with_provider"),
            actor_id,
            request,
        )
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="take_visit",
            entity_type="visit",
            entity_id=visit.id,
            request=request,
            details={"status": visit.status, "attending_doctor_id": str(actor_id)},
        )
        return visit

    def delete_visit(self, visit_id: UUID, actor_id: UUID, request: Request) -> None:
        actor = self.db.get(User, actor_id)
        visit = self.get_visit(visit_id, actor, request)
        entity_id = visit.id
        self.repository.delete(visit)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="delete_visit",
            entity_type="visit",
            entity_id=entity_id,
            request=request,
        )
