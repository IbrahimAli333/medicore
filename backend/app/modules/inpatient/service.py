from __future__ import annotations

import secrets
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import UserRole
from app.models.patient import Patient
from app.models.user import User
from app.modules.appointments.models import Appointment
from app.modules.departments.models import Department
from app.modules.inpatient.models import (
    InpatientAdmission,
    InpatientBed,
    InpatientBedAssignment,
    InpatientCareTeamAssignment,
    InpatientMovement,
    InpatientRoom,
    InpatientSupplyUsage,
    InpatientTask,
    InpatientTransferRequest,
    InpatientVitalSign,
    InpatientWard,
)
from app.modules.inpatient.repository import ACTIVE_ADMISSION_STATUSES, InpatientRepository
from app.modules.inpatient.schemas import (
    AdmissionCreate,
    AdmissionStatus,
    AdmissionUpdate,
    AdmitPatient,
    BedBoardBed,
    BedBoardRoom,
    BedBoardWard,
    BedCreate,
    BedStatus,
    BedUpdate,
    CareTeamAssignmentCreate,
    CareTeamAssignmentUpdate,
    DischargePatient,
    IcuEscalation,
    InpatientDashboardRead,
    InpatientTaskCreate,
    InpatientTaskStatus,
    InpatientTaskUpdate,
    MovementType,
    OccupancySummary,
    RoomCreate,
    RoomUpdate,
    SupplyUsageCreate,
    TransferPatient,
    TransferRequestCreate,
    TransferRequestDecision,
    TransferRequestStatus,
    VitalSignCreate,
    WardCreate,
    WardUpdate,
)
from app.modules.inventory.models import InventoryStockLocation
from app.modules.inventory.schemas import InventoryConsume, InventoryMovementType
from app.modules.inventory.service import InventoryService
from app.modules.notifications.events import (
    record_inpatient_admission,
    record_inpatient_bed_shortage,
    record_inpatient_critical_alert,
    record_inpatient_discharge,
    record_inpatient_icu_escalation,
    record_inpatient_transfer,
)
from app.modules.pharmacy.models import MedicationOrder
from app.modules.staff.models import StaffProfile
from app.modules.visits.models import Visit
from app.services.access_control import (
    can_access_inpatient_admission,
    can_access_patient,
    deny_access,
    require_active_staff_profile,
    require_active_staff_profile_for_user,
)
from app.services.audit import record_audit_log


def _value(value):
    return value.value if hasattr(value, "value") else value


def reject_direct_admission_status_update(values: dict[str, Any]) -> None:
    if "status" in values:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Use admission workflow endpoints to change status",
        )


def validate_transfer_request_pending(current_status: str, action: str) -> None:
    if current_status != TransferRequestStatus.pending.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only pending transfer requests can be {action}",
        )


