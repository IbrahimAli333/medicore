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
from app.modules.imaging.models import (
    ImagingCriticalFinding,
    ImagingModalityCatalog,
    ImagingOrder,
    ImagingReport,
)
from app.modules.imaging.repository import ImagingRepository
from app.modules.imaging.schemas import (
    CriticalFindingSeverity,
    ImagingCancelOrder,
    ImagingCheckIn,
    ImagingComplete,
    ImagingCriticalFindingAcknowledge,
    ImagingCriticalFindingCreate,
    ImagingCriticalFindingSummary,
    ImagingDashboardRead,
    ImagingModalityCatalogCreate,
    ImagingModalityCatalogUpdate,
    ImagingOrderCreate,
    ImagingOrderStatus,
    ImagingOrderUpdate,
    ImagingReportEntry,
    ImagingSchedule,
    ImagingStart,
)
from app.modules.notifications.events import record_imaging_critical_finding
from app.modules.visits.models import Visit
from app.services.access_control import (
    ANCILLARY_RADIOLOGY_ROLES,
    can_access_imaging_order,
    can_access_patient,
    deny_access,
    require_active_staff_profile_for_user,
)
from app.services.audit import record_audit_log


def validate_imaging_report_finalize_status(order_status: str) -> None:
    if order_status != ImagingOrderStatus.completed.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Imaging reports can only be finalized after study completion",
        )


