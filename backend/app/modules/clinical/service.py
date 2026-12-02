from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.models.enums import UserRole
from app.models.patient import Patient
from app.models.user import User
from app.modules.appointments.models import Appointment
from app.modules.clinical.models import (
    ClinicalCarePlan,
    ClinicalCarePlanGoal,
    ClinicalCarePlanIntervention,
    ClinicalCarePlanProgress,
    ClinicalDischargeSummary,
    ClinicalNote,
    ClinicalNoteAddendum,
    ClinicalOrder,
)
from app.modules.clinical.repository import ClinicalRepository
from app.modules.clinical.schemas import (
    CarePlanCreate,
    CarePlanGoalCreate,
    CarePlanInterventionCreate,
    CarePlanProgressCreate,
    CarePlanRead,
    CarePlanStatus,
    CarePlanUpdate,
    ClinicalChartRead,
    ClinicalDashboardRead,
    ClinicalNoteAddendumCreate,
    ClinicalNoteAddendumRead,
    ClinicalNoteAmend,
    ClinicalNoteCreate,
    ClinicalNoteRead,
    ClinicalNoteSign,
    ClinicalNoteStatus,
    ClinicalNoteType,
    ClinicalNoteUpdate,
    ClinicalOrderAction,
    ClinicalOrderCreate,
    ClinicalOrderRead,
    ClinicalOrderStatus,
    ClinicalOrderType,
    ClinicalOrderUpdate,
    ClinicalPatientRead,
    ClinicalTimelineItem,
    DischargeSummaryCreate,
    DischargeSummaryRead,
    DischargeSummaryUpdate,
)
from app.modules.departments.models import Department
from app.modules.imaging.models import ImagingOrder
from app.modules.imaging.schemas import ImagingOrderCreate
from app.modules.imaging.service import ImagingService
from app.modules.inpatient.models import InpatientAdmission, InpatientTask
from app.modules.laboratory.models import LabOrder
from app.modules.notifications.events import (
    record_clinical_amended_note,
    record_clinical_consult_request,
    record_clinical_critical_note,
    record_clinical_discharge_planning,
    record_clinical_new_order,
    record_clinical_unsigned_note,
)
from app.modules.pharmacy.models import MedicationOrder
from app.modules.staff.models import StaffProfile
from app.modules.visits.models import Visit
from app.services.access_control import (
    can_access_limited_clinical_patient,
    can_access_patient,
    deny_access,
    get_effective_role,
    require_active_staff_profile,
    require_active_staff_profile_for_user,
)
from app.services.audit import record_audit_log


def _value(value):
    return value.value if hasattr(value, "value") else value


PHYSICIAN_NOTE_TYPES = {
    ClinicalNoteType.doctor_note.value,
    ClinicalNoteType.soap.value,
    ClinicalNoteType.admission.value,
    ClinicalNoteType.discharge_summary.value,
    ClinicalNoteType.operative_procedure.value,
    ClinicalNoteType.consultation.value,
}

LIMITED_CLINICAL_ROLES = {
    UserRole.finance_staff,
    UserRole.billing_officer,
    UserRole.insurance_officer,
}


CLINICAL_ORDER_ACTION_TRANSITIONS = {
    ClinicalOrderStatus.ordered.value: {
        "acknowledge": ClinicalOrderStatus.acknowledged.value,
        "cancel": ClinicalOrderStatus.cancelled.value,
    },
    ClinicalOrderStatus.acknowledged.value: {
        "acknowledge": ClinicalOrderStatus.acknowledged.value,
        "start": ClinicalOrderStatus.in_progress.value,
        "cancel": ClinicalOrderStatus.cancelled.value,
    },
    ClinicalOrderStatus.in_progress.value: {
        "start": ClinicalOrderStatus.in_progress.value,
        "complete": ClinicalOrderStatus.completed.value,
        "cancel": ClinicalOrderStatus.cancelled.value,
    },
}

CLINICAL_ORDER_TERMINAL_STATUSES = {
    ClinicalOrderStatus.completed.value,
    ClinicalOrderStatus.cancelled.value,
}


def validate_clinical_order_action_transition(current_status: str, action: str) -> str:
    if current_status in CLINICAL_ORDER_TERMINAL_STATUSES:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order is already terminal")
    next_status = CLINICAL_ORDER_ACTION_TRANSITIONS.get(current_status, {}).get(action)
    if not next_status:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot {action} clinical order from {current_status}",
        )
    return next_status


