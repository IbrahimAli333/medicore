from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.patient import Patient
from app.models.user import User
from app.modules.inpatient.models import (
    InpatientAdmission,
    InpatientAuditEvent,
    InpatientBed,
    InpatientBedAssignment,
    InpatientCareTeamAssignment,
    InpatientMovement,
    InpatientRoom,
    InpatientSupplyUsage,
    InpatientTask,
    InpatientTransferRequest,
    InpatientVitalSign,
    InpatientWard,
)
from app.modules.inpatient.occupancy import occupancy_rate, occupancy_summary
from app.services.access_control import filter_inpatient_admission_statement


ACTIVE_ADMISSION_STATUSES = {"admitted", "transferred"}


class InpatientRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _admission_options(self):
        return (
            selectinload(InpatientAdmission.patient),
            selectinload(InpatientAdmission.department),
            selectinload(InpatientAdmission.current_ward).selectinload(InpatientWard.stock_location),
            selectinload(InpatientAdmission.current_room),
            selectinload(InpatientAdmission.current_bed),
            selectinload(InpatientAdmission.attending_physician),
            selectinload(InpatientAdmission.primary_nurse),
            selectinload(InpatientAdmission.bed_assignments).selectinload(InpatientBedAssignment.ward),
            selectinload(InpatientAdmission.bed_assignments).selectinload(InpatientBedAssignment.room),
            selectinload(InpatientAdmission.bed_assignments).selectinload(InpatientBedAssignment.bed),
            selectinload(InpatientAdmission.care_team_assignments).selectinload(InpatientCareTeamAssignment.staff_profile),
            selectinload(InpatientAdmission.care_team_assignments).selectinload(InpatientCareTeamAssignment.user),
        )

    def _ward_options(self):
        return (
            selectinload(InpatientWard.department),
            selectinload(InpatientWard.stock_location),
            selectinload(InpatientWard.rooms),
            selectinload(InpatientWard.beds),
        )

    def get_ward(self, ward_id: UUID) -> Optional[InpatientWard]:
        return self.db.scalar(select(InpatientWard).options(*self._ward_options()).where(InpatientWard.id == ward_id))

    def get_ward_by_code(self, code: str) -> Optional[InpatientWard]:
        return self.db.scalar(select(InpatientWard).where(func.lower(InpatientWard.code) == code.lower()))

    def list_wards(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        department_id: Optional[UUID],
        care_setting: Optional[str],
        is_icu: Optional[bool],
        status_filter: Optional[str],
        is_active: Optional[bool],
    ) -> list[InpatientWard]:
        statement = select(InpatientWard).options(*self._ward_options())
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    InpatientWard.name.ilike(search),
                    InpatientWard.code.ilike(search),
                    InpatientWard.floor.ilike(search),
                    InpatientWard.specialty.ilike(search),
                )
            )
        if department_id:
            statement = statement.where(InpatientWard.department_id == department_id)
        if care_setting:
            statement = statement.where(InpatientWard.care_setting == care_setting)
        if is_icu is not None:
            statement = statement.where(InpatientWard.is_icu == is_icu)
        if status_filter:
            statement = statement.where(InpatientWard.status == status_filter)
        if is_active is not None:
            statement = statement.where(InpatientWard.is_active == is_active)
        wards = list(self.db.scalars(statement.order_by(InpatientWard.name.asc()).offset(skip).limit(limit)).unique().all())
        return self.attach_ward_occupancy(wards)

    def attach_ward_occupancy(self, wards: list[InpatientWard]) -> list[InpatientWard]:
        for ward in wards:
            counts = Counter(bed.status for bed in (ward.beds or []))
            total = len(ward.beds or [])
            occupied = counts.get("occupied", 0)
            out = counts.get("maintenance", 0) + counts.get("out_of_service", 0)
            setattr(ward, "total_beds", total)
            setattr(ward, "occupied_beds", occupied)
            setattr(ward, "available_beds", counts.get("available", 0))
            setattr(ward, "cleaning_beds", counts.get("cleaning", 0))
            setattr(ward, "out_of_service_beds", out)
            setattr(ward, "occupancy_rate", occupancy_rate(occupied_beds=occupied, total_beds=total, out_of_service_beds=out))
        return wards

    def get_room(self, room_id: UUID) -> Optional[InpatientRoom]:
        return self.db.scalar(
            select(InpatientRoom)
            .options(selectinload(InpatientRoom.ward), selectinload(InpatientRoom.beds))
            .where(InpatientRoom.id == room_id)
        )

    def list_rooms(
        self,
        *,
        skip: int,
        limit: int,
        ward_id: Optional[UUID],
        status_filter: Optional[str],
        room_type: Optional[str],
    ) -> list[InpatientRoom]:
        statement = select(InpatientRoom).options(selectinload(InpatientRoom.ward))
        if ward_id:
            statement = statement.where(InpatientRoom.ward_id == ward_id)
        if status_filter:
            statement = statement.where(InpatientRoom.status == status_filter)
        if room_type:
            statement = statement.where(InpatientRoom.room_type == room_type)
        return list(self.db.scalars(statement.order_by(InpatientRoom.room_number.asc()).offset(skip).limit(limit)).all())

    def get_bed(self, bed_id: UUID) -> Optional[InpatientBed]:
        return self.db.scalar(
            select(InpatientBed)
            .options(selectinload(InpatientBed.ward), selectinload(InpatientBed.room))
            .where(InpatientBed.id == bed_id)
        )

    def list_beds(
        self,
        *,
        skip: int,
        limit: int,
        ward_id: Optional[UUID],
        room_id: Optional[UUID],
        status_filter: Optional[str],
        bed_type: Optional[str],
        is_icu: Optional[bool],
        isolation: Optional[bool],
        available_only: bool,
    ) -> list[InpatientBed]:
        statement = select(InpatientBed).options(selectinload(InpatientBed.ward), selectinload(InpatientBed.room))
        if ward_id:
            statement = statement.where(InpatientBed.ward_id == ward_id)
        if room_id:
            statement = statement.where(InpatientBed.room_id == room_id)
        if status_filter:
            statement = statement.where(InpatientBed.status == status_filter)
        if bed_type:
            statement = statement.where(InpatientBed.bed_type == bed_type)
        if is_icu is not None:
            statement = statement.where(InpatientBed.is_icu == is_icu)
        if isolation is not None:
            statement = statement.where(InpatientBed.isolation == isolation)
        if available_only:
            statement = statement.where(InpatientBed.status == "available")
        return list(self.db.scalars(statement.order_by(InpatientBed.bed_number.asc()).offset(skip).limit(limit)).all())

    def get_admission(self, admission_id: UUID) -> Optional[InpatientAdmission]:
        return self.db.scalar(
            select(InpatientAdmission)
            .options(*self._admission_options())
            .where(InpatientAdmission.id == admission_id)
        )

    def get_admission_by_number(self, admission_number: str) -> Optional[InpatientAdmission]:
        return self.db.scalar(select(InpatientAdmission).where(InpatientAdmission.admission_number == admission_number))

    def active_patient_admission(self, patient_id: UUID, *, exclude_admission_id: Optional[UUID] = None) -> Optional[InpatientAdmission]:
        statement = select(InpatientAdmission).where(
            InpatientAdmission.patient_id == patient_id,
            InpatientAdmission.status.in_(ACTIVE_ADMISSION_STATUSES | {"pending"}),
        )
        if exclude_admission_id:
            statement = statement.where(InpatientAdmission.id != exclude_admission_id)
        return self.db.scalar(statement)

    def active_bed_admission(self, bed_id: UUID, *, exclude_admission_id: Optional[UUID] = None) -> Optional[InpatientAdmission]:
        statement = select(InpatientAdmission).where(
            InpatientAdmission.current_bed_id == bed_id,
            InpatientAdmission.status.in_(ACTIVE_ADMISSION_STATUSES),
        )
        if exclude_admission_id:
            statement = statement.where(InpatientAdmission.id != exclude_admission_id)
        return self.db.scalar(statement)

    def list_admissions(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        patient_id: Optional[UUID],
        ward_id: Optional[UUID],
        department_id: Optional[UUID],
        attending_physician_id: Optional[UUID],
        primary_nurse_id: Optional[UUID],
        status_filter: Optional[str],
        source: Optional[str],
        is_icu: Optional[bool],
        discharge_queue: bool,
        current_user: Optional[User],
    ) -> list[InpatientAdmission]:
        statement = select(InpatientAdmission).join(Patient).options(*self._admission_options())
        if patient_id:
            statement = statement.where(InpatientAdmission.patient_id == patient_id)
        if ward_id:
            statement = statement.where(InpatientAdmission.current_ward_id == ward_id)
        if department_id:
            statement = statement.where(InpatientAdmission.department_id == department_id)
        if attending_physician_id:
            statement = statement.where(InpatientAdmission.attending_physician_id == attending_physician_id)
        if primary_nurse_id:
            statement = statement.where(InpatientAdmission.primary_nurse_id == primary_nurse_id)
        if status_filter:
            statement = statement.where(InpatientAdmission.status == status_filter)
        if source:
            statement = statement.where(InpatientAdmission.admission_source == source)
        if is_icu is not None:
            statement = statement.where(InpatientAdmission.is_icu == is_icu)
        if discharge_queue:
            statement = statement.where(
                InpatientAdmission.status.in_(ACTIVE_ADMISSION_STATUSES),
                InpatientAdmission.discharge_ready_at.is_not(None),
            )
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    InpatientAdmission.admission_number.ilike(search),
                    InpatientAdmission.admission_reason.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.last_name.ilike(search),
                )
            )
        if current_user is not None:
            statement = filter_inpatient_admission_statement(statement, self.db, current_user)
        statement = statement.order_by(InpatientAdmission.created_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).unique().all())

    def list_movements(self, admission_id: UUID) -> list[InpatientMovement]:
        return list(
            self.db.scalars(
                select(InpatientMovement)
                .options(selectinload(InpatientMovement.initiated_by))
                .where(InpatientMovement.admission_id == admission_id)
                .order_by(InpatientMovement.occurred_at.asc(), InpatientMovement.created_at.asc())
            ).all()
        )

    def get_care_team_assignment(self, assignment_id: UUID) -> Optional[InpatientCareTeamAssignment]:
        return self.db.scalar(
            select(InpatientCareTeamAssignment)
            .options(
                selectinload(InpatientCareTeamAssignment.staff_profile),
                selectinload(InpatientCareTeamAssignment.user),
                selectinload(InpatientCareTeamAssignment.assigned_by),
            )
            .where(InpatientCareTeamAssignment.id == assignment_id)
        )

    def list_care_team(self, admission_id: UUID, active_only: bool = False) -> list[InpatientCareTeamAssignment]:
        statement = (
            select(InpatientCareTeamAssignment)
            .options(
                selectinload(InpatientCareTeamAssignment.staff_profile),
                selectinload(InpatientCareTeamAssignment.user),
                selectinload(InpatientCareTeamAssignment.assigned_by),
            )
            .where(InpatientCareTeamAssignment.admission_id == admission_id)
        )
        if active_only:
            statement = statement.where(InpatientCareTeamAssignment.is_active.is_(True))
        return list(self.db.scalars(statement.order_by(InpatientCareTeamAssignment.created_at.desc())).all())

    def get_transfer_request(self, transfer_request_id: UUID) -> Optional[InpatientTransferRequest]:
        return self.db.scalar(
            select(InpatientTransferRequest)
            .options(
                selectinload(InpatientTransferRequest.admission).options(*self._admission_options()),
                selectinload(InpatientTransferRequest.patient),
                selectinload(InpatientTransferRequest.requested_ward),
                selectinload(InpatientTransferRequest.requested_room),
                selectinload(InpatientTransferRequest.requested_bed),
            )
            .where(InpatientTransferRequest.id == transfer_request_id)
        )

    def list_transfer_requests(
        self,
        *,
        skip: int,
        limit: int,
        status_filter: Optional[str],
        ward_id: Optional[UUID],
        current_user: Optional[User],
    ) -> list[InpatientTransferRequest]:
        statement = select(InpatientTransferRequest).options(
            selectinload(InpatientTransferRequest.admission).options(*self._admission_options()),
            selectinload(InpatientTransferRequest.patient),
            selectinload(InpatientTransferRequest.requested_ward),
            selectinload(InpatientTransferRequest.requested_room),
            selectinload(InpatientTransferRequest.requested_bed),
        )
        if status_filter:
            statement = statement.where(InpatientTransferRequest.status == status_filter)
        if ward_id:
            statement = statement.where(
                or_(InpatientTransferRequest.from_ward_id == ward_id, InpatientTransferRequest.requested_ward_id == ward_id)
            )
        if current_user is not None:
            statement = statement.join(InpatientTransferRequest.admission)
            statement = filter_inpatient_admission_statement(statement, self.db, current_user)
        return list(
            self.db.scalars(
                statement.order_by(InpatientTransferRequest.requested_at.asc()).offset(skip).limit(limit)
            )
            .unique()
            .all()
        )

    def get_task(self, task_id: UUID) -> Optional[InpatientTask]:
        return self.db.scalar(
            select(InpatientTask)
            .options(selectinload(InpatientTask.patient), selectinload(InpatientTask.assigned_to))
            .where(InpatientTask.id == task_id)
        )

    def list_tasks(
        self,
        *,
        skip: int,
        limit: int,
        admission_id: Optional[UUID],
        assigned_to_id: Optional[UUID],
        status_filter: Optional[str],
        task_type: Optional[str],
        due_before: Optional[datetime],
        current_user: Optional[User],
    ) -> list[InpatientTask]:
        statement = select(InpatientTask).join(InpatientTask.admission).options(
            selectinload(InpatientTask.patient),
            selectinload(InpatientTask.assigned_to),
        )
        if admission_id:
            statement = statement.where(InpatientTask.admission_id == admission_id)
        if assigned_to_id:
            statement = statement.where(InpatientTask.assigned_to_id == assigned_to_id)
        if status_filter:
            statement = statement.where(InpatientTask.status == status_filter)
        if task_type:
            statement = statement.where(InpatientTask.task_type == task_type)
        if due_before:
            statement = statement.where(InpatientTask.due_at <= due_before)
        if current_user is not None:
            statement = filter_inpatient_admission_statement(statement, self.db, current_user)
        return list(self.db.scalars(statement.order_by(InpatientTask.due_at.asc().nullslast()).offset(skip).limit(limit)).unique().all())

    def list_vitals(
        self,
        *,
        skip: int,
        limit: int,
        admission_id: Optional[UUID],
        patient_id: Optional[UUID],
        critical_only: bool,
        current_user: Optional[User],
    ) -> list[InpatientVitalSign]:
        statement = select(InpatientVitalSign).join(InpatientVitalSign.admission).options(
            selectinload(InpatientVitalSign.patient),
            selectinload(InpatientVitalSign.recorded_by),
        )
        if admission_id:
            statement = statement.where(InpatientVitalSign.admission_id == admission_id)
        if patient_id:
            statement = statement.where(InpatientVitalSign.patient_id == patient_id)
        if critical_only:
            statement = statement.where(InpatientVitalSign.is_critical.is_(True))
        if current_user is not None:
            statement = filter_inpatient_admission_statement(statement, self.db, current_user)
        return list(self.db.scalars(statement.order_by(InpatientVitalSign.recorded_at.desc()).offset(skip).limit(limit)).unique().all())

    def add_audit_event(
        self,
        *,
        actor_id: Optional[UUID],
        entity_type: str,
        entity_id: Optional[str],
        action: str,
        admission_id: Optional[UUID] = None,
        patient_id: Optional[UUID] = None,
        ward_id: Optional[UUID] = None,
        bed_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> InpatientAuditEvent:
        event = InpatientAuditEvent(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            admission_id=admission_id,
            patient_id=patient_id,
            ward_id=ward_id,
            bed_id=bed_id,
            details=details,
        )
        self.db.add(event)
        self.db.flush()
        self.db.refresh(event)
        return event

    def list_audit_events(
        self,
        *,
        skip: int,
        limit: int,
        admission_id: Optional[UUID],
        patient_id: Optional[UUID],
        entity_type: Optional[str],
        entity_id: Optional[str],
    ) -> list[InpatientAuditEvent]:
        statement = select(InpatientAuditEvent)
        if admission_id:
            statement = statement.where(InpatientAuditEvent.admission_id == admission_id)
        if patient_id:
            statement = statement.where(InpatientAuditEvent.patient_id == patient_id)
        if entity_type:
            statement = statement.where(InpatientAuditEvent.entity_type == entity_type)
        if entity_id:
            statement = statement.where(InpatientAuditEvent.entity_id == entity_id)
        return list(self.db.scalars(statement.order_by(InpatientAuditEvent.created_at.desc()).offset(skip).limit(limit)).all())

    def occupancy_counts(self, *, ward_id: Optional[UUID] = None, department_id: Optional[UUID] = None) -> dict[str, int | float]:
        statement = select(InpatientBed.status, func.count(InpatientBed.id)).group_by(InpatientBed.status)
        if ward_id:
            statement = statement.where(InpatientBed.ward_id == ward_id)
        if department_id:
            statement = statement.join(InpatientWard, InpatientBed.ward_id == InpatientWard.id).where(
                InpatientWard.department_id == department_id
            )
        counts = dict(self.db.execute(statement).all())
        return occupancy_summary({str(key): int(value) for key, value in counts.items()})

    def active_admission_count(self, *, ward_id: Optional[UUID] = None, department_id: Optional[UUID] = None) -> int:
        statement = select(func.count(InpatientAdmission.id)).where(InpatientAdmission.status.in_(ACTIVE_ADMISSION_STATUSES))
        if ward_id:
            statement = statement.where(InpatientAdmission.current_ward_id == ward_id)
        if department_id:
            statement = statement.where(InpatientAdmission.department_id == department_id)
        return int(self.db.scalar(statement) or 0)

    def count_admissions(
        self,
        status_values: set[str],
        *,
        ward_id: Optional[UUID] = None,
        department_id: Optional[UUID] = None,
    ) -> int:
        statement = select(func.count(InpatientAdmission.id)).where(InpatientAdmission.status.in_(status_values))
        if ward_id:
            statement = statement.where(InpatientAdmission.current_ward_id == ward_id)
        if department_id:
            statement = statement.where(InpatientAdmission.department_id == department_id)
        return int(self.db.scalar(statement) or 0)

    def count_open_transfer_requests(self, *, ward_id: Optional[UUID] = None, department_id: Optional[UUID] = None) -> int:
        statement = select(func.count(InpatientTransferRequest.id)).where(InpatientTransferRequest.status == "pending")
        if ward_id:
            statement = statement.where(
                or_(InpatientTransferRequest.from_ward_id == ward_id, InpatientTransferRequest.requested_ward_id == ward_id)
            )
        if department_id:
            statement = statement.join(InpatientAdmission, InpatientTransferRequest.admission_id == InpatientAdmission.id).where(
                InpatientAdmission.department_id == department_id
            )
        return int(self.db.scalar(statement) or 0)

    def count_open_tasks(
        self,
        *,
        overdue_before: Optional[datetime] = None,
        ward_id: Optional[UUID] = None,
        department_id: Optional[UUID] = None,
    ) -> int:
        statement = select(func.count(InpatientTask.id)).where(InpatientTask.status.in_(("open", "in_progress")))
        if ward_id or department_id:
            statement = statement.join(InpatientAdmission, InpatientTask.admission_id == InpatientAdmission.id)
        if ward_id:
            statement = statement.where(InpatientAdmission.current_ward_id == ward_id)
        if department_id:
            statement = statement.where(InpatientAdmission.department_id == department_id)
        if overdue_before:
            statement = statement.where(InpatientTask.due_at <= overdue_before)
        return int(self.db.scalar(statement) or 0)

    def count_critical_vitals(self, *, ward_id: Optional[UUID] = None, department_id: Optional[UUID] = None) -> int:
        statement = select(func.count(InpatientVitalSign.id)).where(InpatientVitalSign.is_critical.is_(True))
        if ward_id or department_id:
            statement = statement.join(InpatientAdmission, InpatientVitalSign.admission_id == InpatientAdmission.id)
        if ward_id:
            statement = statement.where(InpatientAdmission.current_ward_id == ward_id)
        if department_id:
            statement = statement.where(InpatientAdmission.department_id == department_id)
        return int(self.db.scalar(statement) or 0)

    def discharge_queue_count(self, *, ward_id: Optional[UUID] = None, department_id: Optional[UUID] = None) -> int:
        statement = select(func.count(InpatientAdmission.id)).where(
            InpatientAdmission.status.in_(ACTIVE_ADMISSION_STATUSES),
            InpatientAdmission.discharge_ready_at.is_not(None),
        )
        if ward_id:
            statement = statement.where(InpatientAdmission.current_ward_id == ward_id)
        if department_id:
            statement = statement.where(InpatientAdmission.department_id == department_id)
        return int(
            self.db.scalar(statement)
            or 0
        )

    def bed_board_wards(self, *, ward_id: Optional[UUID] = None, department_id: Optional[UUID] = None) -> list[InpatientWard]:
        statement = (
            select(InpatientWard)
            .options(
                selectinload(InpatientWard.department),
                selectinload(InpatientWard.rooms).selectinload(InpatientRoom.beds),
                selectinload(InpatientWard.beds),
            )
            .where(InpatientWard.is_active.is_(True))
        )
        if ward_id:
            statement = statement.where(InpatientWard.id == ward_id)
        if department_id:
            statement = statement.where(InpatientWard.department_id == department_id)
        wards = list(self.db.scalars(statement.order_by(InpatientWard.name.asc())).unique().all())
        return self.attach_ward_occupancy(wards)

    def active_admissions_by_bed(self, bed_ids: list[UUID]) -> dict[UUID, InpatientAdmission]:
        if not bed_ids:
            return {}
        admissions = self.db.scalars(
            select(InpatientAdmission)
            .options(*self._admission_options())
            .where(
                InpatientAdmission.current_bed_id.in_(bed_ids),
                InpatientAdmission.status.in_(ACTIVE_ADMISSION_STATUSES),
            )
        ).unique()
        return {admission.current_bed_id: admission for admission in admissions if admission.current_bed_id}
