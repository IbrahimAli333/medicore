from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.db.session import get_session_tenant
from app.models.enums import CareSetting, UserRole
from app.models.hospital import UserHospitalMembership
from app.models.patient import Patient
from app.models.user import User
from app.modules.clinical.schemas import ClinicalNoteCreate, ClinicalNoteSign, ClinicalNoteType
from app.modules.clinical.service import ClinicalService
from app.modules.departments.models import Department
from app.modules.emergency.models import EDEncounter
from app.modules.inpatient.models import InpatientAdmission
from app.modules.inpatient.schemas import AdmissionCreate, AdmissionSource, AdmissionStatus
from app.modules.inpatient.service import InpatientService
from app.modules.inventory.models import InventoryItem, InventoryStockLocation
from app.modules.inventory.schemas import InventoryConsume, InventoryMovementType
from app.modules.inventory.service import InventoryService
from app.modules.notifications.service import NotificationService
from app.modules.surgery.models import (
    AnesthesiaEvent,
    ORRoom,
    SurgicalCase,
    SurgicalChecklist,
    SurgicalComplication,
    SurgicalSupplyUsage,
)
from app.modules.surgery.repository import ACTIVE_SURGERY_STATUSES, TERMINAL_SURGERY_STATUSES, SurgeryRepository
from app.modules.surgery.schemas import (
    AnesthesiaEventCreate,
    ORRoomCreate,
    ORRoomStatus,
    ORRoomStatusUpdate,
    ORRoomUpdate,
    OperativeNotePayload,
    PACUDischargePayload,
    PACUStatus,
    PACUStatusUpdate,
    PACUTransferPayload,
    PostOpStatus,
    PreOpStatus,
    SurgeryDashboardRead,
    SurgeryInventoryItemOptionRead,
    SurgeryMetricRead,
    SurgeryOptionsRead,
    SurgerySchedulePayload,
    SurgeryStaffOptionRead,
    SurgeryStockLocationOptionRead,
    SurgicalCaseCancel,
    SurgicalCaseCreate,
    SurgicalCaseEnd,
    SurgicalCaseStart,
    SurgicalCaseStatus,
    SurgicalCaseType,
    SurgicalCaseUpdate,
    SurgicalChecklistUpdate,
    SurgicalComplicationCreate,
    SurgicalPriority,
    SurgicalSupplyUsageCreate,
)
from app.modules.visits.models import Visit
from app.modules.staff.models import StaffModuleAssignment, StaffProfile
from app.services.access_control import (
    can_access_surgical_case,
    deny_access,
    get_access_scope,
    require_active_staff_profile_for_user,
)
from app.services.audit import record_audit_log


def _value(value):
    return value.value if hasattr(value, "value") else value


def _tr(en: str, az: str, ru: str) -> dict[str, str]:
    return {"en": en, "az": az, "ru": ru}


CHECKLIST_FIELDS = (
    "consent_signed",
    "labs_complete",
    "imaging_complete",
    "anesthesia_clearance",
    "blood_availability",
    "allergies_reviewed",
    "medication_holds",
    "npo_confirmed",
)

DIRECT_SURGERY_STATUS_FIELDS = {"status", "pre_op_status", "post_op_status"}

SURGERY_PREOP_ACTION_STATUSES = {
    SurgicalCaseStatus.requested.value,
    SurgicalCaseStatus.scheduled.value,
    SurgicalCaseStatus.pre_op.value,
    SurgicalCaseStatus.patient_arriving.value,
}

SURGERY_INTRAOP_ACTION_STATUSES = {
    SurgicalCaseStatus.in_operation.value,
    SurgicalCaseStatus.closing.value,
}


def reject_direct_surgery_status_update(values: dict[str, Any]) -> None:
    if DIRECT_SURGERY_STATUS_FIELDS.intersection(values):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Use surgery workflow endpoints to change status",
        )


def validate_surgery_case_action_source(current_status: str, allowed_statuses: set[str], action: str) -> None:
    if current_status in TERMINAL_SURGERY_STATUSES:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Cannot {action} a terminal surgical case")
    if current_status not in allowed_statuses:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot {action} surgical case from {current_status}",
        )


class SurgeryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = SurgeryRepository(db)

    def _audit(
        self,
        request: Optional[Request],
        *,
        actor_id: Optional[UUID],
        action: str,
        entity_type: str,
        entity_id: Optional[UUID | str],
        case_id: Optional[UUID] = None,
        patient_id: Optional[UUID] = None,
        department_id: Optional[UUID] = None,
        details: Optional[dict[str, object]] = None,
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
            case_id=case_id,
            patient_id=patient_id,
            department_id=department_id,
            details=details,
        )
        self.db.flush()

    def _generate_case_number(self) -> str:
        today = datetime.now(timezone.utc)
        for _ in range(10):
            case_number = f"OR-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"
            if not self.repository.get_case_by_number(case_number):
                return case_number
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate surgical case number")

    def _validate_patient(self, patient_id: UUID) -> Patient:
        patient = self.db.get(Patient, patient_id)
        if not patient or getattr(patient, "is_deleted", False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        return patient

    def _validate_department(self, department_id: Optional[UUID]) -> Optional[Department]:
        if not department_id:
            return None
        department = self.db.get(Department, department_id)
        if not department or getattr(department, "is_deleted", False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
        return department

    def _default_or_department(self) -> Optional[Department]:
        return self.db.scalar(
            select(Department).where(
                Department.care_setting == CareSetting.operating_room.value,
                Department.is_deleted.is_(False),
                Department.is_active.is_(True),
            )
        )

    def list_options(self) -> SurgeryOptionsRead:
        hospital_id = get_session_tenant(self.db)
        if hospital_id is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Hospital context is required")

        staff_statement = (
            select(User.id, User.full_name, UserHospitalMembership.role)
            .join(StaffProfile, StaffProfile.user_id == User.id)
            .join(
                UserHospitalMembership,
                and_(
                    UserHospitalMembership.user_id == User.id,
                    UserHospitalMembership.hospital_id == StaffProfile.hospital_id,
                ),
            )
            .join(
                StaffModuleAssignment,
                and_(
                    StaffModuleAssignment.staff_profile_id == StaffProfile.id,
                    StaffModuleAssignment.module_key == "surgery",
                    StaffModuleAssignment.is_active.is_(True),
                ),
            )
            .outerjoin(Department, StaffProfile.department_id == Department.id)
            .where(
                StaffProfile.hospital_id == hospital_id,
                User.is_active.is_(True),
                UserHospitalMembership.is_active.is_(True),
                UserHospitalMembership.role.in_({UserRole.doctor, UserRole.nurse}),
                StaffProfile.is_active.is_(True),
                StaffProfile.status == "active",
                or_(
                    StaffProfile.care_setting == CareSetting.operating_room.value,
                    Department.care_setting == CareSetting.operating_room.value,
                ),
            )
            .order_by(User.full_name)
            .limit(200)
        )
        staff_rows = self.db.execute(staff_statement).all()
        items = list(
            self.db.scalars(
                select(InventoryItem)
                .where(InventoryItem.is_active.is_(True))
                .order_by(InventoryItem.name)
                .limit(200)
            ).all()
        )
        locations = list(
            self.db.scalars(
                select(InventoryStockLocation)
                .where(
                    InventoryStockLocation.is_active.is_(True),
                    InventoryStockLocation.care_setting == CareSetting.operating_room.value,
                )
                .order_by(InventoryStockLocation.name)
                .limit(200)
            ).all()
        )
        return SurgeryOptionsRead(
            staff=[
                SurgeryStaffOptionRead(
                    id=user_id,
                    full_name=full_name,
                    role=role.value if hasattr(role, "value") else str(role),
                )
                for user_id, full_name, role in staff_rows
            ],
            inventory_items=[
                SurgeryInventoryItemOptionRead(id=item.id, item_code=item.item_code, name=item.name)
                for item in items
            ],
            stock_locations=[
                SurgeryStockLocationOptionRead(id=location.id, name=location.name, code=location.code)
                for location in locations
            ],
        )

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

    def _validate_ed_encounter(self, encounter_id: Optional[UUID], patient_id: UUID) -> Optional[EDEncounter]:
        if not encounter_id:
            return None
        encounter = self.db.get(EDEncounter, encounter_id)
        if not encounter:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ED encounter not found")
        if encounter.patient_id != patient_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="ED encounter does not belong to this patient")
        return encounter

    def _validate_stock_location(self, location_id: Optional[UUID]) -> Optional[InventoryStockLocation]:
        if not location_id:
            return None
        location = self.db.get(InventoryStockLocation, location_id)
        if not location:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stock location not found")
        return location

    def _validate_user(self, user_id: Optional[UUID], label: str, roles: Optional[set[UserRole]] = None) -> Optional[User]:
        if not user_id:
            return None
        user = self.db.get(User, user_id)
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
        require_active_staff_profile_for_user(self.db, user_id, label=label, roles=roles)
        return user

    def _get_scoped_case(self, case_id: UUID, current_user: User, request: Optional[Request]) -> SurgicalCase:
        case = self.repository.get_case(case_id)
        if not case:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Surgical case not found")
        if not can_access_surgical_case(self.db, current_user, case):
            deny_access(
                self.db,
                current_user,
                request,
                reason="surgical_case_scope_denied",
                entity_type="surgical_case",
                entity_id=case.id,
            )
        return case

    def _emit_surgery_event(
        self,
        *,
        event_type: str,
        priority: str,
        title: dict[str, str],
        message: dict[str, str],
        case: Optional[SurgicalCase],
        actor_id: Optional[UUID],
        target_user_id: Optional[UUID] = None,
        target_roles: Optional[list[UserRole]] = None,
        dedupe_key: Optional[str] = None,
        metadata_json: Optional[dict[str, Any]] = None,
    ) -> None:
        service = NotificationService(self.db)
        patient_id = case.patient_id if case else None
        department_id = case.department_id if case else None
        source_entity_id = case.id if case else None
        service.safe_emit_activity(
            event_type=event_type,
            priority=priority,
            category="clinical",
            source_module="surgery",
            source_entity_type="surgical_case" if case else "or_board",
            source_entity_id=source_entity_id,
            title_i18n=title,
            description_i18n=message,
            actor_id=actor_id,
            patient_id=patient_id,
            department_id=department_id,
            metadata_json=metadata_json,
        )
        service.safe_emit_notification(
            event_type=event_type,
            priority=priority,
            category="clinical",
            source_module="surgery",
            source_entity_type="surgical_case" if case else "or_board",
            source_entity_id=source_entity_id,
            title_i18n=title,
            message_i18n=message,
            patient_id=patient_id,
            department_id=department_id,
            target_user_id=target_user_id,
            target_department_id=department_id,
            target_roles=target_roles or [UserRole.doctor, UserRole.nurse, UserRole.department_manager],
            created_by_id=actor_id,
            dedupe_key=dedupe_key,
            metadata_json=metadata_json,
        )

    def _case_end_time(self, start_at: datetime, duration_minutes: int, turnover_minutes: int) -> datetime:
        return start_at + timedelta(minutes=duration_minutes + turnover_minutes)

    def _team_user_ids(self, values: dict[str, Any], case: Optional[SurgicalCase] = None) -> list[UUID]:
        ids: list[UUID] = []
        for field in (
            "surgeon_id",
            "assistant_surgeon_id",
            "anesthesiologist_id",
            "scrub_nurse_id",
            "circulating_nurse_id",
            "or_technician_id",
        ):
            value = values.get(field)
            if value is None and case is not None:
                value = getattr(case, field)
            if value and value not in ids:
                ids.append(value)
        return ids

    def _validate_team(self, values: dict[str, Any]) -> None:
        self._validate_user(values.get("surgeon_id"), "Surgeon", {UserRole.doctor})
        self._validate_user(values.get("assistant_surgeon_id"), "Assistant surgeon", {UserRole.doctor})
        self._validate_user(values.get("anesthesiologist_id"), "Anesthesiologist", {UserRole.doctor})
        self._validate_user(values.get("scrub_nurse_id"), "Scrub nurse", {UserRole.nurse})
        self._validate_user(values.get("circulating_nurse_id"), "Circulating nurse", {UserRole.nurse})
        self._validate_user(values.get("or_technician_id"), "OR technician", {UserRole.nurse, UserRole.doctor})

    def _ensure_no_conflicts(self, case: SurgicalCase, values: dict[str, Any]) -> None:
        room_id = values.get("room_id", case.room_id)
        start_at = values.get("scheduled_start_at", case.scheduled_start_at)
        duration = values.get("estimated_duration_minutes", case.estimated_duration_minutes)
        turnover = values.get("turnover_minutes", case.turnover_minutes)
        if not room_id or not start_at:
            return
        end_at = self._case_end_time(start_at, duration, turnover)
        conflicts = self.repository.conflicts(
            case_id=case.id,
            room_id=room_id,
            start_at=start_at,
            end_at=end_at,
            team_user_ids=self._team_user_ids(values, case),
        )
        if conflicts:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"message": "Surgery schedule conflict", "conflicts": conflicts},
            )

    def _ensure_checklist(self, case: SurgicalCase) -> SurgicalChecklist:
        if case.checklist:
            return case.checklist
        checklist = SurgicalChecklist(case_id=case.id)
        self.db.add(checklist)
        self.db.flush()
        case.checklist = checklist
        return checklist

    def _update_preop_status_from_checklist(self, case: SurgicalCase) -> list[str]:
        checklist = self._ensure_checklist(case)
        missing = [field for field in CHECKLIST_FIELDS if not getattr(checklist, field)]
        if missing:
            case.pre_op_status = PreOpStatus.incomplete.value
        else:
            case.pre_op_status = PreOpStatus.ready.value
            checklist.completed_at = checklist.completed_at or datetime.now(timezone.utc)
        return missing

    def list_rooms(self, **kwargs) -> list[ORRoom]:
        return self.repository.list_rooms(**kwargs)

    def create_room(self, payload: ORRoomCreate, actor_id: UUID, request: Request) -> ORRoom:
        self._validate_department(payload.department_id)
        self._validate_stock_location(payload.stock_location_id)
        if self.repository.get_room_by_number(payload.department_id, payload.room_number):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="OR room already exists in this department")
        values = {key: _value(value) for key, value in payload.model_dump().items()}
        values["room_number"] = payload.room_number.upper()
        room = ORRoom(**values, created_by_id=actor_id, updated_by_id=actor_id)
        self.db.add(room)
        self.db.commit()
        self.db.refresh(room)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_or_room",
            entity_type="or_room",
            entity_id=room.id,
            department_id=room.department_id,
            details={"room_number": room.room_number, "room_type": room.room_type},
        )
        return self.repository.get_room(room.id) or room

    def update_room(self, room_id: UUID, payload: ORRoomUpdate, actor_id: UUID, request: Request) -> ORRoom:
        room = self.repository.get_room(room_id)
        if not room:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OR room not found")
        values = payload.model_dump(exclude_unset=True)
        if "department_id" in values:
            self._validate_department(values["department_id"])
        if "stock_location_id" in values:
            self._validate_stock_location(values["stock_location_id"])
        if "room_number" in values and values["room_number"]:
            existing = self.repository.get_room_by_number(values.get("department_id", room.department_id), values["room_number"])
            if existing and existing.id != room.id:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="OR room already exists in this department")
            values["room_number"] = values["room_number"].upper()
        for field, value in values.items():
            setattr(room, field, _value(value))
        room.updated_by_id = actor_id
        self.db.add(room)
        self.db.commit()
        self.db.refresh(room)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_or_room",
            entity_type="or_room",
            entity_id=room.id,
            department_id=room.department_id,
            details={"room_number": room.room_number, "status": room.status},
        )
        return self.repository.get_room(room.id) or room

    def update_room_status(self, room_id: UUID, payload: ORRoomStatusUpdate, actor_id: UUID, request: Request) -> ORRoom:
        room = self.repository.get_room(room_id)
        if not room:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OR room not found")
        room.status = payload.status.value
        room.out_of_service_reason = payload.out_of_service_reason
        room.notes = payload.notes or room.notes
        room.updated_by_id = actor_id
        self.db.add(room)
        self.db.commit()
        self.db.refresh(room)
        if payload.status == ORRoomStatus.available:
            self._emit_surgery_event(
                event_type="surgery.or_cleaning_complete",
                priority="info",
                title=_tr("OR cleaning complete", "OR temizliyi tamamlandi", "Уборка операционной завершена"),
                message=_tr(
                    f"{room.room_number} is available.",
                    f"{room.room_number} hazirdir.",
                    f"{room.room_number} доступна.",
                ),
                case=None,
                actor_id=actor_id,
                metadata_json={"room_id": str(room.id)},
            )
        self._audit(
            request,
            actor_id=actor_id,
            action="update_or_room_status",
            entity_type="or_room",
            entity_id=room.id,
            department_id=room.department_id,
            details={"status": room.status},
        )
        return self.repository.get_room(room.id) or room

    def create_case(self, payload: SurgicalCaseCreate, current_user: User, request: Request) -> SurgicalCase:
        patient = self._validate_patient(payload.patient_id)
        visit = self._validate_visit(payload.visit_id, patient.id)
        admission = self._validate_admission(payload.admission_id, patient.id)
        ed_encounter = self._validate_ed_encounter(payload.ed_encounter_id, patient.id)
        department = self._validate_department(payload.department_id) or self._default_or_department()
        if payload.room_id and not self.repository.get_room(payload.room_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OR room not found")
        values = {key: _value(value) for key, value in payload.model_dump().items()}
        self._validate_team(values)
        case = SurgicalCase(
            case_number=self._generate_case_number(),
            patient_id=patient.id,
            visit_id=visit.id if visit else None,
            admission_id=admission.id if admission else None,
            ed_encounter_id=ed_encounter.id if ed_encounter else None,
            department_id=department.id if department else None,
            room_id=payload.room_id,
            case_type=payload.case_type.value,
            procedure_type=payload.procedure_type,
            surgical_specialty=payload.surgical_specialty,
            priority=payload.priority.value,
            diagnosis=payload.diagnosis,
            status=SurgicalCaseStatus.requested.value,
            scheduled_start_at=payload.scheduled_start_at,
            estimated_duration_minutes=payload.estimated_duration_minutes,
            turnover_minutes=payload.turnover_minutes,
            surgeon_id=payload.surgeon_id,
            assistant_surgeon_id=payload.assistant_surgeon_id,
            anesthesiologist_id=payload.anesthesiologist_id,
            scrub_nurse_id=payload.scrub_nurse_id,
            circulating_nurse_id=payload.circulating_nurse_id,
            or_technician_id=payload.or_technician_id,
            metadata_json=payload.metadata_json,
            created_by_id=current_user.id,
            updated_by_id=current_user.id,
        )
        if payload.scheduled_start_at:
            self._ensure_no_conflicts(case, values)
            case.scheduled_end_at = self._case_end_time(payload.scheduled_start_at, payload.estimated_duration_minutes, payload.turnover_minutes)
            case.status = SurgicalCaseStatus.scheduled.value
        if payload.case_type == SurgicalCaseType.emergency and payload.priority == SurgicalPriority.routine:
            case.priority = SurgicalPriority.emergent.value
        self.db.add(case)
        self.db.flush()
        self._ensure_checklist(case)
        self.db.commit()
        case = self.repository.get_case(case.id) or case
        self._audit(
            request,
            actor_id=current_user.id,
            action="create_surgical_case",
            entity_type="surgical_case",
            entity_id=case.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"case_type": case.case_type, "priority": case.priority, "status": case.status},
        )
        if case.case_type == SurgicalCaseType.emergency.value or case.priority in {"emergent", "stat"}:
            self._emit_emergency_surgery(case, current_user.id)
        return case

    def update_case(self, case_id: UUID, payload: SurgicalCaseUpdate, current_user: User, request: Request) -> SurgicalCase:
        case = self._get_scoped_case(case_id, current_user, request)
        values = payload.model_dump(exclude_unset=True)
        reject_direct_surgery_status_update(values)
        if "visit_id" in values:
            self._validate_visit(values["visit_id"], case.patient_id)
        if "admission_id" in values:
            self._validate_admission(values["admission_id"], case.patient_id)
        if "ed_encounter_id" in values:
            self._validate_ed_encounter(values["ed_encounter_id"], case.patient_id)
        if "department_id" in values:
            self._validate_department(values["department_id"])
        if "room_id" in values and values["room_id"] and not self.repository.get_room(values["room_id"]):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OR room not found")
        self._validate_team(values)
        if any(
            key in values
            for key in (
                "room_id",
                "scheduled_start_at",
                "estimated_duration_minutes",
                "turnover_minutes",
                "surgeon_id",
                "assistant_surgeon_id",
                "anesthesiologist_id",
                "scrub_nurse_id",
                "circulating_nurse_id",
                "or_technician_id",
            )
        ):
            self._ensure_no_conflicts(case, values)
        for field, value in values.items():
            setattr(case, field, _value(value))
        if case.scheduled_start_at:
            case.scheduled_end_at = self._case_end_time(case.scheduled_start_at, case.estimated_duration_minutes, case.turnover_minutes)
            if case.status == SurgicalCaseStatus.requested.value:
                case.status = SurgicalCaseStatus.scheduled.value
        case.updated_by_id = current_user.id
        self.db.add(case)
        self.db.commit()
        case = self.repository.get_case(case.id) or case
        self._audit(
            request,
            actor_id=current_user.id,
            action="update_surgical_case",
            entity_type="surgical_case",
            entity_id=case.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"status": case.status, "priority": case.priority},
        )
        return case

    def schedule_case(self, case_id: UUID, payload: SurgerySchedulePayload, current_user: User, request: Request) -> SurgicalCase:
        case = self._get_scoped_case(case_id, current_user, request)
        validate_surgery_case_action_source(case.status, SURGERY_PREOP_ACTION_STATUSES, "schedule")
        room = self.repository.get_room(payload.room_id)
        if not room:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OR room not found")
        if room.status == ORRoomStatus.out_of_service.value:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="OR room is out of service")
        values = {key: _value(value) for key, value in payload.model_dump(exclude_unset=True).items()}
        if "turnover_minutes" not in values or values["turnover_minutes"] is None:
            values["turnover_minutes"] = room.turnover_minutes
        self._validate_team(values)
        self._ensure_no_conflicts(case, values)
        for field, value in values.items():
            setattr(case, field, value)
        case.status = SurgicalCaseStatus.scheduled.value
        case.scheduled_end_at = self._case_end_time(case.scheduled_start_at, case.estimated_duration_minutes, case.turnover_minutes)
        case.updated_by_id = current_user.id
        self.db.add(case)
        self.db.commit()
        case = self.repository.get_case(case.id) or case
        self._audit(
            request,
            actor_id=current_user.id,
            action="schedule_surgical_case",
            entity_type="surgical_case",
            entity_id=case.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"room_id": str(case.room_id), "scheduled_start_at": case.scheduled_start_at.isoformat()},
        )
        return case

    def update_checklist(self, case_id: UUID, payload: SurgicalChecklistUpdate, current_user: User, request: Request) -> SurgicalCase:
        case = self._get_scoped_case(case_id, current_user, request)
        validate_surgery_case_action_source(case.status, SURGERY_PREOP_ACTION_STATUSES, "update checklist for")
        checklist = self._ensure_checklist(case)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(checklist, field, value)
        checklist.updated_by_id = current_user.id
        missing = self._update_preop_status_from_checklist(case)
        if not missing:
            checklist.completed_by_id = current_user.id
            checklist.completed_at = checklist.completed_at or datetime.now(timezone.utc)
        case.updated_by_id = current_user.id
        self.db.add_all([case, checklist])
        self.db.commit()
        case = self.repository.get_case(case.id) or case
        if missing and case.status in {"scheduled", "pre_op", "patient_arriving"}:
            self._emit_missing_checklist(case, missing, current_user.id)
        self._audit(
            request,
            actor_id=current_user.id,
            action="update_surgical_checklist",
            entity_type="surgical_checklist",
            entity_id=checklist.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"missing": missing, "pre_op_status": case.pre_op_status},
        )
        return case

    def start_case(self, case_id: UUID, payload: SurgicalCaseStart, current_user: User, request: Request) -> SurgicalCase:
        case = self._get_scoped_case(case_id, current_user, request)
        validate_surgery_case_action_source(case.status, SURGERY_PREOP_ACTION_STATUSES, "start")
        if case.status == SurgicalCaseStatus.requested.value and case.case_type != SurgicalCaseType.emergency.value and case.priority not in {"emergent", "stat"}:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Elective surgical cases must be scheduled before start")
        missing = self._update_preop_status_from_checklist(case)
        if missing and case.case_type != SurgicalCaseType.emergency.value and case.priority not in {"emergent", "stat"}:
            case.pre_op_status = PreOpStatus.blocked.value
            self.db.add(case)
            self.db.commit()
            self._emit_missing_checklist(case, missing, current_user.id)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"message": "Pre-op checklist is incomplete", "missing": missing},
            )
        now = datetime.now(timezone.utc)
        case.status = SurgicalCaseStatus.in_operation.value
        case.pre_op_status = PreOpStatus.ready.value if not missing else PreOpStatus.incomplete.value
        case.procedure_start_at = payload.procedure_start_at or now
        case.patient_arrival_at = case.patient_arrival_at or now
        case.intra_op_notes = payload.notes or case.intra_op_notes
        case.updated_by_id = current_user.id
        if case.room_id:
            room = self.db.get(ORRoom, case.room_id)
            if room:
                room.status = ORRoomStatus.in_operation.value
                room.updated_by_id = current_user.id
                self.db.add(room)
        self.db.add(case)
        self.db.commit()
        case = self.repository.get_case(case.id) or case
        self._emit_delay_if_needed(case, current_user.id)
        self._audit(
            request,
            actor_id=current_user.id,
            action="start_surgical_case",
            entity_type="surgical_case",
            entity_id=case.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"procedure_start_at": case.procedure_start_at.isoformat()},
        )
        return case

    def end_case(self, case_id: UUID, payload: SurgicalCaseEnd, current_user: User, request: Request) -> SurgicalCase:
        case = self._get_scoped_case(case_id, current_user, request)
        validate_surgery_case_action_source(case.status, SURGERY_INTRAOP_ACTION_STATUSES, "end")
        now = datetime.now(timezone.utc)
        case.procedure_end_at = payload.procedure_end_at or now
        case.intra_op_notes = payload.intra_op_notes or case.intra_op_notes
        case.procedure_summary = payload.procedure_summary or case.procedure_summary
        case.anesthesia_notes = payload.anesthesia_notes or case.anesthesia_notes
        case.post_op_instructions = payload.post_op_instructions or case.post_op_instructions
        case.status = SurgicalCaseStatus.pacu.value if payload.send_to_pacu else SurgicalCaseStatus.completed.value
        case.post_op_status = PostOpStatus.pacu.value if payload.send_to_pacu else PostOpStatus.completed.value
        if payload.send_to_pacu:
            case.pacu_bay = payload.pacu_bay or case.pacu_bay
            case.pacu_status = PACUStatus.recovering.value
            case.pacu_assigned_at = case.pacu_assigned_at or now
        else:
            case.closed_at = now
        case.updated_by_id = current_user.id
        if case.room_id:
            room = self.db.get(ORRoom, case.room_id)
            if room:
                room.status = ORRoomStatus.closing.value if payload.send_to_pacu else ORRoomStatus.cleaning.value
                room.updated_by_id = current_user.id
                self.db.add(room)
        self.db.add(case)
        self.db.commit()
        case = self.repository.get_case(case.id) or case
        if payload.send_to_pacu:
            self._emit_surgery_event(
                event_type="surgery.pacu_transfer",
                priority="info",
                title=_tr("PACU transfer", "PACU transferi", "Перевод в ПАРП"),
                message=_tr(
                    f"{case.case_number} moved to PACU.",
                    f"{case.case_number} PACU-ya kecirildi.",
                    f"{case.case_number} переведен в ПАРП.",
                ),
                case=case,
                actor_id=current_user.id,
            )
        self._audit(
            request,
            actor_id=current_user.id,
            action="end_surgical_case",
            entity_type="surgical_case",
            entity_id=case.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"procedure_end_at": case.procedure_end_at.isoformat(), "status": case.status},
        )
        return case

    def cancel_case(self, case_id: UUID, payload: SurgicalCaseCancel, current_user: User, request: Request) -> SurgicalCase:
        case = self._get_scoped_case(case_id, current_user, request)
        validate_surgery_case_action_source(case.status, ACTIVE_SURGERY_STATUSES, "cancel")
        now = datetime.now(timezone.utc)
        case.status = SurgicalCaseStatus.cancelled.value
        case.cancellation_reason = payload.cancellation_reason
        case.cancelled_at = now
        case.closed_at = now
        case.updated_by_id = current_user.id
        if case.room_id:
            room = self.db.get(ORRoom, case.room_id)
            if room and room.status != ORRoomStatus.out_of_service.value:
                room.status = ORRoomStatus.cleaning.value
                room.updated_by_id = current_user.id
                self.db.add(room)
        self.db.add(case)
        self.db.commit()
        case = self.repository.get_case(case.id) or case
        self._emit_surgery_event(
            event_type="surgery.cancelled",
            priority="warning",
            title=_tr("Surgery cancelled", "Emeliyyat legv edildi", "Операция отменена"),
            message=_tr(
                f"{case.case_number} cancelled: {payload.cancellation_reason}",
                f"{case.case_number} legv edildi: {payload.cancellation_reason}",
                f"{case.case_number} отменена: {payload.cancellation_reason}",
            ),
            case=case,
            actor_id=current_user.id,
        )
        self._audit(
            request,
            actor_id=current_user.id,
            action="cancel_surgical_case",
            entity_type="surgical_case",
            entity_id=case.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"reason": payload.cancellation_reason},
        )
        return case

    def transfer_to_pacu(self, case_id: UUID, payload: PACUTransferPayload, current_user: User, request: Request) -> SurgicalCase:
        case = self._get_scoped_case(case_id, current_user, request)
        validate_surgery_case_action_source(case.status, SURGERY_INTRAOP_ACTION_STATUSES, "transfer to PACU")
        now = datetime.now(timezone.utc)
        case.status = SurgicalCaseStatus.pacu.value
        case.post_op_status = PostOpStatus.pacu.value
        case.pacu_bay = payload.pacu_bay
        case.pacu_status = payload.recovery_status.value
        case.pacu_assigned_at = case.pacu_assigned_at or now
        case.post_op_instructions = payload.notes or case.post_op_instructions
        case.updated_by_id = current_user.id
        if case.room_id:
            room = self.db.get(ORRoom, case.room_id)
            if room:
                room.status = ORRoomStatus.cleaning.value
                room.updated_by_id = current_user.id
                self.db.add(room)
        self.db.add(case)
        self.db.commit()
        case = self.repository.get_case(case.id) or case
        self._emit_surgery_event(
            event_type="surgery.pacu_transfer",
            priority="info",
            title=_tr("PACU transfer", "PACU transferi", "Перевод в ПАРП"),
            message=_tr(f"{case.case_number} assigned to {case.pacu_bay}.", f"{case.case_number} {case.pacu_bay} bolmesine verildi.", f"{case.case_number} назначен в {case.pacu_bay}."),
            case=case,
            actor_id=current_user.id,
        )
        self._audit(
            request,
            actor_id=current_user.id,
            action="transfer_surgical_case_to_pacu",
            entity_type="surgical_case",
            entity_id=case.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"pacu_bay": case.pacu_bay, "pacu_status": case.pacu_status},
        )
        return case

    def update_pacu_status(self, case_id: UUID, payload: PACUStatusUpdate, current_user: User, request: Request) -> SurgicalCase:
        case = self._get_scoped_case(case_id, current_user, request)
        validate_surgery_case_action_source(case.status, {SurgicalCaseStatus.pacu.value}, "update PACU status for")
        case.pacu_status = payload.pacu_status.value
        case.post_op_instructions = payload.notes or case.post_op_instructions
        case.updated_by_id = current_user.id
        self.db.add(case)
        self.db.commit()
        case = self.repository.get_case(case.id) or case
        self._audit(
            request,
            actor_id=current_user.id,
            action="update_pacu_status",
            entity_type="surgical_case",
            entity_id=case.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"pacu_status": case.pacu_status},
        )
        return case

    def discharge_from_pacu(self, case_id: UUID, payload: PACUDischargePayload, current_user: User, request: Request) -> SurgicalCase:
        case = self._get_scoped_case(case_id, current_user, request)
        validate_surgery_case_action_source(case.status, {SurgicalCaseStatus.pacu.value}, "discharge from PACU")
        now = datetime.now(timezone.utc)
        if payload.destination_department_id:
            self._validate_department(payload.destination_department_id)
        admission = None
        if payload.create_inpatient_admission:
            admission = self._create_inpatient_admission(case, payload, current_user, request)
            case.inpatient_admission_id = admission.id
            case.transferred_to_inpatient_at = now
            case.post_op_status = PostOpStatus.inpatient_transfer.value
            case.pacu_status = PACUStatus.transferred_inpatient.value
        else:
            case.post_op_status = PostOpStatus.discharged.value
            case.pacu_status = PACUStatus.discharged.value
        case.status = SurgicalCaseStatus.completed.value
        case.pacu_discharged_at = now
        case.closed_at = now
        case.destination_department_id = payload.destination_department_id
        case.destination = payload.destination
        case.post_op_instructions = payload.post_op_instructions or case.post_op_instructions
        case.updated_by_id = current_user.id
        self.db.add(case)
        self.db.flush()
        case = self.repository.get_case(case.id) or case
        self._emit_surgery_event(
            event_type="surgery.pacu_discharge",
            priority="info",
            title=_tr("PACU discharge", "PACU cixisi", "Выписка из ПАРП"),
            message=_tr(
                f"{case.case_number} discharged from PACU.",
                f"{case.case_number} PACU-dan cixarildi.",
                f"{case.case_number} выписан из ПАРП.",
            ),
            case=case,
            actor_id=current_user.id,
            metadata_json={"admission_id": str(admission.id) if admission else None},
        )
        self._audit(
            request,
            actor_id=current_user.id,
            action="discharge_surgical_case_from_pacu",
            entity_type="surgical_case",
            entity_id=case.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"destination": payload.destination, "inpatient_admission_id": str(admission.id) if admission else None},
        )
        return case

    def _create_inpatient_admission(
        self,
        case: SurgicalCase,
        payload: PACUDischargePayload,
        current_user: User,
        request: Request,
    ) -> InpatientAdmission:
        if case.inpatient_admission_id:
            admission = self.db.get(InpatientAdmission, case.inpatient_admission_id)
            if admission:
                return admission
        physician_id = payload.attending_physician_id or case.surgeon_id
        if not physician_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Attending physician is required for admission")
        self._validate_user(physician_id, "Attending physician", {UserRole.doctor})
        if payload.primary_nurse_id:
            self._validate_user(payload.primary_nurse_id, "Primary nurse", {UserRole.nurse})
        admission_payload = AdmissionCreate(
            patient_id=case.patient_id,
            visit_id=case.visit_id,
            department_id=payload.destination_department_id or case.department_id,
            current_bed_id=payload.inpatient_bed_id,
            attending_physician_id=physician_id,
            primary_nurse_id=payload.primary_nurse_id,
            admission_reason=payload.post_op_instructions or case.diagnosis,
            admission_source=AdmissionSource.surgery,
            status=AdmissionStatus.pending,
            isolation_required=False,
            is_icu=(payload.destination or "").lower() == "icu",
            metadata_json={"source_surgical_case_id": str(case.id), "surgical_case_number": case.case_number},
        )
        return InpatientService(self.db).create_admission(admission_payload, current_user, request)

    def consume_supply(self, case_id: UUID, payload: SurgicalSupplyUsageCreate, current_user: User, request: Request) -> SurgicalSupplyUsage:
        case = self._get_scoped_case(case_id, current_user, request)
        location_id = payload.location_id
        if not location_id and case.room and case.room.stock_location_id:
            location_id = case.room.stock_location_id
        inventory_payload = InventoryConsume(
            item_id=payload.item_id,
            quantity=payload.quantity,
            department_id=case.department_id,
            location_id=location_id,
            stock_lot_id=payload.stock_lot_id,
            movement_type=InventoryMovementType.consume,
            reference_type="surgical_case",
            reference_id=str(case.id),
            reason=payload.reason,
            notes=payload.notes,
        )
        movements = InventoryService(self.db).consume_inpatient_ward_stock(inventory_payload, actor_id=current_user.id, request=request)
        usage = SurgicalSupplyUsage(
            case_id=case.id,
            patient_id=case.patient_id,
            item_id=payload.item_id,
            quantity=payload.quantity,
            location_id=location_id or (movements[0].location_id if movements else None),
            stock_lot_id=payload.stock_lot_id or (movements[0].stock_lot_id if movements else None),
            movement_ids=[str(movement.id) for movement in movements],
            surgical_kit_code=payload.surgical_kit_code,
            is_implant=payload.is_implant,
            implant_name=payload.implant_name,
            implant_serial_number=payload.implant_serial_number,
            implant_lot_number=payload.implant_lot_number,
            implant_manufacturer=payload.implant_manufacturer,
            device_issue=payload.device_issue,
            reason=payload.reason,
            notes=payload.notes,
            used_by_id=current_user.id,
        )
        self.db.add(usage)
        self.db.commit()
        self.db.refresh(usage)
        if payload.device_issue:
            self._emit_surgery_event(
                event_type="surgery.implant_device_issue",
                priority="critical",
                title=_tr("Implant/device issue", "Implant/cihaz problemi", "Проблема импланта/устройства"),
                message=_tr(
                    f"{case.case_number}: {payload.device_issue}",
                    f"{case.case_number}: {payload.device_issue}",
                    f"{case.case_number}: {payload.device_issue}",
                ),
                case=case,
                actor_id=current_user.id,
                metadata_json={"usage_id": str(usage.id), "item_id": str(payload.item_id)},
            )
        self._audit(
            request,
            actor_id=current_user.id,
            action="consume_surgical_supply",
            entity_type="surgical_supply_usage",
            entity_id=usage.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"item_id": str(payload.item_id), "quantity": str(payload.quantity), "movement_ids": usage.movement_ids},
        )
        return usage

    def add_anesthesia_event(self, case_id: UUID, payload: AnesthesiaEventCreate, current_user: User, request: Request) -> AnesthesiaEvent:
        case = self._get_scoped_case(case_id, current_user, request)
        event = AnesthesiaEvent(
            case_id=case.id,
            event_type=payload.event_type,
            event_time=payload.event_time or datetime.now(timezone.utc),
            medication=payload.medication,
            notes=payload.notes,
            vitals_json=payload.vitals_json,
            recorded_by_id=current_user.id,
        )
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)
        self._audit(
            request,
            actor_id=current_user.id,
            action="record_anesthesia_event",
            entity_type="anesthesia_event",
            entity_id=event.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"event_type": event.event_type},
        )
        return event

    def add_complication(self, case_id: UUID, payload: SurgicalComplicationCreate, current_user: User, request: Request) -> SurgicalComplication:
        case = self._get_scoped_case(case_id, current_user, request)
        complication = SurgicalComplication(
            case_id=case.id,
            complication_type=payload.complication_type,
            severity=payload.severity.value,
            description=payload.description,
            occurred_at=payload.occurred_at or datetime.now(timezone.utc),
            resolved=payload.resolved,
            resolution_notes=payload.resolution_notes,
            recorded_by_id=current_user.id,
        )
        self.db.add(complication)
        self.db.commit()
        self.db.refresh(complication)
        if complication.severity in {"major", "critical"}:
            self._emit_surgery_event(
                event_type="surgery.complication",
                priority="critical" if complication.severity == "critical" else "warning",
                title=_tr("Surgical complication", "Cerrahi agirlasma", "Хирургическое осложнение"),
                message=_tr(
                    f"{case.case_number}: {complication.complication_type}.",
                    f"{case.case_number}: {complication.complication_type}.",
                    f"{case.case_number}: {complication.complication_type}.",
                ),
                case=case,
                actor_id=current_user.id,
                metadata_json={"severity": complication.severity},
            )
        self._audit(
            request,
            actor_id=current_user.id,
            action="record_surgical_complication",
            entity_type="surgical_complication",
            entity_id=complication.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"severity": complication.severity, "type": complication.complication_type},
        )
        return complication

    def create_operative_note(self, case_id: UUID, payload: OperativeNotePayload, current_user: User, request: Request):
        case = self._get_scoped_case(case_id, current_user, request)
        body_parts = [
            payload.body,
            f"Procedure summary: {payload.procedure_summary}" if payload.procedure_summary else None,
            f"Anesthesia notes: {payload.anesthesia_notes}" if payload.anesthesia_notes else None,
        ]
        note = ClinicalService(self.db).create_note(
            ClinicalNoteCreate(
                patient_id=case.patient_id,
                visit_id=case.visit_id,
                admission_id=case.admission_id or case.inpatient_admission_id,
                note_type=ClinicalNoteType.operative_procedure,
                title=payload.title or f"Operative note {case.case_number}",
                body="\n\n".join(part for part in body_parts if part),
                references={"surgical_case_id": str(case.id), "case_number": case.case_number},
                metadata={"source_module": "surgery", "procedure_type": case.procedure_type},
            ),
            current_user,
            request,
        )
        if payload.sign_immediately:
            note = ClinicalService(self.db).sign_note(note.id, ClinicalNoteSign(attestation="Signed from OR workflow."), current_user, request)
        self._audit(
            request,
            actor_id=current_user.id,
            action="create_operative_note",
            entity_type="clinical_note",
            entity_id=note.id,
            case_id=case.id,
            patient_id=case.patient_id,
            department_id=case.department_id,
            details={"note_number": note.note_number},
        )
        return note

    def dashboard(self, current_user: User, request: Request, department_id: Optional[UUID] = None) -> SurgeryDashboardRead:
        if department_id:
            self._validate_department(department_id)
        active_cases = self.repository.active_cases(current_user=current_user, department_id=department_id)
        today_cases = self.repository.scheduled_today(current_user=current_user, department_id=department_id)
        rooms = self.repository.list_rooms(skip=0, limit=500, department_id=department_id, status_filter=None, room_type=None, available_only=False)
        metrics = self.repository.dashboard_metrics(active_cases, today_cases, rooms)
        delayed_cases = [case for case in active_cases if getattr(case, "timer_summary", None) and case.timer_summary.delay_minutes > 15]
        pacu_queue = [case for case in active_cases if case.status == SurgicalCaseStatus.pacu.value]
        for case in delayed_cases[:10]:
            self._emit_delay_if_needed(case, current_user.id)
        role_board = self._role_board(current_user)
        self._audit(
            request,
            actor_id=current_user.id,
            action="view_surgery_dashboard",
            entity_type="surgery_dashboard",
            entity_id="dashboard",
            department_id=department_id,
            details={"role_board": role_board, "active_cases": metrics["active_cases"]},
        )
        return SurgeryDashboardRead(
            generated_at=datetime.now(timezone.utc),
            role_board=role_board,
            metrics=SurgeryMetricRead(**metrics),
            rooms=rooms,
            scheduled_cases=today_cases[:25],
            active_cases=active_cases[:25],
            pacu_queue=pacu_queue[:25],
            delayed_cases=delayed_cases[:25],
        )

    def _role_board(self, current_user: User) -> str:
        if current_user.role == UserRole.doctor:
            title = (current_user.staff_profile.title or "").lower() if current_user.staff_profile else ""
            if "anesth" in title:
                return "anesthesia_board"
            return "surgeon_board"
        if current_user.role == UserRole.nurse:
            title = (current_user.staff_profile.title or "").lower() if current_user.staff_profile else ""
            if "charge" in title:
                return "or_charge_nurse"
            return "or_nurse"
        if current_user.role == UserRole.department_manager:
            return "or_operations"
        if current_user.role == UserRole.inventory_manager:
            return "or_inventory"
        return "or_operations"

    def _emit_emergency_surgery(self, case: SurgicalCase, actor_id: Optional[UUID]) -> None:
        self._emit_surgery_event(
            event_type="surgery.emergency",
            priority="critical",
            title=_tr("Emergency surgery", "Tecili emeliyyat", "Экстренная операция"),
            message=_tr(
                f"{case.case_number}: {case.procedure_type}.",
                f"{case.case_number}: {case.procedure_type}.",
                f"{case.case_number}: {case.procedure_type}.",
            ),
            case=case,
            actor_id=actor_id,
            dedupe_key=f"surgery.emergency:{case.id}",
            metadata_json={"priority": case.priority},
        )

    def _emit_missing_checklist(self, case: SurgicalCase, missing: list[str], actor_id: Optional[UUID]) -> None:
        self._emit_surgery_event(
            event_type="surgery.missing_preop_checklist",
            priority="warning",
            title=_tr("Missing pre-op checklist item", "Pre-op yoxlama catismir", "Не заполнен предоперационный чеклист"),
            message=_tr(
                f"{case.case_number}: missing {', '.join(missing)}.",
                f"{case.case_number}: catismayan {', '.join(missing)}.",
                f"{case.case_number}: не заполнено {', '.join(missing)}.",
            ),
            case=case,
            actor_id=actor_id,
            dedupe_key=f"surgery.missing_preop:{case.id}:{'-'.join(missing)}",
            metadata_json={"missing": missing},
        )

    def _emit_delay_if_needed(self, case: SurgicalCase, actor_id: Optional[UUID]) -> None:
        timer = getattr(case, "timer_summary", None)
        if not timer or timer.delay_minutes <= 15:
            return
        self._emit_surgery_event(
            event_type="surgery.or_delay",
            priority="warning",
            title=_tr("OR delay", "OR gecikmesi", "Задержка операционной"),
            message=_tr(
                f"{case.case_number} delayed {timer.delay_minutes} min.",
                f"{case.case_number} {timer.delay_minutes} deq gecikir.",
                f"{case.case_number} задержан на {timer.delay_minutes} мин.",
            ),
            case=case,
            actor_id=actor_id,
            dedupe_key=f"surgery.or_delay:{case.id}",
            metadata_json={"delay_minutes": timer.delay_minutes},
        )
