from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.patient import Patient
from app.models.user import User
from app.modules.pharmacy.models import (
    MedicationAdministration,
    MedicationCatalog,
    MedicationDispense,
    MedicationOrder,
    MedicationOrderWarning,
    PharmacyAuditEvent,
)
from app.modules.visits.models import Visit
from app.services.access_control import filter_pharmacy_order_statement


class PharmacyRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _order_options(self):
        return (
            selectinload(MedicationOrder.patient),
            selectinload(MedicationOrder.visit),
            selectinload(MedicationOrder.prescribing_provider),
            selectinload(MedicationOrder.department),
            selectinload(MedicationOrder.medication),
            selectinload(MedicationOrder.verified_by),
            selectinload(MedicationOrder.dispensing_started_by),
            selectinload(MedicationOrder.dispensed_by),
            selectinload(MedicationOrder.administered_by),
            selectinload(MedicationOrder.warnings).selectinload(MedicationOrderWarning.acknowledged_by),
            selectinload(MedicationOrder.dispenses).selectinload(MedicationDispense.dispensed_by),
            selectinload(MedicationOrder.administrations).selectinload(MedicationAdministration.administered_by),
        )

    def get_catalog_item(self, medication_id: UUID) -> Optional[MedicationCatalog]:
        return self.db.get(MedicationCatalog, medication_id)

    def get_catalog_by_code(self, code: str) -> Optional[MedicationCatalog]:
        return self.db.scalar(select(MedicationCatalog).where(MedicationCatalog.code == code))

    def list_catalog(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        is_active: Optional[bool],
        controlled_substance: Optional[bool],
    ) -> list[MedicationCatalog]:
        statement = select(MedicationCatalog)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    MedicationCatalog.code.ilike(search),
                    MedicationCatalog.name.ilike(search),
                    MedicationCatalog.generic_name.ilike(search),
                    MedicationCatalog.brand_name.ilike(search),
                    MedicationCatalog.rxnorm_code.ilike(search),
                    MedicationCatalog.therapeutic_class.ilike(search),
                )
            )
        if is_active is not None:
            statement = statement.where(MedicationCatalog.is_active == is_active)
        if controlled_substance is not None:
            statement = statement.where(MedicationCatalog.controlled_substance == controlled_substance)
        statement = statement.order_by(MedicationCatalog.name.asc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def get_order(self, order_id: UUID) -> Optional[MedicationOrder]:
        return self.db.scalar(select(MedicationOrder).options(*self._order_options()).where(MedicationOrder.id == order_id))

    def get_order_by_number(self, order_number: str) -> Optional[MedicationOrder]:
        return self.db.scalar(select(MedicationOrder).where(MedicationOrder.order_number == order_number))

    def list_orders(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        patient_id: Optional[UUID],
        visit_id: Optional[UUID],
        admission_id: Optional[UUID],
        status_filter: Optional[str],
        priority: Optional[str],
        controlled_substance: Optional[bool],
        warning: Optional[str],
        due_before: Optional[datetime],
        doctor_scope_id: Optional[UUID],
        current_user: Optional[User] = None,
    ) -> list[MedicationOrder]:
        statement = (
            select(MedicationOrder)
            .join(Patient, MedicationOrder.patient_id == Patient.id)
            .outerjoin(Visit, MedicationOrder.visit_id == Visit.id)
            .options(*self._order_options())
        )
        if doctor_scope_id:
            statement = statement.where(
                or_(
                    MedicationOrder.prescribing_provider_id == doctor_scope_id,
                    Patient.primary_doctor_id == doctor_scope_id,
                    Visit.attending_doctor_id == doctor_scope_id,
                )
            )
        if patient_id:
            statement = statement.where(MedicationOrder.patient_id == patient_id)
        if visit_id:
            statement = statement.where(MedicationOrder.visit_id == visit_id)
        if admission_id:
            statement = statement.where(MedicationOrder.admission_id == admission_id)
        if status_filter:
            statement = statement.where(MedicationOrder.status == status_filter)
        if priority:
            statement = statement.where(MedicationOrder.priority == priority)
        if controlled_substance is not None:
            statement = statement.where(MedicationOrder.controlled_substance == controlled_substance)
        if warning == "yes":
            statement = statement.where(MedicationOrder.has_warnings.is_(True))
        elif warning == "open":
            statement = statement.join(MedicationOrder.warnings).where(MedicationOrderWarning.acknowledged_at.is_(None))
        if due_before:
            statement = statement.where(MedicationOrder.next_due_at <= due_before)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    MedicationOrder.order_number.ilike(search),
                    MedicationOrder.medication_code.ilike(search),
                    MedicationOrder.medication_name.ilike(search),
                    MedicationOrder.generic_name.ilike(search),
                    MedicationOrder.dose.ilike(search),
                    MedicationOrder.frequency.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.last_name.ilike(search),
                )
            )
        if current_user is not None:
            statement = filter_pharmacy_order_statement(statement, self.db, current_user)
        statement = (
            statement.order_by(MedicationOrder.next_due_at.asc().nullslast(), MedicationOrder.ordered_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(self.db.scalars(statement).unique().all())

    def active_patient_orders(
        self,
        patient_id: UUID,
        *,
        exclude_order_id: Optional[UUID] = None,
    ) -> list[MedicationOrder]:
        statement = (
            select(MedicationOrder)
            .options(selectinload(MedicationOrder.medication))
            .where(
                MedicationOrder.patient_id == patient_id,
                MedicationOrder.status.notin_(("cancelled", "expired", "administered")),
            )
        )
        if exclude_order_id:
            statement = statement.where(MedicationOrder.id != exclude_order_id)
        return list(self.db.scalars(statement).unique().all())

    def patient_history(
        self,
        patient_id: UUID,
        doctor_scope_id: Optional[UUID],
        current_user: Optional[User] = None,
    ) -> list[MedicationOrder]:
        statement = (
            select(MedicationOrder)
            .join(Patient, MedicationOrder.patient_id == Patient.id)
            .outerjoin(Visit, MedicationOrder.visit_id == Visit.id)
            .options(*self._order_options())
            .where(MedicationOrder.patient_id == patient_id)
        )
        if doctor_scope_id:
            statement = statement.where(
                or_(
                    MedicationOrder.prescribing_provider_id == doctor_scope_id,
                    Patient.primary_doctor_id == doctor_scope_id,
                    Visit.attending_doctor_id == doctor_scope_id,
                )
            )
        if current_user is not None:
            statement = filter_pharmacy_order_statement(statement, self.db, current_user)
        statement = statement.order_by(MedicationOrder.ordered_at.desc())
        return list(self.db.scalars(statement).unique().all())

    def get_warning(self, warning_id: UUID) -> Optional[MedicationOrderWarning]:
        return self.db.scalar(
            select(MedicationOrderWarning)
            .options(
                selectinload(MedicationOrderWarning.order).selectinload(MedicationOrder.patient),
                selectinload(MedicationOrderWarning.order).selectinload(MedicationOrder.prescribing_provider),
                selectinload(MedicationOrderWarning.acknowledged_by),
            )
            .where(MedicationOrderWarning.id == warning_id)
        )

    def list_warnings(
        self,
        *,
        acknowledged: Optional[bool],
        warning_type: Optional[str],
        patient_id: Optional[UUID],
        doctor_scope_id: Optional[UUID],
        current_user: Optional[User] = None,
    ) -> list[MedicationOrderWarning]:
        statement = (
            select(MedicationOrderWarning)
            .join(MedicationOrderWarning.order)
            .join(Patient, MedicationOrder.patient_id == Patient.id)
            .outerjoin(Visit, MedicationOrder.visit_id == Visit.id)
            .options(
                selectinload(MedicationOrderWarning.order).selectinload(MedicationOrder.patient),
                selectinload(MedicationOrderWarning.order).selectinload(MedicationOrder.prescribing_provider),
                selectinload(MedicationOrderWarning.acknowledged_by),
            )
        )
        if acknowledged is True:
            statement = statement.where(MedicationOrderWarning.acknowledged_at.is_not(None))
        elif acknowledged is False:
            statement = statement.where(MedicationOrderWarning.acknowledged_at.is_(None))
        if warning_type:
            statement = statement.where(MedicationOrderWarning.warning_type == warning_type)
        if patient_id:
            statement = statement.where(MedicationOrderWarning.patient_id == patient_id)
        if doctor_scope_id:
            statement = statement.where(
                or_(
                    MedicationOrder.prescribing_provider_id == doctor_scope_id,
                    Patient.primary_doctor_id == doctor_scope_id,
                    Visit.attending_doctor_id == doctor_scope_id,
                )
            )
        if current_user is not None:
            statement = filter_pharmacy_order_statement(statement, self.db, current_user)
        statement = statement.order_by(MedicationOrderWarning.created_at.desc())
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
        medication_id: Optional[UUID] = None,
        warning_id: Optional[UUID] = None,
        dispense_id: Optional[UUID] = None,
        administration_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> PharmacyAuditEvent:
        event = PharmacyAuditEvent(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            patient_id=patient_id,
            order_id=order_id,
            medication_id=medication_id,
            warning_id=warning_id,
            dispense_id=dispense_id,
            administration_id=administration_id,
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
        medication_id: Optional[UUID],
        warning_id: Optional[UUID],
        dispense_id: Optional[UUID],
        administration_id: Optional[UUID],
    ) -> list[PharmacyAuditEvent]:
        statement = select(PharmacyAuditEvent)
        if entity_type:
            statement = statement.where(PharmacyAuditEvent.entity_type == entity_type)
        if entity_id:
            statement = statement.where(PharmacyAuditEvent.entity_id == entity_id)
        if patient_id:
            statement = statement.where(PharmacyAuditEvent.patient_id == patient_id)
        if order_id:
            statement = statement.where(PharmacyAuditEvent.order_id == order_id)
        if medication_id:
            statement = statement.where(PharmacyAuditEvent.medication_id == medication_id)
        if warning_id:
            statement = statement.where(PharmacyAuditEvent.warning_id == warning_id)
        if dispense_id:
            statement = statement.where(PharmacyAuditEvent.dispense_id == dispense_id)
        if administration_id:
            statement = statement.where(PharmacyAuditEvent.administration_id == administration_id)
        statement = statement.order_by(PharmacyAuditEvent.created_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())
