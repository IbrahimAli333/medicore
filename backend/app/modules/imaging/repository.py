from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.patient import Patient
from app.models.user import User
from app.modules.imaging.models import (
    ImagingAuditEvent,
    ImagingCriticalFinding,
    ImagingModalityCatalog,
    ImagingOrder,
    ImagingReport,
)
from app.modules.visits.models import Visit
from app.services.access_control import filter_imaging_order_statement


class ImagingRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _order_options(self):
        return (
            selectinload(ImagingOrder.patient),
            selectinload(ImagingOrder.visit),
            selectinload(ImagingOrder.ordering_provider),
            selectinload(ImagingOrder.department),
            selectinload(ImagingOrder.modality),
            selectinload(ImagingOrder.assigned_radiologist),
            selectinload(ImagingOrder.technologist),
            selectinload(ImagingOrder.report).selectinload(ImagingReport.radiologist),
            selectinload(ImagingOrder.critical_findings).selectinload(ImagingCriticalFinding.communicated_by),
            selectinload(ImagingOrder.critical_findings).selectinload(ImagingCriticalFinding.acknowledged_by),
        )

    def get_modality(self, modality_id: UUID) -> Optional[ImagingModalityCatalog]:
        return self.db.get(ImagingModalityCatalog, modality_id)

    def get_modality_by_code(self, code: str) -> Optional[ImagingModalityCatalog]:
        return self.db.scalar(select(ImagingModalityCatalog).where(ImagingModalityCatalog.code == code))

    def list_modalities(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        is_active: Optional[bool],
    ) -> list[ImagingModalityCatalog]:
        statement = select(ImagingModalityCatalog)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    ImagingModalityCatalog.code.ilike(search),
                    ImagingModalityCatalog.name.ilike(search),
                    ImagingModalityCatalog.description.ilike(search),
                )
            )
        if is_active is not None:
            statement = statement.where(ImagingModalityCatalog.is_active == is_active)
        statement = statement.order_by(ImagingModalityCatalog.name.asc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def get_order(self, order_id: UUID) -> Optional[ImagingOrder]:
        return self.db.scalar(select(ImagingOrder).options(*self._order_options()).where(ImagingOrder.id == order_id))

    def get_order_by_number(self, order_number: str) -> Optional[ImagingOrder]:
        return self.db.scalar(select(ImagingOrder).where(ImagingOrder.order_number == order_number))

    def list_orders(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        patient_id: Optional[UUID],
        visit_id: Optional[UUID],
        status_filter: Optional[str],
        priority: Optional[str],
        modality_code: Optional[str],
        critical: Optional[str],
        scheduled_from: Optional[datetime],
        scheduled_to: Optional[datetime],
        doctor_scope_id: Optional[UUID],
        current_user: Optional[User] = None,
    ) -> list[ImagingOrder]:
        statement = (
            select(ImagingOrder)
            .join(Patient, ImagingOrder.patient_id == Patient.id)
            .outerjoin(Visit, ImagingOrder.visit_id == Visit.id)
            .options(*self._order_options())
        )
        if doctor_scope_id:
            statement = statement.where(
                ImagingOrder.status == "completed",
                or_(
                    ImagingOrder.ordering_provider_id == doctor_scope_id,
                    Patient.primary_doctor_id == doctor_scope_id,
                    Visit.attending_doctor_id == doctor_scope_id,
                ),
            )
        if patient_id:
            statement = statement.where(ImagingOrder.patient_id == patient_id)
        if visit_id:
            statement = statement.where(ImagingOrder.visit_id == visit_id)
        if status_filter:
            statement = statement.where(ImagingOrder.status == status_filter)
        if priority:
            statement = statement.where(ImagingOrder.priority == priority)
        if modality_code:
            statement = statement.where(ImagingOrder.modality_code == modality_code)
        if critical == "yes":
            statement = statement.where(ImagingOrder.has_critical_finding.is_(True))
        elif critical == "open":
            statement = statement.join(ImagingOrder.critical_findings).where(
                ImagingCriticalFinding.acknowledged_at.is_(None)
            )
        if scheduled_from:
            statement = statement.where(ImagingOrder.scheduled_start_at >= scheduled_from)
        if scheduled_to:
            statement = statement.where(ImagingOrder.scheduled_start_at <= scheduled_to)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    ImagingOrder.order_number.ilike(search),
                    ImagingOrder.modality_code.ilike(search),
                    ImagingOrder.modality_name.ilike(search),
                    ImagingOrder.body_part.ilike(search),
                    ImagingOrder.study_description.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.last_name.ilike(search),
                )
            )
        if current_user is not None:
            statement = filter_imaging_order_statement(statement, self.db, current_user)
        statement = (
            statement.order_by(ImagingOrder.scheduled_start_at.asc().nullslast(), ImagingOrder.ordered_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(self.db.scalars(statement).unique().all())

    def patient_history(
        self,
        patient_id: UUID,
        doctor_scope_id: Optional[UUID],
        current_user: Optional[User] = None,
    ) -> list[ImagingOrder]:
        statement = (
            select(ImagingOrder)
            .join(Patient, ImagingOrder.patient_id == Patient.id)
            .outerjoin(Visit, ImagingOrder.visit_id == Visit.id)
            .options(*self._order_options())
            .where(ImagingOrder.patient_id == patient_id)
        )
        if doctor_scope_id:
            statement = statement.where(
                ImagingOrder.status == "completed",
                or_(
                    ImagingOrder.ordering_provider_id == doctor_scope_id,
                    Patient.primary_doctor_id == doctor_scope_id,
                    Visit.attending_doctor_id == doctor_scope_id,
                ),
            )
        if current_user is not None:
            statement = filter_imaging_order_statement(statement, self.db, current_user)
        statement = statement.order_by(ImagingOrder.completed_at.desc().nullslast(), ImagingOrder.ordered_at.desc())
        return list(self.db.scalars(statement).unique().all())

    def get_critical_finding(self, finding_id: UUID) -> Optional[ImagingCriticalFinding]:
        return self.db.scalar(
            select(ImagingCriticalFinding)
            .options(
                selectinload(ImagingCriticalFinding.order).selectinload(ImagingOrder.patient),
                selectinload(ImagingCriticalFinding.order).selectinload(ImagingOrder.ordering_provider),
                selectinload(ImagingCriticalFinding.order).selectinload(ImagingOrder.assigned_radiologist),
                selectinload(ImagingCriticalFinding.communicated_by),
                selectinload(ImagingCriticalFinding.acknowledged_by),
            )
            .where(ImagingCriticalFinding.id == finding_id)
        )

    def list_critical_findings(
        self,
        *,
        acknowledged: Optional[bool],
        doctor_scope_id: Optional[UUID],
        current_user: Optional[User] = None,
    ) -> list[ImagingCriticalFinding]:
        statement = (
            select(ImagingCriticalFinding)
            .join(ImagingCriticalFinding.order)
            .join(Patient, ImagingOrder.patient_id == Patient.id)
            .outerjoin(Visit, ImagingOrder.visit_id == Visit.id)
            .options(
                selectinload(ImagingCriticalFinding.order).selectinload(ImagingOrder.patient),
                selectinload(ImagingCriticalFinding.order).selectinload(ImagingOrder.ordering_provider),
                selectinload(ImagingCriticalFinding.order).selectinload(ImagingOrder.assigned_radiologist),
                selectinload(ImagingCriticalFinding.communicated_by),
                selectinload(ImagingCriticalFinding.acknowledged_by),
            )
        )
        if acknowledged is True:
            statement = statement.where(ImagingCriticalFinding.acknowledged_at.is_not(None))
        elif acknowledged is False:
            statement = statement.where(ImagingCriticalFinding.acknowledged_at.is_(None))
        if doctor_scope_id:
            statement = statement.where(
                ImagingOrder.status == "completed",
                or_(
                    ImagingOrder.ordering_provider_id == doctor_scope_id,
                    Patient.primary_doctor_id == doctor_scope_id,
                    Visit.attending_doctor_id == doctor_scope_id,
                ),
            )
        if current_user is not None:
            statement = filter_imaging_order_statement(statement, self.db, current_user)
        statement = statement.order_by(ImagingCriticalFinding.communicated_at.desc())
        return list(self.db.scalars(statement).unique().all())

    def add_audit_event(
        self,
        *,
        actor_id: Optional[UUID],
        entity_type: str,
        entity_id: Optional[str],
        action: str,
        patient_id: Optional[UUID] = None,
        order_id: Optional[UUID] = None,
        report_id: Optional[UUID] = None,
        critical_finding_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
        commit: bool = True,
    ) -> ImagingAuditEvent:
        event = ImagingAuditEvent(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            patient_id=patient_id,
            order_id=order_id,
            report_id=report_id,
            critical_finding_id=critical_finding_id,
            details=details,
        )
        # Kept for existing callers; module audit writes are request-scoped.
        _ = commit
        self.db.add(event)
        self.db.flush()
        self.db.refresh(event)
        return event

    def list_audit_events(
        self,
        *,
        skip: int,
        limit: int,
        entity_type: Optional[str],
        entity_id: Optional[str],
        patient_id: Optional[UUID],
        order_id: Optional[UUID],
        report_id: Optional[UUID],
        critical_finding_id: Optional[UUID],
    ) -> list[ImagingAuditEvent]:
        statement = select(ImagingAuditEvent)
        if entity_type:
            statement = statement.where(ImagingAuditEvent.entity_type == entity_type)
        if entity_id:
            statement = statement.where(ImagingAuditEvent.entity_id == entity_id)
        if patient_id:
            statement = statement.where(ImagingAuditEvent.patient_id == patient_id)
        if order_id:
            statement = statement.where(ImagingAuditEvent.order_id == order_id)
        if report_id:
            statement = statement.where(ImagingAuditEvent.report_id == report_id)
        if critical_finding_id:
            statement = statement.where(ImagingAuditEvent.critical_finding_id == critical_finding_id)
        statement = statement.order_by(ImagingAuditEvent.created_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())
