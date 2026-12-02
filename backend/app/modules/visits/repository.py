from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.modules.visits.models import Visit
from app.modules.visits.schemas import VisitCreate, VisitUpdate
from app.models.patient import Patient
from app.models.user import User
from app.services.access_control import filter_visit_statement


class VisitRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, visit_id: UUID) -> Optional[Visit]:
        return self.db.scalar(
            select(Visit)
            .options(
                selectinload(Visit.patient),
                selectinload(Visit.appointment),
                selectinload(Visit.attending_doctor),
                selectinload(Visit.assigned_nurse),
                selectinload(Visit.department),
            )
            .where(Visit.id == visit_id)
        )

    def get_by_appointment(self, appointment_id: UUID) -> Optional[Visit]:
        return self.db.scalar(
            select(Visit)
            .options(
                selectinload(Visit.patient),
                selectinload(Visit.appointment),
                selectinload(Visit.attending_doctor),
                selectinload(Visit.assigned_nurse),
                selectinload(Visit.department),
            )
            .where(Visit.appointment_id == appointment_id)
        )

    def list(
        self,
        *,
        skip: int = 0,
        limit: int = 100,
        q: Optional[str] = None,
        patient_id: Optional[UUID] = None,
        attending_doctor_id: Optional[UUID] = None,
        department_id: Optional[UUID] = None,
        status: str | Sequence[str] | None = None,
        visit_type: Optional[str] = None,
        service_type: Optional[str] = None,
        admitted_from: Optional[datetime] = None,
        admitted_to: Optional[datetime] = None,
        current_user: Optional[User] = None,
    ) -> list[Visit]:
        statement = select(Visit).options(
            selectinload(Visit.patient),
            selectinload(Visit.appointment),
            selectinload(Visit.attending_doctor),
            selectinload(Visit.assigned_nurse),
            selectinload(Visit.department),
        )
        if patient_id:
            statement = statement.where(Visit.patient_id == patient_id)
        if attending_doctor_id:
            statement = statement.where(Visit.attending_doctor_id == attending_doctor_id)
        if department_id:
            statement = statement.where(Visit.department_id == department_id)
        if isinstance(status, str):
            status_values = [status]
        else:
            status_values = [value for value in status if value] if status else []
        if status_values:
            statement = statement.where(Visit.status.in_(status_values))
        if visit_type:
            statement = statement.where(Visit.visit_type == visit_type)
        if service_type:
            statement = statement.where(Visit.service_type == service_type)
        if admitted_from:
            statement = statement.where(Visit.admitted_at >= admitted_from)
        if admitted_to:
            statement = statement.where(Visit.admitted_at <= admitted_to)
        if q:
            search = f"%{q.strip()}%"
            statement = statement.join(Visit.patient)
            statement = statement.where(
                or_(
                    Visit.reason_for_visit.ilike(search),
                    Visit.notes.ilike(search),
                    Visit.visit_type.ilike(search),
                    Visit.service_type.ilike(search),
                    Patient.medical_record_number.ilike(search),
                    Patient.first_name.ilike(search),
                    Patient.last_name.ilike(search),
                )
            )
        if current_user is not None:
            statement = filter_visit_statement(statement, self.db, current_user)
        statement = statement.order_by(Visit.admitted_at.desc().nullslast(), Visit.created_at.desc()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def create(self, payload: VisitCreate, actor_id: Optional[UUID]) -> Visit:
        visit = Visit(**payload.model_dump(), created_by_id=actor_id, updated_by_id=actor_id)
        self.db.add(visit)
        self.db.flush()
        self.db.refresh(visit)
        return visit

    def update(self, visit: Visit, payload: VisitUpdate, actor_id: Optional[UUID]) -> Visit:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(visit, field, value)
        visit.updated_by_id = actor_id
        self.db.add(visit)
        self.db.flush()
        self.db.refresh(visit)
        return visit

    def delete(self, visit: Visit) -> None:
        self.db.delete(visit)
        self.db.flush()
