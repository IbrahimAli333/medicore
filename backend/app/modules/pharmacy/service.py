from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import Permission, UserRole, role_has_permission
from app.models.patient import Patient
from app.models.user import User
from app.modules.departments.models import Department
from app.modules.inventory.service import InventoryService
from app.modules.inpatient.models import InpatientAdmission
from app.modules.notifications.events import record_medication_warning
from app.modules.pharmacy.models import (
    MedicationAdministration,
    MedicationCatalog,
    MedicationDispense,
    MedicationOrder,
    MedicationOrderWarning,
)
from app.modules.pharmacy.repository import PharmacyRepository
from app.modules.pharmacy.schemas import (
    MedicationAdministrationStatus,
    MedicationCatalogCreate,
    MedicationCatalogUpdate,
    MedicationOrderCreate,
    MedicationOrderStatus,
    MedicationOrderUpdate,
    PharmacyAdministrationCreate,
    PharmacyCancelOrder,
    PharmacyDashboardRead,
    PharmacyDispenseCreate,
    PharmacyStartDispense,
    PharmacyVerifyOrder,
    PharmacyWarningAcknowledge,
    PharmacyWarningSummary,
)
from app.modules.visits.models import Visit
from app.services.access_control import (
    ANCILLARY_PHARMACY_ROLES,
    can_access_patient,
    can_access_pharmacy_order,
    deny_access,
)
from app.services.audit import record_audit_log


CANCELLABLE_MEDICATION_ORDER_STATUSES = {
    MedicationOrderStatus.ordered.value,
    MedicationOrderStatus.verified.value,
    MedicationOrderStatus.dispensing.value,
}


def validate_medication_order_cancellable(current_status: str) -> None:
    if current_status not in CANCELLABLE_MEDICATION_ORDER_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only medication orders that have not been dispensed can be cancelled",
        )


