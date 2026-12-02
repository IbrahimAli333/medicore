from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import Permission
from app.models.user import User
from app.modules.clinical.schemas import (
    CarePlanCreate,
    CarePlanGoalCreate,
    CarePlanInterventionCreate,
    CarePlanProgressCreate,
    CarePlanRead,
    CarePlanStatus,
    CarePlanUpdate,
    ClinicalAuditEventRead,
    ClinicalChartRead,
    ClinicalDashboardRead,
    ClinicalNoteAddendumCreate,
    ClinicalNoteAddendumRead,
    ClinicalNoteAmend,
    ClinicalNoteCreate,
    ClinicalNoteRead,
    ClinicalNoteSign,
    ClinicalNoteStatus,
    ClinicalNoteType,
    ClinicalNoteUpdate,
    ClinicalOrderAction,
    ClinicalOrderCreate,
    ClinicalOrderRead,
    ClinicalOrderStatus,
    ClinicalOrderType,
    ClinicalOrderUpdate,
    DischargeSummaryCreate,
    DischargeSummaryRead,
    DischargeSummaryUpdate,
)
from app.modules.clinical.service import ClinicalService
from app.modules.common.pagination import pagination_params

router = APIRouter(prefix="/clinical", tags=["clinical"])


@router.get("/dashboard", response_model=ClinicalDashboardRead)
def clinical_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_view)),
) -> ClinicalDashboardRead:
    return ClinicalService(db).dashboard(current_user)


@router.get("/patients/{patient_id}/chart", response_model=ClinicalChartRead)
def patient_chart(
    patient_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_view)),
) -> ClinicalChartRead:
    return ClinicalService(db).patient_chart(patient_id, current_user, request)


@router.get("/notes", response_model=list[ClinicalNoteRead])
def list_notes(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    patient_id: Optional[UUID] = None,
    visit_id: Optional[UUID] = None,
    admission_id: Optional[UUID] = None,
    note_type: Optional[ClinicalNoteType] = None,
    status_filter: Optional[ClinicalNoteStatus] = Query(default=None, alias="status"),
    author_id: Optional[UUID] = None,
    unsigned_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_view)),
) -> list[ClinicalNoteRead]:
    skip, limit = pagination
    return ClinicalService(db).list_notes(
        skip=skip,
        limit=limit,
        q=q,
        patient_id=patient_id,
        visit_id=visit_id,
        admission_id=admission_id,
        note_type=note_type.value if note_type else None,
        status_filter=status_filter.value if status_filter else None,
        author_id=author_id,
        unsigned_only=unsigned_only,
        current_user=current_user,
    )


@router.post("/notes", response_model=ClinicalNoteRead, status_code=status.HTTP_201_CREATED)
def create_note(
    payload: ClinicalNoteCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_manage)),
) -> ClinicalNoteRead:
    return ClinicalService(db).create_note(payload, current_user, request)


@router.get("/notes/{note_id}", response_model=ClinicalNoteRead)
def get_note(
    note_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_view)),
) -> ClinicalNoteRead:
    return ClinicalService(db).get_note(note_id, current_user, request)


@router.patch("/notes/{note_id}", response_model=ClinicalNoteRead)
def update_note(
    note_id: UUID,
    payload: ClinicalNoteUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_manage)),
) -> ClinicalNoteRead:
    return ClinicalService(db).update_note(note_id, payload, current_user, request)


@router.post("/notes/{note_id}/sign", response_model=ClinicalNoteRead)
def sign_note(
    note_id: UUID,
    payload: ClinicalNoteSign,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_sign)),
) -> ClinicalNoteRead:
    return ClinicalService(db).sign_note(note_id, payload, current_user, request)


@router.post("/notes/{note_id}/amend", response_model=ClinicalNoteRead)
def amend_note(
    note_id: UUID,
    payload: ClinicalNoteAmend,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_sign)),
) -> ClinicalNoteRead:
    return ClinicalService(db).amend_note(note_id, payload, current_user, request)


@router.post("/notes/{note_id}/addenda", response_model=ClinicalNoteAddendumRead, status_code=status.HTTP_201_CREATED)
def add_note_addendum(
    note_id: UUID,
    payload: ClinicalNoteAddendumCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_sign)),
) -> ClinicalNoteAddendumRead:
    return ClinicalService(db).add_note_addendum(note_id, payload, current_user, request)


@router.post("/notes/{note_id}/archive", response_model=ClinicalNoteRead)
def archive_note(
    note_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_manage)),
) -> ClinicalNoteRead:
    return ClinicalService(db).archive_note(note_id, current_user, request)


