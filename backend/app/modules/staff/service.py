from typing import Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import get_password_hash
from app.crud.user import get_user_by_email
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.user import User
from app.models.patient import Patient
from app.modules.departments.repository import DepartmentRepository
from app.modules.common.validation import reject_null_updates
from app.modules.notifications.events import record_access_change, record_staff_status_change
from app.modules.staff.models import StaffModuleAssignment, StaffPatientAssignment, StaffProfile
from app.modules.staff.repository import StaffRepository
from app.modules.staff.schemas import (
    StaffAccountCreate,
    StaffModuleAssignmentCreate,
    StaffPatientAssignmentCreate,
    StaffPatientAssignmentUpdate,
    StaffProfileCreate,
    StaffProfileUpdate,
)
from app.services.audit import record_audit_log


class StaffService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = StaffRepository(db)

    def list_staff(
        self,
        *,
        skip: int,
        limit: int,
        q: Optional[str],
        department_id: Optional[UUID],
        status_filter: Optional[str],
        role: Optional[str],
    ) -> list[StaffProfile]:
        return self.repository.list(
            skip=skip,
            limit=limit,
            q=q,
            department_id=department_id,
            status=status_filter,
            role=role,
        )

    def count_staff(
        self,
        *,
        q: Optional[str],
        department_id: Optional[UUID],
        status_filter: Optional[str],
        role: Optional[str],
    ) -> int:
        return self.repository.count(
            q=q,
            department_id=department_id,
            status=status_filter,
            role=role,
        )

    def get_staff(self, staff_id: UUID) -> StaffProfile:
        staff = self.repository.get(staff_id)
        if not staff:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff profile not found")
        return staff

    def _validate_references(self, payload: StaffProfileCreate) -> None:
        if not self.db.get(User, payload.user_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        if payload.department_id and not DepartmentRepository(self.db).get(payload.department_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")

    def _validate_patient(self, patient_id: UUID) -> None:
        patient = self.db.get(Patient, patient_id)
        if not patient or getattr(patient, "is_deleted", False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    def create_staff(self, payload: StaffProfileCreate, actor_id: UUID, request: Request) -> StaffProfile:
        self._validate_references(payload)
        if payload.department_id and "care_setting" not in payload.model_fields_set:
            department = DepartmentRepository(self.db).get(payload.department_id)
            if department:
                payload = payload.model_copy(update={"care_setting": department.care_setting})
        if self.repository.get_by_user_id(payload.user_id):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already has a staff profile")
        if self.repository.get_by_employee_id(payload.employee_id):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Employee ID already exists")
        staff = self.repository.create(payload, actor_id)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="create_staff_profile",
            entity_type="staff_profile",
            entity_id=staff.id,
            request=request,
            details={"employee_id": staff.employee_id, "user_id": str(staff.user_id)},
        )
        return staff

    def create_staff_account(
        self,
        payload: StaffAccountCreate,
        *,
        hospital: Hospital,
        actor_id: UUID,
        request: Request,
    ) -> StaffProfile:
        try:
            if get_user_by_email(self.db, str(payload.user.email)):
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already exists")

            if payload.profile.department_id and not DepartmentRepository(self.db).get(payload.profile.department_id):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")

            if self.repository.get_by_employee_id(payload.profile.employee_id):
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Employee ID already exists")

            profile_payload = payload.profile
            if profile_payload.department_id and "care_setting" not in profile_payload.model_fields_set:
                department = DepartmentRepository(self.db).get(profile_payload.department_id)
                if department:
                    profile_payload = profile_payload.model_copy(update={"care_setting": department.care_setting})

            user = User(
                email=str(payload.user.email).lower(),
                hashed_password=get_password_hash(payload.user.password),
                full_name=payload.user.full_name,
                role=payload.user.role,
                is_active=payload.user.is_active,
                must_change_password=True,
            )
            self.db.add(user)
            self.db.flush()

            self.db.add(
                UserHospitalMembership(
                    user_id=user.id,
                    hospital_id=hospital.id,
                    role=payload.user.role,
                    is_active=payload.user.is_active,
                    is_default=True,
                )
            )

            staff = StaffProfile(
                user_id=user.id,
                **profile_payload.model_dump(),
                created_by_id=actor_id,
                updated_by_id=actor_id,
            )
            self.db.add(staff)
            self.db.flush()
            self.db.refresh(staff)
        except HTTPException:
            self.db.rollback()
            raise
        except IntegrityError as exc:
            self.db.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Staff account already exists") from exc

        record_audit_log(
            self.db,
            actor_id=actor_id,
            hospital_id=hospital.id,
            action="create_staff_account",
            entity_type="staff_profile",
            entity_id=staff.id,
            request=request,
            details={"employee_id": staff.employee_id, "user_id": str(staff.user_id)},
        )
        return self.repository.get(staff.id) or staff

    def assign_module(
        self,
        staff_id: UUID,
        payload: StaffModuleAssignmentCreate,
        actor_id: UUID,
        request: Request,
    ) -> StaffModuleAssignment:
        staff = self.get_staff(staff_id)
        assignment = self.repository.assign_module(staff, payload, actor_id)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="assign_staff_module",
            entity_type="staff_module_assignment",
            entity_id=assignment.id,
            request=request,
            details={"staff_profile_id": str(staff.id), "module_key": assignment.module_key},
        )
        record_access_change(
            self.db,
            action="module_assignment",
            entity_type="staff_module_assignment",
            entity_id=assignment.id,
            actor_id=actor_id,
            target_user_id=staff.user_id,
            metadata_json={"module_key": assignment.module_key, "staff_profile_id": str(staff.id)},
        )
        return assignment

    def assign_patient(
        self,
        staff_id: UUID,
        payload: StaffPatientAssignmentCreate,
        actor_id: UUID,
        request: Request,
    ) -> StaffPatientAssignment:
        staff = self.get_staff(staff_id)
        self._validate_patient(payload.patient_id)
        assignment = self.repository.assign_patient(staff, payload, actor_id)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="assign_staff_patient",
            entity_type="staff_patient_assignment",
            entity_id=assignment.id,
            request=request,
            details={
                "staff_profile_id": str(staff.id),
                "patient_id": str(assignment.patient_id),
                "relationship_type": assignment.relationship_type,
            },
        )
        record_access_change(
            self.db,
            action="patient_assignment",
            entity_type="staff_patient_assignment",
            entity_id=assignment.id,
            actor_id=actor_id,
            target_user_id=staff.user_id,
            metadata_json={
                "patient_id": str(assignment.patient_id),
                "relationship_type": assignment.relationship_type,
                "staff_profile_id": str(staff.id),
            },
        )
        return assignment

    def update_patient_assignment(
        self,
        assignment_id: UUID,
        payload: StaffPatientAssignmentUpdate,
        actor_id: UUID,
        request: Request,
    ) -> StaffPatientAssignment:
        assignment = self.repository.get_patient_assignment(assignment_id)
        if not assignment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff patient assignment not found")
        assignment = self.repository.update_patient_assignment(assignment, payload, actor_id)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="update_staff_patient_assignment",
            entity_type="staff_patient_assignment",
            entity_id=assignment.id,
            request=request,
        )
        record_access_change(
            self.db,
            action="patient_assignment_updated",
            entity_type="staff_patient_assignment",
            entity_id=assignment.id,
            actor_id=actor_id,
            target_user_id=assignment.staff_profile.user_id if assignment.staff_profile else None,
            metadata_json={"patient_id": str(assignment.patient_id)},
        )
        return assignment

    def update_staff(
        self,
        staff_id: UUID,
        payload: StaffProfileUpdate,
        actor_id: UUID,
        request: Request,
    ) -> StaffProfile:
        staff = self.get_staff(staff_id)
        old_status = staff.status
        reject_null_updates(payload, {"employee_id", "status"})
        if payload.department_id and not DepartmentRepository(self.db).get(payload.department_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
        if payload.department_id and "care_setting" not in payload.model_fields_set:
            department = DepartmentRepository(self.db).get(payload.department_id)
            if department:
                payload = payload.model_copy(update={"care_setting": department.care_setting})
        if payload.employee_id:
            existing = self.repository.get_by_employee_id(payload.employee_id)
            if existing and existing.id != staff.id:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Employee ID already exists")
        staff = self.repository.update(staff, payload, actor_id)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="update_staff_profile",
            entity_type="staff_profile",
            entity_id=staff.id,
            request=request,
        )
        record_staff_status_change(self.db, staff=staff, old_status=old_status, actor_id=actor_id)
        return staff

    def delete_staff(self, staff_id: UUID, actor_id: UUID, request: Request) -> None:
        staff = self.get_staff(staff_id)
        entity_id = staff.id
        self.repository.delete(staff)
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action="delete_staff_profile",
            entity_type="staff_profile",
            entity_id=entity_id,
            request=request,
        )
