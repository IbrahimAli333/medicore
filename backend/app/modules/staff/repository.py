from collections.abc import Iterable
from typing import Optional
from uuid import UUID

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.attributes import set_committed_value

from app.models.hospital import UserHospitalMembership
from app.models.user import User
from app.modules.staff.models import StaffModuleAssignment, StaffPatientAssignment, StaffProfile
from app.modules.staff.schemas import (
    StaffModuleAssignmentCreate,
    StaffPatientAssignmentCreate,
    StaffPatientAssignmentUpdate,
    StaffProfileCreate,
    StaffProfileUpdate,
)


class StaffRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _apply_membership_view(self, staff_profiles: Iterable[StaffProfile]) -> list[StaffProfile]:
        profiles = list(staff_profiles)
        if not profiles:
            return profiles

        user_ids = {profile.user_id for profile in profiles}
        hospital_ids = {profile.hospital_id for profile in profiles}
        memberships = self.db.scalars(
            select(UserHospitalMembership).where(
                UserHospitalMembership.user_id.in_(user_ids),
                UserHospitalMembership.hospital_id.in_(hospital_ids),
            )
        ).all()
        membership_by_scope = {
            (membership.user_id, membership.hospital_id): membership
            for membership in memberships
        }

        for profile in profiles:
            membership = membership_by_scope.get((profile.user_id, profile.hospital_id))
            if not membership or not profile.user:
                continue
            set_committed_value(profile.user, "role", membership.role)
            set_committed_value(profile.user, "is_active", membership.is_active)
        return profiles

    def get(self, staff_id: UUID) -> Optional[StaffProfile]:
        staff = self.db.scalar(
            select(StaffProfile)
            .options(
                selectinload(StaffProfile.user),
                selectinload(StaffProfile.department),
                selectinload(StaffProfile.module_assignments),
                selectinload(StaffProfile.patient_assignments),
            )
            .where(StaffProfile.id == staff_id)
        )
        return self._apply_membership_view([staff])[0] if staff else None

    def get_by_user_id(self, user_id: UUID) -> Optional[StaffProfile]:
        staff = self.db.scalar(select(StaffProfile).where(StaffProfile.user_id == user_id))
        return self._apply_membership_view([staff])[0] if staff else None

    def get_by_employee_id(self, employee_id: str) -> Optional[StaffProfile]:
        staff = self.db.scalar(select(StaffProfile).where(StaffProfile.employee_id == employee_id))
        return self._apply_membership_view([staff])[0] if staff else None

    def _list_statement(
        self,
        *,
        q: Optional[str] = None,
        department_id: Optional[UUID] = None,
        status: Optional[str] = None,
        role: Optional[str] = None,
    ) -> Select[tuple[StaffProfile]]:
        statement = select(StaffProfile)
        if q:
            statement = statement.join(StaffProfile.user)
        if role:
            statement = statement.join(
                UserHospitalMembership,
                and_(
                    UserHospitalMembership.user_id == StaffProfile.user_id,
                    UserHospitalMembership.hospital_id == StaffProfile.hospital_id,
                ),
            )
        if department_id:
            statement = statement.where(StaffProfile.department_id == department_id)
        if status:
            statement = statement.where(StaffProfile.status == status)
        if role:
            statement = statement.where(
                UserHospitalMembership.role == role,
                UserHospitalMembership.is_active.is_(True),
            )
        if q:
            search = f"%{q.strip()}%"
            statement = statement.where(
                or_(
                    StaffProfile.employee_id.ilike(search),
                    StaffProfile.title.ilike(search),
                    StaffProfile.specialization.ilike(search),
                    StaffProfile.phone.ilike(search),
                    User.email.ilike(search),
                    User.full_name.ilike(search),
                )
            )
        return statement

    def count(
        self,
        *,
        q: Optional[str] = None,
        department_id: Optional[UUID] = None,
        status: Optional[str] = None,
        role: Optional[str] = None,
    ) -> int:
        statement = self._list_statement(
            q=q,
            department_id=department_id,
            status=status,
            role=role,
        ).subquery()
        return int(self.db.scalar(select(func.count()).select_from(statement)) or 0)

    def list(
        self,
        *,
        skip: int = 0,
        limit: int = 100,
        q: Optional[str] = None,
        department_id: Optional[UUID] = None,
        status: Optional[str] = None,
        role: Optional[str] = None,
    ) -> list[StaffProfile]:
        statement = self._list_statement(
            q=q,
            department_id=department_id,
            status=status,
            role=role,
        ).options(
            selectinload(StaffProfile.user),
            selectinload(StaffProfile.department),
            selectinload(StaffProfile.module_assignments),
            selectinload(StaffProfile.patient_assignments),
        )
        statement = statement.order_by(StaffProfile.employee_id).offset(skip).limit(limit)
        return self._apply_membership_view(self.db.scalars(statement).all())

    def create(self, payload: StaffProfileCreate, actor_id: Optional[UUID]) -> StaffProfile:
        staff = StaffProfile(**payload.model_dump(), created_by_id=actor_id, updated_by_id=actor_id)
        self.db.add(staff)
        self.db.flush()
        self.db.refresh(staff)
        return self.get(staff.id) or staff

    def update(self, staff: StaffProfile, payload: StaffProfileUpdate, actor_id: Optional[UUID]) -> StaffProfile:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(staff, field, value)
        staff.updated_by_id = actor_id
        self.db.add(staff)
        self.db.flush()
        self.db.refresh(staff)
        return self.get(staff.id) or staff

    def delete(self, staff: StaffProfile) -> None:
        self.db.delete(staff)
        self.db.flush()

    def assign_module(
        self,
        staff: StaffProfile,
        payload: StaffModuleAssignmentCreate,
        actor_id: Optional[UUID],
    ) -> StaffModuleAssignment:
        existing = self.db.scalar(
            select(StaffModuleAssignment).where(
                StaffModuleAssignment.staff_profile_id == staff.id,
                StaffModuleAssignment.module_key == payload.module_key,
            )
        )
        if existing:
            existing.is_active = payload.is_active
            existing.assigned_by_id = actor_id
            self.db.add(existing)
            self.db.flush()
            self.db.refresh(existing)
            return existing
        assignment = StaffModuleAssignment(
            staff_profile_id=staff.id,
            module_key=payload.module_key,
            is_active=payload.is_active,
            assigned_by_id=actor_id,
        )
        self.db.add(assignment)
        self.db.flush()
        self.db.refresh(assignment)
        return assignment

    def assign_patient(
        self,
        staff: StaffProfile,
        payload: StaffPatientAssignmentCreate,
        actor_id: Optional[UUID],
    ) -> StaffPatientAssignment:
        existing = self.db.scalar(
            select(StaffPatientAssignment).where(
                StaffPatientAssignment.staff_profile_id == staff.id,
                StaffPatientAssignment.patient_id == payload.patient_id,
                StaffPatientAssignment.relationship_type == payload.relationship_type,
            )
        )
        if existing:
            for field, value in payload.model_dump(exclude_unset=True).items():
                setattr(existing, field, value)
            existing.updated_by_id = actor_id
            self.db.add(existing)
            self.db.flush()
            self.db.refresh(existing)
            return existing
        assignment = StaffPatientAssignment(
            staff_profile_id=staff.id,
            **payload.model_dump(),
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(assignment)
        self.db.flush()
        self.db.refresh(assignment)
        return assignment

    def get_patient_assignment(self, assignment_id: UUID) -> Optional[StaffPatientAssignment]:
        return self.db.get(StaffPatientAssignment, assignment_id)

    def update_patient_assignment(
        self,
        assignment: StaffPatientAssignment,
        payload: StaffPatientAssignmentUpdate,
        actor_id: Optional[UUID],
    ) -> StaffPatientAssignment:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(assignment, field, value)
        assignment.updated_by_id = actor_id
        self.db.add(assignment)
        self.db.flush()
        self.db.refresh(assignment)
        return assignment
