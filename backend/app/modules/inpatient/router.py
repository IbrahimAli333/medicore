from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import CareSetting, Permission
from app.models.user import User
from app.modules.common.pagination import pagination_params
from app.modules.inpatient.models import (
    InpatientAdmission,
    InpatientBed,
    InpatientCareTeamAssignment,
    InpatientRoom,
    InpatientSupplyUsage,
    InpatientTask,
    InpatientTransferRequest,
    InpatientVitalSign,
    InpatientWard,
)
from app.modules.inpatient.schemas import (
    AdmissionCreate,
    AdmissionRead,
    AdmissionSource,
    AdmissionStatus,
    AdmissionUpdate,
    AdmitPatient,
    BedBoardWard,
    BedCreate,
    BedRead,
    BedStatus,
    BedType,
    BedUpdate,
    CareTeamAssignmentCreate,
    CareTeamAssignmentRead,
    CareTeamAssignmentUpdate,
    DischargePatient,
    IcuEscalation,
    InpatientAuditEventRead,
    InpatientDashboardRead,
    InpatientTaskCreate,
    InpatientTaskRead,
    InpatientTaskStatus,
    InpatientTaskType,
    InpatientTaskUpdate,
    MovementRead,
    RoomCreate,
    RoomRead,
    RoomStatus,
    RoomType,
    RoomUpdate,
    SupplyUsageCreate,
    SupplyUsageRead,
    TransferPatient,
    TransferRequestCreate,
    TransferRequestDecision,
    TransferRequestRead,
    TransferRequestStatus,
    VitalSignCreate,
    VitalSignRead,
    WardCreate,
    WardRead,
    WardStatus,
    WardUpdate,
)
from app.modules.inpatient.service import InpatientService
from app.modules.pharmacy.schemas import MedicationOrderRead

router = APIRouter(prefix="/inpatient", tags=["inpatient"])


@router.get("/dashboard", response_model=InpatientDashboardRead)
def inpatient_dashboard(
    request: Request,
    ward_id: Optional[UUID] = None,
    department_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_view)),
) -> InpatientDashboardRead:
    return InpatientService(db).dashboard(ward_id=ward_id, department_id=department_id, current_user=current_user, request=request)


@router.get("/bed-board", response_model=list[BedBoardWard])
def bed_board(
    request: Request,
    ward_id: Optional[UUID] = None,
    department_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_view)),
) -> list[BedBoardWard]:
    return InpatientService(db).bed_board(ward_id=ward_id, department_id=department_id, current_user=current_user, request=request)


@router.get("/wards", response_model=list[WardRead])
def list_wards(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    department_id: Optional[UUID] = None,
    care_setting: Optional[CareSetting] = None,
    is_icu: Optional[bool] = None,
    status_filter: Optional[WardStatus] = Query(default=None, alias="status"),
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inpatient_view)),
) -> list[InpatientWard]:
    skip, limit = pagination
    return InpatientService(db).list_wards(
        skip=skip,
        limit=limit,
        q=q,
        department_id=department_id,
        care_setting=care_setting.value if care_setting else None,
        is_icu=is_icu,
        status_filter=status_filter.value if status_filter else None,
        is_active=is_active,
    )


@router.post("/wards", response_model=WardRead, status_code=status.HTTP_201_CREATED)
def create_ward(
    payload: WardCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientWard:
    return InpatientService(db).create_ward(payload, current_user.id, request)


@router.get("/wards/{ward_id}", response_model=WardRead)
def read_ward(
    ward_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inpatient_view)),
) -> InpatientWard:
    return InpatientService(db)._validate_ward(ward_id)


@router.patch("/wards/{ward_id}", response_model=WardRead)
def update_ward(
    ward_id: UUID,
    payload: WardUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientWard:
    return InpatientService(db).update_ward(ward_id, payload, current_user.id, request)


@router.get("/rooms", response_model=list[RoomRead])
def list_rooms(
    pagination: tuple[int, int] = Depends(pagination_params),
    ward_id: Optional[UUID] = None,
    status_filter: Optional[RoomStatus] = Query(default=None, alias="status"),
    room_type: Optional[RoomType] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inpatient_view)),
) -> list[InpatientRoom]:
    skip, limit = pagination
    return InpatientService(db).list_rooms(
        skip=skip,
        limit=limit,
        ward_id=ward_id,
        status_filter=status_filter.value if status_filter else None,
        room_type=room_type.value if room_type else None,
    )


