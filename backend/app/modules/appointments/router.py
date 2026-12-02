from datetime import date, datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import Permission
from app.models.user import User
from app.modules.appointments.models import Appointment
from app.modules.appointments.schemas import (
    AppointmentConflictError,
    AppointmentCreate,
    AppointmentProviderRead,
    AppointmentRead,
    AppointmentSlotRead,
    AppointmentStatus,
    AppointmentUpdate,
)
from app.modules.appointments.service import AppointmentService
from app.modules.common.pagination import pagination_params

router = APIRouter(prefix="/appointments", tags=["appointments"])
APPOINTMENT_CONFLICT_RESPONSES = {
    status.HTTP_409_CONFLICT: {
        "model": AppointmentConflictError,
        "description": "Doctor already has an overlapping appointment",
    }
}


@router.get("", response_model=list[AppointmentRead])
def list_appointments(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    patient_id: Optional[UUID] = None,
    doctor_id: Optional[UUID] = None,
    department_id: Optional[UUID] = None,
    status_filter: Optional[AppointmentStatus] = Query(default=None, alias="status"),
    starts_at: Optional[datetime] = None,
    ends_at: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.appointments_view)),
) -> list[Appointment]:
    skip, limit = pagination
    return AppointmentService(db).list_appointments(
        skip=skip,
        limit=limit,
        q=q,
        patient_id=patient_id,
        doctor_id=doctor_id,
        department_id=department_id,
        status_filter=status_filter.value if status_filter else None,
        starts_at=starts_at,
        ends_at=ends_at,
        current_user=current_user,
    )


@router.post(
    "",
    response_model=AppointmentRead,
    status_code=status.HTTP_201_CREATED,
    responses=APPOINTMENT_CONFLICT_RESPONSES,
)
def create_appointment(
    payload: AppointmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.appointments_manage)),
) -> Appointment:
    return AppointmentService(db).create_appointment(payload, current_user.id, request)


@router.get("/providers", response_model=list[AppointmentProviderRead])
def list_scheduling_providers(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    department_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.appointments_view)),
) -> list[AppointmentProviderRead]:
    skip, limit = pagination
    return AppointmentService(db).list_scheduling_providers(
        skip=skip,
        limit=limit,
        q=q,
        department_id=department_id,
    )


@router.get("/slots", response_model=list[AppointmentSlotRead])
def list_available_slots(
    doctor_id: UUID,
    appointment_date: date = Query(alias="date"),
    department_id: Optional[UUID] = None,
    duration_minutes: int = Query(default=30, ge=5, le=240),
    timezone_offset_minutes: int = Query(default=0, ge=-840, le=840),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.appointments_view)),
) -> list[AppointmentSlotRead]:
    return AppointmentService(db).available_slots(
        doctor_id=doctor_id,
        department_id=department_id,
        appointment_date=appointment_date,
        duration_minutes=duration_minutes,
        timezone_offset_minutes=timezone_offset_minutes,
    )


@router.get("/{appointment_id}", response_model=AppointmentRead)
def read_appointment(
    appointment_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.appointments_view)),
) -> Appointment:
    return AppointmentService(db).get_appointment(appointment_id, current_user, request)


@router.patch(
    "/{appointment_id}",
    response_model=AppointmentRead,
    responses=APPOINTMENT_CONFLICT_RESPONSES,
)
def update_appointment(
    appointment_id: UUID,
    payload: AppointmentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.appointments_manage)),
) -> Appointment:
    return AppointmentService(db).update_appointment(appointment_id, payload, current_user.id, request)


@router.delete("/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_appointment(
    appointment_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.appointments_manage)),
) -> Response:
    AppointmentService(db).delete_appointment(appointment_id, current_user.id, request)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
