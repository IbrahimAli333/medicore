from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_hospital, require_permissions
from app.db.session import get_db
from app.models.enums import Permission, UserRole
from app.models.hospital import Hospital
from app.models.user import User
from app.modules.common.pagination import (
    Page,
    PageParams,
    build_page,
    page_or_offset_pagination_params,
)
from app.modules.staff.models import StaffProfile
from app.modules.staff.schemas import (
    StaffAccountCreate,
    StaffModuleAssignmentCreate,
    StaffModuleAssignmentRead,
    StaffPatientAssignmentCreate,
    StaffPatientAssignmentRead,
    StaffPatientAssignmentUpdate,
    StaffProfileCreate,
    StaffProfileRead,
    StaffProfileUpdate,
    StaffStatus,
)
from app.modules.staff.service import StaffService
from app.services.account_status import set_account_active, staff_profile_is_deactivated
from app.services.role_assignment import (
    require_account_status_change_allowed,
    require_role_assignable,
    require_staff_profile_manageable,
)

router = APIRouter(prefix="/staff", tags=["staff"])


def _manageable_staff(
    service: StaffService,
    db: Session,
    current_user: User,
    request: Request,
    staff_id: UUID,
) -> StaffProfile:
    staff = service.get_staff(staff_id)
    require_staff_profile_manageable(
        db,
        current_user,
        request,
        user_id=staff.user_id,
        hospital_id=staff.hospital_id,
        staff_profile_id=staff.id,
    )
    return staff


def _status_value(value: object) -> str:
    return value.value if isinstance(value, StaffStatus) else str(value)


@router.get("", response_model=Page[StaffProfileRead])
def list_staff(
    pagination: PageParams = Depends(page_or_offset_pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    department_id: Optional[UUID] = None,
    status_filter: Optional[StaffStatus] = Query(default=None, alias="status"),
    role: Optional[UserRole] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.staff_view)),
) -> Page[StaffProfileRead]:
    service = StaffService(db)
    status_value = status_filter.value if status_filter else None
    role_value = role.value if role else None
    staff = service.list_staff(
        skip=pagination.skip,
        limit=pagination.limit,
        q=q,
        department_id=department_id,
        status_filter=status_value,
        role=role_value,
    )
    total = service.count_staff(
        q=q,
        department_id=department_id,
        status_filter=status_value,
        role=role_value,
    )
    return build_page(staff, total=total, params=pagination)


@router.post("", response_model=StaffProfileRead, status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: StaffProfileCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.staff_manage)),
) -> StaffProfile:
    require_staff_profile_manageable(
        db, current_user, request, user_id=payload.user_id, hospital_id=current_hospital.id
    )
    return StaffService(db).create_staff(payload, current_user.id, request)


@router.post("/accounts", response_model=StaffProfileRead, status_code=status.HTTP_201_CREATED)
def create_staff_account(
    payload: StaffAccountCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_hospital: Hospital = Depends(get_current_hospital),
    current_user: User = Depends(require_permissions(Permission.staff_manage)),
) -> StaffProfile:
    require_role_assignable(db, current_user, request, payload.user.role)
    return StaffService(db).create_staff_account(
        payload,
        hospital=current_hospital,
        actor_id=current_user.id,
        request=request,
    )


@router.get("/{staff_id}", response_model=StaffProfileRead)
def read_staff(
    staff_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.staff_view)),
) -> StaffProfile:
    return StaffService(db).get_staff(staff_id)


@router.patch("/{staff_id}", response_model=StaffProfileRead)
def update_staff(
    staff_id: UUID,
    payload: StaffProfileUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.staff_manage)),
) -> StaffProfile:
    service = StaffService(db)
    staff = _manageable_staff(service, db, current_user, request, staff_id)
    changes = payload.model_dump(exclude_unset=True)
    was_deactivated = staff_profile_is_deactivated(status=staff.status, is_active=staff.is_active)
    becomes_deactivated = staff_profile_is_deactivated(
        status=_status_value(changes.get("status") or staff.status),
        is_active=changes["is_active"] if changes.get("is_active") is not None else staff.is_active,
    )
    account_status_changes = was_deactivated != becomes_deactivated
    if account_status_changes:
        target = db.get(User, staff.user_id)
        require_account_status_change_allowed(
            db, current_user, request, target=target, active=not becomes_deactivated
        )
    user_id, hospital_id = staff.user_id, staff.hospital_id
    updated = service.update_staff(staff_id, payload, current_user.id, request)
    if account_status_changes:
        # Suspending or terminating staff blocks their sign-in everywhere and ends their sessions.
        set_account_active(
            db,
            user_id=user_id,
            hospital_id=hospital_id,
            active=not becomes_deactivated,
            actor_id=current_user.id,
            request=request,
            source="staff_profile",
        )
    return updated


@router.delete("/{staff_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_staff(
    staff_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.staff_manage)),
) -> Response:
    service = StaffService(db)
    _manageable_staff(service, db, current_user, request, staff_id)
    service.delete_staff(staff_id, current_user.id, request)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{staff_id}/module-assignments", response_model=StaffModuleAssignmentRead, status_code=status.HTTP_201_CREATED)
def assign_staff_module(
    staff_id: UUID,
    payload: StaffModuleAssignmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.staff_manage)),
):
    service = StaffService(db)
    _manageable_staff(service, db, current_user, request, staff_id)
    return service.assign_module(staff_id, payload, current_user.id, request)


@router.post("/{staff_id}/patient-assignments", response_model=StaffPatientAssignmentRead, status_code=status.HTTP_201_CREATED)
def assign_staff_patient(
    staff_id: UUID,
    payload: StaffPatientAssignmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.staff_manage)),
):
    return StaffService(db).assign_patient(staff_id, payload, current_user.id, request)


@router.patch("/patient-assignments/{assignment_id}", response_model=StaffPatientAssignmentRead)
def update_staff_patient_assignment(
    assignment_id: UUID,
    payload: StaffPatientAssignmentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.staff_manage)),
):
    return StaffService(db).update_patient_assignment(assignment_id, payload, current_user.id, request)