@router.post("/rooms", response_model=RoomRead, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: RoomCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientRoom:
    return InpatientService(db).create_room(payload, current_user.id, request)


@router.patch("/rooms/{room_id}", response_model=RoomRead)
def update_room(
    room_id: UUID,
    payload: RoomUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientRoom:
    return InpatientService(db).update_room(room_id, payload, current_user.id, request)


@router.get("/beds", response_model=list[BedRead])
def list_beds(
    pagination: tuple[int, int] = Depends(pagination_params),
    ward_id: Optional[UUID] = None,
    room_id: Optional[UUID] = None,
    status_filter: Optional[BedStatus] = Query(default=None, alias="status"),
    bed_type: Optional[BedType] = None,
    is_icu: Optional[bool] = None,
    isolation: Optional[bool] = None,
    available_only: bool = False,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inpatient_view)),
) -> list[InpatientBed]:
    skip, limit = pagination
    return InpatientService(db).list_beds(
        skip=skip,
        limit=limit,
        ward_id=ward_id,
        room_id=room_id,
        status_filter=status_filter.value if status_filter else None,
        bed_type=bed_type.value if bed_type else None,
        is_icu=is_icu,
        isolation=isolation,
        available_only=available_only,
    )


@router.post("/beds", response_model=BedRead, status_code=status.HTTP_201_CREATED)
def create_bed(
    payload: BedCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientBed:
    return InpatientService(db).create_bed(payload, current_user.id, request)


@router.patch("/beds/{bed_id}", response_model=BedRead)
def update_bed(
    bed_id: UUID,
    payload: BedUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientBed:
    return InpatientService(db).update_bed(bed_id, payload, current_user.id, request)


@router.get("/admissions", response_model=list[AdmissionRead])
def list_admissions(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    patient_id: Optional[UUID] = None,
    ward_id: Optional[UUID] = None,
    department_id: Optional[UUID] = None,
    attending_physician_id: Optional[UUID] = None,
    primary_nurse_id: Optional[UUID] = None,
    status_filter: Optional[AdmissionStatus] = Query(default=None, alias="status"),
    source: Optional[AdmissionSource] = None,
    is_icu: Optional[bool] = None,
    discharge_queue: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_view)),
) -> list[InpatientAdmission]:
    skip, limit = pagination
    return InpatientService(db).list_admissions(
        skip=skip,
        limit=limit,
        q=q,
        patient_id=patient_id,
        ward_id=ward_id,
        department_id=department_id,
        attending_physician_id=attending_physician_id,
        primary_nurse_id=primary_nurse_id,
        status_filter=status_filter.value if status_filter else None,
        source=source.value if source else None,
        is_icu=is_icu,
        discharge_queue=discharge_queue,
        current_user=current_user,
    )


@router.post("/admissions", response_model=AdmissionRead, status_code=status.HTTP_201_CREATED)
def create_admission(
    payload: AdmissionCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientAdmission:
    return InpatientService(db).create_admission(payload, current_user, request)


@router.get("/admissions/{admission_id}", response_model=AdmissionRead)
def read_admission(
    admission_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_view)),
) -> InpatientAdmission:
    return InpatientService(db).get_admission(admission_id, current_user, request)


