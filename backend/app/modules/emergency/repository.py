from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.patient import Patient
from app.models.user import User
from app.modules.emergency.models import (
    DEFAULT_ESCALATION_MINUTES,
    DEFAULT_TARGET_PROVIDER_MINUTES,
    DEFAULT_TARGET_TRIAGE_MINUTES,
    EDAcuityLevel,
    EDAuditEvent,
    EDEncounter,
    EDEscalationEvent,
    EDRoom,
    EDRoomAssignment,
)
from app.modules.emergency.schemas import EDQueueName, EDTimerSummary
from app.modules.imaging.models import ImagingOrder
from app.modules.laboratory.models import LabOrder
from app.services.access_control import filter_ed_encounter_statement


ACTIVE_ED_STATUSES = {
    "arrived",
    "waiting_triage",
    "in_triage",
    "triaged",
    "waiting_provider",
    "with_provider",
    "lab_imaging_pending",
    "admission_pending",
    "discharge_pending",
}
TERMINAL_ED_STATUSES = {"discharged", "admitted", "transferred", "left_without_being_seen", "cancelled"}


def minutes_between(start: Optional[datetime], end: Optional[datetime]) -> Optional[int]:
    if not start or not end or end < start:
        return None
    return int((end - start).total_seconds() // 60)


class EmergencyRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _encounter_options(self):
        return (
            selectinload(EDEncounter.patient),
            selectinload(EDEncounter.visit),
            selectinload(EDEncounter.department),
            selectinload(EDEncounter.destination_department),
            selectinload(EDEncounter.acuity_level),
            selectinload(EDEncounter.room).selectinload(EDRoom.department),
            selectinload(EDEncounter.room).selectinload(EDRoom.stock_location),
            selectinload(EDEncounter.assigned_provider),
            selectinload(EDEncounter.triage_nurse),
            selectinload(EDEncounter.primary_nurse),
        )

    def _room_options(self):
        return (selectinload(EDRoom.department), selectinload(EDRoom.stock_location))

    def get_acuity_level(self, acuity_level_id: UUID) -> Optional[EDAcuityLevel]:
        return self.db.get(EDAcuityLevel, acuity_level_id)

    def get_acuity_by_score(self, score: int, system: str = "ESI") -> Optional[EDAcuityLevel]:
        return self.db.scalar(
            select(EDAcuityLevel).where(
                EDAcuityLevel.system == system,
                EDAcuityLevel.level == score,
                EDAcuityLevel.is_active.is_(True),
            )
        )

    def list_acuity_levels(self, *, active_only: bool = False, system: Optional[str] = None) -> list[EDAcuityLevel]:
        statement = select(EDAcuityLevel)
        if active_only:
            statement = statement.where(EDAcuityLevel.is_active.is_(True))
        if system:
            statement = statement.where(EDAcuityLevel.system == system)
        return list(self.db.scalars(statement.order_by(EDAcuityLevel.system.asc(), EDAcuityLevel.level.asc())).all())

    def get_room(self, room_id: UUID) -> Optional[EDRoom]:
        room = self.db.scalar(select(EDRoom).options(*self._room_options()).where(EDRoom.id == room_id))
        if room:
            self.attach_room_state([room])
        return room

    def get_room_by_number(self, department_id: Optional[UUID], room_number: str) -> Optional[EDRoom]:
        statement = select(EDRoom).where(func.lower(EDRoom.room_number) == room_number.lower())
        if department_id:
            statement = statement.where(EDRoom.department_id == department_id)
        else:
            statement = statement.where(EDRoom.department_id.is_(None))
        return self.db.scalar(statement)

    def list_rooms(
        self,
        *,
        skip: int,
        limit: int,
        department_id: Optional[UUID],
        status_filter: Optional[str],
        room_type: Optional[str],
        available_only: bool,
    ) -> list[EDRoom]:
        statement = select(EDRoom).options(*self._room_options())
        if department_id:
            statement = statement.where(EDRoom.department_id == department_id)
        if status_filter:
            statement = statement.where(EDRoom.status == status_filter)
        if room_type:
            statement = statement.where(EDRoom.room_type == room_type)
        if available_only:
            statement = statement.where(EDRoom.status == "available")
        rooms = list(self.db.scalars(statement.order_by(EDRoom.room_number.asc()).offset(skip).limit(limit)).all())
        return self.attach_room_state(rooms)

    def get_encounter(self, encounter_id: UUID) -> Optional[EDEncounter]:
        encounter = self.db.scalar(select(EDEncounter).options(*self._encounter_options()).where(EDEncounter.id == encounter_id))
        if encounter:
            self.attach_timers([encounter])
        return encounter

    def get_encounter_by_number(self, encounter_number: str) -> Optional[EDEncounter]:
        return self.db.scalar(select(EDEncounter).where(EDEncounter.encounter_number == encounter_number))

    def list_encounters(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        department_id: Optional[UUID],
        status_filter: Optional[str],
        arrival_mode: Optional[str],
        acuity_score: Optional[int],
        queue: Optional[str],
        critical_only: bool,
        current_user: Optional[User],
    ) -> list[EDEncounter]:
        statement = select(EDEncounter).join(Patient).options(*self._encounter_options())
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    EDEncounter.encounter_number.ilike(search),
                    EDEncounter.chief_complaint.ilike(search),
                    EDEncounter.ambulance_unit.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.last_name.ilike(search),
                )
            )
        if department_id:
            statement = statement.where(EDEncounter.department_id == department_id)
        if status_filter:
            statement = statement.where(EDEncounter.status == status_filter)
        if arrival_mode:
            statement = statement.where(EDEncounter.arrival_mode == arrival_mode)
        if acuity_score is not None:
            statement = statement.where(EDEncounter.acuity_score == acuity_score)
        if queue:
            statement = self.apply_queue_filter(statement, queue)
        if critical_only:
            statement = statement.where(self.critical_predicate())
        if current_user is not None:
            statement = filter_ed_encounter_statement(statement, self.db, current_user)
        rows = list(
            self.db.scalars(
                statement.order_by(EDEncounter.arrived_at.asc(), EDEncounter.created_at.asc()).offset(skip).limit(limit)
            )
            .unique()
            .all()
        )
        return self.attach_timers(rows)

    def active_encounters(self, current_user: Optional[User] = None, department_id: Optional[UUID] = None) -> list[EDEncounter]:
        statement = select(EDEncounter).options(*self._encounter_options()).where(EDEncounter.status.in_(ACTIVE_ED_STATUSES))
        if department_id:
            statement = statement.where(EDEncounter.department_id == department_id)
        if current_user is not None:
            statement = filter_ed_encounter_statement(statement, self.db, current_user)
        rows = list(self.db.scalars(statement.order_by(EDEncounter.arrived_at.asc())).unique().all())
        return self.attach_timers(rows)

    def critical_predicate(self):
        return or_(
            EDEncounter.acuity_score.in_([1, 2]),
            EDEncounter.trauma_flag.is_(True),
            EDEncounter.sepsis_flag.is_(True),
            EDEncounter.stroke_flag.is_(True),
        )

    def apply_queue_filter(self, statement, queue: str):
        if queue == EDQueueName.waiting_room.value:
            return statement.where(EDEncounter.status.in_(["arrived", "waiting_triage"]))
        if queue == EDQueueName.triage.value:
            return statement.where(EDEncounter.status.in_(["waiting_triage", "in_triage"]))
        if queue == EDQueueName.provider.value:
            return statement.where(EDEncounter.status.in_(["triaged", "waiting_provider"]))
        if queue == EDQueueName.lab_imaging_pending.value:
            return statement.where(EDEncounter.status == "lab_imaging_pending")
        if queue == EDQueueName.admission.value:
            return statement.where(EDEncounter.status == "admission_pending")
        if queue == EDQueueName.discharge.value:
            return statement.where(EDEncounter.status == "discharge_pending")
        if queue == EDQueueName.critical.value:
            return statement.where(self.critical_predicate(), EDEncounter.status.in_(ACTIVE_ED_STATUSES))
        return statement

    def queues(self, current_user: User, department_id: Optional[UUID] = None, limit_per_queue: int = 25) -> dict[str, list[EDEncounter]]:
        return {
            "waiting_room": self.list_encounters(
                skip=0,
                limit=limit_per_queue,
                q=None,
                department_id=department_id,
                status_filter=None,
                arrival_mode=None,
                acuity_score=None,
                queue=EDQueueName.waiting_room.value,
                critical_only=False,
                current_user=current_user,
            ),
            "triage_queue": self.list_encounters(
                skip=0,
                limit=limit_per_queue,
                q=None,
                department_id=department_id,
                status_filter=None,
                arrival_mode=None,
                acuity_score=None,
                queue=EDQueueName.triage.value,
                critical_only=False,
                current_user=current_user,
            ),
            "provider_queue": self.list_encounters(
                skip=0,
                limit=limit_per_queue,
                q=None,
                department_id=department_id,
                status_filter=None,
                arrival_mode=None,
                acuity_score=None,
                queue=EDQueueName.provider.value,
                critical_only=False,
                current_user=current_user,
            ),
            "lab_imaging_pending_queue": self.list_encounters(
                skip=0,
                limit=limit_per_queue,
                q=None,
                department_id=department_id,
                status_filter=None,
                arrival_mode=None,
                acuity_score=None,
                queue=EDQueueName.lab_imaging_pending.value,
                critical_only=False,
                current_user=current_user,
            ),
            "admission_queue": self.list_encounters(
                skip=0,
                limit=limit_per_queue,
                q=None,
                department_id=department_id,
                status_filter=None,
                arrival_mode=None,
                acuity_score=None,
                queue=EDQueueName.admission.value,
                critical_only=False,
                current_user=current_user,
            ),
            "discharge_queue": self.list_encounters(
                skip=0,
                limit=limit_per_queue,
                q=None,
                department_id=department_id,
                status_filter=None,
                arrival_mode=None,
                acuity_score=None,
                queue=EDQueueName.discharge.value,
                critical_only=False,
                current_user=current_user,
            ),
            "critical_patient_queue": self.list_encounters(
                skip=0,
                limit=limit_per_queue,
                q=None,
                department_id=department_id,
                status_filter=None,
                arrival_mode=None,
                acuity_score=None,
                queue=EDQueueName.critical.value,
                critical_only=True,
                current_user=current_user,
            ),
        }

    def attach_timers(self, encounters: list[EDEncounter]) -> list[EDEncounter]:
        now = datetime.now(timezone.utc)
        for encounter in encounters:
            lab_time = encounter.first_lab_ordered_at or self._first_lab_time(encounter)
            imaging_time = encounter.first_imaging_ordered_at or self._first_imaging_time(encounter)
            provider_time = encounter.provider_seen_at
            closed_at = encounter.discharged_at or encounter.admitted_at or encounter.transferred_at
            end = closed_at or now
            wait_minutes = minutes_between(encounter.arrived_at, provider_time or end) or 0
            door_to_provider = minutes_between(encounter.arrived_at, provider_time or (None if encounter.status in TERMINAL_ED_STATUSES else now))
            door_to_lab = minutes_between(encounter.arrived_at, lab_time)
            door_to_imaging = minutes_between(encounter.arrived_at, imaging_time)
            unattended = minutes_between(encounter.last_staff_contact_at or encounter.triaged_at or encounter.arrived_at, now)
            breaches: list[str] = []
            acuity = encounter.acuity_level
            target_triage = acuity.target_triage_minutes if acuity else DEFAULT_TARGET_TRIAGE_MINUTES
            target_provider = acuity.target_provider_minutes if acuity else DEFAULT_TARGET_PROVIDER_MINUTES
            escalation_minutes = acuity.escalation_minutes if acuity else DEFAULT_ESCALATION_MINUTES
            if encounter.triaged_at is None and minutes_between(encounter.arrived_at, now) and minutes_between(encounter.arrived_at, now) > target_triage:
                breaches.append("triage_delay")
            if provider_time is None and door_to_provider is not None and door_to_provider > target_provider:
                breaches.append("provider_delay")
            if provider_time is None and door_to_provider is not None and door_to_provider > escalation_minutes:
                breaches.append("critical_wait_time")
            if (encounter.acuity_score or 5) <= 2 and unattended is not None and unattended > 15:
                breaches.append("unattended_critical")
            setattr(
                encounter,
                "timer_summary",
                EDTimerSummary(
                    wait_minutes=wait_minutes,
                    door_to_provider_minutes=door_to_provider,
                    door_to_lab_minutes=door_to_lab,
                    door_to_imaging_minutes=door_to_imaging,
                    unattended_minutes=unattended,
                    breached_thresholds=breaches,
                ),
            )
        return encounters

    def _first_lab_time(self, encounter: EDEncounter) -> Optional[datetime]:
        statement = select(func.min(LabOrder.requested_at)).where(LabOrder.patient_id == encounter.patient_id)
        if encounter.visit_id:
            statement = statement.where(or_(LabOrder.visit_id == encounter.visit_id, LabOrder.requested_at >= encounter.arrived_at))
        else:
            statement = statement.where(LabOrder.requested_at >= encounter.arrived_at)
        return self.db.scalar(statement)

    def _first_imaging_time(self, encounter: EDEncounter) -> Optional[datetime]:
        statement = select(func.min(ImagingOrder.ordered_at)).where(ImagingOrder.patient_id == encounter.patient_id)
        if encounter.visit_id:
            statement = statement.where(or_(ImagingOrder.visit_id == encounter.visit_id, ImagingOrder.ordered_at >= encounter.arrived_at))
        else:
            statement = statement.where(ImagingOrder.ordered_at >= encounter.arrived_at)
        return self.db.scalar(statement)

    def attach_room_state(self, rooms: list[EDRoom]) -> list[EDRoom]:
        if not rooms:
            return rooms
        room_ids = [room.id for room in rooms]
        active_rows = self.db.scalars(
            select(EDEncounter)
            .options(selectinload(EDEncounter.patient))
            .where(EDEncounter.room_id.in_(room_ids), EDEncounter.status.in_(ACTIVE_ED_STATUSES))
            .order_by(EDEncounter.arrived_at.asc())
        ).all()
        by_room: dict[UUID, EDEncounter] = {}
        for encounter in active_rows:
            by_room.setdefault(encounter.room_id, encounter)  # type: ignore[arg-type]
        for room in rooms:
            encounter = by_room.get(room.id)
            setattr(room, "active_encounter_id", encounter.id if encounter else None)
            if encounter and encounter.patient:
                setattr(room, "active_patient_name", f"{encounter.patient.first_name} {encounter.patient.last_name}")
            else:
                setattr(room, "active_patient_name", None)
        return rooms

    def dashboard_metrics(self, encounters: list[EDEncounter], rooms: list[EDRoom]):
        grouped: dict[str, int] = defaultdict(int)
        total_wait = 0
        for encounter in encounters:
            grouped[encounter.status] += 1
            total_wait += encounter.timer_summary.wait_minutes if getattr(encounter, "timer_summary", None) else 0
        critical = sum(
            1
            for encounter in encounters
            if (encounter.acuity_score or 5) <= 2 or encounter.trauma_flag or encounter.sepsis_flag or encounter.stroke_flag
        )
        occupied_rooms = sum(1 for room in rooms if room.status == "occupied" or getattr(room, "active_encounter_id", None))
        total_rooms = len(rooms)
        return {
            "active": len(encounters),
            "waiting": grouped["arrived"] + grouped["waiting_triage"],
            "triage": grouped["in_triage"] + grouped["triaged"],
            "provider": grouped["waiting_provider"] + grouped["with_provider"],
            "lab_imaging_pending": grouped["lab_imaging_pending"],
            "admission": grouped["admission_pending"],
            "discharge": grouped["discharge_pending"],
            "critical": critical,
            "ambulance_en_route_or_arrived": sum(1 for encounter in encounters if encounter.arrival_mode == "ambulance"),
            "occupied_rooms": occupied_rooms,
            "total_rooms": total_rooms,
            "room_occupancy_rate": round((occupied_rooms / total_rooms) * 100, 1) if total_rooms else 0.0,
            "average_wait_minutes": int(total_wait / len(encounters)) if encounters else 0,
        }

    def list_escalations(
        self,
        *,
        skip: int,
        limit: int,
        status_filter: Optional[str],
        alert_type: Optional[str],
        department_id: Optional[UUID],
    ) -> list[EDEscalationEvent]:
        statement = select(EDEscalationEvent).options(selectinload(EDEscalationEvent.encounter).options(*self._encounter_options()))
        if status_filter:
            statement = statement.where(EDEscalationEvent.status == status_filter)
        if alert_type:
            statement = statement.where(EDEscalationEvent.alert_type == alert_type)
        if department_id:
            statement = statement.where(EDEscalationEvent.department_id == department_id)
        return list(
            self.db.scalars(statement.order_by(EDEscalationEvent.created_at.desc()).offset(skip).limit(limit)).unique().all()
        )

    def get_open_escalation(self, dedupe_key: str) -> Optional[EDEscalationEvent]:
        return self.db.scalar(select(EDEscalationEvent).where(EDEscalationEvent.dedupe_key == dedupe_key))

    def active_room_assignment(self, encounter_id: UUID) -> Optional[EDRoomAssignment]:
        return self.db.scalar(
            select(EDRoomAssignment).where(
                EDRoomAssignment.encounter_id == encounter_id,
                EDRoomAssignment.is_active.is_(True),
            )
        )

    def add_audit_event(
        self,
        *,
        actor_id: Optional[UUID],
        entity_type: str,
        entity_id: Optional[str],
        action: str,
        encounter_id: Optional[UUID] = None,
        patient_id: Optional[UUID] = None,
        department_id: Optional[UUID] = None,
        details: Optional[dict[str, object]] = None,
    ) -> EDAuditEvent:
        event = EDAuditEvent(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            encounter_id=encounter_id,
            patient_id=patient_id,
            department_id=department_id,
            details=details,
        )
        self.db.add(event)
        return event

    def list_audit_events(
        self,
        *,
        skip: int,
        limit: int,
        encounter_id: Optional[UUID],
        patient_id: Optional[UUID],
        entity_type: Optional[str],
        entity_id: Optional[str],
    ) -> list[EDAuditEvent]:
        statement = select(EDAuditEvent)
        if encounter_id:
            statement = statement.where(EDAuditEvent.encounter_id == encounter_id)
        if patient_id:
            statement = statement.where(EDAuditEvent.patient_id == patient_id)
        if entity_type:
            statement = statement.where(EDAuditEvent.entity_type == entity_type)
        if entity_id:
            statement = statement.where(EDAuditEvent.entity_id == entity_id)
        return list(self.db.scalars(statement.order_by(EDAuditEvent.created_at.desc()).offset(skip).limit(limit)).all())