class InpatientService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = InpatientRepository(db)

    def _audit(
        self,
        request: Optional[Request],
        *,
        actor_id: Optional[UUID],
        action: str,
        entity_type: str,
        entity_id: Optional[UUID | str],
        admission_id: Optional[UUID] = None,
        patient_id: Optional[UUID] = None,
        ward_id: Optional[UUID] = None,
        bed_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            request=request,
            details=details,
        )
        self.repository.add_audit_event(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id else None,
            action=action,
            admission_id=admission_id,
            patient_id=patient_id,
            ward_id=ward_id,
            bed_id=bed_id,
            details=details,
        )

    def _generate_admission_number(self) -> str:
        today = datetime.now(timezone.utc)
        for _ in range(10):
            admission_number = f"IP-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"
            if not self.repository.get_admission_by_number(admission_number):
                return admission_number
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate admission number")

    def _validate_patient(self, patient_id: UUID) -> Patient:
        patient = self.db.get(Patient, patient_id)
        if not patient or getattr(patient, "is_deleted", False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        return patient

    def _validate_department(self, department_id: Optional[UUID]) -> Optional[Department]:
        if not department_id:
            return None
        department = self.db.get(Department, department_id)
        if not department or getattr(department, "is_deleted", False):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
        return department

    def _validate_stock_location(self, location_id: Optional[UUID]) -> Optional[InventoryStockLocation]:
        if not location_id:
            return None
        location = self.db.get(InventoryStockLocation, location_id)
        if not location:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stock location not found")
        return location

    def _validate_user(self, user_id: UUID, label: str, roles: Optional[set[UserRole]] = None) -> User:
        user = self.db.get(User, user_id)
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
        require_active_staff_profile_for_user(self.db, user_id, label=label, roles=roles)
        return user

    def _validate_staff_profile(self, staff_profile_id: Optional[UUID]) -> Optional[StaffProfile]:
        if not staff_profile_id:
            return None
        return require_active_staff_profile(self.db, staff_profile_id, label="Staff profile")

    def _validate_visit(self, visit_id: Optional[UUID], patient_id: UUID) -> Optional[Visit]:
        if not visit_id:
            return None
        visit = self.db.get(Visit, visit_id)
        if not visit:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found")
        if visit.patient_id != patient_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Visit does not belong to this patient")
        return visit

    def _validate_appointment(self, appointment_id: Optional[UUID], patient_id: UUID) -> Optional[Appointment]:
        if not appointment_id:
            return None
        appointment = self.db.get(Appointment, appointment_id)
        if not appointment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")
        if appointment.patient_id != patient_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Appointment does not belong to this patient",
            )
        return appointment

    def _get_scoped_admission(self, admission_id: UUID, current_user: User, request: Optional[Request]) -> InpatientAdmission:
        admission = self.repository.get_admission(admission_id)
        if not admission:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admission not found")
        if not can_access_inpatient_admission(self.db, current_user, admission):
            deny_access(
                self.db,
                current_user,
                request,
                reason="inpatient_admission_scope_denied",
                entity_type="inpatient_admission",
                entity_id=admission.id,
            )
        return admission

    def _validate_ward(self, ward_id: UUID) -> InpatientWard:
        ward = self.repository.get_ward(ward_id)
        if not ward:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ward not found")
        return ward

    def _validate_room(self, room_id: UUID) -> InpatientRoom:
        room = self.repository.get_room(room_id)
        if not room:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
        return room

    def _validate_bed(self, bed_id: UUID) -> InpatientBed:
        bed = self.repository.get_bed(bed_id)
        if not bed:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found")
        return bed

    def _restriction_matches(self, restriction: Optional[str], patient: Patient) -> bool:
        if not restriction:
            return True
        gender = (patient.gender or "").strip().lower()
        return gender == restriction

    def _validate_bed_for_assignment(
        self,
        *,
        bed: InpatientBed,
        patient: Patient,
        admission: Optional[InpatientAdmission],
        isolation_required: bool,
        require_icu: bool,
    ) -> None:
        room = bed.room
        ward = bed.ward
        if not room or not ward:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Bed is not linked to an active room and ward")
        if ward.status != "active" or not ward.is_active or room.status != "active":
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Ward or room is not available for admission")
        if bed.status != BedStatus.available.value:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Bed is not available")
        if self.repository.active_bed_admission(bed.id, exclude_admission_id=admission.id if admission else None):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Bed is already occupied")
        for restriction in (ward.gender_restriction, room.gender_restriction, bed.gender_restriction):
            if not self._restriction_matches(restriction, patient):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Bed gender restriction does not match patient",
                )
        if isolation_required and not (bed.isolation or room.isolation_capable or ward.isolation_capable):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Isolation-capable bed is required")
        if require_icu and not (bed.is_icu or room.is_icu or ward.is_icu):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="ICU-capable bed is required")

    def _available_beds_for_ward(self, ward_id: UUID) -> int:
        return int(
            self.db.scalar(
                select(func.count(InpatientBed.id)).where(
                    InpatientBed.ward_id == ward_id,
                    InpatientBed.status == BedStatus.available.value,
                )
            )
            or 0
        )

    def _emit_bed_shortage_if_needed(self, ward_id: Optional[UUID], actor_id: Optional[UUID]) -> None:
        if not ward_id:
            return
        available = self._available_beds_for_ward(ward_id)
        if available <= 0:
            ward = self.repository.get_ward(ward_id)
            if ward:
                record_inpatient_bed_shortage(self.db, ward=ward, actor_id=actor_id)

    def list_wards(self, **kwargs) -> list[InpatientWard]:
        return self.repository.list_wards(**kwargs)

    def create_ward(self, payload: WardCreate, actor_id: UUID, request: Request) -> InpatientWard:
        if self.repository.get_ward_by_code(payload.code):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ward code already exists")
        self._validate_department(payload.department_id)
        self._validate_stock_location(payload.stock_location_id)
        values = {key: _value(value) for key, value in payload.model_dump().items()}
        values["code"] = payload.code.upper()
        ward = InpatientWard(
            **values,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(ward)
        self.db.commit()
        self.db.refresh(ward)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_inpatient_ward",
            entity_type="inpatient_ward",
            entity_id=ward.id,
            ward_id=ward.id,
            details={"code": ward.code, "name": ward.name},
        )
        return self.repository.get_ward(ward.id) or ward

    def update_ward(self, ward_id: UUID, payload: WardUpdate, actor_id: UUID, request: Request) -> InpatientWard:
        ward = self._validate_ward(ward_id)
        values = payload.model_dump(exclude_unset=True)
        if "code" in values and values["code"] and values["code"].upper() != ward.code:
            if self.repository.get_ward_by_code(values["code"]):
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ward code already exists")
            values["code"] = values["code"].upper()
        if "department_id" in values:
            self._validate_department(values["department_id"])
        if "stock_location_id" in values:
            self._validate_stock_location(values["stock_location_id"])
        for field, value in values.items():
            setattr(ward, field, _value(value))
        ward.updated_by_id = actor_id
        self.db.add(ward)
        self.db.commit()
        self.db.refresh(ward)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_inpatient_ward",
            entity_type="inpatient_ward",
            entity_id=ward.id,
            ward_id=ward.id,
            details={"code": ward.code, "status": ward.status},
        )
        return self.repository.get_ward(ward.id) or ward

    def list_rooms(self, **kwargs) -> list[InpatientRoom]:
        return self.repository.list_rooms(**kwargs)

    def create_room(self, payload: RoomCreate, actor_id: UUID, request: Request) -> InpatientRoom:
        ward = self._validate_ward(payload.ward_id)
        room = InpatientRoom(
            ward_id=ward.id,
            room_number=payload.room_number,
            name=payload.name,
            room_type=payload.room_type.value,
            gender_restriction=payload.gender_restriction.value if payload.gender_restriction else None,
            is_icu=payload.is_icu or ward.is_icu,
            isolation_capable=payload.isolation_capable,
            status=payload.status.value,
            notes=payload.notes,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(room)
        self.db.commit()
        self.db.refresh(room)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_inpatient_room",
            entity_type="inpatient_room",
            entity_id=room.id,
            ward_id=room.ward_id,
            details={"room_number": room.room_number, "ward_id": str(room.ward_id)},
        )
        return self.repository.get_room(room.id) or room

    def update_room(self, room_id: UUID, payload: RoomUpdate, actor_id: UUID, request: Request) -> InpatientRoom:
        room = self._validate_room(room_id)
        values = payload.model_dump(exclude_unset=True)
        if "ward_id" in values and values["ward_id"]:
            self._validate_ward(values["ward_id"])
        for field, value in values.items():
            setattr(room, field, _value(value))
        room.updated_by_id = actor_id
        self.db.add(room)
        self.db.commit()
        self.db.refresh(room)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_inpatient_room",
            entity_type="inpatient_room",
            entity_id=room.id,
            ward_id=room.ward_id,
            details={"room_number": room.room_number, "status": room.status},
        )
        return self.repository.get_room(room.id) or room

    def list_beds(self, **kwargs) -> list[InpatientBed]:
        return self.repository.list_beds(**kwargs)

    def create_bed(self, payload: BedCreate, actor_id: UUID, request: Request) -> InpatientBed:
        ward = self._validate_ward(payload.ward_id)
        room = self._validate_room(payload.room_id)
        if room.ward_id != ward.id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Room does not belong to ward")
        bed = InpatientBed(
            ward_id=ward.id,
            room_id=room.id,
            bed_number=payload.bed_number,
            label=payload.label,
            bed_type=payload.bed_type.value,
            status=payload.status.value,
            gender_restriction=payload.gender_restriction.value if payload.gender_restriction else None,
            is_icu=payload.is_icu or room.is_icu or ward.is_icu,
            isolation=payload.isolation,
            out_of_service_reason=payload.out_of_service_reason,
            last_cleaned_at=payload.last_cleaned_at,
            notes=payload.notes,
            created_by_id=actor_id,
            updated_by_id=actor_id,
        )
        self.db.add(bed)
        self.db.commit()
        self.db.refresh(bed)
        self._audit(
            request,
            actor_id=actor_id,
            action="create_inpatient_bed",
            entity_type="inpatient_bed",
            entity_id=bed.id,
            ward_id=bed.ward_id,
            bed_id=bed.id,
            details={"bed_number": bed.bed_number, "status": bed.status},
        )
        return self.repository.get_bed(bed.id) or bed

    def update_bed(self, bed_id: UUID, payload: BedUpdate, actor_id: UUID, request: Request) -> InpatientBed:
        bed = self._validate_bed(bed_id)
        values = payload.model_dump(exclude_unset=True)
        next_ward_id = values.get("ward_id", bed.ward_id)
        next_room_id = values.get("room_id", bed.room_id)
        if "ward_id" in values and values["ward_id"]:
            self._validate_ward(values["ward_id"])
        if "room_id" in values and values["room_id"]:
            room = self._validate_room(values["room_id"])
            if room.ward_id != next_ward_id:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Room does not belong to ward")
        if "status" in values and values["status"] and values["status"].value in {"maintenance", "out_of_service"}:
            if self.repository.active_bed_admission(bed.id):
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Occupied bed cannot be taken out of service")
        for field, value in values.items():
            setattr(bed, field, _value(value))
        if values.get("status") == BedStatus.available and not bed.last_cleaned_at:
            bed.last_cleaned_at = datetime.now(timezone.utc)
        bed.updated_by_id = actor_id
        self.db.add(bed)
        self.db.commit()
        self.db.refresh(bed)
        self._audit(
            request,
            actor_id=actor_id,
            action="update_inpatient_bed",
            entity_type="inpatient_bed",
            entity_id=bed.id,
            ward_id=bed.ward_id,
            bed_id=bed.id,
            details={"bed_number": bed.bed_number, "status": bed.status},
        )
        return self.repository.get_bed(bed.id) or bed

    def list_admissions(self, **kwargs) -> list[InpatientAdmission]:
        return self.repository.list_admissions(**kwargs)

    def get_admission(self, admission_id: UUID, current_user: User, request: Request) -> InpatientAdmission:
        return self._get_scoped_admission(admission_id, current_user, request)

    def create_admission(self, payload: AdmissionCreate, current_user: User, request: Request) -> InpatientAdmission:
        patient = self._validate_patient(payload.patient_id)
        if not can_access_patient(self.db, current_user, patient):
            deny_access(self.db, current_user, request, reason="patient_scope_denied", entity_type="patient", entity_id=patient.id)
        if self.repository.active_patient_admission(patient.id):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Patient already has an active inpatient admission")
        visit = self._validate_visit(payload.visit_id, patient.id)
        appointment = self._validate_appointment(payload.appointment_id, patient.id)
        self._validate_user(payload.attending_physician_id, "Attending physician", {UserRole.doctor})
        if payload.primary_nurse_id:
            self._validate_user(payload.primary_nurse_id, "Primary nurse", {UserRole.nurse})
        department_id = payload.department_id or (visit.department_id if visit else None)
        bed = self.repository.get_bed(payload.current_bed_id) if payload.current_bed_id else None
        if bed:
            self._validate_bed_for_assignment(
                bed=bed,
                patient=patient,
                admission=None,
                isolation_required=payload.isolation_required,
                require_icu=payload.is_icu,
            )
            department_id = department_id or bed.ward.department_id
        ward_id = payload.current_ward_id or (bed.ward_id if bed else None)
        room_id = payload.current_room_id or (bed.room_id if bed else None)
        if ward_id:
            ward = self._validate_ward(ward_id)
            department_id = department_id or ward.department_id
        if room_id:
            room = self._validate_room(room_id)
            if ward_id and room.ward_id != ward_id:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Room does not belong to ward")
        self._validate_department(department_id)
        admission = InpatientAdmission(
            admission_number=self._generate_admission_number(),
            patient_id=patient.id,
            visit_id=visit.id if visit else None,
            appointment_id=appointment.id if appointment else None,
            department_id=department_id,
            current_ward_id=None,
            current_room_id=None,
            current_bed_id=None,
            attending_physician_id=payload.attending_physician_id,
            primary_nurse_id=payload.primary_nurse_id,
            admission_reason=payload.admission_reason,
            admission_source=payload.admission_source.value,
            status=AdmissionStatus.pending.value,
            isolation_required=payload.isolation_required,
            is_icu=payload.is_icu,
            discharge_ready_at=payload.discharge_ready_at,
            expected_discharge_at=payload.expected_discharge_at,
            admitted_at=None,
            notes=payload.notes,
            metadata_json=payload.metadata_json,
            created_by_id=current_user.id,
            updated_by_id=current_user.id,
        )
        self.db.add(admission)
        self.db.flush()
        if bed and payload.status in {AdmissionStatus.admitted, AdmissionStatus.transferred}:
            self._assign_bed(
                admission=admission,
                bed=bed,
                patient=patient,
                actor_id=current_user.id,
                reason="Initial admission bed assignment",
                occurred_at=payload.admitted_at or datetime.now(timezone.utc),
                movement_type=MovementType.admission.value,
            )
            admission.status = AdmissionStatus.admitted.value
            admission.admitted_at = payload.admitted_at or datetime.now(timezone.utc)
        elif payload.status == AdmissionStatus.admitted:
            admission.status = AdmissionStatus.admitted.value
            admission.admitted_at = payload.admitted_at or datetime.now(timezone.utc)
        self.db.flush()
        admission = self.repository.get_admission(admission.id) or admission
        self._audit(
            request,
            actor_id=current_user.id,
            action="create_inpatient_admission",
            entity_type="inpatient_admission",
            entity_id=admission.id,
            admission_id=admission.id,
            patient_id=admission.patient_id,
            ward_id=admission.current_ward_id,
            bed_id=admission.current_bed_id,
            details={"admission_number": admission.admission_number, "status": admission.status},
        )
        record_inpatient_admission(self.db, admission=admission, actor_id=current_user.id)
        self._emit_bed_shortage_if_needed(ward_id, current_user.id)
        return admission

    def update_admission(
        self,
        admission_id: UUID,
        payload: AdmissionUpdate,
        current_user: User,
        request: Request,
    ) -> InpatientAdmission:
        admission = self._get_scoped_admission(admission_id, current_user, request)
        values = payload.model_dump(exclude_unset=True)
        reject_direct_admission_status_update(values)
        if "attending_physician_id" in values and values["attending_physician_id"]:
            self._validate_user(values["attending_physician_id"], "Attending physician", {UserRole.doctor})
        if "primary_nurse_id" in values and values["primary_nurse_id"]:
            self._validate_user(values["primary_nurse_id"], "Primary nurse", {UserRole.nurse})
        if "department_id" in values:
            self._validate_department(values["department_id"])
        for field, value in values.items():
            setattr(admission, field, _value(value))
        admission.updated_by_id = current_user.id
        self.db.add(admission)
        self.db.commit()
        admission = self.repository.get_admission(admission.id) or admission
        self._audit(
            request,
            actor_id=current_user.id,
            action="update_inpatient_admission",
            entity_type="inpatient_admission",
            entity_id=admission.id,
            admission_id=admission.id,
            patient_id=admission.patient_id,
            ward_id=admission.current_ward_id,
            bed_id=admission.current_bed_id,
            details={"status": admission.status},
        )
        return admission

    def _assign_bed(
        self,
        *,
        admission: InpatientAdmission,
        bed: InpatientBed,
        patient: Patient,
        actor_id: UUID,
        reason: Optional[str],
        occurred_at: datetime,
        movement_type: str,
    ) -> None:
        previous_ward_id = admission.current_ward_id
        previous_room_id = admission.current_room_id
        previous_bed_id = admission.current_bed_id
        if previous_bed_id:
            previous_bed = self.db.get(InpatientBed, previous_bed_id)
            if previous_bed and previous_bed.id != bed.id:
                previous_bed.status = BedStatus.cleaning.value
                previous_bed.updated_by_id = actor_id
                self.db.add(previous_bed)
        for assignment in self.db.scalars(
            select(InpatientBedAssignment).where(
                InpatientBedAssignment.admission_id == admission.id,
                InpatientBedAssignment.is_active.is_(True),
            )
        ):
            assignment.is_active = False
            assignment.ended_at = occurred_at
            self.db.add(assignment)
        admission.current_ward_id = bed.ward_id
        admission.current_room_id = bed.room_id
        admission.current_bed_id = bed.id
        admission.department_id = admission.department_id or bed.ward.department_id
        admission.is_icu = bool(bed.is_icu or bed.room.is_icu or bed.ward.is_icu)
        admission.updated_by_id = actor_id
        bed.status = BedStatus.occupied.value
        bed.updated_by_id = actor_id
        assignment = InpatientBedAssignment(
            admission_id=admission.id,
            patient_id=patient.id,
            ward_id=bed.ward_id,
            room_id=bed.room_id,
            bed_id=bed.id,
            assignment_reason=reason,
            started_at=occurred_at,
            is_active=True,
            initiated_by_id=actor_id,
        )
        movement = InpatientMovement(
            admission_id=admission.id,
            patient_id=patient.id,
            movement_type=movement_type,
            from_ward_id=previous_ward_id,
            from_room_id=previous_room_id,
            from_bed_id=previous_bed_id,
            to_ward_id=bed.ward_id,
            to_room_id=bed.room_id,
            to_bed_id=bed.id,
            reason=reason,
            initiated_by_id=actor_id,
            occurred_at=occurred_at,
        )
        self.db.add_all([admission, bed, assignment, movement])

    def admit_patient(self, admission_id: UUID, payload: AdmitPatient, current_user: User, request: Request) -> InpatientAdmission:
        admission = self._get_scoped_admission(admission_id, current_user, request)
        if admission.status not in {AdmissionStatus.pending.value, AdmissionStatus.admitted.value}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only pending admissions can be admitted")
        patient = self._validate_patient(admission.patient_id)
        bed = self._validate_bed(payload.bed_id) if payload.bed_id else None
        if not bed:
            admission.status = AdmissionStatus.pending.value
            admission.current_ward_id = payload.ward_id or admission.current_ward_id
            admission.current_room_id = payload.room_id or admission.current_room_id
            admission.updated_by_id = current_user.id
            self.db.add(admission)
            self.db.flush()
            self._emit_bed_shortage_if_needed(payload.ward_id or admission.current_ward_id, current_user.id)
            return self.repository.get_admission(admission.id) or admission
        if payload.ward_id and bed.ward_id != payload.ward_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Bed does not belong to requested ward")
        if payload.room_id and bed.room_id != payload.room_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Bed does not belong to requested room")
        self._validate_bed_for_assignment(
            bed=bed,
            patient=patient,
            admission=admission,
            isolation_required=admission.isolation_required,
            require_icu=admission.is_icu,
        )
        occurred_at = payload.admitted_at or datetime.now(timezone.utc)
        self._assign_bed(
            admission=admission,
            bed=bed,
            patient=patient,
            actor_id=current_user.id,
            reason=payload.assignment_reason or payload.notes or "Admission",
            occurred_at=occurred_at,
            movement_type=MovementType.admission.value,
        )
        admission.status = AdmissionStatus.admitted.value
        admission.admitted_at = admission.admitted_at or occurred_at
        if payload.notes:
            admission.notes = payload.notes
        self.db.flush()
        admission = self.repository.get_admission(admission.id) or admission
        self._audit(
            request,
            actor_id=current_user.id,
            action="admit_inpatient",
            entity_type="inpatient_admission",
            entity_id=admission.id,
            admission_id=admission.id,
            patient_id=admission.patient_id,
            ward_id=admission.current_ward_id,
            bed_id=admission.current_bed_id,
            details={"admission_number": admission.admission_number, "bed_id": str(admission.current_bed_id)},
        )
        record_inpatient_admission(self.db, admission=admission, actor_id=current_user.id)
        self._emit_bed_shortage_if_needed(admission.current_ward_id, current_user.id)
        return admission

    def transfer_patient(self, admission_id: UUID, payload: TransferPatient, current_user: User, request: Request) -> InpatientAdmission:
        admission = self._get_scoped_admission(admission_id, current_user, request)
        if admission.status not in ACTIVE_ADMISSION_STATUSES:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Only active admissions can be transferred")
        transfer_request = None
        if payload.transfer_request_id:
            transfer_request = self.repository.get_transfer_request(payload.transfer_request_id)
            if not transfer_request:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer request not found")
            if transfer_request.admission_id != admission.id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Transfer request does not belong to this admission",
                )
            validate_transfer_request_pending(transfer_request.status, "completed")
        patient = self._validate_patient(admission.patient_id)
        bed = self._validate_bed(payload.bed_id)
        if payload.ward_id and bed.ward_id != payload.ward_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Bed does not belong to requested ward")
        if payload.room_id and bed.room_id != payload.room_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Bed does not belong to requested room")
        self._validate_bed_for_assignment(
            bed=bed,
            patient=patient,
            admission=admission,
            isolation_required=admission.isolation_required,
            require_icu=admission.is_icu,
        )
        if admission.current_ward_id and admission.current_ward_id != bed.ward_id:
            movement_type = MovementType.ward_transfer.value
        elif admission.current_room_id and admission.current_room_id != bed.room_id:
            movement_type = MovementType.room_transfer.value
        else:
            movement_type = MovementType.bed_transfer.value
        occurred_at = payload.occurred_at or datetime.now(timezone.utc)
        self._assign_bed(
            admission=admission,
            bed=bed,
            patient=patient,
            actor_id=current_user.id,
            reason=payload.reason,
            occurred_at=occurred_at,
            movement_type=movement_type,
        )
        admission.status = AdmissionStatus.transferred.value
        if transfer_request:
            transfer_request.status = "completed"
            transfer_request.completed_by_id = current_user.id
            transfer_request.completed_at = occurred_at
            self.db.add(transfer_request)
        self.db.flush()
        admission = self.repository.get_admission(admission.id) or admission
        self._audit(
            request,
            actor_id=current_user.id,
            action="transfer_inpatient",
            entity_type="inpatient_admission",
            entity_id=admission.id,
            admission_id=admission.id,
            patient_id=admission.patient_id,
            ward_id=admission.current_ward_id,
            bed_id=admission.current_bed_id,
            details={"movement_type": movement_type, "reason": payload.reason},
        )
        record_inpatient_transfer(self.db, admission=admission, actor_id=current_user.id, movement_type=movement_type)
        self._emit_bed_shortage_if_needed(admission.current_ward_id, current_user.id)
        return admission

    def discharge_patient(self, admission_id: UUID, payload: DischargePatient, current_user: User, request: Request, *, deceased: bool = False) -> InpatientAdmission:
        admission = self._get_scoped_admission(admission_id, current_user, request)
        if admission.status not in ACTIVE_ADMISSION_STATUSES | {AdmissionStatus.pending.value}:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Admission is already finalized")
        occurred_at = payload.discharged_at or datetime.now(timezone.utc)
        for assignment in self.db.scalars(
            select(InpatientBedAssignment).where(
                InpatientBedAssignment.admission_id == admission.id,
                InpatientBedAssignment.is_active.is_(True),
            )
        ):
            assignment.is_active = False
            assignment.ended_at = occurred_at
            self.db.add(assignment)
        if admission.current_bed_id:
            bed = self.db.get(InpatientBed, admission.current_bed_id)
            if bed:
                bed.status = payload.bed_status.value
                bed.updated_by_id = current_user.id
                self.db.add(bed)
        movement = InpatientMovement(
            admission_id=admission.id,
            patient_id=admission.patient_id,
            movement_type=MovementType.deceased.value if deceased else MovementType.discharge.value,
            from_ward_id=admission.current_ward_id,
            from_room_id=admission.current_room_id,
            from_bed_id=admission.current_bed_id,
            reason=payload.notes or payload.disposition,
            initiated_by_id=current_user.id,
            occurred_at=occurred_at,
        )
        admission.status = AdmissionStatus.deceased.value if deceased else AdmissionStatus.discharged.value
        admission.discharged_at = occurred_at
        admission.discharge_disposition = payload.disposition
        admission.discharge_notes = payload.notes
        admission.updated_by_id = current_user.id
        self.db.add_all([admission, movement])
        self.db.flush()
        admission = self.repository.get_admission(admission.id) or admission
        self._audit(
            request,
            actor_id=current_user.id,
            action="deceased_inpatient" if deceased else "discharge_inpatient",
            entity_type="inpatient_admission",
            entity_id=admission.id,
            admission_id=admission.id,
            patient_id=admission.patient_id,
            ward_id=movement.from_ward_id,
            bed_id=movement.from_bed_id,
            details={"status": admission.status, "bed_status": payload.bed_status.value},
        )
        record_inpatient_discharge(self.db, admission=admission, actor_id=current_user.id, deceased=deceased)
        return admission

    def icu_escalation(self, admission_id: UUID, payload: IcuEscalation, current_user: User, request: Request) -> InpatientAdmission:
        admission = self._get_scoped_admission(admission_id, current_user, request)
        patient = self._validate_patient(admission.patient_id)
        bed = self._validate_bed(payload.bed_id)
        self._validate_bed_for_assignment(
            bed=bed,
            patient=patient,
            admission=admission,
            isolation_required=admission.isolation_required,
            require_icu=True,
        )
        admission.is_icu = True
        occurred_at = payload.occurred_at or datetime.now(timezone.utc)
        self._assign_bed(
            admission=admission,
            bed=bed,
            patient=patient,
            actor_id=current_user.id,
            reason=payload.reason,
            occurred_at=occurred_at,
            movement_type=MovementType.icu_escalation.value,
        )
        admission.status = AdmissionStatus.transferred.value
        self.db.commit()
        admission = self.repository.get_admission(admission.id) or admission
        self._audit(
            request,
            actor_id=current_user.id,
            action="icu_escalation",
            entity_type="inpatient_admission",
            entity_id=admission.id,
            admission_id=admission.id,
            patient_id=admission.patient_id,
            ward_id=admission.current_ward_id,
            bed_id=admission.current_bed_id,
            details={"reason": payload.reason},
        )
        record_inpatient_icu_escalation(self.db, admission=admission, actor_id=current_user.id)
        return admission

    def list_movements(self, admission_id: UUID, current_user: User, request: Request):
        self._get_scoped_admission(admission_id, current_user, request)
        return self.repository.list_movements(admission_id)

    def add_care_team_assignment(
        self,
        admission_id: UUID,
        payload: CareTeamAssignmentCreate,
        current_user: User,
        request: Request,
    ) -> InpatientCareTeamAssignment:
        admission = self._get_scoped_admission(admission_id, current_user, request)
        staff = self._validate_staff_profile(payload.staff_profile_id)
        user = self._validate_user(payload.user_id, "Care team user") if payload.user_id else (staff.user if staff else None)
        assignment = InpatientCareTeamAssignment(
            admission_id=admission.id,
            staff_profile_id=staff.id if staff else None,
            user_id=user.id if user else None,
            role=payload.role.value,
            shift_start_at=payload.shift_start_at,
            shift_end_at=payload.shift_end_at,
            is_active=payload.is_active,
            assigned_by_id=current_user.id,
        )
        self.db.add(assignment)
        self.db.commit()
        self.db.refresh(assignment)
        self._audit(
            request,
            actor_id=current_user.id,
            action="assign_inpatient_care_team",
            entity_type="inpatient_care_team_assignment",
            entity_id=assignment.id,
            admission_id=admission.id,
            patient_id=admission.patient_id,
            ward_id=admission.current_ward_id,
            details={"role": assignment.role, "user_id": str(assignment.user_id) if assignment.user_id else None},
        )
        return self.repository.get_care_team_assignment(assignment.id) or assignment

    def update_care_team_assignment(
        self,
        assignment_id: UUID,
        payload: CareTeamAssignmentUpdate,
        current_user: User,
        request: Request,
    ) -> InpatientCareTeamAssignment:
        assignment = self.repository.get_care_team_assignment(assignment_id)
        if not assignment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care team assignment not found")
        self._get_scoped_admission(assignment.admission_id, current_user, request)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(assignment, field, _value(value))
        self.db.add(assignment)
        self.db.commit()
        self.db.refresh(assignment)
        self._audit(
            request,
            actor_id=current_user.id,
            action="update_inpatient_care_team",
            entity_type="inpatient_care_team_assignment",
            entity_id=assignment.id,
            admission_id=assignment.admission_id,
            details={"is_active": assignment.is_active},
        )
        return self.repository.get_care_team_assignment(assignment.id) or assignment

    def list_care_team(self, admission_id: UUID, current_user: User, request: Request, active_only: bool = False):
        self._get_scoped_admission(admission_id, current_user, request)
        return self.repository.list_care_team(admission_id, active_only=active_only)

    def create_transfer_request(
        self,
        admission_id: UUID,
        payload: TransferRequestCreate,
        current_user: User,
        request: Request,
    ) -> InpatientTransferRequest:
        admission = self._get_scoped_admission(admission_id, current_user, request)
        if payload.requested_ward_id:
            self._validate_ward(payload.requested_ward_id)
        if payload.requested_room_id:
            self._validate_room(payload.requested_room_id)
        if payload.requested_bed_id:
            self._validate_bed(payload.requested_bed_id)
        transfer = InpatientTransferRequest(
            admission_id=admission.id,
            patient_id=admission.patient_id,
            from_ward_id=admission.current_ward_id,
            from_room_id=admission.current_room_id,
            from_bed_id=admission.current_bed_id,
            requested_ward_id=payload.requested_ward_id,
            requested_room_id=payload.requested_room_id,
            requested_bed_id=payload.requested_bed_id,
            priority=payload.priority.value,
            reason=payload.reason,
            status="pending",
            requested_by_id=current_user.id,
            notes=payload.notes,
        )
        self.db.add(transfer)
        self.db.commit()
        self.db.refresh(transfer)
        self._audit(
            request,
            actor_id=current_user.id,
            action="request_inpatient_transfer",
            entity_type="inpatient_transfer_request",
            entity_id=transfer.id,
            admission_id=admission.id,
            patient_id=admission.patient_id,
            ward_id=admission.current_ward_id,
            bed_id=admission.current_bed_id,
            details={"priority": transfer.priority, "reason": transfer.reason},
        )
        return self.repository.get_transfer_request(transfer.id) or transfer

    def list_transfer_requests(self, **kwargs):
        return self.repository.list_transfer_requests(**kwargs)

    def complete_transfer_request(
        self,
        transfer_request_id: UUID,
        payload: TransferRequestDecision,
        current_user: User,
        request: Request,
    ) -> InpatientAdmission:
        transfer = self.repository.get_transfer_request(transfer_request_id)
        if not transfer:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer request not found")
        validate_transfer_request_pending(transfer.status, "completed")
        bed_id = payload.bed_id or transfer.requested_bed_id
        if not bed_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Bed is required to complete transfer")
        return self.transfer_patient(
            transfer.admission_id,
            TransferPatient(bed_id=bed_id, reason=payload.reason or transfer.reason, transfer_request_id=transfer.id),
            current_user,
            request,
        )

    def cancel_transfer_request(
        self,
        transfer_request_id: UUID,
        payload: TransferRequestDecision,
        current_user: User,
        request: Request,
    ) -> InpatientTransferRequest:
        transfer = self.repository.get_transfer_request(transfer_request_id)
        if not transfer:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer request not found")
        validate_transfer_request_pending(transfer.status, "cancelled")
        self._get_scoped_admission(transfer.admission_id, current_user, request)
        transfer.status = "cancelled"
        transfer.cancelled_by_id = current_user.id
        transfer.cancelled_at = datetime.now(timezone.utc)
        transfer.notes = payload.notes or transfer.notes
        self.db.add(transfer)
        self.db.commit()
        self.db.refresh(transfer)
        self._audit(
            request,
            actor_id=current_user.id,
            action="cancel_inpatient_transfer_request",
            entity_type="inpatient_transfer_request",
            entity_id=transfer.id,
            admission_id=transfer.admission_id,
            patient_id=transfer.patient_id,
            details={"reason": payload.reason},
        )
        return self.repository.get_transfer_request(transfer.id) or transfer

    def create_task(self, payload: InpatientTaskCreate, current_user: User, request: Request) -> InpatientTask:
        admission = self._get_scoped_admission(payload.admission_id, current_user, request)
        if payload.assigned_to_id:
            self._validate_user(payload.assigned_to_id, "Assigned user")
        if payload.assigned_staff_profile_id:
            self._validate_staff_profile(payload.assigned_staff_profile_id)
        task = InpatientTask(
            admission_id=admission.id,
            patient_id=admission.patient_id,
            assigned_to_id=payload.assigned_to_id,
            assigned_staff_profile_id=payload.assigned_staff_profile_id,
            task_type=payload.task_type.value,
            priority=payload.priority.value,
            status=payload.status.value,
            title=payload.title,
            description=payload.description,
            due_at=payload.due_at,
            created_by_id=current_user.id,
            updated_by_id=current_user.id,
        )
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        self._audit(
            request,
            actor_id=current_user.id,
            action="create_inpatient_task",
            entity_type="inpatient_task",
            entity_id=task.id,
            admission_id=admission.id,
            patient_id=admission.patient_id,
            ward_id=admission.current_ward_id,
            details={"task_type": task.task_type, "priority": task.priority},
        )
        return self.repository.get_task(task.id) or task

    def update_task(self, task_id: UUID, payload: InpatientTaskUpdate, current_user: User, request: Request) -> InpatientTask:
        task = self.repository.get_task(task_id)
        if not task:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
        self._get_scoped_admission(task.admission_id, current_user, request)
        values = payload.model_dump(exclude_unset=True)
        if "assigned_to_id" in values and values["assigned_to_id"]:
            self._validate_user(values["assigned_to_id"], "Assigned user")
        if "assigned_staff_profile_id" in values and values["assigned_staff_profile_id"]:
            self._validate_staff_profile(values["assigned_staff_profile_id"])
        for field, value in values.items():
            setattr(task, field, _value(value))
        if values.get("status") == InpatientTaskStatus.done:
            task.completed_at = task.completed_at or datetime.now(timezone.utc)
            task.completed_by_id = current_user.id
        task.updated_by_id = current_user.id
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        self._audit(
            request,
            actor_id=current_user.id,
            action="update_inpatient_task",
            entity_type="inpatient_task",
            entity_id=task.id,
            admission_id=task.admission_id,
            patient_id=task.patient_id,
            details={"status": task.status},
        )
        return self.repository.get_task(task.id) or task

    def complete_task(self, task_id: UUID, current_user: User, request: Request) -> InpatientTask:
        return self.update_task(task_id, InpatientTaskUpdate(status=InpatientTaskStatus.done), current_user, request)

    def list_tasks(self, **kwargs):
        return self.repository.list_tasks(**kwargs)

    def create_vital_sign(self, payload: VitalSignCreate, current_user: User, request: Request) -> InpatientVitalSign:
        admission = self._get_scoped_admission(payload.admission_id, current_user, request)
        vital = InpatientVitalSign(
            admission_id=admission.id,
            patient_id=admission.patient_id,
            recorded_by_id=current_user.id,
            recorded_at=payload.recorded_at or datetime.now(timezone.utc),
            temperature_c=payload.temperature_c,
            heart_rate=payload.heart_rate,
            systolic_bp=payload.systolic_bp,
            diastolic_bp=payload.diastolic_bp,
            respiratory_rate=payload.respiratory_rate,
            oxygen_saturation=payload.oxygen_saturation,
            pain_score=payload.pain_score,
            is_critical=payload.is_critical,
            notes=payload.notes,
        )
        self.db.add(vital)
        self.db.commit()
        self.db.refresh(vital)
        self._audit(
            request,
            actor_id=current_user.id,
            action="record_inpatient_vitals",
            entity_type="inpatient_vital_sign",
            entity_id=vital.id,
            admission_id=admission.id,
            patient_id=admission.patient_id,
            ward_id=admission.current_ward_id,
            bed_id=admission.current_bed_id,
            details={"is_critical": vital.is_critical},
        )
        if vital.is_critical:
            record_inpatient_critical_alert(self.db, admission=admission, actor_id=current_user.id, reason="Critical inpatient vitals")
        return vital

    def list_vitals(self, **kwargs):
        return self.repository.list_vitals(**kwargs)

    def consume_supply(
        self,
        admission_id: UUID,
        payload: SupplyUsageCreate,
        current_user: User,
        request: Request,
    ) -> list[InpatientSupplyUsage]:
        admission = self._get_scoped_admission(admission_id, current_user, request)
        ward = self.repository.get_ward(admission.current_ward_id) if admission.current_ward_id else None
        location_id = payload.location_id or (ward.stock_location_id if ward else None)
        consume_payload = InventoryConsume(
            item_id=payload.item_id,
            quantity=payload.quantity,
            department_id=admission.department_id,
            location_id=location_id,
            stock_lot_id=payload.stock_lot_id,
            movement_type=InventoryMovementType.consume,
            reference_type="inpatient_admission",
            reference_id=str(admission.id),
            reason=payload.reason or "Inpatient ward usage",
            notes=payload.notes,
        )
        movements = InventoryService(self.db).consume_inpatient_ward_stock(
            consume_payload,
            actor_id=current_user.id,
            request=request,
        )
        usages: list[InpatientSupplyUsage] = []
        for movement in movements:
            usage = InpatientSupplyUsage(
                admission_id=admission.id,
                patient_id=admission.patient_id,
                ward_id=admission.current_ward_id,
                stock_location_id=movement.source_location_id or location_id,
                item_id=movement.item_id,
                stock_lot_id=movement.stock_lot_id,
                movement_id=movement.id,
                quantity=Decimal(movement.quantity),
                reason=payload.reason,
                notes=payload.notes,
                used_by_id=current_user.id,
            )
            self.db.add(usage)
            usages.append(usage)
        self.db.commit()
        for usage in usages:
            self.db.refresh(usage)
        self._audit(
            request,
            actor_id=current_user.id,
            action="consume_inpatient_supply",
            entity_type="inpatient_supply_usage",
            entity_id=usages[0].id if usages else admission.id,
            admission_id=admission.id,
            patient_id=admission.patient_id,
            ward_id=admission.current_ward_id,
            bed_id=admission.current_bed_id,
            details={"item_id": str(payload.item_id), "quantity": str(payload.quantity), "movement_count": len(movements)},
        )
        return usages

    def _effective_department_filter(
        self,
        current_user: Optional[User],
        requested_department_id: Optional[UUID],
        request: Optional[Request] = None,
    ) -> Optional[UUID]:
        if not current_user or current_user.role in {UserRole.admin, UserRole.receptionist}:
            return requested_department_id
        staff_department_id = current_user.staff_profile.department_id if current_user.staff_profile else None
        if requested_department_id and staff_department_id and requested_department_id != staff_department_id:
            deny_access(
                self.db,
                current_user,
                request,
                reason="inpatient_department_scope_denied",
                entity_type="department",
                entity_id=requested_department_id,
            )
        return staff_department_id or requested_department_id

    def bed_board(
        self,
        *,
        ward_id: Optional[UUID],
        department_id: Optional[UUID],
        current_user: Optional[User] = None,
        request: Optional[Request] = None,
    ) -> list[BedBoardWard]:
        scoped_department_id = self._effective_department_filter(current_user, department_id, request)
        wards = self.repository.bed_board_wards(ward_id=ward_id, department_id=scoped_department_id)
        bed_ids = [bed.id for ward in wards for bed in ward.beds]
        admission_by_bed = self.repository.active_admissions_by_bed(bed_ids)
        board: list[BedBoardWard] = []
        for ward in wards:
            rooms: list[BedBoardRoom] = []
            for room in sorted(ward.rooms, key=lambda item: item.room_number):
                beds = [
                    BedBoardBed(
                        id=bed.id,
                        bed_number=bed.bed_number,
                        label=bed.label,
                        bed_type=bed.bed_type,
                        status=bed.status,
                        is_icu=bed.is_icu,
                        isolation=bed.isolation,
                        gender_restriction=bed.gender_restriction,
                        admission=admission_by_bed.get(bed.id),
                    )
                    for bed in sorted(room.beds, key=lambda item: item.bed_number)
                ]
                rooms.append(
                    BedBoardRoom(
                        id=room.id,
                        room_number=room.room_number,
                        name=room.name,
                        room_type=room.room_type,
                        status=room.status,
                        is_icu=room.is_icu,
                        isolation_capable=room.isolation_capable,
                        beds=beds,
                    )
                )
            board.append(
                BedBoardWard(
                    id=ward.id,
                    name=ward.name,
                    code=ward.code,
                    department_id=ward.department_id,
                    is_icu=ward.is_icu,
                    isolation_capable=ward.isolation_capable,
                    status=ward.status,
                    total_beds=getattr(ward, "total_beds", 0),
                    occupied_beds=getattr(ward, "occupied_beds", 0),
                    available_beds=getattr(ward, "available_beds", 0),
                    cleaning_beds=getattr(ward, "cleaning_beds", 0),
                    out_of_service_beds=getattr(ward, "out_of_service_beds", 0),
                    occupancy_rate=getattr(ward, "occupancy_rate", 0.0),
                    rooms=rooms,
                )
            )
        return board

    def dashboard(
        self,
        *,
        ward_id: Optional[UUID],
        department_id: Optional[UUID],
        current_user: Optional[User] = None,
        request: Optional[Request] = None,
    ) -> InpatientDashboardRead:
        now = datetime.now(timezone.utc)
        scoped_department_id = self._effective_department_filter(current_user, department_id, request)
        active_admission_ids = select(InpatientAdmission.id).where(InpatientAdmission.status.in_(ACTIVE_ADMISSION_STATUSES))
        if ward_id:
            active_admission_ids = active_admission_ids.where(InpatientAdmission.current_ward_id == ward_id)
        if scoped_department_id:
            active_admission_ids = active_admission_ids.where(InpatientAdmission.department_id == scoped_department_id)
        medication_due = int(
            self.db.scalar(
                select(func.count(MedicationOrder.id)).where(
                    MedicationOrder.admission_id.in_(active_admission_ids),
                    MedicationOrder.status.in_(("verified", "dispensed")),
                    MedicationOrder.next_due_at.is_not(None),
                    MedicationOrder.next_due_at <= now,
                )
            )
            or 0
        )
        icu_statement = select(func.count(InpatientAdmission.id)).where(
            InpatientAdmission.status.in_(ACTIVE_ADMISSION_STATUSES),
            InpatientAdmission.is_icu.is_(True),
        )
        if ward_id:
            icu_statement = icu_statement.where(InpatientAdmission.current_ward_id == ward_id)
        if scoped_department_id:
            icu_statement = icu_statement.where(InpatientAdmission.department_id == scoped_department_id)
        return InpatientDashboardRead(
            active_admissions=self.repository.active_admission_count(ward_id=ward_id, department_id=scoped_department_id),
            pending_admissions=self.repository.count_admissions(
                {AdmissionStatus.pending.value},
                ward_id=ward_id,
                department_id=scoped_department_id,
            ),
            transfer_queue=self.repository.count_open_transfer_requests(ward_id=ward_id, department_id=scoped_department_id),
            discharge_queue=self.repository.discharge_queue_count(ward_id=ward_id, department_id=scoped_department_id),
            icu_patients=int(self.db.scalar(icu_statement) or 0),
            medication_due=medication_due,
            open_tasks=self.repository.count_open_tasks(ward_id=ward_id, department_id=scoped_department_id),
            overdue_tasks=self.repository.count_open_tasks(
                overdue_before=now,
                ward_id=ward_id,
                department_id=scoped_department_id,
            ),
            critical_vitals=self.repository.count_critical_vitals(ward_id=ward_id, department_id=scoped_department_id),
            occupancy=OccupancySummary(**self.repository.occupancy_counts(ward_id=ward_id, department_id=scoped_department_id)),
            ward_occupancy=self.bed_board(
                ward_id=ward_id,
                department_id=scoped_department_id,
                current_user=current_user,
                request=request,
            ),
        )

    def medication_queue(self, *, skip: int, limit: int, admission_id: Optional[UUID], due_before: Optional[datetime], current_user: User):
        from app.services.access_control import filter_inpatient_admission_statement

        statement = select(MedicationOrder).join(InpatientAdmission, MedicationOrder.admission_id == InpatientAdmission.id).where(
            MedicationOrder.admission_id.is_not(None)
        )
        if admission_id:
            admission = self._get_scoped_admission(admission_id, current_user, None)
            statement = statement.where(MedicationOrder.admission_id == admission.id)
        if due_before:
            statement = statement.where(MedicationOrder.next_due_at <= due_before)
        statement = filter_inpatient_admission_statement(statement, self.db, current_user)
        statement = statement.order_by(MedicationOrder.next_due_at.asc().nullslast()).offset(skip).limit(limit)
        return list(self.db.scalars(statement).all())

    def list_audit_events(self, **kwargs):
        return self.repository.list_audit_events(**kwargs)
