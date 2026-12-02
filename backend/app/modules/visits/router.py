from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import Permission
from app.models.user import User
from app.modules.common.pagination import pagination_params
from app.modules.visits.models import Visit
from app.modules.visits.schemas import (
    VisitAssignProvider,
    VisitCreate,
    VisitRead,
    VisitServiceType,
    VisitStatus,
    VisitType,
    VisitUpdate,
)
from app.modules.visits.service import VisitService

router = APIRouter(prefix="/visits", tags=["visits"])


@router.get("", response_model=list[VisitRead])
def list_visits(
    pagination: tuple[int, int] = Depends(pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    patient_id: Optional[UUID] = None,
    attending_doctor_id: Optional[UUID] = None,
    department_id: Optional[UUID] = None,
    status_filter: Optional[list[VisitStatus]] = Query(default=None, alias="status"),
    visit_type: Optional[VisitType] = None,
    service_type: Optional[VisitServiceType] = None,
    admitted_from: Optional[datetime] = None,
    admitted_to: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.visits_view)),
) -> list[Visit]:
    skip, limit = pagination
    return VisitService(db).list_visits(
        skip=skip,
        limit=limit,
        q=q,
        patient_id=patient_id,
        attending_doctor_id=attending_doctor_id,
        department_id=department_id,
        status_filter=[status.value for status in status_filter] if status_filter else None,
        visit_type=visit_type.value if visit_type else None,
        service_type=service_type.value if service_type else None,
        admitted_from=admitted_from,
        admitted_to=admitted_to,
        current_user=current_user,
    )


@router.post("", response_model=VisitRead, status_code=status.HTTP_201_CREATED)
def create_visit(
    payload: VisitCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.visits_manage)),
) -> Visit:
    return VisitService(db).create_visit(payload, current_user.id, request)


@router.get("/{visit_id}", response_model=VisitRead)
def read_visit(
    visit_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.visits_view)),
) -> Visit:
    return VisitService(db).get_visit(visit_id, current_user, request)


@router.patch("/{visit_id}", response_model=VisitRead)
def update_visit(
    visit_id: UUID,
    payload: VisitUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.visits_manage)),
) -> Visit:
    return VisitService(db).update_visit(visit_id, payload, current_user.id, request)


@router.post("/{visit_id}/assign-provider", response_model=VisitRead)
def assign_visit_provider(
    visit_id: UUID,
    payload: VisitAssignProvider,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.visits_manage)),
) -> Visit:
    return VisitService(db).assign_provider(visit_id, payload, current_user.id, request)


@router.post("/{visit_id}/take", response_model=VisitRead)
def take_visit(
    visit_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.visits_manage)),
) -> Visit:
    return VisitService(db).take_visit(visit_id, current_user.id, request)


@router.delete("/{visit_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_visit(
    visit_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.visits_manage)),
) -> Response:
    VisitService(db).delete_visit(visit_id, current_user.id, request)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