class ImagingService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = ImagingRepository(db)

    def _audit(
        self,
        request: Optional[Request],
        *,
        actor_id: Optional[UUID],
        action: str,
        entity_type: str,
        entity_id: Optional[UUID | str],
        patient_id: Optional[UUID] = None,
        order_id: Optional[UUID] = None,
        report_id: Optional[UUID] = None,
        critical_finding_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
        commit: bool = True,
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
            report_id=report_id,
            critical_finding_id=critical_finding_id,
            details=details,
            commit=commit,
        )

    def _doctor_scope_id(self, current_user: User) -> Optional[UUID]:
        if current_user.role == UserRole.doctor and not role_has_permission(current_user.role, Permission.radiology_manage):
            return current_user.id
        return None

    def _validate_patient(self, patient_id: UUID) -> Patient:
        patient = self.db.get(Patient, patient_id)
        if not patient or getattr(patient, "is_deleted", False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        return patient

    def _validate_user(
        self,
        user_id: UUID,
        label: str = "User",
        roles: Optional[set[UserRole]] = None,
        *,
        require_staff: bool = True,
    ) -> User:
        user = self.db.get(User, user_id)
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
        if require_staff:
            require_active_staff_profile_for_user(self.db, user_id, label=label, roles=roles)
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

    def _validate_modality(self, code: str) -> ImagingModalityCatalog:
        modality = self.repository.get_modality_by_code(code)
        if not modality or not modality.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Imaging modality not found")
        return modality

    def _assert_doctor_can_read_order(self, order: ImagingOrder, current_user: User) -> None:
        if not can_access_imaging_order(self.db, current_user, order):
            deny_access(
                self.db,
                current_user,
                None,
                reason="imaging_order_scope_denied",
                entity_type="imaging_order",
                entity_id=order.id,
            )

    def _generate_order_number(self) -> str:
        today = datetime.now(timezone.utc)
        for _ in range(10):
            order_number = f"IMG-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"
            if not self.repository.get_order_by_number(order_number):
                return order_number
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate imaging order number")

    def list_modalities(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        is_active: Optional[bool],
    ) -> list[ImagingModalityCatalog]:
        return self.repository.list_modalities(skip=skip, limit=limit, q=q, is_active=is_active)

    def get_modality(self, modality_id: UUID) -> ImagingModalityCatalog:
        modality = self.repository.get_modality(modality_id)
        if not modality:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Imaging modality not found")
        return modality

    def create_modality(
        self,
        payload: ImagingModalityCatalogCreate,
        actor_id: UUID,
        request: Request,
    ) -> ImagingModalityCatalog:
        if self.repository.get_modality_by_code(payload.code.value):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Imaging modality already exists")
        modality = ImagingModalityCatalog(
            code=payload.code.value,
            name=payload.name,
            description=payload.description,
            is_active=payload.is_active,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(modality)
        self.db.commit()
        self.db.refresh(modality)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_imaging_modality",
            entity_type="imaging_modality_catalog",
            entity_id=modality.id,
            details={"code": modality.code},
        )
        return modality

    def update_modality(
        self,
        modality_id: UUID,
        payload: ImagingModalityCatalogUpdate,
        actor_id: UUID,
        request: Request,
    ) -> ImagingModalityCatalog:
        modality = self.get_modality(modality_id)
        values = payload.model_dump(exclude_unset=True)
        if "code" in values and values["code"] and values["code"].value != modality.code:
            if self.repository.get_modality_by_code(values["code"].value):
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Imaging modality already exists")
        for field, value in values.items():
            if hasattr(value, "value"):
                value = value.value
            setattr(modality, field, value)
        modality.updated_by_id = actor_id
        self.db.add(modality)
        self.db.commit()
        self.db.refresh(modality)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_imaging_modality",
            entity_type="imaging_modality_catalog",
            entity_id=modality.id,
            details={"code": modality.code},
        )
        return modality

    def deactivate_modality(self, modality_id: UUID, actor_id: UUID, request: Request) -> ImagingModalityCatalog:
        modality = self.get_modality(modality_id)
        modality.is_active = False
        modality.updated_by_id = actor_id
        self.db.add(modality)
        self.db.commit()
        self.db.refresh(modality)
        self._audit(
            request,
            actor_id=actor_id,
            action="deactivate_imaging_modality",
            entity_type="imaging_modality_catalog",
            entity_id=modality.id,
            details={"code": modality.code},
        )
        return modality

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
        current_user: User,
    ) -> list[ImagingOrder]:
        return self.repository.list_orders(
            skip=skip,
            limit=limit,
            q=q,
            patient_id=patient_id,
            visit_id=visit_id,
            status_filter=status_filter,
            priority=priority,
            modality_code=modality_code,
            critical=critical,
            scheduled_from=scheduled_from,
            scheduled_to=scheduled_to,
            doctor_scope_id=self._doctor_scope_id(current_user),
            current_user=current_user,
        )

    def get_order(self, order_id: UUID, current_user: User) -> ImagingOrder:
        order = self.repository.get_order(order_id)
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Imaging order not found")
        self._assert_doctor_can_read_order(order, current_user)
        return order

    def create_order_without_commit(self, payload: ImagingOrderCreate, actor_id: UUID) -> ImagingOrder:
        patient = self._validate_patient(payload.patient_id)
        visit = self._validate_visit(payload.visit_id, patient.id)
        ordering_provider_id = payload.ordering_provider_id or (visit.attending_doctor_id if visit and visit.attending_doctor_id else actor_id)
        self._validate_user(ordering_provider_id, "Ordering provider")
        department_id = payload.department_id or (visit.department_id if visit else None)
        self._validate_department(department_id)
        modality = self._validate_modality(payload.modality_code.value)

        order = ImagingOrder(
            order_number=self._generate_order_number(),
            patient_id=patient.id,
            visit_id=visit.id if visit else None,
            ordering_provider_id=ordering_provider_id,
            department_id=department_id,
            modality_id=modality.id,
            modality_code=modality.code,
            modality_name=modality.name,
            status="ordered",
            priority=payload.priority.value,
            body_part=payload.body_part,
            study_description=payload.study_description,
            clinical_indication=payload.clinical_indication,
            ordered_at=payload.ordered_at or datetime.now(timezone.utc),
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(order)
        self.db.flush()
        return order

    def record_order_created_audit(
        self,
        order: ImagingOrder,
        actor_id: UUID,
        request: Optional[Request],
        *,
        details: Optional[dict[str, Any]] = None,
        commit: bool = True,
    ) -> None:
        audit_details = {"order_number": order.order_number, "modality_code": order.modality_code}
        if details:
            audit_details.update(details)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_imaging_order",
            entity_type="imaging_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            details=audit_details,
            commit=commit,
        )

    def create_order(self, payload: ImagingOrderCreate, actor_id: UUID, request: Request) -> ImagingOrder:
        order = self.create_order_without_commit(payload, actor_id)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id, require_staff=False))
        self.record_order_created_audit(order, actor_id, request)
        return order

    def update_order(
        self,
        order_id: UUID,
        payload: ImagingOrderUpdate,
        actor_id: UUID,
        request: Request,
    ) -> ImagingOrder:
        order = self.get_order(order_id, self._validate_user(actor_id, require_staff=False))
        if order.status in {"completed", "cancelled"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Completed or cancelled orders cannot be edited")
        values = payload.model_dump(exclude_unset=True)
        for user_field, label in {
            "ordering_provider_id": "Ordering provider",
            "assigned_radiologist_id": "Radiologist",
            "technologist_id": "Technologist",
        }.items():
            if user_field in values and values[user_field]:
                roles = None
                if user_field == "assigned_radiologist_id":
                    roles = {UserRole.radiologist}
                elif user_field == "technologist_id":
                    roles = {UserRole.radiology_technician}
                self._validate_user(values[user_field], label, roles=roles)
        if "department_id" in values:
            self._validate_department(values["department_id"])
        for field, value in values.items():
            if hasattr(value, "value"):
                value = value.value
            setattr(order, field, value)
        order.updated_by_id = actor_id
        self.db.add(order)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id, require_staff=False))
        self._audit(
            request,
            actor_id=actor_id,
            action="update_imaging_order",
            entity_type="imaging_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            details={"order_number": order.order_number},
        )
        return order

    def schedule_order(self, order_id: UUID, payload: ImagingSchedule, actor_id: UUID, request: Request) -> ImagingOrder:
        order = self.get_order(order_id, self._validate_user(actor_id, require_staff=False))
        if order.status not in {"ordered", "scheduled"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only ordered studies can be scheduled")
        if payload.assigned_radiologist_id:
            self._validate_user(payload.assigned_radiologist_id, "Radiologist", roles={UserRole.radiologist})
        if payload.technologist_id:
            self._validate_user(payload.technologist_id, "Technologist", roles={UserRole.radiology_technician})
        order.scheduled_start_at = payload.scheduled_start_at
        order.scheduled_end_at = payload.scheduled_end_at
        order.assigned_radiologist_id = payload.assigned_radiologist_id or order.assigned_radiologist_id
        order.technologist_id = payload.technologist_id or order.technologist_id
        order.status = "scheduled"
        order.updated_by_id = actor_id
        self.db.add(order)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id, require_staff=False))
        self._audit(
            request,
            actor_id=actor_id,
            action="schedule_imaging_order",
            entity_type="imaging_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            details={"order_number": order.order_number, "scheduled_start_at": order.scheduled_start_at.isoformat()},
        )
        return order

    def check_in_order(self, order_id: UUID, payload: ImagingCheckIn, actor_id: UUID, request: Request) -> ImagingOrder:
        order = self.get_order(order_id, self._validate_user(actor_id, require_staff=False))
        if order.status not in {"ordered", "scheduled", "checked_in"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Study cannot be checked in")
        order.checked_in_at = payload.checked_in_at or datetime.now(timezone.utc)
        order.status = "checked_in"
        order.updated_by_id = actor_id
        self.db.add(order)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id, require_staff=False))
        self._audit(
            request,
            actor_id=actor_id,
            action="check_in_imaging_order",
            entity_type="imaging_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            details={"order_number": order.order_number},
        )
        return order

    def start_order(self, order_id: UUID, payload: ImagingStart, actor_id: UUID, request: Request) -> ImagingOrder:
        order = self.get_order(order_id, self._validate_user(actor_id, require_staff=False))
        if order.status not in {"scheduled", "checked_in", "in_progress"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Study must be scheduled or checked in before start")
        if payload.technologist_id:
            self._validate_user(payload.technologist_id, "Technologist", roles={UserRole.radiology_technician})
            order.technologist_id = payload.technologist_id
        order.started_at = payload.started_at or datetime.now(timezone.utc)
        order.status = "in_progress"
        order.updated_by_id = actor_id
        self.db.add(order)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id, require_staff=False))
        self._audit(
            request,
            actor_id=actor_id,
            action="start_imaging_study",
            entity_type="imaging_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            details={"order_number": order.order_number},
        )
        return order

    def complete_order(self, order_id: UUID, payload: ImagingComplete, actor_id: UUID, request: Request) -> ImagingOrder:
        order = self.get_order(order_id, self._validate_user(actor_id, require_staff=False))
        if order.status not in {"checked_in", "in_progress"}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Study must be in progress before completion")
        order.completed_at = payload.completed_at or datetime.now(timezone.utc)
        order.status = "completed"
        order.updated_by_id = actor_id
        self.db.add(order)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id, require_staff=False))
        self._audit(
            request,
            actor_id=actor_id,
            action="complete_imaging_study",
            entity_type="imaging_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            details={"order_number": order.order_number},
        )
        return order

    def save_report(
        self,
        order_id: UUID,
        payload: ImagingReportEntry,
        actor_id: UUID,
        request: Request,
        *,
        finalize: bool = False,
    ) -> ImagingOrder:
        order = self.get_order(order_id, self._validate_user(actor_id, require_staff=False))
        if order.status == "cancelled":
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Cancelled orders cannot be reported")
        if finalize:
            validate_imaging_report_finalize_status(order.status)
        if order.report and order.report.status == "final" and not finalize:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Final reports cannot be edited as draft")
        radiologist_id = payload.radiologist_id or order.assigned_radiologist_id or actor_id
        self._validate_user(radiologist_id, "Radiologist", roles={UserRole.radiologist})
        now = datetime.now(timezone.utc)
        report = order.report
        if not report:
            report = ImagingReport(order_id=order.id, created_by_id=actor_id)
        report.radiologist_id = radiologist_id
        report.technique = payload.technique
        report.findings = payload.findings
        report.impression = payload.impression
        report.recommendation = payload.recommendation
        report.dictated_at = report.dictated_at or now
        report.status = "final" if finalize else "draft"
        report.finalized_at = now if finalize else report.finalized_at
        report.updated_by_id = actor_id
        order.report = report
        if finalize:
            order.status = "completed"
            order.completed_at = order.completed_at or now
        order.assigned_radiologist_id = order.assigned_radiologist_id or radiologist_id
        order.updated_by_id = actor_id
        self.db.add_all([order, report])
        self.db.flush()
        order = self.get_order(order.id, self._validate_user(actor_id, require_staff=False))
        self._audit(
            request,
            actor_id=actor_id,
            action="finalize_imaging_report" if finalize else "save_imaging_report",
            entity_type="imaging_report",
            entity_id=order.report.id if order.report else None,
            patient_id=order.patient_id,
            order_id=order.id,
            report_id=order.report.id if order.report else None,
            details={"order_number": order.order_number, "status": order.report.status if order.report else None},
        )
        return order

    def record_critical_finding(
        self,
        order_id: UUID,
        payload: ImagingCriticalFindingCreate,
        actor_id: UUID,
        request: Request,
    ) -> ImagingOrder:
        order = self.get_order(order_id, self._validate_user(actor_id, require_staff=False))
        if order.status == "cancelled":
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Cancelled orders cannot receive critical findings")
        now = datetime.now(timezone.utc)
        finding = ImagingCriticalFinding(
            order_id=order.id,
            report_id=order.report.id if order.report else None,
            patient_id=order.patient_id,
            severity=payload.severity.value,
            finding=payload.finding,
            notified_to=payload.notified_to,
            notification_method=payload.notification_method,
            read_back_confirmed=payload.read_back_confirmed,
            communicated_at=now,
            communicated_by_id=actor_id,
            acknowledged_at=now if payload.read_back_confirmed else None,
            acknowledged_by_id=actor_id if payload.read_back_confirmed else None,
            notes=payload.notes,
        )
        if isinstance(order, ImagingOrder):
            finding.order = order
            if order.report:
                finding.report = order.report
        order.has_critical_finding = True
        order.updated_by_id = actor_id
        self.db.add_all([order, finding])
        self.db.flush()
        order = self.get_order(order.id, self._validate_user(actor_id, require_staff=False))
        self._audit(
            request,
            actor_id=actor_id,
            action="record_imaging_critical_finding",
            entity_type="imaging_critical_finding",
            entity_id=finding.id,
            patient_id=order.patient_id,
            order_id=order.id,
            report_id=order.report.id if order.report else None,
            critical_finding_id=finding.id,
            details={"order_number": order.order_number, "severity": payload.severity.value},
        )
        record_imaging_critical_finding(self.db, order=order, finding=finding, actor_id=actor_id)
        return order

    def acknowledge_critical_finding(
        self,
        finding_id: UUID,
        payload: ImagingCriticalFindingAcknowledge,
        actor_id: UUID,
        request: Request,
    ) -> ImagingCriticalFinding:
        finding = self.repository.get_critical_finding(finding_id)
        if not finding:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Critical finding not found")
        finding.read_back_confirmed = True
        finding.acknowledged_at = datetime.now(timezone.utc)
        finding.acknowledged_by_id = actor_id
        finding.notes = payload.notes or finding.notes
        self.db.add(finding)
        self.db.commit()
        finding = self.repository.get_critical_finding(finding_id)
        assert finding is not None
        self._audit(
            request,
            actor_id=actor_id,
            action="acknowledge_imaging_critical_finding",
            entity_type="imaging_critical_finding",
            entity_id=finding.id,
            patient_id=finding.patient_id,
            order_id=finding.order_id,
            report_id=finding.report_id,
            critical_finding_id=finding.id,
            details={"order_number": finding.order.order_number if finding.order else None},
        )
        return finding

    def cancel_order(self, order_id: UUID, payload: ImagingCancelOrder, actor_id: UUID, request: Request) -> ImagingOrder:
        order = self.get_order(order_id, self._validate_user(actor_id, require_staff=False))
        if order.status == "completed":
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Completed orders cannot be cancelled")
        order.status = "cancelled"
        order.cancel_reason = payload.reason
        order.cancelled_at = datetime.now(timezone.utc)
        order.updated_by_id = actor_id
        self.db.add(order)
        self.db.commit()
        order = self.get_order(order.id, self._validate_user(actor_id, require_staff=False))
        self._audit(
            request,
            actor_id=actor_id,
            action="cancel_imaging_order",
            entity_type="imaging_order",
            entity_id=order.id,
            patient_id=order.patient_id,
            order_id=order.id,
            details={"reason": payload.reason, "order_number": order.order_number},
        )
        return order

    def patient_history(self, patient_id: UUID, current_user: User) -> list[ImagingOrder]:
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

    def dashboard(self, current_user: User) -> ImagingDashboardRead:
        doctor_scope_id = self._doctor_scope_id(current_user)
        if current_user.role not in ANCILLARY_RADIOLOGY_ROLES:
            scoped = self.repository.list_orders(
                skip=0,
                limit=500,
                q=None,
                patient_id=None,
                visit_id=None,
                status_filter=None,
                priority=None,
                modality_code=None,
                critical=None,
                scheduled_from=None,
                scheduled_to=None,
                doctor_scope_id=doctor_scope_id,
                current_user=current_user,
            )
            return self._dashboard_from_orders(scoped)

        statuses = ["ordered", "scheduled", "checked_in", "in_progress", "completed", "cancelled"]
        counts = {
            status_value: int(
                self.db.scalar(select(func.count(ImagingOrder.id)).where(ImagingOrder.status == status_value)) or 0
            )
            for status_value in statuses
        }
        today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start.replace(hour=23, minute=59, second=59, microsecond=999999)
        scheduled_today = int(
            self.db.scalar(
                select(func.count(ImagingOrder.id)).where(
                    ImagingOrder.scheduled_start_at >= today_start,
                    ImagingOrder.scheduled_start_at <= today_end,
                    ImagingOrder.status.notin_(("cancelled",)),
                )
            )
            or 0
        )
        completed_today = int(
            self.db.scalar(
                select(func.count(ImagingOrder.id)).where(
                    ImagingOrder.completed_at >= today_start,
                    ImagingOrder.completed_at <= today_end,
                    ImagingOrder.status == "completed",
                )
            )
            or 0
        )
        awaiting_report = int(
            self.db.scalar(
                select(func.count(ImagingOrder.id)).where(
                    ImagingOrder.status == "completed",
                    ~ImagingOrder.report.has(ImagingReport.status == "final"),
                )
            )
            or 0
        )
        critical_open = int(
            self.db.scalar(
                select(func.count(ImagingCriticalFinding.id)).where(ImagingCriticalFinding.acknowledged_at.is_(None))
            )
            or 0
        )
        turnarounds = list(
            self.db.scalars(select(ImagingOrder).where(ImagingOrder.completed_at.is_not(None), ImagingOrder.ordered_at.is_not(None)))
        )
        return ImagingDashboardRead(
            orders_open=int(
                self.db.scalar(select(func.count(ImagingOrder.id)).where(ImagingOrder.status.notin_(("completed", "cancelled")))) or 0
            ),
            scheduled_today=scheduled_today,
            checked_in=counts["checked_in"],
            in_progress=counts["in_progress"],
            awaiting_report=awaiting_report,
            completed_today=completed_today,
            critical_open=critical_open,
            avg_turnaround_minutes=self._avg_turnaround(turnarounds),
            pipeline=[{"status": key, "count": value} for key, value in counts.items()],
        )

    def _dashboard_from_orders(self, orders: list[ImagingOrder]) -> ImagingDashboardRead:
        counts: dict[str, int] = {}
        today = datetime.now(timezone.utc).date()
        for order in orders:
            counts[order.status] = counts.get(order.status, 0) + 1
        return ImagingDashboardRead(
            orders_open=sum(1 for order in orders if order.status not in {"completed", "cancelled"}),
            scheduled_today=sum(1 for order in orders if order.scheduled_start_at and order.scheduled_start_at.date() == today),
            checked_in=counts.get("checked_in", 0),
            in_progress=counts.get("in_progress", 0),
            awaiting_report=sum(1 for order in orders if order.status == "completed" and (not order.report or order.report.status != "final")),
            completed_today=sum(1 for order in orders if order.completed_at and order.completed_at.date() == today),
            critical_open=sum(
                1
                for order in orders
                for finding in order.critical_findings
                if not finding.acknowledged_at
            ),
            avg_turnaround_minutes=self._avg_turnaround(orders),
            pipeline=[
                {"status": status_value, "count": counts.get(status_value, 0)}
                for status_value in ["ordered", "scheduled", "checked_in", "in_progress", "completed", "cancelled"]
            ],
        )

    def critical_findings(
        self,
        current_user: User,
        *,
        acknowledged: Optional[bool],
    ) -> list[ImagingCriticalFindingSummary]:
        return [
            self._critical_summary(finding)
            for finding in self.repository.list_critical_findings(
                acknowledged=acknowledged,
                doctor_scope_id=self._doctor_scope_id(current_user),
                current_user=current_user,
            )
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
        report_id: Optional[UUID],
        critical_finding_id: Optional[UUID],
    ):
        return self.repository.list_audit_events(
            skip=skip,
            limit=limit,
            entity_type=entity_type,
            entity_id=entity_id,
            patient_id=patient_id,
            order_id=order_id,
            report_id=report_id,
            critical_finding_id=critical_finding_id,
        )

    @staticmethod
    def _avg_turnaround(orders: list[ImagingOrder]) -> int:
        minutes = [
            max(0, int((order.completed_at - order.ordered_at).total_seconds() // 60))
            for order in orders
            if order.completed_at and order.ordered_at
        ]
        return round(sum(minutes) / len(minutes)) if minutes else 0

    @staticmethod
    def _critical_summary(finding: ImagingCriticalFinding) -> ImagingCriticalFindingSummary:
        order = finding.order
        patient = order.patient
        radiologist = order.assigned_radiologist
        return ImagingCriticalFindingSummary(
            finding_id=finding.id,
            order_id=order.id,
            order_number=order.order_number,
            patient_id=order.patient_id,
            patient_name=" ".join(part for part in [patient.first_name, patient.middle_name, patient.last_name] if part),
            patient_mrn=patient.medical_record_number,
            modality_code=order.modality_code,
            body_part=order.body_part,
            severity=CriticalFindingSeverity(finding.severity),
            finding=finding.finding,
            notified_to=finding.notified_to,
            communicated_at=finding.communicated_at,
            acknowledged=finding.acknowledged_at is not None,
            acknowledged_at=finding.acknowledged_at,
            radiologist_name=radiologist.full_name if radiologist else None,
            ordering_provider_name=order.ordering_provider.full_name if order.ordering_provider else "Unknown provider",
        )
