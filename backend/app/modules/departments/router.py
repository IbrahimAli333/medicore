from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import Permission, role_has_permission
from app.models.user import User
from app.modules.common.pagination import (
    Page,
    PageParams,
    build_page,
    page_or_offset_pagination_params,
)
from app.modules.departments.models import Department
from app.modules.departments.schemas import DepartmentCreate, DepartmentRead, DepartmentUpdate
from app.modules.departments.service import DepartmentService

router = APIRouter(prefix="/departments", tags=["departments"])


@router.get("", response_model=Page[DepartmentRead])
def list_departments(
    pagination: PageParams = Depends(page_or_offset_pagination_params),
    q: Optional[str] = Query(default=None, min_length=1),
    is_active: Optional[bool] = None,
    include_deleted: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.departments_view)),
) -> Page[DepartmentRead]:
    if include_deleted and not role_has_permission(current_user.role, Permission.departments_manage):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    service = DepartmentService(db)
    departments = service.list_departments(
        skip=pagination.skip,
        limit=pagination.limit,
        q=q,
        is_active=is_active,
        include_deleted=include_deleted,
    )
    total = service.count_departments(
        q=q,
        is_active=is_active,
        include_deleted=include_deleted,
    )
    return build_page(departments, total=total, params=pagination)


@router.post("", response_model=DepartmentRead, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.departments_manage)),
) -> Department:
    return DepartmentService(db).create_department(payload, current_user.id, request)


@router.get("/{department_id}", response_model=DepartmentRead)
def read_department(
    department_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.departments_view)),
) -> Department:
    return DepartmentService(db).get_department(department_id)


@router.patch("/{department_id}", response_model=DepartmentRead)
def update_department(
    department_id: UUID,
    payload: DepartmentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.departments_manage)),
) -> Department:
    return DepartmentService(db).update_department(department_id, payload, current_user.id, request)


@router.delete("/{department_id}", response_model=DepartmentRead)
def delete_department(
    department_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.departments_manage)),
) -> Department:
    return DepartmentService(db).delete_department(department_id, current_user.id, request)
