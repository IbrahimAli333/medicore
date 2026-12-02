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
from app.modules.laboratory.schemas import (
    CriticalResultSummary,
    LabAuditEventRead,
    LabCancelOrder,
    LabCriticalAcknowledge,
    LabDashboardRead,
    LabOrderCreate,
    LabOrderRead,
    LabOrderStatus,
    LabOrderUpdate,
    LabPriority,
    LabResultEntryBatch,
    LabResultRead,
    LabSpecimenCollect,
    LabSpecimenReceive,
    LabTestCatalogCreate,
    LabTestCatalogRead,
    LabTestCatalogUpdate,
)
from app.modules.laboratory.service import LaboratoryService

router = APIRouter(prefix="/laboratory", tags=["laboratory"])


@router.get("/dashboard", response_model=LabDashboardRead)
def laboratory_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_view)),
) -> LabDashboardRead:
    return LaboratoryService(db).dashboard(current_user)


@router.get("/catalog", response_model=list[LabTestCatalogRead])
def list_catalog(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    panel_code: Optional[str] = None,
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.laboratory_view)),
):
    skip, limit = pagination
    return LaboratoryService(db).list_catalog(skip=skip, limit=limit, q=q, panel_code=panel_code, is_active=is_active)


@router.post("/catalog", response_model=LabTestCatalogRead, status_code=status.HTTP_201_CREATED)
def create_catalog_item(
    payload: LabTestCatalogCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_manage)),
):
    return LaboratoryService(db).create_catalog_item(payload, current_user.id, request)


@router.get("/catalog/{catalog_id}", response_model=LabTestCatalogRead)
def read_catalog_item(
    catalog_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.laboratory_view)),
):
    return LaboratoryService(db).get_catalog_item(catalog_id)


@router.patch("/catalog/{catalog_id}", response_model=LabTestCatalogRead)
def update_catalog_item(
    catalog_id: UUID,
    payload: LabTestCatalogUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_manage)),
):
    return LaboratoryService(db).update_catalog_item(catalog_id, payload, current_user.id, request)


@router.delete("/catalog/{catalog_id}", response_model=LabTestCatalogRead)
def deactivate_catalog_item(
    catalog_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_manage)),
):
    return LaboratoryService(db).deactivate_catalog_item(catalog_id, current_user.id, request)


@router.get("/orders", response_model=list[LabOrderRead])
def list_orders(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    patient_id: Optional[UUID] = None,
    visit_id: Optional[UUID] = None,
    status_filter: Optional[LabOrderStatus] = Query(default=None, alias="status"),
    priority: Optional[LabPriority] = None,
    panel_code: Optional[str] = None,
    critical: Optional[str] = Query(default=None, pattern="^(yes|ack)$"),
    requested_from: Optional[datetime] = None,
    requested_to: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_view)),
):
    skip, limit = pagination
    return LaboratoryService(db).list_orders(
        skip=skip,
        limit=limit,
        q=q,
        patient_id=patient_id,
        visit_id=visit_id,
        status_filter=status_filter.value if status_filter else None,
        priority=priority.value if priority else None,
        panel_code=panel_code,
        critical=critical,
        requested_from=requested_from,
        requested_to=requested_to,
        current_user=current_user,
    )


@router.post("/orders", response_model=LabOrderRead, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: LabOrderCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_manage)),
):
    return LaboratoryService(db).create_order(payload, current_user.id, request)


@router.get("/orders/{order_id}", response_model=LabOrderRead)
def read_order(
    order_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_view)),
):
    return LaboratoryService(db).get_order(order_id, current_user)


@router.patch("/orders/{order_id}", response_model=LabOrderRead)
def update_order(
    order_id: UUID,
    payload: LabOrderUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_manage)),
):
    return LaboratoryService(db).update_order(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/collect", response_model=LabOrderRead)
def collect_specimen(
    order_id: UUID,
    payload: LabSpecimenCollect,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_manage)),
):
    return LaboratoryService(db).collect_specimen(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/receive", response_model=LabOrderRead)
def receive_specimen(
    order_id: UUID,
    payload: LabSpecimenReceive,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_manage)),
):
    return LaboratoryService(db).receive_specimen(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/process", response_model=LabOrderRead)
def start_processing(
    order_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_manage)),
):
    return LaboratoryService(db).start_processing(order_id, current_user.id, request)


@router.post("/orders/{order_id}/results", response_model=LabOrderRead)
def enter_results(
    order_id: UUID,
    payload: LabResultEntryBatch,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_manage)),
):
    return LaboratoryService(db).enter_results(order_id, payload, current_user.id, request)


@router.post("/results/{result_id}/acknowledge-critical", response_model=LabResultRead)
def acknowledge_critical(
    result_id: UUID,
    payload: LabCriticalAcknowledge,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_manage)),
):
    return LaboratoryService(db).acknowledge_critical(result_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/verify", response_model=LabOrderRead)
def verify_order(
    order_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_manage)),
):
    return LaboratoryService(db).verify_order(order_id, current_user.id, request)


@router.post("/orders/{order_id}/cancel", response_model=LabOrderRead)
def cancel_order(
    order_id: UUID,
    payload: LabCancelOrder,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_manage)),
):
    return LaboratoryService(db).cancel_order(order_id, payload, current_user.id, request)


@router.get("/critical-results", response_model=list[CriticalResultSummary])
def critical_results(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_view)),
):
    return LaboratoryService(db).critical_results(current_user)


@router.get("/patients/{patient_id}/history", response_model=list[LabOrderRead])
def patient_history(
    patient_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.laboratory_view)),
):
    return LaboratoryService(db).patient_history(patient_id, current_user)


@router.get("/audit-events", response_model=list[LabAuditEventRead])
def list_audit_events(
    pagination: tuple[int, int] = Depends(pagination_params),
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    patient_id: Optional[UUID] = None,
    order_id: Optional[UUID] = None,
    result_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.laboratory_view)),
):
    skip, limit = pagination
    return LaboratoryService(db).list_audit_events(
        skip=skip,
        limit=limit,
        entity_type=entity_type,
        entity_id=entity_id,
        patient_id=patient_id,
        order_id=order_id,
        result_id=result_id,
    )

