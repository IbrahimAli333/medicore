from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.patient import Patient
from app.models.user import User
from app.modules.laboratory.models import (
    LabAuditEvent,
    LabCriticalAcknowledgement,
    LabOrder,
    LabResult,
    LabSpecimen,
    LabTestCatalog,
)
from app.modules.visits.models import Visit
from app.services.access_control import filter_lab_order_statement


class LaboratoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _order_options(self):
        return (
            selectinload(LabOrder.patient),
            selectinload(LabOrder.visit),
            selectinload(LabOrder.ordering_provider),
            selectinload(LabOrder.department),
            selectinload(LabOrder.specimens).selectinload(LabSpecimen.collected_by),
            selectinload(LabOrder.specimens).selectinload(LabSpecimen.received_by),
            selectinload(LabOrder.tests),
            selectinload(LabOrder.results).selectinload(LabResult.order_test),
            selectinload(LabOrder.results).selectinload(LabResult.entered_by),
            selectinload(LabOrder.results).selectinload(LabResult.verified_by),
            selectinload(LabOrder.results).selectinload(LabResult.critical_acknowledgement),
            selectinload(LabOrder.results)
            .selectinload(LabResult.critical_acknowledgement)
            .selectinload(LabCriticalAcknowledgement.acknowledged_by),
        )

    def get_catalog_item(self, catalog_id: UUID) -> Optional[LabTestCatalog]:
        return self.db.get(LabTestCatalog, catalog_id)

    def get_catalog_by_code(self, code: str) -> Optional[LabTestCatalog]:
        return self.db.scalar(select(LabTestCatalog).where(func.lower(LabTestCatalog.code) == code.lower()))

    def list_catalog(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        panel_code: Optional[str],
        is_active: Optional[bool],
    ) -> list[LabTestCatalog]:
        statement = select(LabTestCatalog)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    LabTestCatalog.code.ilike(search),
                    LabTestCatalog.name.ilike(search),
                    LabTestCatalog.panel_code.ilike(search),
                    LabTestCatalog.panel_name.ilike(search),
                    LabTestCatalog.loinc.ilike(search),
                )
            )
        if panel_code:
            statement = statement.where(LabTestCatalog.panel_code == panel_code)
        if is_active is not None:
            statement = statement.where(LabTestCatalog.is_active == is_active)
        statement = statement.order_by(LabTestCatalog.panel_code.asc(), LabTestCatalog.code.asc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def get_order(self, order_id: UUID) -> Optional[LabOrder]:
        return self.db.scalar(select(LabOrder).options(*self._order_options()).where(LabOrder.id == order_id))

    def get_order_by_number(self, order_number: str) -> Optional[LabOrder]:
        return self.db.scalar(select(LabOrder).where(LabOrder.order_number == order_number))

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
        panel_code: Optional[str],
        critical: Optional[str],
        requested_from: Optional[datetime],
        requested_to: Optional[datetime],
        doctor_scope_id: Optional[UUID],
        current_user: Optional[User] = None,
    ) -> list[LabOrder]:
        statement = (
            select(LabOrder)
            .join(Patient, LabOrder.patient_id == Patient.id)
            .outerjoin(Visit, LabOrder.visit_id == Visit.id)
            .options(*self._order_options())
        )
        if doctor_scope_id:
            statement = statement.where(
                LabOrder.status == "resulted",
                or_(
                    LabOrder.ordering_provider_id == doctor_scope_id,
                    Patient.primary_doctor_id == doctor_scope_id,
                    Visit.attending_doctor_id == doctor_scope_id,
                ),
            )
        if patient_id:
            statement = statement.where(LabOrder.patient_id == patient_id)
        if visit_id:
            statement = statement.where(LabOrder.visit_id == visit_id)
        if status_filter:
            statement = statement.where(LabOrder.status == status_filter)
        if priority:
            statement = statement.where(LabOrder.priority == priority)
        if panel_code:
            statement = statement.where(LabOrder.panel_code == panel_code)
        if critical == "yes":
            statement = statement.where(LabOrder.has_critical_result.is_(True))
        elif critical == "ack":
            statement = statement.join(LabOrder.results).where(
                LabResult.flag.in_(("critical_low", "critical_high")),
                ~LabResult.critical_acknowledgement.has(),
            )
        if requested_from:
            statement = statement.where(LabOrder.requested_at >= requested_from)
        if requested_to:
            statement = statement.where(LabOrder.requested_at <= requested_to)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    LabOrder.order_number.ilike(search),
                    LabOrder.panel_code.ilike(search),
                    LabOrder.panel_name.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.last_name.ilike(search),
                )
            )
        if current_user is not None:
            statement = filter_lab_order_statement(statement, self.db, current_user)
        statement = statement.order_by(LabOrder.requested_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).unique().all())

    def patient_history(self, patient_id: UUID, doctor_scope_id: Optional[UUID], current_user: Optional[User] = None) -> list[LabOrder]:
        statement = (
            select(LabOrder)
            .join(Patient, LabOrder.patient_id == Patient.id)
            .outerjoin(Visit, LabOrder.visit_id == Visit.id)
            .options(*self._order_options())
            .where(LabOrder.patient_id == patient_id)
        )
        if doctor_scope_id:
            statement = statement.where(
                LabOrder.status == "resulted",
                or_(
                    LabOrder.ordering_provider_id == doctor_scope_id,
                    Patient.primary_doctor_id == doctor_scope_id,
                    Visit.attending_doctor_id == doctor_scope_id,
                ),
            )
        if current_user is not None:
            statement = filter_lab_order_statement(statement, self.db, current_user)
        statement = statement.order_by(LabOrder.requested_at.desc())
        return list(self.db.scalars(statement).unique().all())

    def get_result(self, result_id: UUID) -> Optional[LabResult]:
        return self.db.scalar(
            select(LabResult)
            .options(
                selectinload(LabResult.order).selectinload(LabOrder.patient),
                selectinload(LabResult.order).selectinload(LabOrder.ordering_provider),
                selectinload(LabResult.order_test),
                selectinload(LabResult.critical_acknowledgement),
                selectinload(LabResult.critical_acknowledgement).selectinload(LabCriticalAcknowledgement.acknowledged_by),
            )
            .where(LabResult.id == result_id)
        )

    def list_critical_results(self, doctor_scope_id: Optional[UUID], current_user: Optional[User] = None) -> list[LabResult]:
        statement = (
            select(LabResult)
            .join(LabResult.order)
            .join(Patient, LabOrder.patient_id == Patient.id)
            .outerjoin(Visit, LabOrder.visit_id == Visit.id)
            .options(
                selectinload(LabResult.order).selectinload(LabOrder.patient),
                selectinload(LabResult.order).selectinload(LabOrder.ordering_provider),
                selectinload(LabResult.order_test),
                selectinload(LabResult.critical_acknowledgement),
                selectinload(LabResult.critical_acknowledgement).selectinload(LabCriticalAcknowledgement.acknowledged_by),
            )
            .where(LabResult.flag.in_(("critical_low", "critical_high")))
        )
        if doctor_scope_id:
            statement = statement.where(
                LabOrder.status == "resulted",
                or_(
                    LabOrder.ordering_provider_id == doctor_scope_id,
                    Patient.primary_doctor_id == doctor_scope_id,
                    Visit.attending_doctor_id == doctor_scope_id,
                ),
            )
        if current_user is not None:
            statement = filter_lab_order_statement(statement, self.db, current_user)
        statement = statement.order_by(LabResult.entered_at.desc())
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
        specimen_id: Optional[UUID] = None,
        result_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> LabAuditEvent:
        event = LabAuditEvent(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            patient_id=patient_id,
            order_id=order_id,
            specimen_id=specimen_id,
            result_id=result_id,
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
        entity_type: Optional[str],
        entity_id: Optional[str],
        patient_id: Optional[UUID],
        order_id: Optional[UUID],
        result_id: Optional[UUID],
    ) -> list[LabAuditEvent]:
        statement = select(LabAuditEvent)
        if entity_type:
            statement = statement.where(LabAuditEvent.entity_type == entity_type)
        if entity_id:
            statement = statement.where(LabAuditEvent.entity_id == entity_id)
        if patient_id:
            statement = statement.where(LabAuditEvent.patient_id == patient_id)
        if order_id:
            statement = statement.where(LabAuditEvent.order_id == order_id)
        if result_id:
            statement = statement.where(LabAuditEvent.result_id == result_id)
        statement = statement.order_by(LabAuditEvent.created_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())
