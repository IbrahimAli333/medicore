from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import Permission
from app.models.user import User
from app.modules.common.pagination import pagination_params
from app.modules.emergency.models import EDAcuityLevel, EDAuditEvent, EDEncounter, EDEscalationEvent, EDRoom, EDSupplyUsage
from app.modules.emergency.schemas import (
    EDAcuityLevelCreate,
    EDAcuityLevelRead,
    EDAcuityLevelUpdate,
    EDArrivalMode,
    EDAuditEventRead,
    EDDashboardRead,
    EDDispositionPayload,
    EDEncounterCreate,
    EDEncounterRead,
    EDEncounterStatus,
    EDEncounterUpdate,
    EDEscalationEventRead,
    EDEscalationStatus,
    EDEscalationType,
    EDProviderAssignment,
    EDQueueBundle,
    EDQueueName,
    EDRoomAssignmentCreate,
    EDRoomCreate,
    EDRoomRead,
    EDRoomStatus,
    EDRoomType,
    EDRoomUpdate,
    EDStatusUpdate,
    EDStaffOptionRead,
    EDSupplyUsageCreate,
    EDSupplyUsageRead,
    EDTriageAssessment,
)
from app.modules.emergency.service import EmergencyService

router = APIRouter(prefix="/ed", tags=["emergency"])


@router.get("/dashboard", response_model=EDDashboardRead)
def dashboard(
    request: Request,
    department_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_view)),
) -> EDDashboardRead:
    return EmergencyService(db).dashboard(current_user=current_user, request=request, department_id=department_id)


@router.get("/queues", response_model=EDQueueBundle)
def queues(
    department_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_view)),
) -> EDQueueBundle:
    data = EmergencyService(db).repository.queues(current_user=current_user, department_id=department_id, limit_per_queue=50)
    return EDQueueBundle(**data)


@router.get("/room-board", response_model=list[EDRoomRead])
def room_board(
    department_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.emergency_view)),
) -> list[EDRoom]:
    return EmergencyService(db).list_rooms(
        skip=0,
        limit=500,
        department_id=department_id,
        status_filter=None,
        room_type=None,
        available_only=False,
    )


@router.get("/acuity-levels", response_model=list[EDAcuityLevelRead])
def list_acuity_levels(
    active_only: bool = False,
    system: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.emergency_view)),
) -> list[EDAcuityLevel]:
    return EmergencyService(db).list_acuity_levels(active_only=active_only, system=system)


@router.get("/staff-options", response_model=list[EDStaffOptionRead])
def list_staff_options(
    department_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.emergency_view)),
) -> list[EDStaffOptionRead]:
    return EmergencyService(db).list_staff_options(department_id=department_id)


@router.post("/acuity-levels", response_model=EDAcuityLevelRead, status_code=status.HTTP_201_CREATED)
def create_acuity_level(
    payload: EDAcuityLevelCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_manage)),
) -> EDAcuityLevel:
    return EmergencyService(db).create_acuity_level(payload, current_user.id, request)


@router.patch("/acuity-levels/{acuity_level_id}", response_model=EDAcuityLevelRead)
def update_acuity_level(
    acuity_level_id: UUID,
    payload: EDAcuityLevelUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_manage)),
) -> EDAcuityLevel:
    return EmergencyService(db).update_acuity_level(acuity_level_id, payload, current_user.id, request)


@router.get("/rooms", response_model=list[EDRoomRead])
def list_rooms(
    pagination: tuple[int, int] = Depends(pagination_params),
    department_id: Optional[UUID] = None,
    status_filter: Optional[EDRoomStatus] = Query(default=None, alias="status"),
    room_type: Optional[EDRoomType] = None,
    available_only: bool = False,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.emergency_view)),
) -> list[EDRoom]:
    skip, limit = pagination
    return EmergencyService(db).list_rooms(
        skip=skip,
        limit=limit,
        department_id=department_id,
        status_filter=status_filter.value if status_filter else None,
        room_type=room_type.value if room_type else None,
        available_only=available_only,
    )


@router.post("/rooms", response_model=EDRoomRead, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: EDRoomCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_manage)),
) -> EDRoom:
    return EmergencyService(db).create_room(payload, current_user.id, request)


@router.patch("/rooms/{room_id}", response_model=EDRoomRead)
def update_room(
    room_id: UUID,
    payload: EDRoomUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_manage)),
) -> EDRoom:
    return EmergencyService(db).update_room(room_id, payload, current_user.id, request)


