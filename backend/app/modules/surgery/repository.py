from __future__ import annotations

from collections import defaultdict
from datetime import datetime, time, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.patient import Patient
from app.models.user import User
from app.modules.surgery.models import ORRoom, SurgeryAuditEvent, SurgicalCase, SurgicalSupplyUsage
from app.modules.surgery.schemas import SurgicalTimerSummary
from app.services.access_control import filter_surgical_case_statement


ACTIVE_SURGERY_STATUSES = {
    "requested",
    "scheduled",
    "pre_op",
    "patient_arriving",
    "in_operation",
    "closing",
    "pacu",
}
TERMINAL_SURGERY_STATUSES = {"completed", "cancelled"}
ROOM_BUSY_STATUSES = {"preparing", "patient_arriving", "in_operation", "closing"}


def minutes_between(start: Optional[datetime], end: Optional[datetime]) -> Optional[int]:
    if not start or not end or end < start:
        return None
    return int((end - start).total_seconds() // 60)


class SurgeryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _case_options(self):
        return (
            selectinload(SurgicalCase.patient),
            selectinload(SurgicalCase.visit),
            selectinload(SurgicalCase.admission),
            selectinload(SurgicalCase.ed_encounter),
            selectinload(SurgicalCase.department),
            selectinload(SurgicalCase.destination_department),
            selectinload(SurgicalCase.room).selectinload(ORRoom.department),
            selectinload(SurgicalCase.room).selectinload(ORRoom.stock_location),
            selectinload(SurgicalCase.surgeon),
            selectinload(SurgicalCase.assistant_surgeon),
            selectinload(SurgicalCase.anesthesiologist),
            selectinload(SurgicalCase.scrub_nurse),
            selectinload(SurgicalCase.circulating_nurse),
            selectinload(SurgicalCase.or_technician),
            selectinload(SurgicalCase.checklist),
            selectinload(SurgicalCase.supply_usages),
            selectinload(SurgicalCase.supply_usages).selectinload(SurgicalSupplyUsage.item),
            selectinload(SurgicalCase.supply_usages).selectinload(SurgicalSupplyUsage.location),
            selectinload(SurgicalCase.anesthesia_events),
            selectinload(SurgicalCase.complications),
        )

    def _room_options(self):
        return (selectinload(ORRoom.department), selectinload(ORRoom.stock_location))

    def get_room(self, room_id: UUID) -> Optional[ORRoom]:
        room = self.db.scalar(select(ORRoom).options(*self._room_options()).where(ORRoom.id == room_id))
        if room:
            self.attach_room_state([room])
        return room

    def get_room_by_number(self, department_id: Optional[UUID], room_number: str) -> Optional[ORRoom]:
        statement = select(ORRoom).where(func.lower(ORRoom.room_number) == room_number.lower())
        if department_id:
            statement = statement.where(ORRoom.department_id == department_id)
        else:
            statement = statement.where(ORRoom.department_id.is_(None))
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
    ) -> list[ORRoom]:
        statement = select(ORRoom).options(*self._room_options())
        if department_id:
            statement = statement.where(ORRoom.department_id == department_id)
        if status_filter:
            statement = statement.where(ORRoom.status == status_filter)
        if room_type:
            statement = statement.where(ORRoom.room_type == room_type)
        if available_only:
            statement = statement.where(ORRoom.status == "available")
        rooms = list(self.db.scalars(statement.order_by(ORRoom.room_number.asc()).offset(skip).limit(limit)).all())
        return self.attach_room_state(rooms)

    def get_case(self, case_id: UUID) -> Optional[SurgicalCase]:
        case = self.db.scalar(select(SurgicalCase).options(*self._case_options()).where(SurgicalCase.id == case_id))
        if case:
            self.attach_timers([case])
        return case

    def get_case_by_number(self, case_number: str) -> Optional[SurgicalCase]:
        return self.db.scalar(select(SurgicalCase).where(SurgicalCase.case_number == case_number))

    def list_cases(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        department_id: Optional[UUID],
        room_id: Optional[UUID],
        status_filter: Optional[str],
        case_type: Optional[str],
        priority: Optional[str],
        surgeon_id: Optional[UUID],
        patient_id: Optional[UUID],
        date_from: Optional[datetime],
        date_to: Optional[datetime],
        pacu_only: bool,
        current_user: Optional[User],
    ) -> list[SurgicalCase]:
        statement = select(SurgicalCase).join(Patient).options(*self._case_options())
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    SurgicalCase.case_number.ilike(search),
                    SurgicalCase.procedure_type.ilike(search),
                    SurgicalCase.surgical_specialty.ilike(search),
                    SurgicalCase.diagnosis.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.last_name.ilike(search),
                )
            )
        if department_id:
            statement = statement.where(SurgicalCase.department_id == department_id)
        if room_id:
            statement = statement.where(SurgicalCase.room_id == room_id)
        if status_filter:
            statement = statement.where(SurgicalCase.status == status_filter)
        if case_type:
            statement = statement.where(SurgicalCase.case_type == case_type)
        if priority:
            statement = statement.where(SurgicalCase.priority == priority)
        if surgeon_id:
            statement = statement.where(
                or_(
                    SurgicalCase.surgeon_id == surgeon_id,
                    SurgicalCase.assistant_surgeon_id == surgeon_id,
                    SurgicalCase.anesthesiologist_id == surgeon_id,
                )
            )
        if patient_id:
            statement = statement.where(SurgicalCase.patient_id == patient_id)
        if date_from:
            statement = statement.where(SurgicalCase.scheduled_start_at >= date_from)
        if date_to:
            statement = statement.where(SurgicalCase.scheduled_start_at <= date_to)
        if pacu_only:
            statement = statement.where(SurgicalCase.status == "pacu")
        if current_user is not None:
            statement = filter_surgical_case_statement(statement, self.db, current_user)
        rows = list(
            self.db.scalars(
                statement.order_by(SurgicalCase.scheduled_start_at.asc().nulls_last(), SurgicalCase.created_at.desc())
                .offset(skip)
                .limit(limit)
            )
            .unique()
            .all()
        )
        return self.attach_timers(rows)

    def active_cases(self, current_user: Optional[User] = None, department_id: Optional[UUID] = None) -> list[SurgicalCase]:
        statement = select(SurgicalCase).options(*self._case_options()).where(SurgicalCase.status.in_(ACTIVE_SURGERY_STATUSES))
        if department_id:
            statement = statement.where(SurgicalCase.department_id == department_id)
        if current_user is not None:
            statement = filter_surgical_case_statement(statement, self.db, current_user)
        rows = list(
            self.db.scalars(statement.order_by(SurgicalCase.scheduled_start_at.asc().nulls_last(), SurgicalCase.created_at.asc()))
            .unique()
            .all()
        )
        return self.attach_timers(rows)

    def calendar_cases(
        self,
        *,
        start_at: datetime,
        end_at: datetime,
        department_id: Optional[UUID],
        room_id: Optional[UUID],
        current_user: User,
    ) -> list[SurgicalCase]:
        statement = (
            select(SurgicalCase)
            .options(*self._case_options())
            .where(SurgicalCase.scheduled_start_at.is_not(None), SurgicalCase.scheduled_start_at >= start_at, SurgicalCase.scheduled_start_at <= end_at)
        )
        if department_id:
            statement = statement.where(SurgicalCase.department_id == department_id)
        if room_id:
            statement = statement.where(SurgicalCase.room_id == room_id)
        statement = filter_surgical_case_statement(statement, self.db, current_user)
        rows = list(self.db.scalars(statement.order_by(SurgicalCase.scheduled_start_at.asc())).unique().all())
        return self.attach_timers(rows)

    def scheduled_today(self, current_user: User, department_id: Optional[UUID] = None) -> list[SurgicalCase]:
        now = datetime.now(timezone.utc)
        start = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
        end = datetime.combine(now.date(), time.max, tzinfo=timezone.utc)
        return self.calendar_cases(
            start_at=start,
            end_at=end,
            department_id=department_id,
            room_id=None,
            current_user=current_user,
        )

    def attach_timers(self, cases: list[SurgicalCase]) -> list[SurgicalCase]:
        now = datetime.now(timezone.utc)
        for case in cases:
            delay_minutes = 0
            minutes_until_scheduled: Optional[int] = None
            if case.scheduled_start_at:
                if case.procedure_start_at:
                    delay_minutes = max(minutes_between(case.scheduled_start_at, case.procedure_start_at) or 0, 0)
                elif case.status not in TERMINAL_SURGERY_STATUSES and now > case.scheduled_start_at:
                    delay_minutes = max(minutes_between(case.scheduled_start_at, now) or 0, 0)
                else:
                    minutes_until_scheduled = minutes_between(now, case.scheduled_start_at)
            procedure_minutes = minutes_between(case.procedure_start_at, case.procedure_end_at or (now if case.status == "in_operation" else None))
            pacu_minutes = minutes_between(case.pacu_assigned_at, case.pacu_discharged_at or (now if case.status == "pacu" else None))
            breaches: list[str] = []
            if delay_minutes > 15:
                breaches.append("or_delay")
            if case.pre_op_status in {"incomplete", "blocked"} and case.status in {"scheduled", "pre_op", "patient_arriving"}:
                breaches.append("missing_preop_checklist")
            if case.priority in {"emergent", "stat"} and case.status in {"requested", "scheduled", "pre_op"}:
                breaches.append("emergency_surgery")
            setattr(
                case,
                "timer_summary",
                SurgicalTimerSummary(
                    minutes_until_scheduled=minutes_until_scheduled,
                    delay_minutes=delay_minutes,
                    procedure_minutes=procedure_minutes,
                    pacu_minutes=pacu_minutes,
                    breached_thresholds=breaches,
                ),
            )
        return cases

    def attach_room_state(self, rooms: list[ORRoom]) -> list[ORRoom]:
        if not rooms:
            return rooms
        room_ids = [room.id for room in rooms]
        active_rows = self.db.scalars(
            select(SurgicalCase)
            .options(selectinload(SurgicalCase.patient))
            .where(SurgicalCase.room_id.in_(room_ids), SurgicalCase.status.in_(ACTIVE_SURGERY_STATUSES))
            .order_by(SurgicalCase.scheduled_start_at.asc().nulls_last(), SurgicalCase.created_at.asc())
        ).all()
        by_room: dict[UUID, SurgicalCase] = {}
        for case in active_rows:
            if case.room_id:
                by_room.setdefault(case.room_id, case)
        for room in rooms:
            active_case = by_room.get(room.id)
            setattr(room, "active_case_id", active_case.id if active_case else None)
            setattr(room, "active_case_number", active_case.case_number if active_case else None)
            if active_case and active_case.patient:
                setattr(room, "active_patient_name", f"{active_case.patient.first_name} {active_case.patient.last_name}")
            else:
                setattr(room, "active_patient_name", None)
        return rooms

    def conflicts(
        self,
        *,
        case_id: Optional[UUID],
        room_id: UUID,
        start_at: datetime,
        end_at: datetime,
        team_user_ids: list[UUID],
    ) -> list[str]:
        statement = (
            select(SurgicalCase)
            .where(
                SurgicalCase.status.notin_(TERMINAL_SURGERY_STATUSES),
                SurgicalCase.scheduled_start_at.is_not(None),
                SurgicalCase.scheduled_end_at.is_not(None),
                SurgicalCase.scheduled_start_at < end_at,
                SurgicalCase.scheduled_end_at > start_at,
            )
        )
        if case_id:
            statement = statement.where(SurgicalCase.id != case_id)
        room_conflict = self.db.scalar(statement.where(SurgicalCase.room_id == room_id))
        conflicts: list[str] = []
        if room_conflict:
            conflicts.append(f"room:{room_conflict.case_number}")
        for user_id in team_user_ids:
            staff_conflict = self.db.scalar(
                statement.where(
                    or_(
                        SurgicalCase.surgeon_id == user_id,
                        SurgicalCase.assistant_surgeon_id == user_id,
                        SurgicalCase.anesthesiologist_id == user_id,
                        SurgicalCase.scrub_nurse_id == user_id,
                        SurgicalCase.circulating_nurse_id == user_id,
                        SurgicalCase.or_technician_id == user_id,
                    )
                )
            )
            if staff_conflict:
                conflicts.append(f"staff:{user_id}:{staff_conflict.case_number}")
        return conflicts

    def dashboard_metrics(self, active_cases: list[SurgicalCase], today_cases: list[SurgicalCase], rooms: list[ORRoom]):
        grouped: dict[str, int] = defaultdict(int)
        for case in active_cases:
            grouped[case.status] += 1
        delayed = sum(1 for case in active_cases if getattr(case, "timer_summary", None) and case.timer_summary.delay_minutes > 15)
        busy_rooms = sum(1 for room in rooms if room.status in ROOM_BUSY_STATUSES or getattr(room, "active_case_id", None))
        total_rooms = len(rooms)
        return {
            "scheduled_today": len(today_cases),
            "active_cases": len(active_cases),
            "in_operation": grouped["in_operation"],
            "pre_op_incomplete": sum(1 for case in active_cases if case.pre_op_status in {"incomplete", "blocked"}),
            "pacu": grouped["pacu"],
            "delayed": delayed,
            "cancelled_today": sum(1 for case in today_cases if case.status == "cancelled"),
            "total_rooms": total_rooms,
            "available_rooms": sum(1 for room in rooms if room.status == "available"),
            "room_occupancy_rate": round((busy_rooms / total_rooms) * 100, 1) if total_rooms else 0.0,
        }

    def add_audit_event(
        self,
        *,
        actor_id: Optional[UUID],
        entity_type: str,
        entity_id: Optional[str],
        action: str,
        case_id: Optional[UUID] = None,
        patient_id: Optional[UUID] = None,
        department_id: Optional[UUID] = None,
        details: Optional[dict[str, object]] = None,
    ) -> SurgeryAuditEvent:
        event = SurgeryAuditEvent(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            case_id=case_id,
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
        case_id: Optional[UUID],
        patient_id: Optional[UUID],
        entity_type: Optional[str],
        entity_id: Optional[str],
    ) -> list[SurgeryAuditEvent]:
        statement = select(SurgeryAuditEvent)
        if case_id:
            statement = statement.where(SurgeryAuditEvent.case_id == case_id)
        if patient_id:
            statement = statement.where(SurgeryAuditEvent.patient_id == patient_id)
        if entity_type:
            statement = statement.where(SurgeryAuditEvent.entity_type == entity_type)
        if entity_id:
            statement = statement.where(SurgeryAuditEvent.entity_id == entity_id)
        return list(self.db.scalars(statement.order_by(SurgeryAuditEvent.created_at.desc()).offset(skip).limit(limit)).all())