@router.get("/orders", response_model=list[ClinicalOrderRead])
def list_orders(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    patient_id: Optional[UUID] = None,
    visit_id: Optional[UUID] = None,
    admission_id: Optional[UUID] = None,
    order_type: Optional[ClinicalOrderType] = None,
    status_filter: Optional[ClinicalOrderStatus] = Query(default=None, alias="status"),
    consultation_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_view)),
) -> list[ClinicalOrderRead]:
    skip, limit = pagination
    return ClinicalService(db).list_orders(
        skip=skip,
        limit=limit,
        q=q,
        patient_id=patient_id,
        visit_id=visit_id,
        admission_id=admission_id,
        order_type=order_type.value if order_type else None,
        status_filter=status_filter.value if status_filter else None,
        consultation_only=consultation_only,
        current_user=current_user,
    )


@router.post("/orders", response_model=ClinicalOrderRead, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: ClinicalOrderCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_manage)),
) -> ClinicalOrderRead:
    return ClinicalService(db).create_order(payload, current_user, request)


@router.get("/orders/{order_id}", response_model=ClinicalOrderRead)
def get_order(
    order_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_view)),
) -> ClinicalOrderRead:
    return ClinicalService(db).get_order(order_id, current_user, request)


@router.patch("/orders/{order_id}", response_model=ClinicalOrderRead)
def update_order(
    order_id: UUID,
    payload: ClinicalOrderUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_manage)),
) -> ClinicalOrderRead:
    return ClinicalService(db).update_order(order_id, payload, current_user, request)


@router.post("/orders/{order_id}/acknowledge", response_model=ClinicalOrderRead)
def acknowledge_order(order_id: UUID, payload: ClinicalOrderAction, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_permissions(Permission.clinical_manage))) -> ClinicalOrderRead:
    return ClinicalService(db).order_action(order_id, "acknowledge", payload, current_user, request)


@router.post("/orders/{order_id}/start", response_model=ClinicalOrderRead)
def start_order(order_id: UUID, payload: ClinicalOrderAction, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_permissions(Permission.clinical_manage))) -> ClinicalOrderRead:
    return ClinicalService(db).order_action(order_id, "start", payload, current_user, request)


@router.post("/orders/{order_id}/complete", response_model=ClinicalOrderRead)
def complete_order(order_id: UUID, payload: ClinicalOrderAction, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_permissions(Permission.clinical_manage))) -> ClinicalOrderRead:
    return ClinicalService(db).order_action(order_id, "complete", payload, current_user, request)


@router.post("/orders/{order_id}/cancel", response_model=ClinicalOrderRead)
def cancel_order(order_id: UUID, payload: ClinicalOrderAction, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_permissions(Permission.clinical_manage))) -> ClinicalOrderRead:
    return ClinicalService(db).order_action(order_id, "cancel", payload, current_user, request)


@router.get("/queues/orders", response_model=list[ClinicalOrderRead])
def physician_order_queue(
    pagination: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_view)),
) -> list[ClinicalOrderRead]:
    skip, limit = pagination
    return ClinicalService(db).list_orders(
        skip=skip,
        limit=limit,
        q=None,
        patient_id=None,
        visit_id=None,
        admission_id=None,
        order_type=None,
        status_filter=None,
        consultation_only=False,
        active_only=True,
        current_user=current_user,
    )


@router.get("/queues/consultations", response_model=list[ClinicalOrderRead])
def consultation_queue(
    pagination: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_view)),
) -> list[ClinicalOrderRead]:
    skip, limit = pagination
    return ClinicalService(db).list_orders(
        skip=skip,
        limit=limit,
        q=None,
        patient_id=None,
        visit_id=None,
        admission_id=None,
        order_type=ClinicalOrderType.consultation.value,
        status_filter=None,
        consultation_only=True,
        active_only=True,
        current_user=current_user,
    )


@router.get("/queues/unsigned-notes", response_model=list[ClinicalNoteRead])
def unsigned_notes_queue(
    pagination: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_view)),
) -> list[ClinicalNoteRead]:
    skip, limit = pagination
    return ClinicalService(db).list_notes(
        skip=skip,
        limit=limit,
        q=None,
        patient_id=None,
        visit_id=None,
        admission_id=None,
        note_type=None,
        status_filter=None,
        author_id=None,
        unsigned_only=True,
        current_user=current_user,
    )


