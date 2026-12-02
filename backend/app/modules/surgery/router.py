from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import Permission
from app.models.user import User
from app.modules.clinical.schemas import ClinicalNoteRead
from app.modules.common.pagination import pagination_params
from app.modules.surgery.models import (
    AnesthesiaEvent,
    ORRoom,
    SurgeryAuditEvent,
    SurgicalCase,
    SurgicalComplication,
    SurgicalSupplyUsage,
)
from app.modules.surgery.schemas import (
    AnesthesiaEventCreate,
    AnesthesiaEventRead,
    ORRoomCreate,
    ORRoomRead,
    ORRoomStatus,
    ORRoomStatusUpdate,
    ORRoomType,
    ORRoomUpdate,
    OperativeNotePayload,
    PACUDischargePayload,
    PACUStatusUpdate,
    PACUTransferPayload,
    SurgeryAuditEventRead,
    SurgeryDashboardRead,
    SurgeryOptionsRead,
    SurgerySchedulePayload,
    SurgicalCaseCancel,
    SurgicalCaseCreate,
    SurgicalCaseEnd,
    SurgicalCaseRead,
    SurgicalCaseStart,
    SurgicalCaseStatus,
    SurgicalCaseType,
    SurgicalCaseUpdate,
    SurgicalComplicationCreate,
    SurgicalComplicationRead,
    SurgicalPriority,
    SurgicalSupplyUsageCreate,
    SurgicalSupplyUsageRead,
    SurgicalChecklistUpdate,
)
from app.modules.surgery.service import SurgeryService

router = APIRouter(prefix="/surgery", tags=["surgery"])


@router.get("/dashboard", response_model=SurgeryDashboardRead)
def dashboard(
    request: Request,
    department_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_view)),
) -> SurgeryDashboardRead:
    return SurgeryService(db).dashboard(current_user=current_user, request=request, department_id=department_id)


@router.get("/calendar", response_model=list[SurgicalCaseRead])
def calendar(
    start_at: Optional[datetime] = None,
    end_at: Optional[datetime] = None,
    department_id: Optional[UUID] = None,
    room_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_view)),
) -> list[SurgicalCase]:
    now = datetime.now(timezone.utc)
    start = start_at or now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = end_at or now.replace(hour=23, minute=59, second=59, microsecond=999999)
    return SurgeryService(db).repository.calendar_cases(
        start_at=start,
        end_at=end,
        department_id=department_id,
        room_id=room_id,
        current_user=current_user,
    )


@router.get("/options", response_model=SurgeryOptionsRead)
def list_options(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.surgery_view)),
) -> SurgeryOptionsRead:
    return SurgeryService(db).list_options()


@router.get("/rooms", response_model=list[ORRoomRead])
def list_rooms(
    pagination: tuple[int, int] = Depends(pagination_params),
    department_id: Optional[UUID] = None,
    status_filter: Optional[ORRoomStatus] = Query(default=None, alias="status"),
    room_type: Optional[ORRoomType] = None,
    available_only: bool = False,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.surgery_view)),
) -> list[ORRoom]:
    skip, limit = pagination
    return SurgeryService(db).list_rooms(
        skip=skip,
        limit=limit,
        department_id=department_id,
        status_filter=status_filter.value if status_filter else None,
        room_type=room_type.value if room_type else None,
        available_only=available_only,
    )


@router.post("/rooms", response_model=ORRoomRead, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: ORRoomCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> ORRoom:
    return SurgeryService(db).create_room(payload, current_user.id, request)


@router.patch("/rooms/{room_id}", response_model=ORRoomRead)
def update_room(
    room_id: UUID,
    payload: ORRoomUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> ORRoom:
    return SurgeryService(db).update_room(room_id, payload, current_user.id, request)


@router.post("/rooms/{room_id}/status", response_model=ORRoomRead)
def update_room_status(
    room_id: UUID,
    payload: ORRoomStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> ORRoom:
    return SurgeryService(db).update_room_status(room_id, payload, current_user.id, request)


@router.get("/room-board", response_model=list[ORRoomRead])
def room_board(
    department_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.surgery_view)),
) -> list[ORRoom]:
    return SurgeryService(db).list_rooms(
        skip=0,
        limit=500,
        department_id=department_id,
        status_filter=None,
        room_type=None,
        available_only=False,
    )


@router.get("/cases", response_model=list[SurgicalCaseRead])
def list_cases(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    department_id: Optional[UUID] = None,
    room_id: Optional[UUID] = None,
    status_filter: Optional[SurgicalCaseStatus] = Query(default=None, alias="status"),
    case_type: Optional[SurgicalCaseType] = None,
    priority: Optional[SurgicalPriority] = None,
    surgeon_id: Optional[UUID] = None,
    patient_id: Optional[UUID] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    pacu_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_view)),
) -> list[SurgicalCase]:
    skip, limit = pagination
    return SurgeryService(db).repository.list_cases(
        skip=skip,
        limit=limit,
        q=q,
        department_id=department_id,
        room_id=room_id,
        status_filter=status_filter.value if status_filter else None,
        case_type=case_type.value if case_type else None,
        priority=priority.value if priority else None,
        surgeon_id=surgeon_id,
        patient_id=patient_id,
        date_from=date_from,
        date_to=date_to,
        pacu_only=pacu_only,
        current_user=current_user,
    )