class ClinicalService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = ClinicalRepository(db)

    def _audit(
        self,
        request: Optional[Request],
        *,
        actor_id: Optional[UUID],
        action: str,
        entity_type: str,
        entity_id: Optional[UUID | str],
        patient_id: Optional[UUID] = None,
        visit_id: Optional[UUID] = None,
        admission_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            request=request,
            details=details,
        )
        self.repository.add_audit_event(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id else None,
            action=action,
            patient_id=patient_id,
            visit_id=visit_id,
            admission_id=admission_id,
            details=details,
        )

    def _generate_note_number(self) -> str:
        today = datetime.now(timezone.utc)
        for _ in range(10):
            note_number = f"CN-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"
            if not self.repository.get_note_by_number(note_number):
                return note_number
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate note number")

    def _generate_order_number(self) -> str:
        today = datetime.now(timezone.utc)
        for _ in range(10):
            order_number = f"CO-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"
            if not self.repository.get_order_by_number(order_number):
                return order_number
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate order number")

    def _validate_patient(self, patient_id: UUID) -> Patient:
        patient = self.db.get(Patient, patient_id)
        if not patient or getattr(patient, "is_deleted", False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        return patient

    def _validate_visit(self, visit_id: Optional[UUID], patient_id: UUID) -> Optional[Visit]:
        if not visit_id:
            return None
        visit = self.db.get(Visit, visit_id)
        if not visit:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found")
        if visit.patient_id != patient_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Visit does not belong to this patient")
        return visit

    def _validate_admission(self, admission_id: Optional[UUID], patient_id: UUID) -> Optional[InpatientAdmission]:
        if not admission_id:
            return None
        admission = self.db.get(InpatientAdmission, admission_id)
        if not admission:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admission not found")
        if admission.patient_id != patient_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Admission does not belong to this patient")
        return admission

    def _validate_department(self, department_id: Optional[UUID]) -> Optional[Department]:
        if not department_id:
            return None
        department = self.db.get(Department, department_id)
        if not department or getattr(department, "is_deleted", False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
        return department

    def _validate_user(self, user_id: Optional[UUID], label: str) -> Optional[User]:
        if not user_id:
            return None
        user = self.db.get(User, user_id)
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
        require_active_staff_profile_for_user(self.db, user_id, label=label)
        return user

    def _validate_staff_profile(self, staff_profile_id: Optional[UUID]) -> Optional[StaffProfile]:
        if not staff_profile_id:
            return None
        return require_active_staff_profile(self.db, staff_profile_id, label="Staff profile")

    def _validate_reference_ids(self, payload: ClinicalOrderCreate) -> None:
        references = (
            (payload.linked_medication_order_id, MedicationOrder, "Medication order"),
            (payload.linked_lab_order_id, LabOrder, "Lab order"),
            (payload.linked_imaging_order_id, ImagingOrder, "Imaging order"),
            (payload.linked_inpatient_task_id, InpatientTask, "Inpatient task"),
        )
        for reference_id, model, label in references:
            if reference_id and not self.db.get(model, reference_id):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")

    def _is_limited_reader(self, user: User) -> bool:
        return get_effective_role(self.db, user) in LIMITED_CLINICAL_ROLES

    def _can_read_patient_context(self, patient: Patient, current_user: User) -> bool:
        role = get_effective_role(self.db, current_user)
        if role == UserRole.admin:
            return True
        if role in LIMITED_CLINICAL_ROLES:
            return can_access_limited_clinical_patient(self.db, current_user, patient.id)
        return can_access_patient(self.db, current_user, patient)

    def _ensure_patient_scope(self, patient: Patient, current_user: User, request: Optional[Request], *, entity_type: str, entity_id: Optional[UUID] = None) -> None:
        if not self._can_read_patient_context(patient, current_user):
            deny_access(
                self.db,
                current_user,
                request,
                reason="clinical_patient_scope_denied",
                entity_type=entity_type,
                entity_id=entity_id or patient.id,
            )

    def _ensure_note_authority(self, note_type: str, current_user: User, *, action: str) -> None:
        if current_user.role == UserRole.admin:
            return
        if note_type in PHYSICIAN_NOTE_TYPES and current_user.role != UserRole.doctor:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Only physicians can {action} this note type")
        if current_user.role not in {UserRole.doctor, UserRole.nurse}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Role cannot {action} clinical notes")

    def _ensure_order_authority(self, order_type: str, current_user: User) -> None:
        if current_user.role == UserRole.admin:
            return
        if order_type == ClinicalOrderType.nursing.value and current_user.role in {UserRole.doctor, UserRole.nurse}:
            return
        if current_user.role != UserRole.doctor:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only physicians can place this order type")

    def _note_snapshot(self, note: ClinicalNote) -> dict[str, Any]:
        return {
            "title": note.title,
            "body": note.body,
            "subjective": note.subjective,
            "objective": note.objective,
            "assessment": note.assessment,
            "plan": note.plan,
            "status": note.status,
            "is_critical": note.is_critical,
            "updated_at": note.updated_at.isoformat() if note.updated_at else None,
        }

    def _serialize_note(self, note: ClinicalNote, current_user: User) -> ClinicalNoteRead:
        dto = ClinicalNoteRead.model_validate(note)
        if self._is_limited_reader(current_user):
            return dto.model_copy(
                update={
                    "body": None,
                    "subjective": None,
                    "objective": None,
                    "assessment": None,
                    "plan": None,
                    "attachments_json": None,
                    "references_json": None,
                    "addenda": [],
                    "revisions": [],
                    "limited_view": True,
                }
            )
        return dto

    def _serialize_order(self, order: ClinicalOrder, current_user: User) -> ClinicalOrderRead:
        dto = ClinicalOrderRead.model_validate(order)
        if self._is_limited_reader(current_user):
            return dto.model_copy(
                update={
                    "instructions": None,
                    "clinical_indication": None,
                    "references_json": None,
                    "metadata_json": None,
                    "limited_view": True,
                }
            )
        return dto

    def _serialize_care_plan(self, care_plan: ClinicalCarePlan, current_user: User) -> CarePlanRead:
        dto = CarePlanRead.model_validate(care_plan)
        if self._is_limited_reader(current_user):
            return dto.model_copy(update={"summary": None, "goals": [], "interventions": [], "progress_entries": [], "limited_view": True})
        return dto

    def _serialize_discharge(self, summary: ClinicalDischargeSummary, current_user: User) -> DischargeSummaryRead:
        dto = DischargeSummaryRead.model_validate(summary)
        if self._is_limited_reader(current_user):
            return dto.model_copy(
                update={
                    "summary": None,
                    "discharge_instructions": None,
                    "follow_up_plan": None,
                    "medication_reconciliation": None,
                    "limited_view": True,
                }
            )
        return dto

    def dashboard(self, current_user: User) -> ClinicalDashboardRead:
        return ClinicalDashboardRead(**self.repository.dashboard_counts(current_user))

    def create_note(self, payload: ClinicalNoteCreate, current_user: User, request: Request) -> ClinicalNoteRead:
        note_type = _value(payload.note_type)
        self._ensure_note_authority(note_type, current_user, action="create")
        patient = self._validate_patient(payload.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_note")
        self._validate_visit(payload.visit_id, payload.patient_id)
        admission = self._validate_admission(payload.admission_id, payload.patient_id)
        staff = current_user.staff_profile
        note = ClinicalNote(
            note_number=self._generate_note_number(),
            patient_id=payload.patient_id,
            visit_id=payload.visit_id,
            admission_id=payload.admission_id,
            ward_id=admission.current_ward_id if admission else None,
            bed_id=admission.current_bed_id if admission else None,
            author_id=current_user.id,
            author_staff_profile_id=staff.id if staff else None,
            note_type=note_type,
            status=ClinicalNoteStatus.draft.value,
            title=payload.title,
            body=payload.body,
            subjective=payload.subjective,
            objective=payload.objective,
            assessment=payload.assessment,
            plan=payload.plan,
            is_critical=payload.is_critical,
            attachments_json=payload.attachments,
            references_json=payload.references,
            metadata_json=payload.metadata,
            created_by_id=current_user.id,
            updated_by_id=current_user.id,
        )
        self.db.add(note)
        self.db.flush()
        self.repository.add_revision(note=note, actor_id=current_user.id, action="created", previous_status=None, new_status=note.status)
        self._audit(
            request,
            actor_id=current_user.id,
            action="clinical_note_created",
            entity_type="clinical_note",
            entity_id=note.id,
            patient_id=note.patient_id,
            visit_id=note.visit_id,
            admission_id=note.admission_id,
            details={"note_type": note.note_type, "status": note.status},
        )
        if note.is_critical:
            record_clinical_critical_note(self.db, note=note, actor_id=current_user.id)
        elif note.status == ClinicalNoteStatus.draft.value:
            record_clinical_unsigned_note(self.db, note=note, actor_id=current_user.id)
        self.db.commit()
        self.db.refresh(note)
        return self._serialize_note(self.repository.get_note(note.id) or note, current_user)

    def update_note(self, note_id: UUID, payload: ClinicalNoteUpdate, current_user: User, request: Request) -> ClinicalNoteRead:
        note = self.repository.get_note(note_id)
        if not note:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clinical note not found")
        patient = self._validate_patient(note.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_note", entity_id=note.id)
        self._ensure_note_authority(note.note_type, current_user, action="edit")
        if note.status != ClinicalNoteStatus.draft.value:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Signed or amended notes require an amendment or addendum")
        if current_user.role != UserRole.admin and note.author_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the author can edit a draft note")
        snapshot = self._note_snapshot(note)
        for field, value in payload.model_dump(exclude_unset=True).items():
            mapped = {"attachments": "attachments_json", "references": "references_json", "metadata": "metadata_json"}.get(field, field)
            setattr(note, mapped, value)
        note.updated_by_id = current_user.id
        self.repository.add_revision(note=note, actor_id=current_user.id, action="edited", previous_status=snapshot["status"], new_status=note.status, snapshot=snapshot)
        self._audit(request, actor_id=current_user.id, action="clinical_note_updated", entity_type="clinical_note", entity_id=note.id, patient_id=note.patient_id, visit_id=note.visit_id, admission_id=note.admission_id)
        self.db.commit()
        self.db.refresh(note)
        return self._serialize_note(self.repository.get_note(note.id) or note, current_user)

    def sign_note(self, note_id: UUID, payload: ClinicalNoteSign, current_user: User, request: Request) -> ClinicalNoteRead:
        note = self.repository.get_note(note_id)
        if not note:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clinical note not found")
        patient = self._validate_patient(note.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_note", entity_id=note.id)
        self._ensure_note_authority(note.note_type, current_user, action="sign")
        if note.status not in {ClinicalNoteStatus.draft.value, ClinicalNoteStatus.amended.value}:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only draft or amended notes can be signed")
        if current_user.role != UserRole.admin and note.author_id != current_user.id and note.note_type not in PHYSICIAN_NOTE_TYPES:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the author can sign this note")
        previous = note.status
        now = datetime.now(timezone.utc)
        note.status = ClinicalNoteStatus.signed.value
        note.signed_by_id = current_user.id
        note.signed_at = now
        note.updated_by_id = current_user.id
        self.repository.add_revision(
            note=note,
            actor_id=current_user.id,
            action="signed",
            previous_status=previous,
            new_status=note.status,
            reason=payload.attestation,
        )
        self._audit(request, actor_id=current_user.id, action="clinical_note_signed", entity_type="clinical_note", entity_id=note.id, patient_id=note.patient_id, visit_id=note.visit_id, admission_id=note.admission_id)
        self.db.commit()
        self.db.refresh(note)
        return self._serialize_note(self.repository.get_note(note.id) or note, current_user)

    def amend_note(self, note_id: UUID, payload: ClinicalNoteAmend, current_user: User, request: Request) -> ClinicalNoteRead:
        note = self.repository.get_note(note_id)
        if not note:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clinical note not found")
        patient = self._validate_patient(note.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_note", entity_id=note.id)
        self._ensure_note_authority(note.note_type, current_user, action="amend")
        if note.status not in {ClinicalNoteStatus.signed.value, ClinicalNoteStatus.amended.value}:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only signed notes can be amended")
        snapshot = self._note_snapshot(note)
        for field, value in payload.model_dump(exclude_unset=True).items():
            if field != "reason":
                setattr(note, field, value)
        previous = note.status
        note.status = ClinicalNoteStatus.amended.value
        note.amended_by_id = current_user.id
        note.amended_at = datetime.now(timezone.utc)
        note.updated_by_id = current_user.id
        self.repository.add_revision(
            note=note,
            actor_id=current_user.id,
            action="amended",
            previous_status=previous,
            new_status=note.status,
            reason=payload.reason,
            snapshot=snapshot,
        )
        self._audit(request, actor_id=current_user.id, action="clinical_note_amended", entity_type="clinical_note", entity_id=note.id, patient_id=note.patient_id, visit_id=note.visit_id, admission_id=note.admission_id, details={"reason": payload.reason})
        record_clinical_amended_note(self.db, note=note, actor_id=current_user.id)
        self.db.commit()
        self.db.refresh(note)
        return self._serialize_note(self.repository.get_note(note.id) or note, current_user)

    def add_note_addendum(self, note_id: UUID, payload: ClinicalNoteAddendumCreate, current_user: User, request: Request) -> ClinicalNoteAddendumRead:
        note = self.repository.get_note(note_id)
        if not note:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clinical note not found")
        patient = self._validate_patient(note.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_note", entity_id=note.id)
        self._ensure_note_authority(note.note_type, current_user, action="add addendum to")
        if note.status == ClinicalNoteStatus.archived.value:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Archived notes cannot receive addenda")
        now = datetime.now(timezone.utc)
        addendum = ClinicalNoteAddendum(
            note_id=note.id,
            author_id=current_user.id,
            content=payload.content,
            signed_at=now if payload.sign_immediately else None,
            metadata_json=payload.metadata,
        )
        previous = note.status
        if note.status == ClinicalNoteStatus.signed.value:
            note.status = ClinicalNoteStatus.amended.value
            note.amended_by_id = current_user.id
            note.amended_at = now
        note.updated_by_id = current_user.id
        self.db.add(addendum)
        self.repository.add_revision(note=note, actor_id=current_user.id, action="addendum", previous_status=previous, new_status=note.status, snapshot=self._note_snapshot(note))
        self._audit(request, actor_id=current_user.id, action="clinical_note_addendum", entity_type="clinical_note_addendum", entity_id=addendum.id, patient_id=note.patient_id, visit_id=note.visit_id, admission_id=note.admission_id)
        record_clinical_amended_note(self.db, note=note, actor_id=current_user.id)
        self.db.commit()
        self.db.refresh(addendum)
        return ClinicalNoteAddendumRead.model_validate(addendum)

    def archive_note(self, note_id: UUID, current_user: User, request: Request) -> ClinicalNoteRead:
        note = self.repository.get_note(note_id)
        if not note:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clinical note not found")
        patient = self._validate_patient(note.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_note", entity_id=note.id)
        self._ensure_note_authority(note.note_type, current_user, action="archive")
        previous = note.status
        note.status = ClinicalNoteStatus.archived.value
        note.archived_by_id = current_user.id
        note.archived_at = datetime.now(timezone.utc)
        note.updated_by_id = current_user.id
        self.repository.add_revision(note=note, actor_id=current_user.id, action="archived", previous_status=previous, new_status=note.status)
        self._audit(request, actor_id=current_user.id, action="clinical_note_archived", entity_type="clinical_note", entity_id=note.id, patient_id=note.patient_id, visit_id=note.visit_id, admission_id=note.admission_id)
        self.db.commit()
        self.db.refresh(note)
        return self._serialize_note(self.repository.get_note(note.id) or note, current_user)

    def list_notes(self, *, current_user: User, **kwargs) -> list[ClinicalNoteRead]:
        return [self._serialize_note(note, current_user) for note in self.repository.list_notes(current_user=current_user, **kwargs)]

    def get_note(self, note_id: UUID, current_user: User, request: Request) -> ClinicalNoteRead:
        note = self.repository.get_note(note_id)
        if not note:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clinical note not found")
        patient = self._validate_patient(note.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_note", entity_id=note.id)
        return self._serialize_note(note, current_user)

    def create_order(self, payload: ClinicalOrderCreate, current_user: User, request: Request) -> ClinicalOrderRead:
        order_type = _value(payload.order_type)
        self._ensure_order_authority(order_type, current_user)
        patient = self._validate_patient(payload.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_order")
        visit = self._validate_visit(payload.visit_id, payload.patient_id)
        self._validate_admission(payload.admission_id, payload.patient_id)
        self._validate_department(payload.target_department_id)
        self._validate_user(payload.assigned_to_id, "Assigned user")
        self._validate_staff_profile(payload.assigned_staff_profile_id)
        self._validate_reference_ids(payload)
        priority = _value(payload.priority)
        clinical_indication = payload.clinical_indication
        imaging_service: Optional[ImagingService] = None
        imaging_order: Optional[ImagingOrder] = None
        if order_type == ClinicalOrderType.imaging.value and payload.imaging_order:
            priority = _value(payload.imaging_order.priority)
            clinical_indication = payload.imaging_order.clinical_indication
            imaging_service = ImagingService(self.db)
            imaging_order = imaging_service.create_order_without_commit(
                ImagingOrderCreate(
                    patient_id=patient.id,
                    visit_id=visit.id if visit else None,
                    modality_code=payload.imaging_order.modality,
                    priority=priority,
                    body_part=payload.imaging_order.body_part,
                    study_description=payload.imaging_order.study_description,
                    clinical_indication=clinical_indication,
                ),
                actor_id=current_user.id,
            )
        order = ClinicalOrder(
            order_number=self._generate_order_number(),
            patient_id=payload.patient_id,
            visit_id=payload.visit_id,
            admission_id=payload.admission_id,
            ordering_provider_id=current_user.id,
            order_type=order_type,
            status=ClinicalOrderStatus.ordered.value,
            priority=priority,
            title=payload.title,
            instructions=payload.instructions,
            clinical_indication=clinical_indication,
            target_department_id=payload.target_department_id,
            assigned_to_id=payload.assigned_to_id,
            assigned_staff_profile_id=payload.assigned_staff_profile_id,
            due_at=payload.due_at,
            linked_medication_order_id=payload.linked_medication_order_id,
            linked_lab_order_id=payload.linked_lab_order_id,
            linked_imaging_order_id=imaging_order.id if imaging_order else payload.linked_imaging_order_id,
            linked_inpatient_task_id=payload.linked_inpatient_task_id,
            references_json=payload.references,
            metadata_json=payload.metadata,
            created_by_id=current_user.id,
            updated_by_id=current_user.id,
        )
        self.db.add(order)
        self.db.flush()
        audit_details = {
            "order_type": order.order_type,
            "priority": order.priority,
            "linked_imaging_order_id": str(order.linked_imaging_order_id) if order.linked_imaging_order_id else None,
        }
        self._audit(request, actor_id=current_user.id, action="clinical_order_created", entity_type="clinical_order", entity_id=order.id, patient_id=order.patient_id, visit_id=order.visit_id, admission_id=order.admission_id, details=audit_details)
        if imaging_service and imaging_order:
            imaging_service.record_order_created_audit(
                imaging_order,
                current_user.id,
                request,
                details={
                    "clinical_order_id": str(order.id),
                    "clinical_order_number": order.order_number,
                },
                commit=False,
            )
        record_clinical_new_order(self.db, order=order, actor_id=current_user.id)
        if order.order_type == ClinicalOrderType.consultation.value:
            record_clinical_consult_request(self.db, order=order, actor_id=current_user.id)
        self.db.commit()
        self.db.refresh(order)
        return self._serialize_order(self.repository.get_order(order.id) or order, current_user)

    def update_order(self, order_id: UUID, payload: ClinicalOrderUpdate, current_user: User, request: Request) -> ClinicalOrderRead:
        order = self.repository.get_order(order_id)
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clinical order not found")
        patient = self._validate_patient(order.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_order", entity_id=order.id)
        if order.status in {ClinicalOrderStatus.completed.value, ClinicalOrderStatus.cancelled.value}:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Completed or cancelled orders cannot be edited")
        self._validate_department(payload.target_department_id)
        self._validate_user(payload.assigned_to_id, "Assigned user")
        self._validate_staff_profile(payload.assigned_staff_profile_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            mapped = {"references": "references_json", "metadata": "metadata_json"}.get(field, field)
            setattr(order, mapped, _value(value))
        order.updated_by_id = current_user.id
        self._audit(request, actor_id=current_user.id, action="clinical_order_updated", entity_type="clinical_order", entity_id=order.id, patient_id=order.patient_id, visit_id=order.visit_id, admission_id=order.admission_id)
        self.db.commit()
        self.db.refresh(order)
        return self._serialize_order(self.repository.get_order(order.id) or order, current_user)

    def order_action(self, order_id: UUID, action: str, payload: ClinicalOrderAction, current_user: User, request: Request) -> ClinicalOrderRead:
        order = self.repository.get_order(order_id)
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clinical order not found")
        patient = self._validate_patient(order.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_order", entity_id=order.id)
        if action not in {"acknowledge", "start", "complete", "cancel"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Unsupported order action")
        if action == "cancel" and not payload.cancel_reason:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Cancel reason is required")
        next_status = validate_clinical_order_action_transition(order.status, action)
        now = datetime.now(timezone.utc)
        if action == "acknowledge":
            order.acknowledged_by_id = current_user.id
            order.acknowledged_at = now
        elif action == "start":
            order.started_by_id = current_user.id
            order.started_at = now
        elif action == "complete":
            order.completed_by_id = current_user.id
            order.completed_at = now
        elif action == "cancel":
            order.cancelled_by_id = current_user.id
            order.cancelled_at = now
            order.cancel_reason = payload.cancel_reason
        order.status = next_status
        order.updated_by_id = current_user.id
        self._audit(request, actor_id=current_user.id, action=f"clinical_order_{action}", entity_type="clinical_order", entity_id=order.id, patient_id=order.patient_id, visit_id=order.visit_id, admission_id=order.admission_id, details=payload.model_dump(exclude_none=True))
        self.db.commit()
        self.db.refresh(order)
        return self._serialize_order(self.repository.get_order(order.id) or order, current_user)

    def list_orders(self, *, current_user: User, **kwargs) -> list[ClinicalOrderRead]:
        return [self._serialize_order(order, current_user) for order in self.repository.list_orders(current_user=current_user, **kwargs)]

    def get_order(self, order_id: UUID, current_user: User, request: Request) -> ClinicalOrderRead:
        order = self.repository.get_order(order_id)
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clinical order not found")
        patient = self._validate_patient(order.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_order", entity_id=order.id)
        return self._serialize_order(order, current_user)

    def create_care_plan(self, payload: CarePlanCreate, current_user: User, request: Request) -> CarePlanRead:
        patient = self._validate_patient(payload.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_care_plan")
        self._validate_visit(payload.visit_id, payload.patient_id)
        self._validate_admission(payload.admission_id, payload.patient_id)
        self._validate_user(payload.assigned_to_id, "Assigned user")
        self._validate_staff_profile(payload.assigned_staff_profile_id)
        care_plan = ClinicalCarePlan(
            patient_id=payload.patient_id,
            visit_id=payload.visit_id,
            admission_id=payload.admission_id,
            title=payload.title,
            diagnosis=payload.diagnosis,
            summary=payload.summary,
            status=_value(payload.status),
            assigned_to_id=payload.assigned_to_id,
            assigned_staff_profile_id=payload.assigned_staff_profile_id,
            next_reassessment_at=payload.next_reassessment_at,
            metadata_json=payload.metadata,
            created_by_id=current_user.id,
            updated_by_id=current_user.id,
        )
        self.db.add(care_plan)
        self.db.flush()
        for goal_payload in payload.goals:
            self.db.add(self._build_goal(care_plan.id, goal_payload, current_user.id))
        for intervention_payload in payload.interventions:
            self.db.add(self._build_intervention(care_plan.id, intervention_payload, current_user.id))
        self._audit(request, actor_id=current_user.id, action="care_plan_created", entity_type="clinical_care_plan", entity_id=care_plan.id, patient_id=care_plan.patient_id, visit_id=care_plan.visit_id, admission_id=care_plan.admission_id)
        self.db.commit()
        self.db.refresh(care_plan)
        return self._serialize_care_plan(self.repository.get_care_plan(care_plan.id) or care_plan, current_user)

    def _build_goal(self, care_plan_id: UUID, payload: CarePlanGoalCreate, actor_id: Optional[UUID]) -> ClinicalCarePlanGoal:
        return ClinicalCarePlanGoal(
            care_plan_id=care_plan_id,
            description=payload.description,
            target_date=payload.target_date,
            status=_value(payload.status),
            created_by_id=actor_id,
        )

    def _build_intervention(self, care_plan_id: UUID, payload: CarePlanInterventionCreate, actor_id: Optional[UUID]) -> ClinicalCarePlanIntervention:
        return ClinicalCarePlanIntervention(
            care_plan_id=care_plan_id,
            goal_id=payload.goal_id,
            description=payload.description,
            frequency=payload.frequency,
            assigned_to_id=payload.assigned_to_id,
            status=_value(payload.status),
            due_at=payload.due_at,
            created_by_id=actor_id,
        )

    def update_care_plan(self, care_plan_id: UUID, payload: CarePlanUpdate, current_user: User, request: Request) -> CarePlanRead:
        care_plan = self.repository.get_care_plan(care_plan_id)
        if not care_plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care plan not found")
        patient = self._validate_patient(care_plan.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_care_plan", entity_id=care_plan.id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            mapped = {"metadata": "metadata_json"}.get(field, field)
            setattr(care_plan, mapped, _value(value))
        if care_plan.status == CarePlanStatus.completed.value and not care_plan.completed_at:
            care_plan.completed_at = datetime.now(timezone.utc)
        care_plan.updated_by_id = current_user.id
        self._audit(request, actor_id=current_user.id, action="care_plan_updated", entity_type="clinical_care_plan", entity_id=care_plan.id, patient_id=care_plan.patient_id, visit_id=care_plan.visit_id, admission_id=care_plan.admission_id)
        self.db.commit()
        self.db.refresh(care_plan)
        return self._serialize_care_plan(self.repository.get_care_plan(care_plan.id) or care_plan, current_user)

    def add_care_plan_goal(self, care_plan_id: UUID, payload: CarePlanGoalCreate, current_user: User, request: Request) -> CarePlanRead:
        care_plan = self.repository.get_care_plan(care_plan_id)
        if not care_plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care plan not found")
        patient = self._validate_patient(care_plan.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_care_plan", entity_id=care_plan.id)
        self.db.add(self._build_goal(care_plan.id, payload, current_user.id))
        care_plan.updated_by_id = current_user.id
        self._audit(request, actor_id=current_user.id, action="care_plan_goal_added", entity_type="clinical_care_plan", entity_id=care_plan.id, patient_id=care_plan.patient_id, admission_id=care_plan.admission_id)
        self.db.commit()
        return self._serialize_care_plan(self.repository.get_care_plan(care_plan.id) or care_plan, current_user)

    def add_care_plan_intervention(self, care_plan_id: UUID, payload: CarePlanInterventionCreate, current_user: User, request: Request) -> CarePlanRead:
        care_plan = self.repository.get_care_plan(care_plan_id)
        if not care_plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care plan not found")
        patient = self._validate_patient(care_plan.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_care_plan", entity_id=care_plan.id)
        self.db.add(self._build_intervention(care_plan.id, payload, current_user.id))
        care_plan.updated_by_id = current_user.id
        self._audit(request, actor_id=current_user.id, action="care_plan_intervention_added", entity_type="clinical_care_plan", entity_id=care_plan.id, patient_id=care_plan.patient_id, admission_id=care_plan.admission_id)
        self.db.commit()
        return self._serialize_care_plan(self.repository.get_care_plan(care_plan.id) or care_plan, current_user)

    def add_care_plan_progress(self, care_plan_id: UUID, payload: CarePlanProgressCreate, current_user: User, request: Request) -> CarePlanRead:
        care_plan = self.repository.get_care_plan(care_plan_id)
        if not care_plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care plan not found")
        patient = self._validate_patient(care_plan.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_care_plan", entity_id=care_plan.id)
        progress = ClinicalCarePlanProgress(
            care_plan_id=care_plan.id,
            goal_id=payload.goal_id,
            intervention_id=payload.intervention_id,
            author_id=current_user.id,
            progress_note=payload.progress_note,
            status=payload.status,
        )
        care_plan.last_reassessed_at = datetime.now(timezone.utc)
        care_plan.updated_by_id = current_user.id
        self.db.add(progress)
        self._audit(request, actor_id=current_user.id, action="care_plan_progress_added", entity_type="clinical_care_plan_progress", entity_id=progress.id, patient_id=care_plan.patient_id, admission_id=care_plan.admission_id)
        self.db.commit()
        return self._serialize_care_plan(self.repository.get_care_plan(care_plan.id) or care_plan, current_user)

    def list_care_plans(self, *, current_user: User, **kwargs) -> list[CarePlanRead]:
        return [self._serialize_care_plan(care_plan, current_user) for care_plan in self.repository.list_care_plans(current_user=current_user, **kwargs)]

    def create_discharge_summary(self, payload: DischargeSummaryCreate, current_user: User, request: Request) -> DischargeSummaryRead:
        patient = self._validate_patient(payload.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_discharge_summary")
        self._validate_visit(payload.visit_id, payload.patient_id)
        self._validate_admission(payload.admission_id, payload.patient_id)
        summary = ClinicalDischargeSummary(
            patient_id=payload.patient_id,
            visit_id=payload.visit_id,
            admission_id=payload.admission_id,
            note_id=payload.note_id,
            disposition=_value(payload.disposition),
            summary=payload.summary,
            discharge_instructions=payload.discharge_instructions,
            follow_up_plan=payload.follow_up_plan,
            medication_reconciliation=payload.medication_reconciliation,
            prepared_by_id=current_user.id,
            created_by_id=current_user.id,
            updated_by_id=current_user.id,
        )
        self.db.add(summary)
        self.db.flush()
        self._audit(request, actor_id=current_user.id, action="discharge_summary_created", entity_type="clinical_discharge_summary", entity_id=summary.id, patient_id=summary.patient_id, visit_id=summary.visit_id, admission_id=summary.admission_id, details={"disposition": summary.disposition})
        record_clinical_discharge_planning(self.db, summary=summary, actor_id=current_user.id)
        self.db.commit()
        self.db.refresh(summary)
        return self._serialize_discharge(self.repository.get_discharge_summary(summary.id) or summary, current_user)

    def update_discharge_summary(self, summary_id: UUID, payload: DischargeSummaryUpdate, current_user: User, request: Request) -> DischargeSummaryRead:
        summary = self.repository.get_discharge_summary(summary_id)
        if not summary:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discharge summary not found")
        patient = self._validate_patient(summary.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_discharge_summary", entity_id=summary.id)
        if summary.status != ClinicalNoteStatus.draft.value:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Signed discharge summaries cannot be edited")
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(summary, field, _value(value))
        summary.updated_by_id = current_user.id
        self._audit(request, actor_id=current_user.id, action="discharge_summary_updated", entity_type="clinical_discharge_summary", entity_id=summary.id, patient_id=summary.patient_id, visit_id=summary.visit_id, admission_id=summary.admission_id)
        self.db.commit()
        self.db.refresh(summary)
        return self._serialize_discharge(self.repository.get_discharge_summary(summary.id) or summary, current_user)

    def sign_discharge_summary(self, summary_id: UUID, current_user: User, request: Request) -> DischargeSummaryRead:
        if current_user.role not in {UserRole.admin, UserRole.doctor}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only physicians can sign discharge summaries")
        summary = self.repository.get_discharge_summary(summary_id)
        if not summary:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discharge summary not found")
        patient = self._validate_patient(summary.patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="clinical_discharge_summary", entity_id=summary.id)
        if summary.status != ClinicalNoteStatus.draft.value:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only draft discharge summaries can be signed")
        summary.status = ClinicalNoteStatus.signed.value
        summary.signed_by_id = current_user.id
        summary.signed_at = datetime.now(timezone.utc)
        summary.updated_by_id = current_user.id
        self._audit(request, actor_id=current_user.id, action="discharge_summary_signed", entity_type="clinical_discharge_summary", entity_id=summary.id, patient_id=summary.patient_id, visit_id=summary.visit_id, admission_id=summary.admission_id)
        self.db.commit()
        self.db.refresh(summary)
        return self._serialize_discharge(self.repository.get_discharge_summary(summary.id) or summary, current_user)

    def list_discharge_summaries(self, *, current_user: User, **kwargs) -> list[DischargeSummaryRead]:
        return [self._serialize_discharge(summary, current_user) for summary in self.repository.list_discharge_summaries(current_user=current_user, **kwargs)]

    def patient_chart(self, patient_id: UUID, current_user: User, request: Request) -> ClinicalChartRead:
        patient = self._validate_patient(patient_id)
        self._ensure_patient_scope(patient, current_user, request, entity_type="patient_chart", entity_id=patient.id)
        notes = self.list_notes(skip=0, limit=50, current_user=current_user, patient_id=patient.id)
        orders = self.list_orders(skip=0, limit=50, current_user=current_user, patient_id=patient.id)
        care_plans = self.list_care_plans(skip=0, limit=20, current_user=current_user, patient_id=patient.id)
        discharge_summaries = self.list_discharge_summaries(skip=0, limit=20, current_user=current_user, patient_id=patient.id)
        timeline: list[ClinicalTimelineItem] = []
        for note in notes:
            timeline.append(
                ClinicalTimelineItem(
                    id=note.id,
                    item_type="note",
                    status=note.status,
                    title=note.title,
                    occurred_at=note.updated_at,
                    author_name=note.author.full_name if note.author else None,
                    priority="critical" if note.is_critical else None,
                    metadata={"note_type": note.note_type},
                )
            )
        for order in orders:
            timeline.append(
                ClinicalTimelineItem(
                    id=order.id,
                    item_type="order",
                    status=order.status,
                    title=order.title,
                    occurred_at=order.created_at,
                    author_name=order.ordering_provider.full_name if order.ordering_provider else None,
                    priority=order.priority,
                    metadata={"order_type": order.order_type},
                )
            )
        for care_plan in care_plans:
            timeline.append(
                ClinicalTimelineItem(
                    id=care_plan.id,
                    item_type="care_plan",
                    status=care_plan.status,
                    title=care_plan.title,
                    occurred_at=care_plan.updated_at,
                    metadata={"reassessment": care_plan.next_reassessment_at.isoformat() if care_plan.next_reassessment_at else None},
                )
            )
        timeline.sort(key=lambda item: item.occurred_at, reverse=True)
        return ClinicalChartRead(
            patient=ClinicalPatientRead.model_validate(patient),
            notes=notes,
            orders=orders,
            care_plans=care_plans,
            discharge_summaries=discharge_summaries,
            timeline=timeline[:100],
        )

    def audit_events(self, **kwargs):
        return self.repository.list_audit_events(**kwargs)