@router.get("/care-plans", response_model=list[CarePlanRead])
def list_care_plans(
    pagination: tuple[int, int] = Depends(pagination_params),
    patient_id: Optional[UUID] = None,
    admission_id: Optional[UUID] = None,
    status_filter: Optional[CarePlanStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_view)),
) -> list[CarePlanRead]:
    skip, limit = pagination
    return ClinicalService(db).list_care_plans(
        skip=skip,
        limit=limit,
        patient_id=patient_id,
        admission_id=admission_id,
        status_filter=status_filter.value if status_filter else None,
        current_user=current_user,
    )


@router.post("/care-plans", response_model=CarePlanRead, status_code=status.HTTP_201_CREATED)
def create_care_plan(
    payload: CarePlanCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_manage)),
) -> CarePlanRead:
    return ClinicalService(db).create_care_plan(payload, current_user, request)


@router.patch("/care-plans/{care_plan_id}", response_model=CarePlanRead)
def update_care_plan(
    care_plan_id: UUID,
    payload: CarePlanUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_manage)),
) -> CarePlanRead:
    return ClinicalService(db).update_care_plan(care_plan_id, payload, current_user, request)


@router.post("/care-plans/{care_plan_id}/goals", response_model=CarePlanRead, status_code=status.HTTP_201_CREATED)
def add_care_plan_goal(care_plan_id: UUID, payload: CarePlanGoalCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_permissions(Permission.clinical_manage))) -> CarePlanRead:
    return ClinicalService(db).add_care_plan_goal(care_plan_id, payload, current_user, request)


@router.post("/care-plans/{care_plan_id}/interventions", response_model=CarePlanRead, status_code=status.HTTP_201_CREATED)
def add_care_plan_intervention(care_plan_id: UUID, payload: CarePlanInterventionCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_permissions(Permission.clinical_manage))) -> CarePlanRead:
    return ClinicalService(db).add_care_plan_intervention(care_plan_id, payload, current_user, request)


@router.post("/care-plans/{care_plan_id}/progress", response_model=CarePlanRead, status_code=status.HTTP_201_CREATED)
def add_care_plan_progress(care_plan_id: UUID, payload: CarePlanProgressCreate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_permissions(Permission.clinical_manage))) -> CarePlanRead:
    return ClinicalService(db).add_care_plan_progress(care_plan_id, payload, current_user, request)


@router.get("/discharge-summaries", response_model=list[DischargeSummaryRead])
def list_discharge_summaries(
    pagination: tuple[int, int] = Depends(pagination_params),
    patient_id: Optional[UUID] = None,
    admission_id: Optional[UUID] = None,
    status_filter: Optional[ClinicalNoteStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_view)),
) -> list[DischargeSummaryRead]:
    skip, limit = pagination
    return ClinicalService(db).list_discharge_summaries(
        skip=skip,
        limit=limit,
        patient_id=patient_id,
        admission_id=admission_id,
        status_filter=status_filter.value if status_filter else None,
        current_user=current_user,
    )


@router.post("/discharge-summaries", response_model=DischargeSummaryRead, status_code=status.HTTP_201_CREATED)
def create_discharge_summary(
    payload: DischargeSummaryCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.clinical_manage)),
) -> DischargeSummaryRead:
    return ClinicalService(db).create_discharge_summary(payload, current_user, request)


@router.patch("/discharge-summaries/{summary_id}", response_model=DischargeSummaryRead)
def update_discharge_summary(summary_id: UUID, payload: DischargeSummaryUpdate, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_permissions(Permission.clinical_manage))) -> DischargeSummaryRead:
    return ClinicalService(db).update_discharge_summary(summary_id, payload, current_user, request)


@router.post("/discharge-summaries/{summary_id}/sign", response_model=DischargeSummaryRead)
def sign_discharge_summary(summary_id: UUID, request: Request, db: Session = Depends(get_db), current_user: User = Depends(require_permissions(Permission.clinical_sign))) -> DischargeSummaryRead:
    return ClinicalService(db).sign_discharge_summary(summary_id, current_user, request)


@router.get("/audit-events", response_model=list[ClinicalAuditEventRead])
def audit_events(
    pagination: tuple[int, int] = Depends(pagination_params),
    patient_id: Optional[UUID] = None,
    admission_id: Optional[UUID] = None,
    entity_type: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.clinical_manage)),
) -> list[ClinicalAuditEventRead]:
    skip, limit = pagination
    return ClinicalService(db).audit_events(skip=skip, limit=limit, patient_id=patient_id, admission_id=admission_id, entity_type=entity_type)
