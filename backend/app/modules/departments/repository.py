from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.modules.departments.models import Department
from app.modules.departments.schemas import DepartmentCreate, DepartmentUpdate


class DepartmentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, department_id: UUID, include_deleted: bool = False) -> Optional[Department]:
        statement = select(Department).where(Department.id == department_id)
        if not include_deleted:
            statement = statement.where(Department.is_deleted.is_(False))
        return self.db.scalar(statement)

    def get_by_code(self, code: str, include_deleted: bool = False) -> Optional[Department]:
        statement = select(Department).where(Department.code == code.upper())
        if not include_deleted:
            statement = statement.where(Department.is_deleted.is_(False))
        return self.db.scalar(statement)

    def _list_statement(
        self,
        *,
        q: Optional[str] = None,
        is_active: Optional[bool] = None,
        include_deleted: bool = False,
    ) -> Select[tuple[Department]]:
        statement = select(Department)
        if not include_deleted:
            statement = statement.where(Department.is_deleted.is_(False))
        if is_active is not None:
            statement = statement.where(Department.is_active.is_(is_active))
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    Department.name.ilike(search),
                    Department.code.ilike(search),
                    Department.description.ilike(search),
                )
            )
        return statement

    def count(
        self,
        *,
        q: Optional[str] = None,
        is_active: Optional[bool] = None,
        include_deleted: bool = False,
    ) -> int:
        statement = self._list_statement(
            q=q,
            is_active=is_active,
            include_deleted=include_deleted,
        ).subquery()
        return int(self.db.scalar(select(func.count()).select_from(statement)) or 0)

    def list(
        self,
        *,
        skip: int = 0,
        limit: int = 100,
        q: Optional[str] = None,
        is_active: Optional[bool] = None,
        include_deleted: bool = False,
    ) -> list[Department]:
        statement = self._list_statement(
            q=q,
            is_active=is_active,
            include_deleted=include_deleted,
        )
        statement = statement.order_by(Department.name).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def create(self, payload: DepartmentCreate, actor_id: Optional[UUID]) -> Department:
        create_data = payload.model_dump()
        create_data["code"] = payload.code.upper()
        department = Department(
            **create_data,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(department)
        self.db.commit()
        self.db.refresh(department)
        return department

    def update(self, department: Department, payload: DepartmentUpdate, actor_id: Optional[UUID]) -> Department:
        update_data = payload.model_dump(exclude_unset=True)
        if "code" in update_data and update_data["code"] is not None:
            update_data["code"] = update_data["code"].upper()
        for field, value in update_data.items():
            setattr(department, field, value)
        department.updated_by_id = actor_id
        self.db.add(department)
        self.db.commit()
        self.db.refresh(department)
        return department

    def soft_delete(self, department: Department, actor_id: Optional[UUID]) -> Department:
        department.is_active = False
        department.is_deleted = True
        department.deleted_at = datetime.now(timezone.utc)
        department.deleted_by_id = actor_id
        department.updated_by_id = actor_id
        self.db.add(department)
        self.db.commit()
        self.db.refresh(department)
        return department