@router.patch("/admissions/{admission_id}", response_model=AdmissionRead)
def update_admission(
    admission_id: UUID,
    payload: AdmissionUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientAdmission:
    return InpatientService(db).update_admission(admission_id, payload, current_user, request)


@router.post("/admissions/{admission_id}/admit", response_model=AdmissionRead)
def admit_patient(
    admission_id: UUID,
    payload: AdmitPatient,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientAdmission:
    return InpatientService(db).admit_patient(admission_id, payload, current_user, request)


@router.post("/admissions/{admission_id}/transfer", response_model=AdmissionRead)
def transfer_patient(
    admission_id: UUID,
    payload: TransferPatient,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientAdmission:
    return InpatientService(db).transfer_patient(admission_id, payload, current_user, request)


@router.post("/admissions/{admission_id}/discharge", response_model=AdmissionRead)
def discharge_patient(
    admission_id: UUID,
    payload: DischargePatient,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientAdmission:
    return InpatientService(db).discharge_patient(admission_id, payload, current_user, request)


@router.post("/admissions/{admission_id}/deceased", response_model=AdmissionRead)
def deceased_patient(
    admission_id: UUID,
    payload: DischargePatient,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientAdmission:
    return InpatientService(db).discharge_patient(admission_id, payload, current_user, request, deceased=True)


@router.post("/admissions/{admission_id}/icu-escalate", response_model=AdmissionRead)
def icu_escalation(
    admission_id: UUID,
    payload: IcuEscalation,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientAdmission:
    return InpatientService(db).icu_escalation(admission_id, payload, current_user, request)


@router.get("/admissions/{admission_id}/movements", response_model=list[MovementRead])
def admission_movements(
    admission_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_view)),
):
    return InpatientService(db).list_movements(admission_id, current_user, request)


@router.get("/admissions/{admission_id}/care-team", response_model=list[CareTeamAssignmentRead])
def list_care_team(
    admission_id: UUID,
    request: Request,
    active_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_view)),
) -> list[InpatientCareTeamAssignment]:
    return InpatientService(db).list_care_team(admission_id, current_user, request, active_only=active_only)


@router.post("/admissions/{admission_id}/care-team", response_model=CareTeamAssignmentRead, status_code=status.HTTP_201_CREATED)
def add_care_team(
    admission_id: UUID,
    payload: CareTeamAssignmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientCareTeamAssignment:
    return InpatientService(db).add_care_team_assignment(admission_id, payload, current_user, request)


@router.patch("/care-team/{assignment_id}", response_model=CareTeamAssignmentRead)
def update_care_team(
    assignment_id: UUID,
    payload: CareTeamAssignmentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientCareTeamAssignment:
    return InpatientService(db).update_care_team_assignment(assignment_id, payload, current_user, request)


@router.post("/admissions/{admission_id}/transfer-requests", response_model=TransferRequestRead, status_code=status.HTTP_201_CREATED)
def create_transfer_request(
    admission_id: UUID,
    payload: TransferRequestCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientTransferRequest:
    return InpatientService(db).create_transfer_request(admission_id, payload, current_user, request)


@router.get("/queues/discharges", response_model=list[AdmissionRead])
def discharge_queue(
    pagination: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_view)),
) -> list[InpatientAdmission]:
    skip, limit = pagination
    return InpatientService(db).list_admissions(
        skip=skip,
        limit=limit,
        q=None,
        patient_id=None,
        ward_id=None,
        department_id=None,
        attending_physician_id=None,
        primary_nurse_id=None,
        status_filter=None,
        source=None,
        is_icu=None,
        discharge_queue=True,
        current_user=current_user,
    )


@router.get("/queues/transfers", response_model=list[TransferRequestRead])
def transfer_queue(
    pagination: tuple[int, int] = Depends(pagination_params),
    status_filter: Optional[TransferRequestStatus] = Query(default=TransferRequestStatus.pending, alias="status"),
    ward_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_view)),
) -> list[InpatientTransferRequest]:
    skip, limit = pagination
    return InpatientService(db).list_transfer_requests(
        skip=skip,
        limit=limit,
        status_filter=status_filter.value if status_filter else None,
        ward_id=ward_id,
        current_user=current_user,
    )


@router.post("/transfer-requests/{transfer_request_id}/complete", response_model=AdmissionRead)
def complete_transfer_request(
    transfer_request_id: UUID,
    payload: TransferRequestDecision,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientAdmission:
    return InpatientService(db).complete_transfer_request(transfer_request_id, payload, current_user, request)


@router.post("/transfer-requests/{transfer_request_id}/cancel", response_model=TransferRequestRead)
def cancel_transfer_request(
    transfer_request_id: UUID,
    payload: TransferRequestDecision,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientTransferRequest:
    return InpatientService(db).cancel_transfer_request(transfer_request_id, payload, current_user, request)


@router.get("/queues/medications", response_model=list[MedicationOrderRead])
def medication_queue(
    pagination: tuple[int, int] = Depends(pagination_params),
    admission_id: Optional[UUID] = None,
    due_before: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_view)),
):
    skip, limit = pagination
    return InpatientService(db).medication_queue(skip=skip, limit=limit, admission_id=admission_id, due_before=due_before, current_user=current_user)


@router.get("/queues/tasks", response_model=list[InpatientTaskRead])
def task_queue(
    pagination: tuple[int, int] = Depends(pagination_params),
    assigned_to_id: Optional[UUID] = None,
    status_filter: Optional[InpatientTaskStatus] = Query(default=None, alias="status"),
    task_type: Optional[InpatientTaskType] = None,
    due_before: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_view)),
) -> list[InpatientTask]:
    skip, limit = pagination
    return InpatientService(db).list_tasks(
        skip=skip,
        limit=limit,
        admission_id=None,
        assigned_to_id=assigned_to_id,
        status_filter=status_filter.value if status_filter else None,
        task_type=task_type.value if task_type else None,
        due_before=due_before,
        current_user=current_user,
    )


