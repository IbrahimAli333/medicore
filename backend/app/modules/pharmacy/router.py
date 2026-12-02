from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import Permission
from app.models.user import User
from app.modules.common.pagination import pagination_params
from app.modules.pharmacy.schemas import (
    MedicationCatalogCreate,
    MedicationCatalogRead,
    MedicationCatalogUpdate,
    MedicationOrderCreate,
    MedicationOrderRead,
    MedicationOrderStatus,
    MedicationOrderUpdate,
    MedicationPriority,
    MedicationWarningRead,
    MedicationWarningType,
    PharmacyAdministrationCreate,
    PharmacyAuditEventRead,
    PharmacyCancelOrder,
    PharmacyDashboardRead,
    PharmacyDispenseCreate,
    PharmacyStartDispense,
    PharmacyWarningSummary,
    PharmacyVerifyOrder,
    PharmacyWarningAcknowledge,
)
from app.modules.pharmacy.service import PharmacyService

router = APIRouter(prefix="/pharmacy", tags=["pharmacy"])


@router.get("/dashboard", response_model=PharmacyDashboardRead)
def pharmacy_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_view)),
) -> PharmacyDashboardRead:
    return PharmacyService(db).dashboard(current_user)


@router.get("/catalog", response_model=list[MedicationCatalogRead])
def list_medication_catalog(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    is_active: Optional[bool] = None,
    controlled_substance: Optional[bool] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.pharmacy_view)),
):
    skip, limit = pagination
    return PharmacyService(db).list_catalog(
        skip=skip,
        limit=limit,
        q=q,
        is_active=is_active,
        controlled_substance=controlled_substance,
    )


@router.post("/catalog", response_model=MedicationCatalogRead, status_code=status.HTTP_201_CREATED)
def create_medication_catalog_item(
    payload: MedicationCatalogCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_manage)),
):
    return PharmacyService(db).create_catalog_item(payload, current_user.id, request)


@router.get("/catalog/{medication_id}", response_model=MedicationCatalogRead)
def read_medication_catalog_item(
    medication_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.pharmacy_view)),
):
    return PharmacyService(db).get_catalog_item(medication_id)


@router.patch("/catalog/{medication_id}", response_model=MedicationCatalogRead)
def update_medication_catalog_item(
    medication_id: UUID,
    payload: MedicationCatalogUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_manage)),
):
    return PharmacyService(db).update_catalog_item(medication_id, payload, current_user.id, request)


@router.delete("/catalog/{medication_id}", response_model=MedicationCatalogRead)
def deactivate_medication_catalog_item(
    medication_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_manage)),
):
    return PharmacyService(db).deactivate_catalog_item(medication_id, current_user.id, request)


@router.get("/orders", response_model=list[MedicationOrderRead])
def list_medication_orders(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    patient_id: Optional[UUID] = None,
    visit_id: Optional[UUID] = None,
    admission_id: Optional[UUID] = None,
    status_filter: Optional[MedicationOrderStatus] = Query(default=None, alias="status"),
    priority: Optional[MedicationPriority] = None,
    controlled_substance: Optional[bool] = None,
    warning: Optional[str] = Query(default=None, pattern="^(yes|open)$"),
    due_before: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_view)),
):
    skip, limit = pagination
    return PharmacyService(db).list_orders(
        skip=skip,
        limit=limit,
        q=q,
        patient_id=patient_id,
        visit_id=visit_id,
        admission_id=admission_id,
        status_filter=status_filter.value if status_filter else None,
        priority=priority.value if priority else None,
        controlled_substance=controlled_substance,
        warning=warning,
        due_before=due_before,
        current_user=current_user,
    )


@router.post("/orders", response_model=MedicationOrderRead, status_code=status.HTTP_201_CREATED)
def create_medication_order(
    payload: MedicationOrderCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_manage)),
):
    return PharmacyService(db).create_order(payload, current_user.id, request)


@router.get("/orders/{order_id}", response_model=MedicationOrderRead)
def read_medication_order(
    order_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_view)),
):
    return PharmacyService(db).get_order(order_id, current_user)


@router.patch("/orders/{order_id}", response_model=MedicationOrderRead)
def update_medication_order(
    order_id: UUID,
    payload: MedicationOrderUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_manage)),
):
    return PharmacyService(db).update_order(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/verify", response_model=MedicationOrderRead)
def verify_medication_order(
    order_id: UUID,
    payload: PharmacyVerifyOrder,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_manage)),
):
    return PharmacyService(db).verify_order(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/dispense/start", response_model=MedicationOrderRead)
def start_medication_dispense(
    order_id: UUID,
    payload: PharmacyStartDispense,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_manage)),
):
    return PharmacyService(db).start_dispense(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/dispense", response_model=MedicationOrderRead)
def dispense_medication_order(
    order_id: UUID,
    payload: PharmacyDispenseCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_manage)),
):
    return PharmacyService(db).dispense_order(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/refill", response_model=MedicationOrderRead)
def refill_medication_order(
    order_id: UUID,
    payload: PharmacyDispenseCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_manage)),
):
    return PharmacyService(db).dispense_order(order_id, payload, current_user.id, request, refill=True)


@router.post("/orders/{order_id}/administer", response_model=MedicationOrderRead)
def administer_medication_order(
    order_id: UUID,
    payload: PharmacyAdministrationCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_manage)),
):
    return PharmacyService(db).administer_order(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/cancel", response_model=MedicationOrderRead)
def cancel_medication_order(
    order_id: UUID,
    payload: PharmacyCancelOrder,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_manage)),
):
    return PharmacyService(db).cancel_order(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/expire", response_model=MedicationOrderRead)
def expire_medication_order(
    order_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_manage)),
):
    return PharmacyService(db).expire_order(order_id, current_user.id, request)


@router.post("/warnings/{warning_id}/acknowledge", response_model=MedicationWarningRead)
def acknowledge_medication_warning(
    warning_id: UUID,
    payload: PharmacyWarningAcknowledge,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_manage)),
):
    return PharmacyService(db).acknowledge_warning(warning_id, payload, current_user.id, request)


@router.get("/warnings", response_model=list[PharmacyWarningSummary])
def list_medication_warnings(
    acknowledged: Optional[bool] = None,
    warning_type: Optional[MedicationWarningType] = None,
    patient_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_view)),
):
    return PharmacyService(db).warning_summaries(
        current_user,
        acknowledged=acknowledged,
        warning_type=warning_type.value if warning_type else None,
        patient_id=patient_id,
    )


@router.get("/patients/{patient_id}/history", response_model=list[MedicationOrderRead])
def patient_medication_history(
    patient_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.pharmacy_view)),
):
    return PharmacyService(db).patient_history(patient_id, current_user)


@router.get("/audit-events", response_model=list[PharmacyAuditEventRead])
def list_pharmacy_audit_events(
    pagination: tuple[int, int] = Depends(pagination_params),
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    patient_id: Optional[UUID] = None,
    order_id: Optional[UUID] = None,
    medication_id: Optional[UUID] = None,
    warning_id: Optional[UUID] = None,
    dispense_id: Optional[UUID] = None,
    administration_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.pharmacy_view)),
):
    skip, limit = pagination
    return PharmacyService(db).list_audit_events(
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
