from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.user import User
from app.modules.clinical.models import (
    ClinicalAuditEvent,
    ClinicalCarePlan,
    ClinicalCarePlanGoal,
    ClinicalCarePlanIntervention,
    ClinicalCarePlanProgress,
    ClinicalDischargeSummary,
    ClinicalNote,
    ClinicalNoteAddendum,
    ClinicalNoteRevision,
    ClinicalOrder,
)
from app.services.access_control import filter_clinical_care_plan_statement, filter_clinical_note_statement, filter_clinical_order_statement


class ClinicalRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_note_by_number(self, note_number: str) -> Optional[ClinicalNote]:
        return self.db.scalar(select(ClinicalNote).where(ClinicalNote.note_number == note_number))

    def get_order_by_number(self, order_number: str) -> Optional[ClinicalOrder]:
        return self.db.scalar(select(ClinicalOrder).where(ClinicalOrder.order_number == order_number))

    def get_note(self, note_id: UUID) -> Optional[ClinicalNote]:
        return self.db.scalar(
            select(ClinicalNote)
            .options(
                selectinload(ClinicalNote.addenda).selectinload(ClinicalNoteAddendum.author),
                selectinload(ClinicalNote.revisions),
                selectinload(ClinicalNote.author),
                selectinload(ClinicalNote.signed_by),
            )
            .where(ClinicalNote.id == note_id)
        )

    def get_order(self, order_id: UUID) -> Optional[ClinicalOrder]:
        return self.db.scalar(
            select(ClinicalOrder)
            .options(selectinload(ClinicalOrder.ordering_provider), selectinload(ClinicalOrder.target_department))
            .where(ClinicalOrder.id == order_id)
        )

    def get_care_plan(self, care_plan_id: UUID) -> Optional[ClinicalCarePlan]:
        return self.db.scalar(
            select(ClinicalCarePlan)
            .options(
                selectinload(ClinicalCarePlan.goals),
                selectinload(ClinicalCarePlan.interventions),
                selectinload(ClinicalCarePlan.progress_entries).selectinload(ClinicalCarePlanProgress.author),
            )
            .where(ClinicalCarePlan.id == care_plan_id)
        )

    def get_discharge_summary(self, summary_id: UUID) -> Optional[ClinicalDischargeSummary]:
        return self.db.scalar(
            select(ClinicalDischargeSummary)
            .options(selectinload(ClinicalDischargeSummary.prepared_by), selectinload(ClinicalDischargeSummary.signed_by))
            .where(ClinicalDischargeSummary.id == summary_id)
        )

    def list_notes(
        self,
        *,
        skip: int,
        limit: int,
        current_user: User,
        patient_id: Optional[UUID] = None,
        visit_id: Optional[UUID] = None,
        admission_id: Optional[UUID] = None,
        note_type: Optional[str] = None,
        status_filter: Optional[str] = None,
        author_id: Optional[UUID] = None,
        unsigned_only: bool = False,
        q: Optional[str] = None,
    ) -> list[ClinicalNote]:
        statement: Select = select(ClinicalNote).options(
            selectinload(ClinicalNote.author),
            selectinload(ClinicalNote.signed_by),
            selectinload(ClinicalNote.addenda).selectinload(ClinicalNoteAddendum.author),
            selectinload(ClinicalNote.revisions),
        )
        if patient_id:
            statement = statement.where(ClinicalNote.patient_id == patient_id)
        if visit_id:
            statement = statement.where(ClinicalNote.visit_id == visit_id)
        if admission_id:
            statement = statement.where(ClinicalNote.admission_id == admission_id)
        if note_type:
            statement = statement.where(ClinicalNote.note_type == note_type)
        if status_filter:
            statement = statement.where(ClinicalNote.status == status_filter)
        if author_id:
            statement = statement.where(ClinicalNote.author_id == author_id)
        if unsigned_only:
            statement = statement.where(ClinicalNote.status == "draft")
        if q:
            pattern = f"%{q.strip()}%"
            statement = statement.where(or_(ClinicalNote.title.ilike(pattern), ClinicalNote.note_number.ilike(pattern)))
        statement = filter_clinical_note_statement(statement, self.db, current_user)
        return list(self.db.scalars(statement.order_by(ClinicalNote.updated_at.desc()).offset(skip).limit(limit)))

    def list_orders(
        self,
        *,
        skip: int,
        limit: int,
        current_user: User,
        patient_id: Optional[UUID] = None,
        visit_id: Optional[UUID] = None,
        admission_id: Optional[UUID] = None,
        order_type: Optional[str] = None,
        status_filter: Optional[str] = None,
        consultation_only: bool = False,
        active_only: bool = False,
        q: Optional[str] = None,
    ) -> list[ClinicalOrder]:
        statement: Select = select(ClinicalOrder).options(
            selectinload(ClinicalOrder.ordering_provider),
            selectinload(ClinicalOrder.target_department),
        )
        if patient_id:
            statement = statement.where(ClinicalOrder.patient_id == patient_id)
        if visit_id:
            statement = statement.where(ClinicalOrder.visit_id == visit_id)
        if admission_id:
            statement = statement.where(ClinicalOrder.admission_id == admission_id)
        if order_type:
            statement = statement.where(ClinicalOrder.order_type == order_type)
        if status_filter:
            statement = statement.where(ClinicalOrder.status == status_filter)
        if active_only:
            statement = statement.where(ClinicalOrder.status.in_(["ordered", "acknowledged", "in_progress"]))
        if consultation_only:
            statement = statement.where(ClinicalOrder.order_type == "consultation")
        if q:
            pattern = f"%{q.strip()}%"
            statement = statement.where(or_(ClinicalOrder.title.ilike(pattern), ClinicalOrder.order_number.ilike(pattern)))
        statement = filter_clinical_order_statement(statement, self.db, current_user)
        return list(self.db.scalars(statement.order_by(ClinicalOrder.created_at.desc()).offset(skip).limit(limit)))

    def list_care_plans(
        self,
        *,
        skip: int,
        limit: int,
        current_user: User,
        patient_id: Optional[UUID] = None,
        admission_id: Optional[UUID] = None,
        status_filter: Optional[str] = None,
    ) -> list[ClinicalCarePlan]:
        statement: Select = select(ClinicalCarePlan).options(
            selectinload(ClinicalCarePlan.goals),
            selectinload(ClinicalCarePlan.interventions),
            selectinload(ClinicalCarePlan.progress_entries).selectinload(ClinicalCarePlanProgress.author),
        )
        if patient_id:
            statement = statement.where(ClinicalCarePlan.patient_id == patient_id)
        if admission_id:
            statement = statement.where(ClinicalCarePlan.admission_id == admission_id)
        if status_filter:
            statement = statement.where(ClinicalCarePlan.status == status_filter)
        statement = filter_clinical_care_plan_statement(statement, self.db, current_user)
        return list(self.db.scalars(statement.order_by(ClinicalCarePlan.updated_at.desc()).offset(skip).limit(limit)))

    def list_discharge_summaries(
        self,
        *,
        skip: int,
        limit: int,
        current_user: User,
        patient_id: Optional[UUID] = None,
        admission_id: Optional[UUID] = None,
        status_filter: Optional[str] = None,
    ) -> list[ClinicalDischargeSummary]:
        statement: Select = select(ClinicalDischargeSummary).options(
            selectinload(ClinicalDischargeSummary.prepared_by),
            selectinload(ClinicalDischargeSummary.signed_by),
        )
        if patient_id:
            statement = statement.where(ClinicalDischargeSummary.patient_id == patient_id)
        if admission_id:
            statement = statement.where(ClinicalDischargeSummary.admission_id == admission_id)
        if status_filter:
            statement = statement.where(ClinicalDischargeSummary.status == status_filter)
        statement = filter_clinical_care_plan_statement(statement, self.db, current_user, model=ClinicalDischargeSummary)
        return list(self.db.scalars(statement.order_by(ClinicalDischargeSummary.updated_at.desc()).offset(skip).limit(limit)))

    def add_revision(
        self,
        *,
        note: ClinicalNote,
        actor_id: Optional[UUID],
        action: str,
        previous_status: Optional[str],
        new_status: Optional[str],
        reason: Optional[str] = None,
        snapshot: Optional[dict[str, Any]] = None,
    ) -> ClinicalNoteRevision:
        revision = ClinicalNoteRevision(
            note_id=note.id,
            actor_id=actor_id,
            action=action,
            previous_status=previous_status,
            new_status=new_status,
            reason=reason,
            snapshot_json=snapshot,
        )
        self.db.add(revision)
        return revision

    def add_audit_event(
        self,
        *,
        actor_id: Optional[UUID],
        entity_type: str,
        entity_id: Optional[str],
        action: str,
        patient_id: Optional[UUID] = None,
        visit_id: Optional[UUID] = None,
        admission_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> ClinicalAuditEvent:
        event = ClinicalAuditEvent(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            patient_id=patient_id,
            visit_id=visit_id,
            admission_id=admission_id,
            details=details,
        )
        self.db.add(event)
        return event

    def dashboard_counts(self, current_user: User) -> dict[str, int]:
        now = datetime.now(timezone.utc)
        notes_statement = filter_clinical_note_statement(select(ClinicalNote.id).where(ClinicalNote.status == "draft"), self.db, current_user)
        amended_statement = filter_clinical_note_statement(select(ClinicalNote.id).where(ClinicalNote.status == "amended"), self.db, current_user)
        orders_statement = filter_clinical_order_statement(
            select(ClinicalOrder.id).where(ClinicalOrder.status.in_(["ordered", "acknowledged", "in_progress"])),
            self.db,
            current_user,
        )
        consult_statement = filter_clinical_order_statement(
            select(ClinicalOrder.id).where(ClinicalOrder.order_type == "consultation").where(ClinicalOrder.status.in_(["ordered", "acknowledged", "in_progress"])),
            self.db,
            current_user,
        )
        discharge_statement = filter_clinical_care_plan_statement(
            select(ClinicalDischargeSummary.id).where(ClinicalDischargeSummary.status == "draft"),
            self.db,
            current_user,
            model=ClinicalDischargeSummary,
        )
        care_statement = filter_clinical_care_plan_statement(
            select(ClinicalCarePlan.id).where(ClinicalCarePlan.status == "active").where(ClinicalCarePlan.next_reassessment_at < now),
            self.db,
            current_user,
        )
        return {
            "unsigned_notes": len(list(self.db.scalars(notes_statement))),
            "active_orders": len(list(self.db.scalars(orders_statement))),
            "consult_requests": len(list(self.db.scalars(consult_statement))),
            "discharge_planning": len(list(self.db.scalars(discharge_statement))),
            "amended_notes": len(list(self.db.scalars(amended_statement))),
            "overdue_care_plans": len(list(self.db.scalars(care_statement))),
        }

    def list_audit_events(
        self,
        *,
        skip: int,
        limit: int,
        patient_id: Optional[UUID] = None,
        admission_id: Optional[UUID] = None,
        entity_type: Optional[str] = None,
    ) -> list[ClinicalAuditEvent]:
        statement = select(ClinicalAuditEvent)
        if patient_id:
            statement = statement.where(ClinicalAuditEvent.patient_id == patient_id)
        if admission_id:
            statement = statement.where(ClinicalAuditEvent.admission_id == admission_id)
        if entity_type:
            statement = statement.where(ClinicalAuditEvent.entity_type == entity_type)
        return list(self.db.scalars(statement.order_by(ClinicalAuditEvent.created_at.desc()).offset(skip).limit(limit)))
