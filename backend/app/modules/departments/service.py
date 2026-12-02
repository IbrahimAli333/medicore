from typing import Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.modules.departments.models import Department
from app.modules.departments.repository import DepartmentRepository
from app.modules.departments.schemas import DepartmentCreate, DepartmentUpdate
from app.modules.common.validation import reject_null_updates
from app.services.audit import record_audit_log


class DepartmentService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = DepartmentRepository(db)

    def list_departments(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        is_active: Optional[bool],
        include_deleted: bool,
    ) -> list[Department]:
        return self.repository.list(
            skip=skip,
            limit=limit,
            q=q,
            is_active=is_active,
            include_deleted=include_deleted,
        )

    def count_departments(
        self,
        *,
        q: Optional[str],
        is_active: Optional[bool],
        include_deleted: bool,
    ) -> int:
        return self.repository.count(
            q=q,
            is_active=is_active,
            include_deleted=include_deleted,
        )

    def get_department(self, department_id: UUID, include_deleted: bool = False) -> Department:
        department = self.repository.get(department_id, include_deleted=include_deleted)
        if not department:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
        return department

    def create_department(self, payload: DepartmentCreate, actor_id: UUID, request: Request) -> Department:
        if self.repository.get_by_code(payload.code, include_deleted=True):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Department code already exists")
        department = self.repository.create(payload, actor_id)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="create_department",
            entity_type="department",
            entity_id=department.id,
            request=request,
            details={"code": department.code},
        )
        return department

    def update_department(
        self,
        department_id: UUID,
        payload: DepartmentUpdate,
        actor_id: UUID,
        request: Request,
    ) -> Department:
        department = self.get_department(department_id)
        reject_null_updates(payload, {"name", "code", "is_active"})
        if payload.code:
            existing = self.repository.get_by_code(payload.code, include_deleted=True)
            if existing and existing.id != department.id:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Department code already exists")
        department = self.repository.update(department, payload, actor_id)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="update_department",
            entity_type="department",
            entity_id=department.id,
            request=request,
        )
        return department

    def delete_department(self, department_id: UUID, actor_id: UUID, request: Request) -> Department:
        department = self.get_department(department_id)
        department = self.repository.soft_delete(department, actor_id)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="delete_department",
            entity_type="department",
            entity_id=department.id,
            request=request,
        )
        return department
