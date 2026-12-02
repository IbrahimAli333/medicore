from __future__ import annotations

import secrets
from datetime import datetime, timezone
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
from app.modules.departments.models import Department
from app.modules.emergency.models import EDAcuityLevel, EDEncounter, EDEscalationEvent, EDRoom, EDRoomAssignment, EDSupplyUsage
from app.modules.emergency.repository import ACTIVE_ED_STATUSES, TERMINAL_ED_STATUSES, EmergencyRepository
from app.modules.emergency.schemas import (
    EDAcuityLevelCreate,
    EDAcuityLevelUpdate,
    EDDisposition,
    EDDispositionPayload,
    EDEncounterCreate,
    EDEncounterStatus,
    EDEncounterUpdate,
    EDMetricRead,
    EDProviderAssignment,
    EDQueueBundle,
    EDRoomAssignmentCreate,
    EDRoomCreate,
    EDRoomStatus,
    EDRoomUpdate,
    EDStatusUpdate,
    EDStaffOptionRead,
    EDSupplyUsageCreate,
    EDTriageAssessment,
    EDDashboardRead,
)
from app.modules.inpatient.models import InpatientAdmission
from app.modules.inpatient.schemas import AdmissionCreate, AdmissionSource, AdmissionStatus
from app.modules.inpatient.service import InpatientService
from app.modules.inventory.models import InventoryStockLocation
from app.modules.inventory.schemas import InventoryConsume, InventoryMovementType
from app.modules.inventory.service import InventoryService
from app.modules.notifications.service import NotificationService
from app.modules.staff.models import StaffModuleAssignment, StaffProfile
from app.modules.visits.models import Visit
from app.services.access_control import (
    can_access_ed_encounter,
    deny_access,
    get_access_scope,
    require_active_staff_profile_for_user,
)
from app.services.audit import record_audit_log


def _value(value):
    return value.value if hasattr(value, "value") else value


def _tr(en: str, az: str, ru: str) -> dict[str, str]:
    return {"en": en, "az": az, "ru": ru}


ED_STATUS_TRANSITIONS = {
    EDEncounterStatus.arrived.value: {
        EDEncounterStatus.waiting_triage.value,
        EDEncounterStatus.in_triage.value,
        EDEncounterStatus.cancelled.value,
        EDEncounterStatus.left_without_being_seen.value,
    },
    EDEncounterStatus.waiting_triage.value: {
        EDEncounterStatus.in_triage.value,
        EDEncounterStatus.triaged.value,
        EDEncounterStatus.cancelled.value,
        EDEncounterStatus.left_without_being_seen.value,
    },
    EDEncounterStatus.in_triage.value: {
        EDEncounterStatus.triaged.value,
        EDEncounterStatus.cancelled.value,
        EDEncounterStatus.left_without_being_seen.value,
    },
    EDEncounterStatus.triaged.value: {
        EDEncounterStatus.waiting_provider.value,
        EDEncounterStatus.with_provider.value,
        EDEncounterStatus.cancelled.value,
        EDEncounterStatus.left_without_being_seen.value,
    },
    EDEncounterStatus.waiting_provider.value: {
        EDEncounterStatus.with_provider.value,
        EDEncounterStatus.cancelled.value,
        EDEncounterStatus.left_without_being_seen.value,
    },
    EDEncounterStatus.with_provider.value: {
        EDEncounterStatus.lab_imaging_pending.value,
        EDEncounterStatus.admission_pending.value,
        EDEncounterStatus.discharge_pending.value,
        EDEncounterStatus.discharged.value,
        EDEncounterStatus.admitted.value,
        EDEncounterStatus.transferred.value,
        EDEncounterStatus.cancelled.value,
    },
    EDEncounterStatus.lab_imaging_pending.value: {
        EDEncounterStatus.with_provider.value,
        EDEncounterStatus.discharge_pending.value,
        EDEncounterStatus.admission_pending.value,
        EDEncounterStatus.cancelled.value,
    },
    EDEncounterStatus.admission_pending.value: {
        EDEncounterStatus.with_provider.value,
        EDEncounterStatus.admitted.value,
        EDEncounterStatus.transferred.value,
        EDEncounterStatus.cancelled.value,
    },
    EDEncounterStatus.discharge_pending.value: {
        EDEncounterStatus.with_provider.value,
        EDEncounterStatus.discharged.value,
        EDEncounterStatus.left_without_being_seen.value,
        EDEncounterStatus.cancelled.value,
    },
}


def validate_ed_status_transition(current_status: str, next_status: str) -> None:
    if current_status == next_status:
        return
    if current_status in TERMINAL_ED_STATUSES:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Terminal ED encounters cannot be reopened")
    if next_status not in ED_STATUS_TRANSITIONS.get(current_status, set()):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot move ED encounter from {current_status} to {next_status}",
        )


def validate_ed_action_source(current_status: str, allowed_statuses: set[str], action: str) -> None:
    if current_status in TERMINAL_ED_STATUSES:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Cannot {action} a terminal ED encounter")
    if current_status not in allowed_statuses:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot {action} ED encounter from {current_status}",
        )