@router.get("/icu", response_model=list[AdmissionRead])
def icu_overview(
    pagination: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_view)),
) -> list[InpatientAdmission]:
    skip, limit = pagination
    return InpatientService(db).list_admissions(
        skip=skip,
        limit=limit,
        q=None,
        patient_id=None,
        ward_id=None,
        department_id=None,
        attending_physician_id=None,
        primary_nurse_id=None,
        status_filter=None,
        source=None,
        is_icu=True,
        discharge_queue=False,
        current_user=current_user,
    )


@router.post("/tasks", response_model=InpatientTaskRead, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: InpatientTaskCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientTask:
    return InpatientService(db).create_task(payload, current_user, request)


@router.patch("/tasks/{task_id}", response_model=InpatientTaskRead)
def update_task(
    task_id: UUID,
    payload: InpatientTaskUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientTask:
    return InpatientService(db).update_task(task_id, payload, current_user, request)


@router.post("/tasks/{task_id}/complete", response_model=InpatientTaskRead)
def complete_task(
    task_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientTask:
    return InpatientService(db).complete_task(task_id, current_user, request)


@router.get("/vitals", response_model=list[VitalSignRead])
def list_vitals(
    pagination: tuple[int, int] = Depends(pagination_params),
    admission_id: Optional[UUID] = None,
    patient_id: Optional[UUID] = None,
    critical_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_view)),
) -> list[InpatientVitalSign]:
    skip, limit = pagination
    return InpatientService(db).list_vitals(
        skip=skip,
        limit=limit,
        admission_id=admission_id,
        patient_id=patient_id,
        critical_only=critical_only,
        current_user=current_user,
    )


@router.post("/vitals", response_model=VitalSignRead, status_code=status.HTTP_201_CREATED)
def create_vital(
    payload: VitalSignCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> InpatientVitalSign:
    return InpatientService(db).create_vital_sign(payload, current_user, request)


@router.post("/admissions/{admission_id}/inventory/consume", response_model=list[SupplyUsageRead])
def consume_supply(
    admission_id: UUID,
    payload: SupplyUsageCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.inpatient_manage)),
) -> list[InpatientSupplyUsage]:
    return InpatientService(db).consume_supply(admission_id, payload, current_user, request)


@router.get("/audit-events", response_model=list[InpatientAuditEventRead])
def audit_events(
    pagination: tuple[int, int] = Depends(pagination_params),
    admission_id: Optional[UUID] = None,
    patient_id: Optional[UUID] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.inpatient_view)),
):
    skip, limit = pagination
    return InpatientService(db).list_audit_events(
        skip=skip,
        limit=limit,
        admission_id=admission_id,
        patient_id=patient_id,
        entity_type=entity_type,
        entity_id=entity_id,
    )