class PharmacyService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = PharmacyRepository(db)

    def _audit(
        self,
        request: Request,
        *,
        actor_id: Optional[UUID],
        action: str,
        entity_type: str,
        entity_id: Optional[UUID | str],
        patient_id: Optional[UUID] = None,
        order_id: Optional[UUID] = None,
        medication_id: Optional[UUID] = None,
        warning_id: Optional[UUID] = None,
        dispense_id: Optional[UUID] = None,
        administration_id: Optional[UUID] = None,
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
            order_id=order_id,
            medication_id=medication_id,
            warning_id=warning_id,
            dispense_id=dispense_id,
            administration_id=administration_id,
            details=details,
        )

    def _doctor_scope_id(self, current_user: User) -> Optional[UUID]:
        if current_user.role == UserRole.doctor and not role_has_permission(current_user.role, Permission.pharmacy_manage):
            return current_user.id
        return None

    def _validate_patient(self, patient_id: UUID) -> Patient:
        patient = self.db.get(Patient, patient_id)
        if not patient or getattr(patient, "is_deleted", False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        return patient

    def _validate_user(self, user_id: UUID, label: str = "User") -> User:
        user = self.db.get(User, user_id)
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
        return user

    def _validate_visit(self, visit_id: Optional[UUID], patient_id: UUID) -> Optional[Visit]:
        if not visit_id:
            return None
        visit = self.db.get(Visit, visit_id)
        if not visit:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found")
        if visit.patient_id != patient_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Visit does not belong to this patient",
            )
        return visit

    def _validate_admission(self, admission_id: Optional[UUID], patient_id: UUID) -> Optional[InpatientAdmission]:
        if not admission_id:
            return None
        admission = self.db.get(InpatientAdmission, admission_id)
        if not admission:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admission not found")
        if admission.patient_id != patient_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Admission does not belong to this patient",
            )
        return admission

    def _active_admission_for_order(self, patient_id: UUID, visit_id: Optional[UUID]) -> Optional[InpatientAdmission]:
        statement = select(InpatientAdmission).where(
            InpatientAdmission.patient_id == patient_id,
            InpatientAdmission.status.in_(("admitted", "transferred")),
        )
        if visit_id:
            statement = statement.where(InpatientAdmission.visit_id == visit_id)
        statement = statement.order_by(InpatientAdmission.admitted_at.desc().nullslast(), InpatientAdmission.created_at.desc())
        admission = self.db.scalar(statement)
        if admission or not visit_id:
            return admission
        return self.db.scalar(
            select(InpatientAdmission)
            .where(
                InpatientAdmission.patient_id == patient_id,
                InpatientAdmission.status.in_(("admitted", "transferred")),
            )
            .order_by(InpatientAdmission.admitted_at.desc().nullslast(), InpatientAdmission.created_at.desc())
        )

    def _validate_department(self, department_id: Optional[UUID]) -> None:
        if not department_id:
            return
        if not self.db.get(Department, department_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")

    def _validate_medication(self, medication_id: UUID) -> MedicationCatalog:
        medication = self.repository.get_catalog_item(medication_id)
        if not medication or not medication.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication not found")
        return medication

    def _assert_doctor_can_read_order(self, order: MedicationOrder, current_user: User) -> None:
        if not can_access_pharmacy_order(self.db, current_user, order):
            deny_access(
                self.db,
                current_user,
                None,
                reason="pharmacy_order_scope_denied",
                entity_type="pharmacy_medication_order",
                entity_id=order.id,
            )

    def _generate_order_number(self) -> str:
        today = datetime.now(timezone.utc)
        for _ in range(10):
            order_number = f"RX-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"
            if not self.repository.get_order_by_number(order_number):
                return order_number
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate medication order number")

    def list_catalog(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        is_active: Optional[bool],
        controlled_substance: Optional[bool],
    ) -> list[MedicationCatalog]:
        return self.repository.list_catalog(
            skip=skip,
            limit=limit,
            q=q,
            is_active=is_active,
            controlled_substance=controlled_substance,
        )

    def get_catalog_item(self, medication_id: UUID) -> MedicationCatalog:
        medication = self.repository.get_catalog_item(medication_id)
        if not medication:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication not found")
        return medication

    def create_catalog_item(self, payload: MedicationCatalogCreate, actor_id: UUID, request: Request) -> MedicationCatalog:
        if self.repository.get_catalog_by_code(payload.code):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Medication code already exists")
        medication = MedicationCatalog(
            code=payload.code,
            name=payload.name,
            generic_name=payload.generic_name,
            brand_name=payload.brand_name,
            rxnorm_code=payload.rxnorm_code,
            form=payload.form,
            strength=payload.strength,
            route=payload.route,
            therapeutic_class=payload.therapeutic_class,
            interaction_group=payload.interaction_group,
            allergy_terms=payload.allergy_terms or None,
            controlled_substance=payload.controlled_substance,
            controlled_schedule=payload.controlled_schedule,
            high_alert=payload.high_alert,
            is_active=payload.is_active,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(medication)
        self.db.commit()
        self.db.refresh(medication)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_medication_catalog_item",
            entity_type="pharmacy_medication_catalog",
            entity_id=medication.id,
            medication_id=medication.id,
            details={"code": medication.code, "name": medication.name},
        )
        return medication

    def update_catalog_item(
        self,
        medication_id: UUID,
        payload: MedicationCatalogUpdate,
        actor_id: UUID,
        request: Request,
    ) -> MedicationCatalog:
        medication = self.get_catalog_item(medication_id)
        values = payload.model_dump(exclude_unset=True)
        if "code" in values and values["code"] and values["code"] != medication.code:
            if self.repository.get_catalog_by_code(values["code"]):
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Medication code already exists")
        for field, value in values.items():
            setattr(medication, field, value)
        medication.updated_by_id = actor_id
        self.db.add(medication)
        self.db.commit()
        self.db.refresh(medication)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_medication_catalog_item",
            entity_type="pharmacy_medication_catalog",
            entity_id=medication.id,
            medication_id=medication.id,
            details={"code": medication.code, "name": medication.name},
        )
        return medication

    def deactivate_catalog_item(self, medication_id: UUID, actor_id: UUID, request: Request) -> MedicationCatalog:
        medication = self.get_catalog_item(medication_id)
        medication.is_active = False
        medication.updated_by_id = actor_id
        self.db.add(medication)
        self.db.commit()
        self.db.refresh(medication)
        self._audit(
            request,
            actor_id=actor_id,
            action="deactivate_medication_catalog_item",
            entity_type="pharmacy_medication_catalog",
            entity_id=medication.id,
            medication_id=medication.id,
            details={"code": medication.code, "name": medication.name},
        )
        return medication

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
        current_user: User,
    ) -> list[MedicationOrder]:
        return self.repository.list_orders(
            skip=skip,
            limit=limit,
            q=q,
            patient_id=patient_id,
            visit_id=visit_id,
            admission_id=admission_id,
            status_filter=status_filter,
            priority=priority,
            controlled_substance=controlled_substance,
            warning=warning,
            due_before=due_before,
            doctor_scope_id=self._doctor_scope_id(current_user),
            current_user=current_user,
        )

    def get_order(self, order_id: UUID, current_user: User) -> MedicationOrder:
        order = self.repository.get_order(order_id)
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication order not found")
        self._assert_doctor_can_read_order(order, current_user)
        return order

    def create_order(self, payload: MedicationOrderCreate, actor_id: UUID, request: Request) -> MedicationOrder:
        patient = self._validate_patient(payload.patient_id)
        visit = self._validate_visit(payload.visit_id, patient.id)
        admission = self._validate_admission(payload.admission_id, patient.id) or self._active_admission_for_order(
            patient.id,
            visit.id if visit else None,
        )
        medication = self._validate_medication(payload.medication_id)
        prescribing_provider_id = payload.prescribing_provider_id or (visit.attending_doctor_id if visit and visit.attending_doctor_id else actor_id)
        self._validate_user(prescribing_provider_id, "Prescribing provider")
        department_id = payload.department_id or (admission.department_id if admission else None) or (visit.department_id if visit else None)
        self._validate_department(department_id)
        order = MedicationOrder(
            order_number=self._generate_order_number(),
            patient_id=patient.id,
            visit_id=visit.id if visit else None,
            admission_id=admission.id if admission else None,
            prescribing_provider_id=prescribing_provider_id,
            department_id=department_id,
            medication_id=medication.id,
            medication_code=medication.code,
            medication_name=medication.name,
            generic_name=medication.generic_name,
            status="ordered",
            priority=payload.priority.value,
            dose=payload.dose,
            dose_unit=payload.dose_unit,
            route=payload.route or medication.route,
            frequency=payload.frequency,
            quantity=payload.quantity,
            days_supply=payload.days_supply,
            refills_allowed=payload.refills_allowed,
            refills_remaining=payload.refills_allowed,
            instructions=payload.instructions,
            diagnosis=payload.diagnosis,
            controlled_substance=medication.controlled_substance,
            controlled_schedule=medication.controlled_schedule,
            high_alert=medication.high_alert,
            ordered_at=payload.ordered_at or datetime.now(timezone.utc),
            start_at=payload.start_at,
            expires_at=payload.expires_at,
            next_due_at=payload.next_due_at or payload.start_at,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(order)
        self.db.flush()
        self._generate_warnings(order.id, actor_id=actor_id)
        order = self.get_order(order.id, self._validate_user(actor_id))
        self._audit(
            request,
            actor_id=actor_id,
            action="create_medication_order",
            entity_type="pharmacy_medication_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            medication_id=order.medication_id,
            details={"order_number": order.order_number, "medication": order.medication_name},
        )
        return order

    def update_order(
        self,
        order_id: UUID,
        payload: MedicationOrderUpdate,
        actor_id: UUID,
        request: Request,
    ) -> MedicationOrder:
        order = self.get_order(order_id, self._validate_user(actor_id))
        if order.status in {"administered", "cancelled", "expired"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Finalized medication orders cannot be edited")
        values = payload.model_dump(exclude_unset=True)
        if "prescribing_provider_id" in values and values["prescribing_provider_id"]:
            self._validate_user(values["prescribing_provider_id"], "Prescribing provider")
        if "department_id" in values:
            self._validate_department(values["department_id"])
        if "admission_id" in values:
            self._validate_admission(values["admission_id"], order.patient_id)
        for field, value in values.items():
            if hasattr(value, "value"):
                value = value.value
            setattr(order, field, value)
        order.updated_by_id = actor_id
        self.db.add(order)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id))
        self._audit(
            request,
            actor_id=actor_id,
            action="update_medication_order",
            entity_type="pharmacy_medication_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            medication_id=order.medication_id,
            details={"order_number": order.order_number},
        )
        return order

    def verify_order(self, order_id: UUID, payload: PharmacyVerifyOrder, actor_id: UUID, request: Request) -> MedicationOrder:
        order = self.get_order(order_id, self._validate_user(actor_id))
        if order.status not in {"ordered", "verified"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only ordered medication can be verified")
        order.status = "verified"
        order.verified_at = order.verified_at or datetime.now(timezone.utc)
        order.verified_by_id = actor_id
        order.updated_by_id = actor_id
        self.db.add(order)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id))
        self._audit(
            request,
            actor_id=actor_id,
            action="verify_medication_order",
            entity_type="pharmacy_medication_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            medication_id=order.medication_id,
            details={"order_number": order.order_number, "notes": payload.notes},
        )
        return order

    def start_dispense(self, order_id: UUID, payload: PharmacyStartDispense, actor_id: UUID, request: Request) -> MedicationOrder:
        order = self.get_order(order_id, self._validate_user(actor_id))
        if order.status not in {"verified", "dispensing"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Medication must be verified before dispensing")
        order.status = "dispensing"
        order.dispensing_started_at = order.dispensing_started_at or datetime.now(timezone.utc)
        order.dispensing_started_by_id = actor_id
        order.updated_by_id = actor_id
        self.db.add(order)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id))
        self._audit(
            request,
            actor_id=actor_id,
            action="start_medication_dispense",
            entity_type="pharmacy_medication_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            medication_id=order.medication_id,
            details={"order_number": order.order_number, "notes": payload.notes},
        )
        return order

    def dispense_order(
        self,
        order_id: UUID,
        payload: PharmacyDispenseCreate,
        actor_id: UUID,
        request: Request,
        *,
        refill: bool = False,
    ) -> MedicationOrder:
        current_user = self._validate_user(actor_id)
        order = self.get_order(order_id, current_user)
        if refill:
            if order.refills_remaining <= 0:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="No refills remaining")
            if order.status in {"cancelled", "expired"}:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Cancelled or expired orders cannot be refilled")
            fill_number = len(order.dispenses)
            order.refills_remaining = max(0, order.refills_remaining - 1)
        else:
            if order.status not in {"verified", "dispensing"}:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Medication must be verified before dispensing")
            fill_number = 0
        dispensed_at = payload.dispensed_at or datetime.now(timezone.utc)
        InventoryService(self.db).consume_linked_medication_stock(
            medication_id=order.medication_id,
            quantity_text=payload.quantity_dispensed,
            department_id=order.department_id,
            actor_id=actor_id,
            request=request,
            reference_id=order.id,
        )
        dispense = MedicationDispense(
            order_id=order.id,
            fill_number=fill_number,
            status="dispensed",
            quantity_dispensed=payload.quantity_dispensed,
            days_supply=payload.days_supply,
            lot_number=payload.lot_number,
            expiration_date=payload.expiration_date,
            dispensed_at=dispensed_at,
            dispensed_by_id=actor_id,
            notes=payload.notes,
        )
        order.status = "dispensed"
        order.dispensed_at = dispensed_at
        order.dispensed_by_id = actor_id
        order.updated_by_id = actor_id
        order.dispenses.append(dispense)
        self.db.add_all([order, dispense])
        self.db.flush()
        order = self.get_order(order.id, current_user)
        dispense_id = dispense.id or next((item.id for item in order.dispenses if item.fill_number == fill_number), None)
        self._audit(
            request,
            actor_id=actor_id,
            action="refill_medication_order" if refill else "dispense_medication_order",
            entity_type="pharmacy_medication_dispense",
            entity_id=dispense_id,
            patient_id=order.patient_id,
            order_id=order.id,
            medication_id=order.medication_id,
            dispense_id=dispense_id,
            details={"order_number": order.order_number, "fill_number": fill_number},
        )
        return order

    def administer_order(
        self,
        order_id: UUID,
        payload: PharmacyAdministrationCreate,
        actor_id: UUID,
        request: Request,
    ) -> MedicationOrder:
        order = self.get_order(order_id, self._validate_user(actor_id))
        if order.status not in {"dispensed", "administered"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Medication must be dispensed before MAR administration")
        administered_at = payload.administered_at or datetime.now(timezone.utc)
        administration = MedicationAdministration(
            order_id=order.id,
            patient_id=order.patient_id,
            status=payload.status.value,
            scheduled_at=payload.scheduled_at,
            administered_at=administered_at,
            administered_by_id=actor_id,
            dose_given=payload.dose_given or order.dose,
            route=payload.route or order.route,
            site=payload.site,
            patient_response=payload.patient_response,
            notes=payload.notes,
        )
        if payload.status == MedicationAdministrationStatus.administered:
            order.status = "administered"
            order.administered_at = administered_at
            order.administered_by_id = actor_id
        order.updated_by_id = actor_id
        self.db.add_all([order, administration])
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id))
        administration_id = order.administrations[-1].id if order.administrations else None
        self._audit(
            request,
            actor_id=actor_id,
            action="record_medication_administration",
            entity_type="pharmacy_medication_administration",
            entity_id=administration_id,
            patient_id=order.patient_id,
            order_id=order.id,
            medication_id=order.medication_id,
            administration_id=administration_id,
            details={"order_number": order.order_number, "status": payload.status.value},
        )
        return order

    def cancel_order(self, order_id: UUID, payload: PharmacyCancelOrder, actor_id: UUID, request: Request) -> MedicationOrder:
        order = self.get_order(order_id, self._validate_user(actor_id))
        validate_medication_order_cancellable(order.status)
        order.status = "cancelled"
        order.cancel_reason = payload.reason
        order.cancelled_at = datetime.now(timezone.utc)
        order.updated_by_id = actor_id
        self.db.add(order)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id))
        self._audit(
            request,
            actor_id=actor_id,
            action="cancel_medication_order",
            entity_type="pharmacy_medication_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            medication_id=order.medication_id,
            details={"order_number": order.order_number, "reason": payload.reason},
        )
        return order

    def expire_order(self, order_id: UUID, actor_id: UUID, request: Request) -> MedicationOrder:
        order = self.get_order(order_id, self._validate_user(actor_id))
        if order.status in {"administered", "cancelled"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Finalized medication orders cannot be expired")
        order.status = "expired"
        order.updated_by_id = actor_id
        self.db.add(order)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id))
        self._audit(
            request,
            actor_id=actor_id,
            action="expire_medication_order",
            entity_type="pharmacy_medication_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            medication_id=order.medication_id,
            details={"order_number": order.order_number},
        )
        return order

    def acknowledge_warning(
        self,
        warning_id: UUID,
        payload: PharmacyWarningAcknowledge,
        actor_id: UUID,
        request: Request,
    ) -> MedicationOrderWarning:
        warning = self.repository.get_warning(warning_id)
        if not warning:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication warning not found")
        acknowledged_by = self.db.get(User, actor_id)
        warning.acknowledged_at = datetime.now(timezone.utc)
        warning.acknowledged_by_id = actor_id
        if acknowledged_by:
            warning.acknowledged_by = acknowledged_by
        warning.notes = payload.notes or warning.notes
        self.db.add(warning)
        self.db.flush()
        self._sync_order_warning_flag(warning.order_id)
        self._audit(
            request,
            actor_id=actor_id,
            action="acknowledge_medication_warning",
            entity_type="pharmacy_medication_warning",
            entity_id=warning.id,
            patient_id=warning.patient_id,
            order_id=warning.order_id,
            warning_id=warning.id,
            details={"warning_type": warning.warning_type},
        )
        return warning

    def patient_history(self, patient_id: UUID, current_user: User) -> list[MedicationOrder]:
        patient = self._validate_patient(patient_id)
        if not can_access_patient(self.db, current_user, patient):
            deny_access(
                self.db,
                current_user,
                None,
                reason="patient_scope_denied",
                entity_type="patient",
                entity_id=patient.id,
            )
        return self.repository.patient_history(patient_id, self._doctor_scope_id(current_user), current_user=current_user)

    def warning_summaries(
        self,
        current_user: User,
        *,
        acknowledged: Optional[bool],
        warning_type: Optional[str],
        patient_id: Optional[UUID],
    ) -> list[PharmacyWarningSummary]:
        return [
            self._warning_summary(warning)
            for warning in self.repository.list_warnings(
                acknowledged=acknowledged,
                warning_type=warning_type,
                patient_id=patient_id,
                doctor_scope_id=self._doctor_scope_id(current_user),
                current_user=current_user,
            )
        ]

    def dashboard(self, current_user: User) -> PharmacyDashboardRead:
        doctor_scope_id = self._doctor_scope_id(current_user)
        if current_user.role not in ANCILLARY_PHARMACY_ROLES:
            orders = self.repository.list_orders(
                skip=0,
                limit=500,
                q=None,
                patient_id=None,
                visit_id=None,
                admission_id=None,
                status_filter=None,
                priority=None,
                controlled_substance=None,
                warning=None,
                due_before=None,
                doctor_scope_id=doctor_scope_id,
                current_user=current_user,
            )
            return self._dashboard_from_orders(orders)

        statuses = ["ordered", "verified", "dispensing", "dispensed", "administered", "cancelled", "expired"]
        counts = {
            status_value: int(
                self.db.scalar(select(func.count(MedicationOrder.id)).where(MedicationOrder.status == status_value)) or 0
            )
            for status_value in statuses
        }
        today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start.replace(hour=23, minute=59, second=59, microsecond=999999)
        administered_today = int(
            self.db.scalar(
                select(func.count(MedicationAdministration.id)).where(
                    MedicationAdministration.status == "administered",
                    MedicationAdministration.administered_at >= today_start,
                    MedicationAdministration.administered_at <= today_end,
                )
            )
            or 0
        )
        warnings_open = int(
            self.db.scalar(select(func.count(MedicationOrderWarning.id)).where(MedicationOrderWarning.acknowledged_at.is_(None))) or 0
        )
        controlled_open = int(
            self.db.scalar(
                select(func.count(MedicationOrder.id)).where(
                    MedicationOrder.controlled_substance.is_(True),
                    MedicationOrder.status.notin_(("administered", "cancelled", "expired")),
                )
            )
            or 0
        )
        refills_available = int(
            self.db.scalar(
                select(func.count(MedicationOrder.id)).where(
                    MedicationOrder.refills_remaining > 0,
                    MedicationOrder.status.notin_(("cancelled", "expired")),
                )
            )
            or 0
        )
        return PharmacyDashboardRead(
            orders_open=int(
                self.db.scalar(select(func.count(MedicationOrder.id)).where(MedicationOrder.status.notin_(("administered", "cancelled", "expired")))) or 0
            ),
            ordered=counts["ordered"],
            verified=counts["verified"],
            dispensing=counts["dispensing"],
            dispensed=counts["dispensed"],
            administered_today=administered_today,
            cancelled=counts["cancelled"],
            expired=counts["expired"],
            warnings_open=warnings_open,
            controlled_open=controlled_open,
            refills_available=refills_available,
            pipeline=[{"status": key, "count": value} for key, value in counts.items()],
        )

    def _dashboard_from_orders(self, orders: list[MedicationOrder]) -> PharmacyDashboardRead:
        counts: dict[str, int] = {}
        today = datetime.now(timezone.utc).date()
        for order in orders:
            counts[order.status] = counts.get(order.status, 0) + 1
        return PharmacyDashboardRead(
            orders_open=sum(1 for order in orders if order.status not in {"administered", "cancelled", "expired"}),
            ordered=counts.get("ordered", 0),
            verified=counts.get("verified", 0),
            dispensing=counts.get("dispensing", 0),
            dispensed=counts.get("dispensed", 0),
            administered_today=sum(1 for order in orders if order.administered_at and order.administered_at.date() == today),
            cancelled=counts.get("cancelled", 0),
            expired=counts.get("expired", 0),
            warnings_open=sum(1 for order in orders for warning in order.warnings if not warning.acknowledged_at),
            controlled_open=sum(1 for order in orders if order.controlled_substance and order.status not in {"administered", "cancelled", "expired"}),
            refills_available=sum(1 for order in orders if order.refills_remaining > 0 and order.status not in {"cancelled", "expired"}),
            pipeline=[
                {"status": status_value, "count": counts.get(status_value, 0)}
                for status_value in ["ordered", "verified", "dispensing", "dispensed", "administered", "cancelled", "expired"]
            ],
        )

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
    ):
        return self.repository.list_audit_events(
            skip=skip,
            limit=limit,
            entity_type=entity_type,
            entity_id=entity_id,
            patient_id=patient_id,
            order_id=order_id,
            medication_id=medication_id,
            warning_id=warning_id,
            dispense_id=dispense_id,
            administration_id=administration_id,
        )

    def _generate_warnings(self, order_id: UUID, actor_id: Optional[UUID] = None) -> None:
        order = self.repository.get_order(order_id)
        if not order or not order.medication:
            return
        warnings: list[MedicationOrderWarning] = []
        warnings.extend(self._allergy_warnings(order))
        warnings.extend(self._interaction_warnings(order))
        if order.controlled_substance:
            schedule = f" Schedule {order.controlled_schedule}" if order.controlled_schedule else ""
            warnings.append(
                MedicationOrderWarning(
                    order_id=order.id,
                    patient_id=order.patient_id,
                    warning_type="controlled_substance",
                    severity="warning",
                    message=f"{order.medication_name} is flagged as a controlled substance{schedule}.",
                )
            )
        order.has_warnings = bool(warnings)
        self.db.add(order)
        for warning in warnings:
            order.warnings.append(warning)
            self.db.add(warning)
        self.db.flush()
        for warning in warnings:
            if warning.acknowledged_at is None:
                record_medication_warning(self.db, warning=warning, actor_id=actor_id)

    def _allergy_warnings(self, order: MedicationOrder) -> list[MedicationOrderWarning]:
        allergies = (order.patient.allergies or "").lower() if order.patient else ""
        if not allergies:
            return []
        medication = order.medication
        terms = [
            medication.name,
            medication.generic_name,
            medication.brand_name,
            *(medication.allergy_terms or []),
        ]
        matches = sorted({term.strip() for term in terms if term and term.strip() and term.strip().lower() in allergies})
        if not matches:
            return []
        return [
            MedicationOrderWarning(
                order_id=order.id,
                patient_id=order.patient_id,
                warning_type="allergy",
                severity="critical",
                message=f"Patient allergy list matches: {', '.join(matches)}.",
            )
        ]

    def _interaction_warnings(self, order: MedicationOrder) -> list[MedicationOrderWarning]:
        interaction_group = order.medication.interaction_group if order.medication else None
        if not interaction_group:
            return []
        warnings: list[MedicationOrderWarning] = []
        for active_order in self.repository.active_patient_orders(order.patient_id, exclude_order_id=order.id):
            active_group = active_order.medication.interaction_group if active_order.medication else None
            if active_group and active_group == interaction_group:
                warnings.append(
                    MedicationOrderWarning(
                        order_id=order.id,
                        patient_id=order.patient_id,
                        warning_type="interaction",
                        severity="warning",
                        related_medication_order_id=active_order.id,
                        message=f"Potential interaction with active medication order {active_order.order_number}: {active_order.medication_name}.",
                    )
                )
        return warnings

    def _sync_order_warning_flag(self, order_id: UUID) -> None:
        open_warnings = int(
            self.db.scalar(
                select(func.count(MedicationOrderWarning.id)).where(
                    MedicationOrderWarning.order_id == order_id,
                    MedicationOrderWarning.acknowledged_at.is_(None),
                )
            )
            or 0
        )
        order = self.repository.get_order(order_id)
        if order:
            order.has_warnings = open_warnings > 0
            self.db.add(order)
            self.db.flush()

    @staticmethod
    def _warning_summary(warning: MedicationOrderWarning) -> PharmacyWarningSummary:
        order = warning.order
        patient = order.patient
        return PharmacyWarningSummary(
            warning_id=warning.id,
            order_id=order.id,
            order_number=order.order_number,
            patient_id=order.patient_id,
            patient_name=" ".join(part for part in [patient.first_name, patient.middle_name, patient.last_name] if part),
            patient_mrn=patient.medical_record_number,
            medication_name=order.medication_name,
            warning_type=warning.warning_type,
            severity=warning.severity,
            message=warning.message,
            acknowledged=warning.acknowledged_at is not None,
            acknowledged_at=warning.acknowledged_at,
            created_at=warning.created_at,
        )