@router.post("/cases", response_model=SurgicalCaseRead, status_code=status.HTTP_201_CREATED)
def create_case(
    payload: SurgicalCaseCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> SurgicalCase:
    return SurgeryService(db).create_case(payload, current_user, request)


@router.get("/cases/{case_id}", response_model=SurgicalCaseRead)
def get_case(
    case_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_view)),
) -> SurgicalCase:
    return SurgeryService(db)._get_scoped_case(case_id, current_user, request)


@router.patch("/cases/{case_id}", response_model=SurgicalCaseRead)
def update_case(
    case_id: UUID,
    payload: SurgicalCaseUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> SurgicalCase:
    return SurgeryService(db).update_case(case_id, payload, current_user, request)


@router.post("/cases/{case_id}/schedule", response_model=SurgicalCaseRead)
def schedule_case(
    case_id: UUID,
    payload: SurgerySchedulePayload,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> SurgicalCase:
    return SurgeryService(db).schedule_case(case_id, payload, current_user, request)


@router.post("/cases/{case_id}/pre-op-checklist", response_model=SurgicalCaseRead)
def update_checklist(
    case_id: UUID,
    payload: SurgicalChecklistUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> SurgicalCase:
    return SurgeryService(db).update_checklist(case_id, payload, current_user, request)


@router.post("/cases/{case_id}/start", response_model=SurgicalCaseRead)
def start_case(
    case_id: UUID,
    payload: SurgicalCaseStart,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> SurgicalCase:
    return SurgeryService(db).start_case(case_id, payload, current_user, request)


@router.post("/cases/{case_id}/end", response_model=SurgicalCaseRead)
def end_case(
    case_id: UUID,
    payload: SurgicalCaseEnd,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> SurgicalCase:
    return SurgeryService(db).end_case(case_id, payload, current_user, request)


@router.post("/cases/{case_id}/cancel", response_model=SurgicalCaseRead)
def cancel_case(
    case_id: UUID,
    payload: SurgicalCaseCancel,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> SurgicalCase:
    return SurgeryService(db).cancel_case(case_id, payload, current_user, request)


@router.post("/cases/{case_id}/pacu/transfer", response_model=SurgicalCaseRead)
def transfer_to_pacu(
    case_id: UUID,
    payload: PACUTransferPayload,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> SurgicalCase:
    return SurgeryService(db).transfer_to_pacu(case_id, payload, current_user, request)


@router.post("/cases/{case_id}/pacu/status", response_model=SurgicalCaseRead)
def update_pacu_status(
    case_id: UUID,
    payload: PACUStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> SurgicalCase:
    return SurgeryService(db).update_pacu_status(case_id, payload, current_user, request)


@router.post("/cases/{case_id}/pacu/discharge", response_model=SurgicalCaseRead)
def discharge_from_pacu(
    case_id: UUID,
    payload: PACUDischargePayload,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> SurgicalCase:
    return SurgeryService(db).discharge_from_pacu(case_id, payload, current_user, request)


@router.post("/cases/{case_id}/inventory/consume", response_model=SurgicalSupplyUsageRead)
def consume_supply(
    case_id: UUID,
    payload: SurgicalSupplyUsageCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> SurgicalSupplyUsage:
    return SurgeryService(db).consume_supply(case_id, payload, current_user, request)


@router.post("/cases/{case_id}/anesthesia-events", response_model=AnesthesiaEventRead)
def add_anesthesia_event(
    case_id: UUID,
    payload: AnesthesiaEventCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> AnesthesiaEvent:
    return SurgeryService(db).add_anesthesia_event(case_id, payload, current_user, request)


@router.post("/cases/{case_id}/complications", response_model=SurgicalComplicationRead)
def add_complication(
    case_id: UUID,
    payload: SurgicalComplicationCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> SurgicalComplication:
    return SurgeryService(db).add_complication(case_id, payload, current_user, request)


@router.post("/cases/{case_id}/operative-note", response_model=ClinicalNoteRead)
def create_operative_note(
    case_id: UUID,
    payload: OperativeNotePayload,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.surgery_manage)),
) -> ClinicalNoteRead:
    return SurgeryService(db).create_operative_note(case_id, payload, current_user, request)


@router.get("/audit-events", response_model=list[SurgeryAuditEventRead])
def audit_events(
    pagination: tuple[int, int] = Depends(pagination_params),
    case_id: Optional[UUID] = None,
    patient_id: Optional[UUID] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.surgery_view)),
) -> list[SurgeryAuditEvent]:
    skip, limit = pagination
    return SurgeryService(db).repository.list_audit_events(
        skip=skip,
        limit=limit,
        case_id=case_id,
        patient_id=patient_id,
        entity_type=entity_type,
        entity_id=entity_id,
    )