class EmergencyService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = EmergencyRepository(db)

    def _audit(
        self,
        request: Optional[Request],
        *,
        actor_id: Optional[UUID],
        action: str,
        entity_type: str,
        entity_id: Optional[UUID | str],
        encounter_id: Optional[UUID] = None,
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
            encounter_id=encounter_id,
            patient_id=patient_id,
            department_id=department_id,
            details=details,
        )
        self.db.flush()

    def _generate_encounter_number(self) -> str:
        today = datetime.now(timezone.utc)
        for _ in range(10):
            encounter_number = f"ED-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"
            if not self.repository.get_encounter_by_number(encounter_number):
                return encounter_number
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate ED encounter number")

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

    def _default_ed_department(self) -> Optional[Department]:
        return self.db.scalar(
            select(Department).where(
                Department.care_setting == CareSetting.emergency.value,
                Department.is_deleted.is_(False),
                Department.is_active.is_(True),
            )
        )

    def _validate_stock_location(self, location_id: Optional[UUID]) -> Optional[InventoryStockLocation]:
        if not location_id:
            return None
        location = self.db.get(InventoryStockLocation, location_id)
        if not location:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stock location not found")
        return location

    def _validate_user(self, user_id: UUID, label: str, roles: Optional[set[UserRole]] = None) -> User:
        user = self.db.get(User, user_id)
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
        require_active_staff_profile_for_user(self.db, user_id, label=label, roles=roles)
        return user

    def list_staff_options(self, department_id: Optional[UUID] = None) -> list[EDStaffOptionRead]:
        department = self._validate_department(department_id)
        if department and department.care_setting != CareSetting.emergency.value:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Department is not an ED department")

        hospital_id = get_session_tenant(self.db)
        if hospital_id is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Hospital context is required")

        statement = (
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
                    StaffModuleAssignment.module_key == "emergency",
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
                    StaffProfile.care_setting == CareSetting.emergency.value,
                    Department.care_setting == CareSetting.emergency.value,
                ),
            )
        )
        if department_id:
            statement = statement.where(StaffProfile.department_id == department_id)

        rows = self.db.execute(statement.order_by(User.full_name)).all()
        return [
            EDStaffOptionRead(
                id=user_id,
                full_name=full_name,
                role=role.value if hasattr(role, "value") else str(role),
            )
            for user_id, full_name, role in rows
        ]

    def _validate_visit(self, visit_id: Optional[UUID], patient_id: UUID) -> Optional[Visit]:
        if not visit_id:
            return None
        visit = self.db.get(Visit, visit_id)
        if not visit:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found")
        if visit.patient_id != patient_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Visit does not belong to this patient")
        return visit

    def _get_scoped_encounter(self, encounter_id: UUID, current_user: User, request: Optional[Request]) -> EDEncounter:
        encounter = self.repository.get_encounter(encounter_id)
        if not encounter:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ED encounter not found")
        if not can_access_ed_encounter(self.db, current_user, encounter):
            deny_access(
                self.db,
                current_user,
                request,
                reason="ed_encounter_scope_denied",
                entity_type="ed_encounter",
                entity_id=encounter.id,
            )
        return encounter

    def _create_or_update_visit(
        self,
        encounter: EDEncounter,
        *,
        provider_id: UUID,
        nurse_id: Optional[UUID],
        actor_id: UUID,
    ) -> Visit:
        if encounter.visit_id:
            visit = self.db.get(Visit, encounter.visit_id)
            if not visit:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked visit not found")
            visit.attending_doctor_id = provider_id
            visit.assigned_nurse_id = nurse_id or encounter.primary_nurse_id
            visit.department_id = encounter.department_id
            visit.care_setting = CareSetting.emergency.value
            visit.visit_type = "emergency"
            visit.status = "with_provider"
            visit.updated_by_id = actor_id
            self.db.add(visit)
            return visit
        visit = Visit(
            patient_id=encounter.patient_id,
            appointment_id=None,
            attending_doctor_id=provider_id,
            assigned_nurse_id=nurse_id or encounter.primary_nurse_id,
            department_id=encounter.department_id,
            care_setting=CareSetting.emergency.value,
            visit_type="emergency",
            reason_for_visit=encounter.chief_complaint,
            status="with_provider",
            admitted_at=encounter.arrived_at,
            notes="Created from Emergency Department workflow.",
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(visit)
        self.db.flush()
        encounter.visit_id = visit.id
        return visit

    def _emit_ed_event(
        self,
        *,
        event_type: str,
        priority: str,
        title: dict[str, str],
        message: dict[str, str],
        encounter: Optional[EDEncounter],
        actor_id: Optional[UUID],
        target_user_id: Optional[UUID] = None,
        target_roles: Optional[list[UserRole]] = None,
        dedupe_key: Optional[str] = None,
        metadata_json: Optional[dict[str, Any]] = None,
    ) -> None:
        service = NotificationService(self.db)
        patient_id = encounter.patient_id if encounter else None
        department_id = encounter.department_id if encounter else None
        source_entity_id = encounter.id if encounter else None
        service.safe_emit_activity(
            event_type=event_type,
            priority=priority,
            category="clinical",
            source_module="emergency",
            source_entity_type="ed_encounter" if encounter else "ed_board",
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
            source_module="emergency",
            source_entity_type="ed_encounter" if encounter else "ed_board",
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

    def list_acuity_levels(self, active_only: bool = False, system: Optional[str] = None) -> list[EDAcuityLevel]:
        return self.repository.list_acuity_levels(active_only=active_only, system=system)

    def create_acuity_level(self, payload: EDAcuityLevelCreate, actor_id: UUID, request: Request) -> EDAcuityLevel:
        if self.repository.get_acuity_by_score(payload.level, payload.system.value):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Acuity level already exists for this system")
        level = EDAcuityLevel(**{key: _value(value) for key, value in payload.model_dump().items()}, created_by_id=actor_id, updated_by_id=actor_id)
        self.db.add(level)
        self.db.commit()
        self.db.refresh(level)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_ed_acuity_level",
            entity_type="ed_acuity_level",
            entity_id=level.id,
            details={"system": level.system, "level": level.level},
        )
        return level

    def update_acuity_level(self, acuity_level_id: UUID, payload: EDAcuityLevelUpdate, actor_id: UUID, request: Request) -> EDAcuityLevel:
        level = self.repository.get_acuity_level(acuity_level_id)
        if not level:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Acuity level not found")
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(level, field, _value(value))
        level.updated_by_id = actor_id
        self.db.add(level)
        self.db.commit()
        self.db.refresh(level)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_ed_acuity_level",
            entity_type="ed_acuity_level",
            entity_id=level.id,
            details={"system": level.system, "level": level.level, "is_active": level.is_active},
        )
        return level

    def list_rooms(self, **kwargs) -> list[EDRoom]:
        return self.repository.list_rooms(**kwargs)

    def create_room(self, payload: EDRoomCreate, actor_id: UUID, request: Request) -> EDRoom:
        self._validate_department(payload.department_id)
        self._validate_stock_location(payload.stock_location_id)
        if self.repository.get_room_by_number(payload.department_id, payload.room_number):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="ED room already exists in this department")
        values = {key: _value(value) for key, value in payload.model_dump().items()}
        values["room_number"] = payload.room_number.upper()
        room = EDRoom(**values, created_by_id=actor_id, updated_by_id=actor_id)
        self.db.add(room)
        self.db.commit()
        self.db.refresh(room)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_ed_room",
            entity_type="ed_room",
            entity_id=room.id,
            department_id=room.department_id,
            details={"room_number": room.room_number, "room_type": room.room_type},
        )
        return self.repository.get_room(room.id) or room

    def update_room(self, room_id: UUID, payload: EDRoomUpdate, actor_id: UUID, request: Request) -> EDRoom:
        room = self.repository.get_room(room_id)
        if not room:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ED room not found")
        values = payload.model_dump(exclude_unset=True)
        if "department_id" in values:
            self._validate_department(values["department_id"])
        if "stock_location_id" in values:
            self._validate_stock_location(values["stock_location_id"])
        if "room_number" in values and values["room_number"]:
            existing = self.repository.get_room_by_number(values.get("department_id", room.department_id), values["room_number"])
            if existing and existing.id != room.id:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="ED room already exists in this department")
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
            action="update_ed_room",
            entity_type="ed_room",
            entity_id=room.id,
            department_id=room.department_id,
            details={"room_number": room.room_number, "status": room.status},
        )
        return self.repository.get_room(room.id) or room

    def create_encounter(self, payload: EDEncounterCreate, current_user: User, request: Request) -> EDEncounter:
        patient = self._validate_patient(payload.patient_id)
        visit = self._validate_visit(payload.visit_id, patient.id)
        department = self._validate_department(payload.department_id) or self._default_ed_department()
        if payload.assigned_provider_id:
            self._validate_user(payload.assigned_provider_id, "Assigned provider", {UserRole.doctor})
        if payload.primary_nurse_id:
            self._validate_user(payload.primary_nurse_id, "Primary nurse", {UserRole.nurse})
        now = datetime.now(timezone.utc)
        encounter = EDEncounter(
            encounter_number=self._generate_encounter_number(),
            patient_id=patient.id,
            visit_id=visit.id if visit else None,
            department_id=department.id if department else None,
            arrival_mode=payload.arrival_mode.value,
            ambulance_unit=payload.ambulance_unit,
            status=EDEncounterStatus.waiting_triage.value,
            chief_complaint=payload.chief_complaint,
            trauma_flag=payload.trauma_flag,
            infectious_isolation=payload.infectious_isolation,
            sepsis_flag=payload.sepsis_flag,
            stroke_flag=payload.stroke_flag,
            assigned_provider_id=payload.assigned_provider_id,
            primary_nurse_id=payload.primary_nurse_id,
            arrived_at=payload.arrived_at or now,
            last_staff_contact_at=now,
            metadata_json=payload.metadata_json,
            created_by_id=current_user.id,
            updated_by_id=current_user.id,
        )
        self.db.add(encounter)
        self.db.commit()
        encounter = self.repository.get_encounter(encounter.id) or encounter
        self._audit(
            request,
            actor_id=current_user.id,
            action="create_ed_encounter",
            entity_type="ed_encounter",
            entity_id=encounter.id,
            encounter_id=encounter.id,
            patient_id=encounter.patient_id,
            department_id=encounter.department_id,
            details={"arrival_mode": encounter.arrival_mode, "status": encounter.status},
        )
        self._emit_ed_event(
            event_type="ed.arrival",
            priority="warning" if encounter.arrival_mode == "ambulance" else "info",
            title=_tr("ED arrival", "TY sobesine gelis", "Поступление в ОП"),
            message=_tr(
                f"{encounter.encounter_number} arrived by {encounter.arrival_mode}.",
                f"{encounter.encounter_number} {encounter.arrival_mode} ile geldi.",
                f"{encounter.encounter_number}: способ поступления {encounter.arrival_mode}.",
            ),
            encounter=encounter,
            actor_id=current_user.id,
            target_roles=[UserRole.doctor, UserRole.nurse, UserRole.receptionist],
            metadata_json={"arrival_mode": encounter.arrival_mode},
        )
        self._emit_flag_alerts(encounter, current_user.id)
        return encounter

    def update_encounter(self, encounter_id: UUID, payload: EDEncounterUpdate, current_user: User, request: Request) -> EDEncounter:
        encounter = self._get_scoped_encounter(encounter_id, current_user, request)
        values = payload.model_dump(exclude_unset=True)
        if "department_id" in values:
            self._validate_department(values["department_id"])
        if "primary_nurse_id" in values and values["primary_nurse_id"]:
            self._validate_user(values["primary_nurse_id"], "Primary nurse", {UserRole.nurse})
        for field, value in values.items():
            setattr(encounter, field, _value(value))
        encounter.updated_by_id = current_user.id
        self.db.add(encounter)
        self.db.commit()
        encounter = self.repository.get_encounter(encounter.id) or encounter
        self._audit(
            request,
            actor_id=current_user.id,
            action="update_ed_encounter",
            entity_type="ed_encounter",
            entity_id=encounter.id,
            encounter_id=encounter.id,
            patient_id=encounter.patient_id,
            department_id=encounter.department_id,
            details={"status": encounter.status},
        )
        self._emit_flag_alerts(encounter, current_user.id)
        return encounter

    def triage(self, encounter_id: UUID, payload: EDTriageAssessment, current_user: User, request: Request) -> EDEncounter:
        encounter = self._get_scoped_encounter(encounter_id, current_user, request)
        validate_ed_action_source(
            encounter.status,
            {
                EDEncounterStatus.arrived.value,
                EDEncounterStatus.waiting_triage.value,
                EDEncounterStatus.in_triage.value,
                EDEncounterStatus.triaged.value,
            },
            "triage",
        )
        now = datetime.now(timezone.utc)
        acuity = self.repository.get_acuity_level(payload.acuity_level_id) if payload.acuity_level_id else None
        if not acuity and payload.acuity_score is not None:
            acuity = self.repository.get_acuity_by_score(payload.acuity_score)
        if not acuity:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Acuity level not found")
        encounter.acuity_level_id = acuity.id
        encounter.acuity_score = acuity.level
        encounter.triage_started_at = payload.triage_started_at or encounter.triage_started_at or now
        encounter.triaged_at = payload.triaged_at or now
        encounter.triage_nurse_id = current_user.id if current_user.role == UserRole.nurse else encounter.triage_nurse_id
        encounter.status = EDEncounterStatus.waiting_provider.value
        encounter.chief_complaint = payload.chief_complaint or encounter.chief_complaint
        encounter.triage_notes = payload.triage_notes
        for field in ("trauma_flag", "infectious_isolation", "sepsis_flag", "stroke_flag"):
            value = getattr(payload, field)
            if value is not None:
                setattr(encounter, field, value)
        encounter.last_staff_contact_at = now
        encounter.updated_by_id = current_user.id
        self.db.add(encounter)
        self.db.commit()
        encounter = self.repository.get_encounter(encounter.id) or encounter
        self._audit(
            request,
            actor_id=current_user.id,
            action="triage_ed_encounter",
            entity_type="ed_encounter",
            entity_id=encounter.id,
            encounter_id=encounter.id,
            patient_id=encounter.patient_id,
            department_id=encounter.department_id,
            details={"acuity_score": encounter.acuity_score, "status": encounter.status},
        )
        if encounter.acuity_score and encounter.acuity_score <= 2:
            self._emit_ed_event(
                event_type="ed.critical_acuity",
                priority="critical",
                title=_tr("Critical ED acuity", "Kritik TY prioriteti", "Критическая срочность ОП"),
                message=_tr(
                    f"{encounter.encounter_number} triaged ESI {encounter.acuity_score}.",
                    f"{encounter.encounter_number} ESI {encounter.acuity_score} kimi triaj edildi.",
                    f"{encounter.encounter_number}: триаж ESI {encounter.acuity_score}.",
                ),
                encounter=encounter,
                actor_id=current_user.id,
                dedupe_key=f"ed.critical_acuity:{encounter.id}",
                metadata_json={"acuity_score": encounter.acuity_score},
            )
        self._emit_flag_alerts(encounter, current_user.id)
        return encounter

    def assign_provider(self, encounter_id: UUID, payload: EDProviderAssignment, current_user: User, request: Request) -> EDEncounter:
        encounter = self._get_scoped_encounter(encounter_id, current_user, request)
        validate_ed_action_source(
            encounter.status,
            {
                EDEncounterStatus.triaged.value,
                EDEncounterStatus.waiting_provider.value,
                EDEncounterStatus.with_provider.value,
                EDEncounterStatus.lab_imaging_pending.value,
                EDEncounterStatus.admission_pending.value,
                EDEncounterStatus.discharge_pending.value,
            },
            "assign provider to",
        )
        provider = self._validate_user(payload.provider_id, "ED provider", {UserRole.doctor})
        if payload.primary_nurse_id:
            self._validate_user(payload.primary_nurse_id, "Primary nurse", {UserRole.nurse})
        now = datetime.now(timezone.utc)
        encounter.assigned_provider_id = provider.id
        encounter.primary_nurse_id = payload.primary_nurse_id or encounter.primary_nurse_id
        encounter.provider_assigned_at = encounter.provider_assigned_at or now
        encounter.provider_seen_at = payload.provider_seen_at or encounter.provider_seen_at or now
        encounter.status = EDEncounterStatus.with_provider.value
        encounter.last_staff_contact_at = now
        encounter.updated_by_id = current_user.id
        self._create_or_update_visit(
            encounter,
            provider_id=provider.id,
            nurse_id=payload.primary_nurse_id,
            actor_id=current_user.id,
        )
        self.db.add(encounter)
        self.db.commit()
        encounter = self.repository.get_encounter(encounter.id) or encounter
        self._audit(
            request,
            actor_id=current_user.id,
            action="assign_ed_provider",
            entity_type="ed_encounter",
            entity_id=encounter.id,
            encounter_id=encounter.id,
            patient_id=encounter.patient_id,
            department_id=encounter.department_id,
            details={"provider_id": str(provider.id), "visit_id": str(encounter.visit_id) if encounter.visit_id else None},
        )
        return encounter

    def assign_room(self, encounter_id: UUID, payload: EDRoomAssignmentCreate, current_user: User, request: Request) -> EDEncounter:
        encounter = self._get_scoped_encounter(encounter_id, current_user, request)
        validate_ed_action_source(encounter.status, ACTIVE_ED_STATUSES, "assign room to")
        room = self.repository.get_room(payload.room_id)
        if not room:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ED room not found")
        if room.status in {EDRoomStatus.maintenance.value, EDRoomStatus.out_of_service.value}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="ED room is not available")
        active_room_encounter = self.db.scalar(
            select(EDEncounter).where(
                EDEncounter.room_id == room.id,
                EDEncounter.status.in_(ACTIVE_ED_STATUSES),
                EDEncounter.id != encounter.id,
            )
        )
        if active_room_encounter and room.status == EDRoomStatus.occupied.value:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="ED room is occupied")
        previous_room_id = encounter.room_id
        active_assignment = self.repository.active_room_assignment(encounter.id)
        now = datetime.now(timezone.utc)
        if active_assignment:
            active_assignment.is_active = False
            active_assignment.released_at = now
            self.db.add(active_assignment)
        if previous_room_id and previous_room_id != room.id:
            previous_room = self.db.get(EDRoom, previous_room_id)
            if previous_room:
                previous_room.status = EDRoomStatus.cleaning.value
                previous_room.updated_by_id = current_user.id
                self.db.add(previous_room)
        room.status = EDRoomStatus.occupied.value
        room.updated_by_id = current_user.id
        encounter.room_id = room.id
        encounter.last_staff_contact_at = now
        encounter.updated_by_id = current_user.id
        assignment = EDRoomAssignment(
            encounter_id=encounter.id,
            patient_id=encounter.patient_id,
            room_id=room.id,
            previous_room_id=previous_room_id,
            reason=payload.reason,
            assigned_by_id=current_user.id,
            assigned_at=now,
            is_active=True,
        )
        self.db.add_all([room, encounter, assignment])
        self.db.commit()
        encounter = self.repository.get_encounter(encounter.id) or encounter
        self._audit(
            request,
            actor_id=current_user.id,
            action="assign_ed_room",
            entity_type="ed_room_assignment",
            entity_id=assignment.id,
            encounter_id=encounter.id,
            patient_id=encounter.patient_id,
            department_id=encounter.department_id,
            details={"room_id": str(room.id), "previous_room_id": str(previous_room_id) if previous_room_id else None},
        )
        return encounter

    def update_status(self, encounter_id: UUID, payload: EDStatusUpdate, current_user: User, request: Request) -> EDEncounter:
        encounter = self._get_scoped_encounter(encounter_id, current_user, request)
        now = datetime.now(timezone.utc)
        validate_ed_status_transition(encounter.status, payload.status.value)
        encounter.status = payload.status.value
        encounter.disposition_notes = payload.notes or encounter.disposition_notes
        encounter.last_staff_contact_at = payload.last_staff_contact_at or now
        if payload.status == EDEncounterStatus.discharged:
            encounter.discharged_at = now
        elif payload.status == EDEncounterStatus.admitted:
            encounter.admitted_at = now
        elif payload.status == EDEncounterStatus.transferred:
            encounter.transferred_at = now
        self._release_room_if_terminal(encounter, current_user.id)
        encounter.updated_by_id = current_user.id
        self.db.add(encounter)
        self.db.commit()
        encounter = self.repository.get_encounter(encounter.id) or encounter
        self._audit(
            request,
            actor_id=current_user.id,
            action="update_ed_status",
            entity_type="ed_encounter",
            entity_id=encounter.id,
            encounter_id=encounter.id,
            patient_id=encounter.patient_id,
            department_id=encounter.department_id,
            details={"status": encounter.status},
        )
        return encounter

    def disposition(self, encounter_id: UUID, payload: EDDispositionPayload, current_user: User, request: Request) -> EDEncounter:
        encounter = self._get_scoped_encounter(encounter_id, current_user, request)
        validate_ed_action_source(
            encounter.status,
            {
                EDEncounterStatus.with_provider.value,
                EDEncounterStatus.lab_imaging_pending.value,
                EDEncounterStatus.admission_pending.value,
                EDEncounterStatus.discharge_pending.value,
            },
            "set disposition for",
        )
        if payload.destination_department_id:
            self._validate_department(payload.destination_department_id)
        now = datetime.now(timezone.utc)
        encounter.disposition = payload.disposition.value
        encounter.disposition_notes = payload.notes
        encounter.destination_department_id = payload.destination_department_id
        encounter.destination = payload.destination
        encounter.disposition_decided_at = encounter.disposition_decided_at or now
        encounter.last_staff_contact_at = now
        if payload.disposition == EDDisposition.discharge:
            encounter.status = EDEncounterStatus.discharged.value if payload.finalize else EDEncounterStatus.discharge_pending.value
            if payload.finalize:
                encounter.discharged_at = now
        elif payload.disposition == EDDisposition.left_without_being_seen:
            encounter.status = EDEncounterStatus.left_without_being_seen.value
            encounter.discharged_at = now
        elif payload.disposition in {EDDisposition.admit_inpatient, EDDisposition.transfer_icu}:
            admission = self._create_inpatient_admission(encounter, payload, current_user, request)
            encounter.inpatient_admission_id = admission.id
            encounter.status = EDEncounterStatus.admitted.value if payload.finalize else EDEncounterStatus.admission_pending.value
            encounter.admitted_at = now if payload.finalize else None
            if payload.disposition == EDDisposition.transfer_icu:
                self._emit_ed_event(
                    event_type="ed.icu_escalation",
                    priority="critical",
                    title=_tr("ICU escalation from ED", "TY-den ICU eskalasiyasi", "Перевод из ОП в ОИТ"),
                    message=_tr(
                        f"{encounter.encounter_number} requires ICU transfer.",
                        f"{encounter.encounter_number} ICU transferi teleb edir.",
                        f"{encounter.encounter_number} требует перевода в ОИТ.",
                    ),
                    encounter=encounter,
                    actor_id=current_user.id,
                    dedupe_key=f"ed.icu_escalation:{encounter.id}",
                )
        elif payload.disposition in {EDDisposition.transfer_or, EDDisposition.transfer_external}:
            encounter.status = EDEncounterStatus.transferred.value if payload.finalize else EDEncounterStatus.admission_pending.value
            if payload.finalize:
                encounter.transferred_at = now
        self._release_room_if_terminal(encounter, current_user.id)
        encounter.updated_by_id = current_user.id
        self.db.add(encounter)
        self.db.flush()
        encounter = self.repository.get_encounter(encounter.id) or encounter
        self._audit(
            request,
            actor_id=current_user.id,
            action="set_ed_disposition",
            entity_type="ed_encounter",
            entity_id=encounter.id,
            encounter_id=encounter.id,
            patient_id=encounter.patient_id,
            department_id=encounter.department_id,
            details={"disposition": encounter.disposition, "status": encounter.status},
        )
        return encounter

    def _create_inpatient_admission(
        self,
        encounter: EDEncounter,
        payload: EDDispositionPayload,
        current_user: User,
        request: Request,
    ):
        if encounter.inpatient_admission_id:
            admission = self.db.get(InpatientAdmission, encounter.inpatient_admission_id)
            if admission:
                return admission
        physician_id = payload.attending_physician_id or encounter.assigned_provider_id
        if not physician_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Attending physician is required for admission")
        self._validate_user(physician_id, "Attending physician", {UserRole.doctor})
        if payload.primary_nurse_id:
            self._validate_user(payload.primary_nurse_id, "Primary nurse", {UserRole.nurse})
        admission_payload = AdmissionCreate(
            patient_id=encounter.patient_id,
            visit_id=encounter.visit_id,
            department_id=payload.destination_department_id or encounter.department_id,
            current_bed_id=payload.inpatient_bed_id,
            attending_physician_id=physician_id,
            primary_nurse_id=payload.primary_nurse_id or encounter.primary_nurse_id,
            admission_reason=payload.notes or encounter.chief_complaint,
            admission_source=AdmissionSource.emergency,
            status=AdmissionStatus.pending,
            isolation_required=encounter.infectious_isolation,
            is_icu=payload.disposition == EDDisposition.transfer_icu,
            metadata_json={"source_ed_encounter_id": str(encounter.id), "ed_encounter_number": encounter.encounter_number},
        )
        return InpatientService(self.db).create_admission(admission_payload, current_user, request)

    def _release_room_if_terminal(self, encounter: EDEncounter, actor_id: UUID) -> None:
        if encounter.status not in {"discharged", "admitted", "transferred", "left_without_being_seen", "cancelled"}:
            return
        if encounter.room_id:
            room = self.db.get(EDRoom, encounter.room_id)
            if room:
                room.status = EDRoomStatus.cleaning.value
                room.updated_by_id = actor_id
                self.db.add(room)
        active_assignment = self.repository.active_room_assignment(encounter.id)
        if active_assignment:
            active_assignment.is_active = False
            active_assignment.released_at = datetime.now(timezone.utc)
            self.db.add(active_assignment)

    def consume_supply(self, encounter_id: UUID, payload: EDSupplyUsageCreate, current_user: User, request: Request) -> EDSupplyUsage:
        encounter = self._get_scoped_encounter(encounter_id, current_user, request)
        inventory_payload = InventoryConsume(
            item_id=payload.item_id,
            quantity=payload.quantity,
            department_id=encounter.department_id,
            location_id=payload.location_id,
            stock_lot_id=payload.stock_lot_id,
            movement_type=InventoryMovementType.consume,
            reference_type="ed_encounter",
            reference_id=str(encounter.id),
            reason=payload.reason,
            notes=payload.notes,
        )
        movements = InventoryService(self.db).consume_inpatient_ward_stock(inventory_payload, actor_id=current_user.id, request=request)
        usage = EDSupplyUsage(
            encounter_id=encounter.id,
            patient_id=encounter.patient_id,
            item_id=payload.item_id,
            quantity=payload.quantity,
            location_id=payload.location_id or (movements[0].location_id if movements else None),
            stock_lot_id=payload.stock_lot_id or (movements[0].stock_lot_id if movements else None),
            movement_ids=[str(movement.id) for movement in movements],
            reason=payload.reason,
            notes=payload.notes,
            used_by_id=current_user.id,
        )
        encounter.last_staff_contact_at = datetime.now(timezone.utc)
        self.db.add_all([usage, encounter])
        self.db.commit()
        self.db.refresh(usage)
        self._audit(
            request,
            actor_id=current_user.id,
            action="consume_ed_supply",
            entity_type="ed_supply_usage",
            entity_id=usage.id,
            encounter_id=encounter.id,
            patient_id=encounter.patient_id,
            department_id=encounter.department_id,
            details={"item_id": str(payload.item_id), "quantity": str(payload.quantity), "movement_ids": usage.movement_ids},
        )
        return usage

    def dashboard(self, current_user: User, request: Request, department_id: Optional[UUID] = None) -> EDDashboardRead:
        if department_id:
            self._validate_department(department_id)
        self.evaluate_escalations(current_user, request, department_id=department_id)
        encounters = self.repository.active_encounters(current_user=current_user, department_id=department_id)
        rooms = self.repository.list_rooms(skip=0, limit=500, department_id=department_id, status_filter=None, room_type=None, available_only=False)
        metrics = self.repository.dashboard_metrics(encounters, rooms)
        queues = self.repository.queues(current_user=current_user, department_id=department_id, limit_per_queue=15)
        acuity_levels = self.repository.list_acuity_levels(active_only=True)
        escalations = self.repository.list_escalations(skip=0, limit=20, status_filter="open", alert_type=None, department_id=department_id)
        role_board = self._role_board(current_user)
        self._audit(
            request,
            actor_id=current_user.id,
            action="view_ed_dashboard",
            entity_type="ed_dashboard",
            entity_id="dashboard",
            department_id=department_id,
            details={"role_board": role_board, "active": metrics["active"]},
        )
        return EDDashboardRead(
            generated_at=datetime.now(timezone.utc),
            role_board=role_board,
            metrics=EDMetricRead(**metrics),
            queues=EDQueueBundle(**queues),
            rooms=rooms,
            acuity_levels=acuity_levels,
            escalations=escalations,
        )

    def _role_board(self, current_user: User) -> str:
        if current_user.role == UserRole.doctor:
            return "ed_physician"
        if current_user.role == UserRole.nurse:
            scope = get_access_scope(self.db, current_user)
            title = (current_user.staff_profile.title or "").lower() if current_user.staff_profile else ""
            if "charge" in title:
                return "charge_nurse"
            return "triage_nurse"
        if current_user.role == UserRole.receptionist:
            return "ambulance_arrival"
        if current_user.role == UserRole.department_manager:
            return "ed_operations"
        return "ed_operations"

    def evaluate_escalations(
        self,
        current_user: User,
        request: Request,
        department_id: Optional[UUID] = None,
    ) -> list[EDEscalationEvent]:
        encounters = self.repository.active_encounters(current_user=current_user, department_id=department_id)
        created: list[EDEscalationEvent] = []
        for encounter in encounters:
            timer = getattr(encounter, "timer_summary", None)
            if not timer:
                continue
            for breach in timer.breached_thresholds:
                priority = "critical" if breach in {"critical_wait_time", "unattended_critical"} else "warning"
                observed_minutes = timer.wait_minutes
                if breach == "provider_delay":
                    observed_minutes = timer.door_to_provider_minutes
                elif breach == "door_to_lab_delay":
                    observed_minutes = timer.door_to_lab_minutes
                elif breach == "door_to_imaging_delay":
                    observed_minutes = timer.door_to_imaging_minutes
                elif breach == "unattended_critical":
                    observed_minutes = timer.unattended_minutes
                created.append(
                    self._create_escalation(
                        encounter=encounter,
                        alert_type=breach,
                        priority=priority,
                        observed_minutes=observed_minutes,
                        threshold_minutes=encounter.acuity_level.escalation_minutes if encounter.acuity_level else None,
                        actor_id=current_user.id,
                    )
                )
        rooms = self.repository.list_rooms(skip=0, limit=500, department_id=department_id, status_filter=None, room_type=None, available_only=False)
        metrics = self.repository.dashboard_metrics(encounters, rooms)
        if metrics["total_rooms"] and metrics["active"] > max(metrics["total_rooms"], 1):
            created.append(
                self._create_escalation(
                    encounter=None,
                    alert_type="overcrowding",
                    priority="critical",
                    observed_minutes=None,
                    threshold_minutes=None,
                    actor_id=current_user.id,
                    department_id=department_id,
                    message=f"ED active census {metrics['active']} exceeds tracked room capacity {metrics['total_rooms']}.",
                    metadata_json={"active": metrics["active"], "total_rooms": metrics["total_rooms"]},
                )
            )
        self.db.commit()
        for escalation in created:
            self.db.refresh(escalation)
        return created

    def _create_escalation(
        self,
        *,
        encounter: Optional[EDEncounter],
        alert_type: str,
        priority: str,
        observed_minutes: Optional[int],
        threshold_minutes: Optional[int],
        actor_id: Optional[UUID],
        department_id: Optional[UUID] = None,
        message: Optional[str] = None,
        metadata_json: Optional[dict[str, Any]] = None,
    ) -> EDEscalationEvent:
        dedupe_subject = encounter.id if encounter else (department_id or "global")
        dedupe_key = f"ed.{alert_type}:{dedupe_subject}"
        existing = self.repository.get_open_escalation(dedupe_key)
        if existing:
            return existing
        text = message or f"{encounter.encounter_number} has ED escalation {alert_type}."
        escalation = EDEscalationEvent(
            encounter_id=encounter.id if encounter else None,
            patient_id=encounter.patient_id if encounter else None,
            department_id=encounter.department_id if encounter else department_id,
            alert_type=alert_type,
            priority=priority,
            threshold_minutes=threshold_minutes,
            observed_minutes=observed_minutes,
            message=text,
            status="open",
            dedupe_key=dedupe_key,
            created_by_id=actor_id,
            metadata_json=metadata_json,
        )
        self.db.add(escalation)
        self._emit_ed_event(
            event_type=f"ed.{alert_type}",
            priority=priority,
            title=_tr("ED escalation", "TY eskalasiyasi", "Эскалация ОП"),
            message=_tr(text, text, text),
            encounter=encounter,
            actor_id=actor_id,
            dedupe_key=dedupe_key,
            metadata_json={"alert_type": alert_type, **(metadata_json or {})},
        )
        return escalation

    def _emit_flag_alerts(self, encounter: EDEncounter, actor_id: Optional[UUID]) -> None:
        flag_events = [
            ("trauma_arrival", encounter.trauma_flag, "Trauma arrival"),
            ("sepsis_flag", encounter.sepsis_flag, "Sepsis flag"),
            ("stroke_flag", encounter.stroke_flag, "Stroke flag"),
        ]
        for alert_type, enabled, en in flag_events:
            if not enabled:
                continue
            priority = "critical"
            message = f"{encounter.encounter_number}: {en.lower()}."
            self._create_escalation(
                encounter=encounter,
                alert_type=alert_type,
                priority=priority,
                observed_minutes=None,
                threshold_minutes=None,
                actor_id=actor_id,
                message=message,
            )