@router.get("/encounters", response_model=list[EDEncounterRead])
def list_encounters(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    department_id: Optional[UUID] = None,
    status_filter: Optional[EDEncounterStatus] = Query(default=None, alias="status"),
    arrival_mode: Optional[EDArrivalMode] = None,
    acuity_score: Optional[int] = Query(default=None, ge=1, le=5),
    queue: Optional[EDQueueName] = None,
    critical_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_view)),
) -> list[EDEncounter]:
    skip, limit = pagination
    return EmergencyService(db).repository.list_encounters(
        skip=skip,
        limit=limit,
        q=q,
        department_id=department_id,
        status_filter=status_filter.value if status_filter else None,
        arrival_mode=arrival_mode.value if arrival_mode else None,
        acuity_score=acuity_score,
        queue=queue.value if queue else None,
        critical_only=critical_only,
        current_user=current_user,
    )


@router.post("/encounters", response_model=EDEncounterRead, status_code=status.HTTP_201_CREATED)
def create_encounter(
    payload: EDEncounterCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_manage)),
) -> EDEncounter:
    return EmergencyService(db).create_encounter(payload, current_user, request)


@router.get("/encounters/{encounter_id}", response_model=EDEncounterRead)
def get_encounter(
    encounter_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_view)),
) -> EDEncounter:
    return EmergencyService(db)._get_scoped_encounter(encounter_id, current_user, request)


@router.patch("/encounters/{encounter_id}", response_model=EDEncounterRead)
def update_encounter(
    encounter_id: UUID,
    payload: EDEncounterUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_manage)),
) -> EDEncounter:
    return EmergencyService(db).update_encounter(encounter_id, payload, current_user, request)


@router.post("/encounters/{encounter_id}/triage", response_model=EDEncounterRead)
def triage_encounter(
    encounter_id: UUID,
    payload: EDTriageAssessment,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_manage)),
) -> EDEncounter:
    return EmergencyService(db).triage(encounter_id, payload, current_user, request)


@router.post("/encounters/{encounter_id}/provider", response_model=EDEncounterRead)
def assign_provider(
    encounter_id: UUID,
    payload: EDProviderAssignment,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_manage)),
) -> EDEncounter:
    return EmergencyService(db).assign_provider(encounter_id, payload, current_user, request)


@router.post("/encounters/{encounter_id}/room", response_model=EDEncounterRead)
def assign_room(
    encounter_id: UUID,
    payload: EDRoomAssignmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_manage)),
) -> EDEncounter:
    return EmergencyService(db).assign_room(encounter_id, payload, current_user, request)


@router.post("/encounters/{encounter_id}/status", response_model=EDEncounterRead)
def update_status(
    encounter_id: UUID,
    payload: EDStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_manage)),
) -> EDEncounter:
    return EmergencyService(db).update_status(encounter_id, payload, current_user, request)


@router.post("/encounters/{encounter_id}/disposition", response_model=EDEncounterRead)
def set_disposition(
    encounter_id: UUID,
    payload: EDDispositionPayload,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_manage)),
) -> EDEncounter:
    return EmergencyService(db).disposition(encounter_id, payload, current_user, request)


@router.post("/encounters/{encounter_id}/inventory/consume", response_model=EDSupplyUsageRead)
def consume_supply(
    encounter_id: UUID,
    payload: EDSupplyUsageCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_manage)),
) -> EDSupplyUsage:
    return EmergencyService(db).consume_supply(encounter_id, payload, current_user, request)


@router.get("/escalations", response_model=list[EDEscalationEventRead])
def list_escalations(
    pagination: tuple[int, int] = Depends(pagination_params),
    status_filter: Optional[EDEscalationStatus] = Query(default=None, alias="status"),
    alert_type: Optional[EDEscalationType] = None,
    department_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.emergency_view)),
) -> list[EDEscalationEvent]:
    skip, limit = pagination
    return EmergencyService(db).repository.list_escalations(
        skip=skip,
        limit=limit,
        status_filter=status_filter.value if status_filter else None,
        alert_type=alert_type.value if alert_type else None,
        department_id=department_id,
    )


@router.post("/escalations/run", response_model=list[EDEscalationEventRead])
def run_escalations(
    request: Request,
    department_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.emergency_manage)),
) -> list[EDEscalationEvent]:
    return EmergencyService(db).evaluate_escalations(current_user, request, department_id=department_id)


@router.get("/audit-events", response_model=list[EDAuditEventRead])
def audit_events(
    pagination: tuple[int, int] = Depends(pagination_params),
    encounter_id: Optional[UUID] = None,
    patient_id: Optional[UUID] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.emergency_view)),
) -> list[EDAuditEvent]:
    skip, limit = pagination
    return EmergencyService(db).repository.list_audit_events(
        skip=skip,
        limit=limit,
        encounter_id=encounter_id,
        patient_id=patient_id,
        entity_type=entity_type,
        entity_id=entity_id,
    )
