from __future__ import annotations

import secrets
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import Permission, UserRole, role_has_permission
from app.models.patient import Patient
from app.models.user import User
from app.modules.departments.models import Department
from app.modules.laboratory.models import (
    LabCriticalAcknowledgement,
    LabOrder,
    LabOrderTest,
    LabResult,
    LabSpecimen,
    LabTestCatalog,
)
from app.modules.laboratory.repository import LaboratoryRepository
from app.modules.laboratory.schemas import (
    CriticalResultSummary,
    LabCancelOrder,
    LabCriticalAcknowledge,
    LabDashboardRead,
    LabOrderCreate,
    LabOrderUpdate,
    LabResultEntryBatch,
    LabSpecimenCollect,
    LabSpecimenReceive,
    LabTestCatalogCreate,
    LabTestCatalogUpdate,
    ResultFlag,
)
from app.modules.notifications.events import record_lab_critical_result
from app.modules.visits.models import Visit
from app.services.access_control import (
    ANCILLARY_LAB_ROLES,
    can_access_lab_order,
    can_access_patient,
    deny_access,
)
from app.services.audit import record_audit_log


LAB_ORDER_ACTION_STATUSES = {
    "collect": {"requested", "collected"},
    "receive": {"collected", "in_lab"},
    "process": {"in_lab", "processing"},
    "results": {"processing", "result_pending"},
    "verify": {"result_pending"},
    "cancel": {"requested", "collected", "in_lab", "processing", "result_pending"},
}


def validate_lab_order_action_status(order_status: str, action: str) -> None:
    if order_status not in LAB_ORDER_ACTION_STATUSES.get(action, set()):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot {action} lab order from {order_status}",
        )


class LaboratoryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = LaboratoryRepository(db)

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
        specimen_id: Optional[UUID] = None,
        result_id: Optional[UUID] = None,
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
            specimen_id=specimen_id,
            result_id=result_id,
            details=details,
        )

    def _doctor_scope_id(self, current_user: User) -> Optional[UUID]:
        if current_user.role == UserRole.doctor and not role_has_permission(current_user.role, Permission.laboratory_manage):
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

    def _validate_department(self, department_id: Optional[UUID]) -> None:
        if not department_id:
            return
        if not self.db.get(Department, department_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")

    def _assert_doctor_can_read_order(self, order: LabOrder, current_user: User) -> None:
        if not can_access_lab_order(self.db, current_user, order):
            deny_access(
                self.db,
                current_user,
                None,
                reason="lab_order_scope_denied",
                entity_type="lab_order",
                entity_id=order.id,
            )

    def _generate_order_number(self) -> str:
        today = datetime.now(timezone.utc)
        for _ in range(10):
            order_number = f"LAB-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"
            if not self.repository.get_order_by_number(order_number):
                return order_number
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate lab order number")

    def _generate_accession_number(self) -> str:
        today = datetime.now(timezone.utc)
        for _ in range(10):
            accession_number = f"A-{today:%Y}-{secrets.token_hex(3).upper()}"
            exists = self.db.scalar(select(LabSpecimen).where(LabSpecimen.accession_number == accession_number))
            if not exists:
                return accession_number
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate accession number")

    def list_catalog(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        panel_code: Optional[str],
        is_active: Optional[bool],
    ) -> list[LabTestCatalog]:
        return self.repository.list_catalog(skip=skip, limit=limit, q=q, panel_code=panel_code, is_active=is_active)

    def get_catalog_item(self, catalog_id: UUID) -> LabTestCatalog:
        item = self.repository.get_catalog_item(catalog_id)
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lab catalog item not found")
        return item

    def create_catalog_item(
        self,
        payload: LabTestCatalogCreate,
        actor_id: UUID,
        request: Request,
    ) -> LabTestCatalog:
        if self.repository.get_catalog_by_code(payload.code):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Lab catalog code already exists")
        values = payload.model_dump()
        values["specimen_type"] = payload.specimen_type.value
        item = LabTestCatalog(
            **values,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_lab_catalog_item",
            entity_type="lab_test_catalog",
            entity_id=item.id,
            details={"code": item.code, "panel_code": item.panel_code},
        )
        return item

    def update_catalog_item(
        self,
        catalog_id: UUID,
        payload: LabTestCatalogUpdate,
        actor_id: UUID,
        request: Request,
    ) -> LabTestCatalog:
        item = self.get_catalog_item(catalog_id)
        values = payload.model_dump(exclude_unset=True)
        if "code" in values and values["code"] and values["code"].lower() != item.code.lower():
            if self.repository.get_catalog_by_code(values["code"]):
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Lab catalog code already exists")
        for field, value in values.items():
            if hasattr(value, "value"):
                value = value.value
            setattr(item, field, value)
        item.updated_by_id = actor_id
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_lab_catalog_item",
            entity_type="lab_test_catalog",
            entity_id=item.id,
            details={"code": item.code},
        )
        return item

    def deactivate_catalog_item(self, catalog_id: UUID, actor_id: UUID, request: Request) -> LabTestCatalog:
        item = self.get_catalog_item(catalog_id)
        item.is_active = False
        item.updated_by_id = actor_id
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        self._audit(
            request,
            actor_id=actor_id,
            action="deactivate_lab_catalog_item",
            entity_type="lab_test_catalog",
            entity_id=item.id,
            details={"code": item.code},
        )
        return item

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
        current_user: User,
    ) -> list[LabOrder]:
        return self.repository.list_orders(
            skip=skip,
            limit=limit,
            q=q,
            patient_id=patient_id,
            visit_id=visit_id,
            status_filter=status_filter,
            priority=priority,
            panel_code=panel_code,
            critical=critical,
            requested_from=requested_from,
            requested_to=requested_to,
            doctor_scope_id=self._doctor_scope_id(current_user),
            current_user=current_user,
        )

    def get_order(self, order_id: UUID, current_user: User) -> LabOrder:
        order = self.repository.get_order(order_id)
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lab order not found")
        self._assert_doctor_can_read_order(order, current_user)
        return order

    def _build_order_test(self, payload, sort_order: int) -> LabOrderTest:
        catalog: Optional[LabTestCatalog] = None
        if payload.catalog_test_id:
            catalog = self.repository.get_catalog_item(payload.catalog_test_id)
            if not catalog or not catalog.is_active:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lab catalog item not found")
        elif payload.test_code:
            catalog = self.repository.get_catalog_by_code(payload.test_code)

        if catalog:
            return LabOrderTest(
                catalog_test_id=catalog.id,
                test_code=catalog.code,
                test_name=catalog.name,
                loinc=catalog.loinc,
                unit=catalog.unit,
                reference_low=catalog.reference_low,
                reference_high=catalog.reference_high,
                critical_low=catalog.critical_low,
                critical_high=catalog.critical_high,
                reference_text=catalog.reference_text,
                sort_order=sort_order,
            )
        return LabOrderTest(
            test_code=payload.test_code,
            test_name=payload.test_name,
            loinc=payload.loinc,
            unit=payload.unit,
            reference_low=payload.reference_low,
            reference_high=payload.reference_high,
            critical_low=payload.critical_low,
            critical_high=payload.critical_high,
            reference_text=payload.reference_text,
            sort_order=sort_order,
        )

    def create_order(self, payload: LabOrderCreate, actor_id: UUID, request: Request) -> LabOrder:
        patient = self._validate_patient(payload.patient_id)
        visit = self._validate_visit(payload.visit_id, patient.id)
        ordering_provider_id = payload.ordering_provider_id or (visit.attending_doctor_id if visit and visit.attending_doctor_id else actor_id)
        self._validate_user(ordering_provider_id, "Ordering provider")
        department_id = payload.department_id or (visit.department_id if visit else None)
        self._validate_department(department_id)

        order = LabOrder(
            order_number=self._generate_order_number(),
            patient_id=patient.id,
            visit_id=visit.id if visit else None,
            ordering_provider_id=ordering_provider_id,
            department_id=department_id,
            status="requested",
            priority=payload.priority.value,
            panel_code=payload.panel_code,
            panel_name=payload.panel_name,
            clinical_note=payload.clinical_note,
            requested_at=payload.requested_at or datetime.now(timezone.utc),
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(order)
        self.db.flush()
        for idx, test_payload in enumerate(payload.tests):
            order_test = self._build_order_test(test_payload, idx)
            order_test.order_id = order.id
            self.db.add(order_test)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id))
        self._audit(
            request,
            actor_id=actor_id,
            action="create_lab_order",
            entity_type="lab_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            details={"order_number": order.order_number, "panel_code": order.panel_code},
        )
        return order

    def update_order(self, order_id: UUID, payload: LabOrderUpdate, actor_id: UUID, request: Request) -> LabOrder:
        order = self.get_order(order_id, self._validate_user(actor_id))
        if order.status in {"resulted", "cancelled"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Released or cancelled orders cannot be edited")
        values = payload.model_dump(exclude_unset=True)
        if "ordering_provider_id" in values and values["ordering_provider_id"]:
            self._validate_user(values["ordering_provider_id"], "Ordering provider")
        if "department_id" in values:
            self._validate_department(values["department_id"])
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
            action="update_lab_order",
            entity_type="lab_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            details={"order_number": order.order_number},
        )
        return order

    def collect_specimen(
        self,
        order_id: UUID,
        payload: LabSpecimenCollect,
        actor_id: UUID,
        request: Request,
    ) -> LabOrder:
        order = self.get_order(order_id, self._validate_user(actor_id))
        validate_lab_order_action_status(order.status, "collect")
        now = payload.collected_at or datetime.now(timezone.utc)
        specimen = order.specimen
        if not specimen:
            specimen = LabSpecimen(
                order_id=order.id,
                accession_number=self._generate_accession_number(),
                specimen_type=payload.specimen_type.value,
            )
        specimen.specimen_type = payload.specimen_type.value
        specimen.container = payload.container
        specimen.source = payload.source
        specimen.collected_at = now
        specimen.collected_by_id = actor_id
        specimen.status = "collected"
        specimen.conditions = payload.conditions or None
        order.status = "collected"
        order.collected_at = now
        order.updated_by_id = actor_id
        self.db.add_all([order, specimen])
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id))
        self._audit(
            request,
            actor_id=actor_id,
            action="collect_lab_specimen",
            entity_type="lab_specimen",
            entity_id=order.specimen.id if order.specimen else None,
            patient_id=order.patient_id,
            order_id=order.id,
            specimen_id=order.specimen.id if order.specimen else None,
            details={"order_number": order.order_number, "accession_number": order.specimen.accession_number if order.specimen else None},
        )
        return order

    def receive_specimen(
        self,
        order_id: UUID,
        payload: LabSpecimenReceive,
        actor_id: UUID,
        request: Request,
    ) -> LabOrder:
        order = self.get_order(order_id, self._validate_user(actor_id))
        specimen = order.specimen
        if not specimen:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Specimen has not been collected")
        validate_lab_order_action_status(order.status, "receive")
        specimen.status = "received"
        specimen.received_at = payload.received_at or datetime.now(timezone.utc)
        specimen.received_by_id = actor_id
        specimen.conditions = payload.conditions or specimen.conditions
        order.status = "in_lab"
        order.updated_by_id = actor_id
        self.db.add_all([order, specimen])
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id))
        self._audit(
            request,
            actor_id=actor_id,
            action="receive_lab_specimen",
            entity_type="lab_specimen",
            entity_id=specimen.id,
            patient_id=order.patient_id,
            order_id=order.id,
            specimen_id=specimen.id,
            details={"accession_number": specimen.accession_number},
        )
        return order

    def start_processing(self, order_id: UUID, actor_id: UUID, request: Request) -> LabOrder:
        order = self.get_order(order_id, self._validate_user(actor_id))
        specimen = order.specimen
        if not specimen or specimen.status not in {"received", "processing"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Specimen must be received before processing")
        validate_lab_order_action_status(order.status, "process")
        specimen.status = "processing"
        order.status = "processing"
        order.updated_by_id = actor_id
        self.db.add_all([order, specimen])
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id))
        self._audit(
            request,
            actor_id=actor_id,
            action="start_lab_processing",
            entity_type="lab_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
        )
        return order

    def enter_results(
        self,
        order_id: UUID,
        payload: LabResultEntryBatch,
        actor_id: UUID,
        request: Request,
    ) -> LabOrder:
        order = self.get_order(order_id, self._validate_user(actor_id))
        validate_lab_order_action_status(order.status, "results")
        test_by_id = {test.id: test for test in order.tests}
        test_by_code = {test.test_code.lower(): test for test in order.tests}
        existing_by_test = {result.order_test_id: result for result in order.results}

        touched: list[LabResult] = []
        for entry in payload.results:
            order_test = test_by_id.get(entry.order_test_id) if entry.order_test_id else None
            if not order_test and entry.test_code:
                order_test = test_by_code.get(entry.test_code.lower())
            if not order_test:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lab order test not found")
            result = existing_by_test.get(order_test.id)
            if not result:
                result = LabResult(order_id=order.id, order_test_id=order_test.id)
                if isinstance(order, LabOrder):
                    result.order = order
                    result.order_test = order_test
                elif hasattr(order, "results"):
                    order.results.append(result)
            result.value = entry.value
            result.flag = self._flag_value(order_test, entry.value).value
            result.methodology = entry.methodology
            result.notes = entry.notes
            result.entered_at = datetime.now(timezone.utc)
            result.entered_by_id = actor_id
            result.verified_at = None
            result.verified_by_id = None
            self.db.add(result)
            touched.append(result)

        order.status = "result_pending"
        order.has_critical_result = self._order_has_critical(order, extra=touched)
        order.updated_by_id = actor_id
        self.db.add(order)
        critical_results = [
            result
            for result in touched
            if result.flag in {"critical_low", "critical_high"}
        ]
        self.db.flush()
        order = self.get_order(order.id, self._validate_user(actor_id))
        self._audit(
            request,
            actor_id=actor_id,
            action="enter_lab_results",
            entity_type="lab_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            details={"order_number": order.order_number, "result_count": len(touched)},
        )
        for result in critical_results:
            record_lab_critical_result(self.db, order=order, result=result, actor_id=actor_id)
        return order

    def acknowledge_critical(
        self,
        result_id: UUID,
        payload: LabCriticalAcknowledge,
        actor_id: UUID,
        request: Request,
    ) -> LabResult:
        result = self.repository.get_result(result_id)
        if not result:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lab result not found")
        if result.flag not in {"critical_low", "critical_high"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only critical results require acknowledgement")
        ack = result.critical_acknowledgement
        if not ack:
            ack = LabCriticalAcknowledgement(result_id=result.id, acknowledged_by_id=actor_id, notified_to=payload.notified_to)
        ack.acknowledged_at = datetime.now(timezone.utc)
        ack.acknowledged_by_id = actor_id
        ack.notified_to = payload.notified_to
        ack.notes = payload.notes
        self.db.add(ack)
        self.db.commit()
        result = self.repository.get_result(result_id)
        assert result is not None
        self._audit(
            request,
            actor_id=actor_id,
            action="acknowledge_lab_critical_result",
            entity_type="lab_result",
            entity_id=result.id,
            patient_id=result.order.patient_id if result.order else None,
            order_id=result.order_id,
            result_id=result.id,
            details={"notified_to": payload.notified_to, "test_code": result.order_test.test_code if result.order_test else None},
        )
        return result

    def verify_order(self, order_id: UUID, actor_id: UUID, request: Request) -> LabOrder:
        order = self.get_order(order_id, self._validate_user(actor_id))
        validate_lab_order_action_status(order.status, "verify")
        if not order.results:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="No results have been entered")
        result_test_ids = {result.order_test_id for result in order.results}
        missing = [test.test_code for test in order.tests if test.id not in result_test_ids]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Missing results for: {', '.join(missing)}",
            )
        unacknowledged = [
            result
            for result in order.results
            if result.flag in {"critical_low", "critical_high"} and not result.critical_acknowledgement
        ]
        if unacknowledged:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Critical results must be acknowledged before verification",
            )

        now = datetime.now(timezone.utc)
        for result in order.results:
            result.verified_at = result.verified_at or now
            result.verified_by_id = result.verified_by_id or actor_id
            self.db.add(result)
        for specimen in order.specimens:
            specimen.status = "stored"
            self.db.add(specimen)
        order.status = "resulted"
        order.reported_at = now
        order.updated_by_id = actor_id
        order.has_critical_result = self._order_has_critical(order)
        self.db.add(order)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id))
        self._audit(
            request,
            actor_id=actor_id,
            action="verify_lab_order",
            entity_type="lab_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            details={"order_number": order.order_number},
        )
        return order

    def cancel_order(self, order_id: UUID, payload: LabCancelOrder, actor_id: UUID, request: Request) -> LabOrder:
        order = self.get_order(order_id, self._validate_user(actor_id))
        validate_lab_order_action_status(order.status, "cancel")
        order.status = "cancelled"
        order.cancel_reason = payload.reason
        order.cancelled_at = datetime.now(timezone.utc)
        order.updated_by_id = actor_id
        for specimen in order.specimens:
            specimen.status = "discarded"
            self.db.add(specimen)
        self.db.add(order)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id))
        self._audit(
            request,
            actor_id=actor_id,
            action="cancel_lab_order",
            entity_type="lab_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            details={"reason": payload.reason, "order_number": order.order_number},
        )
        return order

    def patient_history(self, patient_id: UUID, current_user: User) -> list[LabOrder]:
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

    def dashboard(self, current_user: User) -> LabDashboardRead:
        doctor_scope_id = self._doctor_scope_id(current_user)
        if current_user.role not in ANCILLARY_LAB_ROLES:
            scoped = self.repository.list_orders(
                skip=0,
                limit=500,
                q=None,
                patient_id=None,
                visit_id=None,
                status_filter=None,
                priority=None,
                panel_code=None,
                critical=None,
                requested_from=None,
                requested_to=None,
                doctor_scope_id=doctor_scope_id,
                current_user=current_user,
            )
            return self._dashboard_from_orders(scoped)

        statuses = ["requested", "collected", "in_lab", "processing", "result_pending", "resulted", "cancelled"]
        counts = {
            status_value: int(
                self.db.scalar(select(func.count(LabOrder.id)).where(LabOrder.status == status_value)) or 0
            )
            for status_value in statuses
        }
        open_count = int(
            self.db.scalar(select(func.count(LabOrder.id)).where(LabOrder.status.notin_(("resulted", "cancelled")))) or 0
        )
        stat_count = int(
            self.db.scalar(
                select(func.count(LabOrder.id)).where(
                    LabOrder.priority == "stat",
                    LabOrder.status.notin_(("resulted", "cancelled")),
                )
            )
            or 0
        )
        critical_unacknowledged = int(
            self.db.scalar(
                select(func.count(LabResult.id)).where(
                    LabResult.flag.in_(("critical_low", "critical_high")),
                    ~LabResult.critical_acknowledgement.has(),
                )
            )
            or 0
        )
        turnarounds = list(
            self.db.scalars(select(LabOrder).where(LabOrder.reported_at.is_not(None), LabOrder.requested_at.is_not(None)))
        )
        avg_turnaround = self._avg_turnaround(turnarounds)
        return LabDashboardRead(
            orders_open=open_count,
            orders_stat=stat_count,
            awaiting_collection=counts["requested"],
            awaiting_result=counts["in_lab"] + counts["processing"],
            awaiting_verification=counts["result_pending"],
            critical_unacknowledged=critical_unacknowledged,
            avg_turnaround_minutes=avg_turnaround,
            pipeline=[{"status": key, "count": value} for key, value in counts.items()],
        )

    def _dashboard_from_orders(self, orders: list[LabOrder]) -> LabDashboardRead:
        counts: dict[str, int] = {}
        for order in orders:
            counts[order.status] = counts.get(order.status, 0) + 1
        critical_unacknowledged = sum(
            1
            for order in orders
            for result in order.results
            if result.flag in {"critical_low", "critical_high"} and not result.critical_acknowledgement
        )
        return LabDashboardRead(
            orders_open=sum(1 for order in orders if order.status not in {"resulted", "cancelled"}),
            orders_stat=sum(1 for order in orders if order.priority == "stat" and order.status not in {"resulted", "cancelled"}),
            awaiting_collection=counts.get("requested", 0),
            awaiting_result=counts.get("in_lab", 0) + counts.get("processing", 0),
            awaiting_verification=counts.get("result_pending", 0),
            critical_unacknowledged=critical_unacknowledged,
            avg_turnaround_minutes=self._avg_turnaround(orders),
            pipeline=[
                {"status": status_value, "count": counts.get(status_value, 0)}
                for status_value in ["requested", "collected", "in_lab", "processing", "result_pending", "resulted", "cancelled"]
            ],
        )

    def critical_results(self, current_user: User) -> list[CriticalResultSummary]:
        return [
            self._critical_summary(result)
            for result in self.repository.list_critical_results(self._doctor_scope_id(current_user), current_user=current_user)
        ]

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
    ):
        return self.repository.list_audit_events(
            skip=skip,
            limit=limit,
            entity_type=entity_type,
            entity_id=entity_id,
            patient_id=patient_id,
            order_id=order_id,
            result_id=result_id,
        )

    @staticmethod
    def _avg_turnaround(orders: list[LabOrder]) -> int:
        minutes = [
            max(0, int((order.reported_at - order.requested_at).total_seconds() // 60))
            for order in orders
            if order.reported_at and order.requested_at
        ]
        return round(sum(minutes) / len(minutes)) if minutes else 0

    @staticmethod
    def _flag_value(order_test: LabOrderTest, raw_value: str) -> ResultFlag:
        value = raw_value.strip()
        if not value:
            return ResultFlag.pending
        try:
            numeric = Decimal(value)
        except InvalidOperation:
            if order_test.reference_text:
                return ResultFlag.normal if value.lower() == order_test.reference_text.lower() else ResultFlag.abnormal
            return ResultFlag.abnormal

        if order_test.critical_low is not None and numeric <= order_test.critical_low:
            return ResultFlag.critical_low
        if order_test.critical_high is not None and numeric >= order_test.critical_high:
            return ResultFlag.critical_high
        if order_test.reference_low is not None and numeric < order_test.reference_low:
            return ResultFlag.low
        if order_test.reference_high is not None and numeric > order_test.reference_high:
            return ResultFlag.high
        return ResultFlag.normal

    @staticmethod
    def _order_has_critical(order: LabOrder, extra: Optional[list[LabResult]] = None) -> bool:
        results = list(order.results)
        if extra:
            by_test = {result.order_test_id: result for result in results}
            for result in extra:
                by_test[result.order_test_id] = result
            results = list(by_test.values())
        return any(result.flag in {"critical_low", "critical_high"} for result in results)

    @staticmethod
    def _critical_summary(result: LabResult) -> CriticalResultSummary:
        order = result.order
        order_test = result.order_test
        patient = order.patient
        ack = result.critical_acknowledgement
        return CriticalResultSummary(
            order_id=order.id,
            order_number=order.order_number,
            patient_id=order.patient_id,
            patient_name=" ".join(part for part in [patient.first_name, patient.middle_name, patient.last_name] if part),
            patient_mrn=patient.medical_record_number,
            result_id=result.id,
            test_code=order_test.test_code,
            test_name=order_test.test_name,
            value=result.value,
            unit=order_test.unit,
            flag=ResultFlag(result.flag),
            resulted_at=result.entered_at,
            acknowledged=ack is not None,
            acknowledged_at=ack.acknowledged_at if ack else None,
            acknowledged_by_name=ack.acknowledged_by.full_name if ack and ack.acknowledged_by else None,
            ordering_provider_name=order.ordering_provider.full_name if order.ordering_provider else "Unknown provider",
        )
