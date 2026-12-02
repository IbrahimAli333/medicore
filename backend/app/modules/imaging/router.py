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
from app.modules.imaging.schemas import (
    ImagingAuditEventRead,
    ImagingCancelOrder,
    ImagingCheckIn,
    ImagingComplete,
    ImagingCriticalFindingAcknowledge,
    ImagingCriticalFindingCreate,
    ImagingCriticalFindingRead,
    ImagingCriticalFindingSummary,
    ImagingDashboardRead,
    ImagingModality,
    ImagingModalityCatalogCreate,
    ImagingModalityCatalogRead,
    ImagingModalityCatalogUpdate,
    ImagingOrderCreate,
    ImagingOrderRead,
    ImagingOrderStatus,
    ImagingOrderUpdate,
    ImagingPriority,
    ImagingReportEntry,
    ImagingSchedule,
    ImagingStart,
)
from app.modules.imaging.service import ImagingService

router = APIRouter(prefix="/imaging", tags=["imaging"])


@router.get("/dashboard", response_model=ImagingDashboardRead)
def imaging_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_view)),
) -> ImagingDashboardRead:
    return ImagingService(db).dashboard(current_user)


@router.get("/modalities", response_model=list[ImagingModalityCatalogRead])
def list_modalities(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.radiology_view)),
):
    skip, limit = pagination
    return ImagingService(db).list_modalities(skip=skip, limit=limit, q=q, is_active=is_active)


@router.post("/modalities", response_model=ImagingModalityCatalogRead, status_code=status.HTTP_201_CREATED)
def create_modality(
    payload: ImagingModalityCatalogCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).create_modality(payload, current_user.id, request)


@router.get("/modalities/{modality_id}", response_model=ImagingModalityCatalogRead)
def read_modality(
    modality_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.radiology_view)),
):
    return ImagingService(db).get_modality(modality_id)


@router.patch("/modalities/{modality_id}", response_model=ImagingModalityCatalogRead)
def update_modality(
    modality_id: UUID,
    payload: ImagingModalityCatalogUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).update_modality(modality_id, payload, current_user.id, request)


@router.delete("/modalities/{modality_id}", response_model=ImagingModalityCatalogRead)
def deactivate_modality(
    modality_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).deactivate_modality(modality_id, current_user.id, request)


@router.get("/orders", response_model=list[ImagingOrderRead])
def list_orders(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    patient_id: Optional[UUID] = None,
    visit_id: Optional[UUID] = None,
    status_filter: Optional[ImagingOrderStatus] = Query(default=None, alias="status"),
    priority: Optional[ImagingPriority] = None,
    modality_code: Optional[ImagingModality] = None,
    critical: Optional[str] = Query(default=None, pattern="^(yes|open)$"),
    scheduled_from: Optional[datetime] = None,
    scheduled_to: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_view)),
):
    skip, limit = pagination
    return ImagingService(db).list_orders(
        skip=skip,
        limit=limit,
        q=q,
        patient_id=patient_id,
        visit_id=visit_id,
        status_filter=status_filter.value if status_filter else None,
        priority=priority.value if priority else None,
        modality_code=modality_code.value if modality_code else None,
        critical=critical,
        scheduled_from=scheduled_from,
        scheduled_to=scheduled_to,
        current_user=current_user,
    )


@router.post("/orders", response_model=ImagingOrderRead, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: ImagingOrderCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).create_order(payload, current_user.id, request)


@router.get("/orders/{order_id}", response_model=ImagingOrderRead)
def read_order(
    order_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_view)),
):
    return ImagingService(db).get_order(order_id, current_user)


@router.patch("/orders/{order_id}", response_model=ImagingOrderRead)
def update_order(
    order_id: UUID,
    payload: ImagingOrderUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).update_order(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/schedule", response_model=ImagingOrderRead)
def schedule_order(
    order_id: UUID,
    payload: ImagingSchedule,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).schedule_order(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/check-in", response_model=ImagingOrderRead)
def check_in_order(
    order_id: UUID,
    payload: ImagingCheckIn,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).check_in_order(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/start", response_model=ImagingOrderRead)
def start_order(
    order_id: UUID,
    payload: ImagingStart,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).start_order(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/complete", response_model=ImagingOrderRead)
def complete_order(
    order_id: UUID,
    payload: ImagingComplete,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).complete_order(order_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/report", response_model=ImagingOrderRead)
def save_report(
    order_id: UUID,
    payload: ImagingReportEntry,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).save_report(order_id, payload, current_user.id, request, finalize=False)


@router.post("/orders/{order_id}/report/finalize", response_model=ImagingOrderRead)
def finalize_report(
    order_id: UUID,
    payload: ImagingReportEntry,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).save_report(order_id, payload, current_user.id, request, finalize=True)


@router.post("/orders/{order_id}/critical-findings", response_model=ImagingOrderRead)
def record_critical_finding(
    order_id: UUID,
    payload: ImagingCriticalFindingCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).record_critical_finding(order_id, payload, current_user.id, request)


@router.post("/critical-findings/{finding_id}/acknowledge", response_model=ImagingCriticalFindingRead)
def acknowledge_critical_finding(
    finding_id: UUID,
    payload: ImagingCriticalFindingAcknowledge,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).acknowledge_critical_finding(finding_id, payload, current_user.id, request)


@router.post("/orders/{order_id}/cancel", response_model=ImagingOrderRead)
def cancel_order(
    order_id: UUID,
    payload: ImagingCancelOrder,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_manage)),
):
    return ImagingService(db).cancel_order(order_id, payload, current_user.id, request)


@router.get("/critical-findings", response_model=list[ImagingCriticalFindingSummary])
def critical_findings(
    acknowledged: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_view)),
):
    return ImagingService(db).critical_findings(current_user, acknowledged=acknowledged)


@router.get("/patients/{patient_id}/history", response_model=list[ImagingOrderRead])
def patient_history(
    patient_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.radiology_view)),
):
    return ImagingService(db).patient_history(patient_id, current_user)


@router.get("/audit-events", response_model=list[ImagingAuditEventRead])
def list_audit_events(
    pagination: tuple[int, int] = Depends(pagination_params),
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    patient_id: Optional[UUID] = None,
    order_id: Optional[UUID] = None,
    report_id: Optional[UUID] = None,
    critical_finding_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.radiology_view)),
):
    skip, limit = pagination
    return ImagingService(db).list_audit_events(
        skip=skip,
        limit=limit,
        entity_type=entity_type,
        entity_id=entity_id,
        patient_id=patient_id,
        order_id=order_id,
        report_id=report_id,
        critical_finding_id=critical_finding_id,
    )
