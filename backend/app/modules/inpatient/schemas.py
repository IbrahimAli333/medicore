from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import CareSetting


class AdmissionSource(str, Enum):
    emergency = "emergency"
    ambulator = "ambulator"
    transfer = "transfer"
    surgery = "surgery"


class AdmissionStatus(str, Enum):
    pending = "pending"
    admitted = "admitted"
    transferred = "transferred"
    discharged = "discharged"
    deceased = "deceased"


class WardStatus(str, Enum):
    active = "active"
    maintenance = "maintenance"
    out_of_service = "out_of_service"


class RoomStatus(str, Enum):
    active = "active"
    maintenance = "maintenance"
    out_of_service = "out_of_service"


class RoomType(str, Enum):
    standard = "standard"
    private = "private"
    semi_private = "semi_private"
    icu = "icu"
    isolation = "isolation"


class BedStatus(str, Enum):
    available = "available"
    occupied = "occupied"
    cleaning = "cleaning"
    maintenance = "maintenance"
    out_of_service = "out_of_service"
    reserved = "reserved"


class BedType(str, Enum):
    standard = "standard"
    icu = "icu"
    isolation = "isolation"
    bariatric = "bariatric"
    pediatric = "pediatric"


class GenderRestriction(str, Enum):
    male = "male"
    female = "female"
    other = "other"


class MovementType(str, Enum):
    admission = "admission"
    bed_assignment = "bed_assignment"
    bed_transfer = "bed_transfer"
    room_transfer = "room_transfer"
    ward_transfer = "ward_transfer"
    discharge = "discharge"
    deceased = "deceased"
    icu_escalation = "icu_escalation"


class CareTeamRole(str, Enum):
    attending = "attending"
    nurse = "nurse"
    charge_nurse = "charge_nurse"
    care_team = "care_team"
    consulting = "consulting"


class TransferRequestStatus(str, Enum):
    pending = "pending"
    completed = "completed"
    cancelled = "cancelled"


class OperationalPriority(str, Enum):
    routine = "routine"
    urgent = "urgent"
    stat = "stat"


class InpatientTaskType(str, Enum):
    vitals = "vitals"
    medication = "medication"
    assessment = "assessment"
    procedure = "procedure"
    discharge = "discharge"
    transfer = "transfer"
    rounding = "rounding"
    task = "task"


class InpatientTaskStatus(str, Enum):
    open = "open"
    in_progress = "in_progress"
    done = "done"
    cancelled = "cancelled"


class InpatientPatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str
    first_name: str
    middle_name: Optional[str] = None
    last_name: str
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    allergies: Optional[str] = None


class InpatientUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    role: str


class InpatientDepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    care_setting: Optional[CareSetting] = None


class InpatientStockLocationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str
    care_setting: Optional[CareSetting] = None
    location_type: str


class InpatientStaffRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: str
    title: Optional[str] = None
    user: Optional[InpatientUserRead] = None


class InpatientItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    item_code: str
    name: str
    item_type: str


class WardBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    code: str = Field(min_length=1, max_length=80)
    department_id: Optional[UUID] = None
    stock_location_id: Optional[UUID] = None
    care_setting: CareSetting = CareSetting.ward
    floor: Optional[str] = Field(default=None, max_length=80)
    specialty: Optional[str] = Field(default=None, max_length=120)
    gender_restriction: Optional[GenderRestriction] = None
    is_icu: bool = False
    isolation_capable: bool = False
    status: WardStatus = WardStatus.active
    is_active: bool = True
    notes: Optional[str] = None


class WardCreate(WardBase):
    pass


class WardUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    code: Optional[str] = Field(default=None, min_length=1, max_length=80)
    department_id: Optional[UUID] = None
    stock_location_id: Optional[UUID] = None
    care_setting: Optional[CareSetting] = None
    floor: Optional[str] = Field(default=None, max_length=80)
    specialty: Optional[str] = Field(default=None, max_length=120)
    gender_restriction: Optional[GenderRestriction] = None
    is_icu: Optional[bool] = None
    isolation_capable: Optional[bool] = None
    status: Optional[WardStatus] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None


class WardRead(WardBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    department: Optional[InpatientDepartmentRead] = None
    stock_location: Optional[InpatientStockLocationRead] = None
    total_beds: int = 0
    occupied_beds: int = 0
    available_beds: int = 0
    cleaning_beds: int = 0
    out_of_service_beds: int = 0
    occupancy_rate: float = 0.0


class RoomBase(BaseModel):
    ward_id: UUID
    room_number: str = Field(min_length=1, max_length=80)
    name: Optional[str] = Field(default=None, max_length=255)
    room_type: RoomType = RoomType.standard
    gender_restriction: Optional[GenderRestriction] = None
    is_icu: bool = False
    isolation_capable: bool = False
    status: RoomStatus = RoomStatus.active
    notes: Optional[str] = None


class RoomCreate(RoomBase):
    pass


class RoomUpdate(BaseModel):
    ward_id: Optional[UUID] = None
    room_number: Optional[str] = Field(default=None, min_length=1, max_length=80)
    name: Optional[str] = Field(default=None, max_length=255)
    room_type: Optional[RoomType] = None
    gender_restriction: Optional[GenderRestriction] = None
    is_icu: Optional[bool] = None
    isolation_capable: Optional[bool] = None
    status: Optional[RoomStatus] = None
    notes: Optional[str] = None


class RoomRead(RoomBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    ward: Optional[WardRead] = None


class BedBase(BaseModel):
    ward_id: UUID
    room_id: UUID
    bed_number: str = Field(min_length=1, max_length=80)
    label: Optional[str] = Field(default=None, max_length=120)
    bed_type: BedType = BedType.standard
    status: BedStatus = BedStatus.available
    gender_restriction: Optional[GenderRestriction] = None
    is_icu: bool = False
    isolation: bool = False
    out_of_service_reason: Optional[str] = None
    last_cleaned_at: Optional[datetime] = None
    notes: Optional[str] = None


class BedCreate(BedBase):
    pass


class BedUpdate(BaseModel):
    ward_id: Optional[UUID] = None
    room_id: Optional[UUID] = None
    bed_number: Optional[str] = Field(default=None, min_length=1, max_length=80)
    label: Optional[str] = Field(default=None, max_length=120)
    bed_type: Optional[BedType] = None
    status: Optional[BedStatus] = None
    gender_restriction: Optional[GenderRestriction] = None
    is_icu: Optional[bool] = None
    isolation: Optional[bool] = None
    out_of_service_reason: Optional[str] = None
    last_cleaned_at: Optional[datetime] = None
    notes: Optional[str] = None


class BedRead(BedBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    ward: Optional[WardRead] = None
    room: Optional[RoomRead] = None


class AdmissionBase(BaseModel):
    patient_id: UUID
    visit_id: Optional[UUID] = None
    appointment_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    current_ward_id: Optional[UUID] = None
    current_room_id: Optional[UUID] = None
    current_bed_id: Optional[UUID] = None
    attending_physician_id: UUID
    primary_nurse_id: Optional[UUID] = None
    admission_reason: str = Field(min_length=1)
    admission_source: AdmissionSource
    status: AdmissionStatus = AdmissionStatus.pending
    isolation_required: bool = False
    is_icu: bool = False
    discharge_ready_at: Optional[datetime] = None
    expected_discharge_at: Optional[datetime] = None
    admitted_at: Optional[datetime] = None
    discharged_at: Optional[datetime] = None
    discharge_disposition: Optional[str] = Field(default=None, max_length=120)
    discharge_notes: Optional[str] = None
    notes: Optional[str] = None
    metadata_json: Optional[dict[str, Any]] = None

    @model_validator(mode="after")
    def validate_admission_dates(self) -> "AdmissionBase":
        if self.admitted_at and self.discharged_at and self.discharged_at < self.admitted_at:
            raise ValueError("discharged_at cannot be before admitted_at")
        return self


class AdmissionCreate(AdmissionBase):
    pass


class AdmissionUpdate(BaseModel):
    visit_id: Optional[UUID] = None
    appointment_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    attending_physician_id: Optional[UUID] = None
    primary_nurse_id: Optional[UUID] = None
    admission_reason: Optional[str] = Field(default=None, min_length=1)
    admission_source: Optional[AdmissionSource] = None
    status: Optional[AdmissionStatus] = None
    isolation_required: Optional[bool] = None
    is_icu: Optional[bool] = None
    discharge_ready_at: Optional[datetime] = None
    expected_discharge_at: Optional[datetime] = None
    discharge_disposition: Optional[str] = Field(default=None, max_length=120)
    discharge_notes: Optional[str] = None
    notes: Optional[str] = None
    metadata_json: Optional[dict[str, Any]] = None


class AdmitPatient(BaseModel):
    ward_id: Optional[UUID] = None
    room_id: Optional[UUID] = None
    bed_id: Optional[UUID] = None
    admitted_at: Optional[datetime] = None
    assignment_reason: Optional[str] = None
    notes: Optional[str] = None


class BedAssignmentCreate(BaseModel):
    bed_id: UUID
    assignment_reason: Optional[str] = None
    started_at: Optional[datetime] = None


class TransferPatient(BaseModel):
    ward_id: Optional[UUID] = None
    room_id: Optional[UUID] = None
    bed_id: UUID
    reason: str = Field(min_length=1)
    occurred_at: Optional[datetime] = None
    transfer_request_id: Optional[UUID] = None


class DischargePatient(BaseModel):
    disposition: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = None
    discharged_at: Optional[datetime] = None
    bed_status: BedStatus = BedStatus.cleaning


class IcuEscalation(BaseModel):
    bed_id: UUID
    reason: str = Field(min_length=1)
    occurred_at: Optional[datetime] = None


class BedAssignmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    admission_id: UUID
    patient_id: UUID
    ward_id: UUID
    room_id: UUID
    bed_id: UUID
    assignment_reason: Optional[str] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
    is_active: bool
    initiated_by_id: Optional[UUID] = None
    created_at: datetime
    ward: Optional[WardRead] = None
    room: Optional[RoomRead] = None
    bed: Optional[BedRead] = None
    initiated_by: Optional[InpatientUserRead] = None


class MovementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    admission_id: UUID
    patient_id: UUID
    movement_type: MovementType
    from_ward_id: Optional[UUID] = None
    from_room_id: Optional[UUID] = None
    from_bed_id: Optional[UUID] = None
    to_ward_id: Optional[UUID] = None
    to_room_id: Optional[UUID] = None
    to_bed_id: Optional[UUID] = None
    reason: Optional[str] = None
    initiated_by_id: Optional[UUID] = None
    occurred_at: datetime
    metadata_json: Optional[dict[str, Any]] = None
    created_at: datetime
    initiated_by: Optional[InpatientUserRead] = None


class CareTeamAssignmentCreate(BaseModel):
    staff_profile_id: Optional[UUID] = None
    user_id: Optional[UUID] = None
    role: CareTeamRole = CareTeamRole.nurse
    shift_start_at: Optional[datetime] = None
    shift_end_at: Optional[datetime] = None
    is_active: bool = True

    @model_validator(mode="after")
    def require_staff_or_user(self) -> "CareTeamAssignmentCreate":
        if not self.staff_profile_id and not self.user_id:
            raise ValueError("staff_profile_id or user_id is required")
        if self.shift_start_at and self.shift_end_at and self.shift_end_at <= self.shift_start_at:
            raise ValueError("shift_end_at must be after shift_start_at")
        return self


class CareTeamAssignmentUpdate(BaseModel):
    role: Optional[CareTeamRole] = None
    shift_start_at: Optional[datetime] = None
    shift_end_at: Optional[datetime] = None
    is_active: Optional[bool] = None


class CareTeamAssignmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    admission_id: UUID
    staff_profile_id: Optional[UUID] = None
    user_id: Optional[UUID] = None
    role: CareTeamRole
    shift_start_at: Optional[datetime] = None
    shift_end_at: Optional[datetime] = None
    is_active: bool
    assigned_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    staff_profile: Optional[InpatientStaffRead] = None
    user: Optional[InpatientUserRead] = None
    assigned_by: Optional[InpatientUserRead] = None


class TransferRequestCreate(BaseModel):
    requested_ward_id: Optional[UUID] = None
    requested_room_id: Optional[UUID] = None
    requested_bed_id: Optional[UUID] = None
    priority: OperationalPriority = OperationalPriority.routine
    reason: str = Field(min_length=1)
    notes: Optional[str] = None


class TransferRequestDecision(BaseModel):
    bed_id: Optional[UUID] = None
    notes: Optional[str] = None
    reason: Optional[str] = None


class TransferRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    admission_id: UUID
    patient_id: UUID
    from_ward_id: Optional[UUID] = None
    from_room_id: Optional[UUID] = None
    from_bed_id: Optional[UUID] = None
    requested_ward_id: Optional[UUID] = None
    requested_room_id: Optional[UUID] = None
    requested_bed_id: Optional[UUID] = None
    priority: OperationalPriority
    reason: str
    status: TransferRequestStatus
    requested_by_id: Optional[UUID] = None
    requested_at: datetime
    completed_by_id: Optional[UUID] = None
    completed_at: Optional[datetime] = None
    cancelled_by_id: Optional[UUID] = None
    cancelled_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    admission: Optional["AdmissionRead"] = None
    patient: Optional[InpatientPatientRead] = None
    requested_ward: Optional[WardRead] = None
    requested_room: Optional[RoomRead] = None
    requested_bed: Optional[BedRead] = None


class InpatientTaskCreate(BaseModel):
    admission_id: UUID
    assigned_to_id: Optional[UUID] = None
    assigned_staff_profile_id: Optional[UUID] = None
    task_type: InpatientTaskType = InpatientTaskType.task
    priority: OperationalPriority = OperationalPriority.routine
    status: InpatientTaskStatus = InpatientTaskStatus.open
    title: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    due_at: Optional[datetime] = None


class InpatientTaskUpdate(BaseModel):
    assigned_to_id: Optional[UUID] = None
    assigned_staff_profile_id: Optional[UUID] = None
    task_type: Optional[InpatientTaskType] = None
    priority: Optional[OperationalPriority] = None
    status: Optional[InpatientTaskStatus] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None
    due_at: Optional[datetime] = None


class InpatientTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    admission_id: UUID
    patient_id: UUID
    assigned_to_id: Optional[UUID] = None
    assigned_staff_profile_id: Optional[UUID] = None
    task_type: InpatientTaskType
    priority: OperationalPriority
    status: InpatientTaskStatus
    title: str
    description: Optional[str] = None
    due_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    completed_by_id: Optional[UUID] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[InpatientPatientRead] = None
    assigned_to: Optional[InpatientUserRead] = None


class VitalSignCreate(BaseModel):
    admission_id: UUID
    recorded_at: Optional[datetime] = None
    temperature_c: Optional[Decimal] = None
    heart_rate: Optional[int] = Field(default=None, ge=0, le=300)
    systolic_bp: Optional[int] = Field(default=None, ge=0, le=300)
    diastolic_bp: Optional[int] = Field(default=None, ge=0, le=200)
    respiratory_rate: Optional[int] = Field(default=None, ge=0, le=100)
    oxygen_saturation: Optional[Decimal] = Field(default=None, ge=0, le=100)
    pain_score: Optional[int] = Field(default=None, ge=0, le=10)
    is_critical: bool = False
    notes: Optional[str] = None


class VitalSignRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    admission_id: UUID
    patient_id: UUID
    recorded_by_id: Optional[UUID] = None
    recorded_at: datetime
    temperature_c: Optional[Decimal] = None
    heart_rate: Optional[int] = None
    systolic_bp: Optional[int] = None
    diastolic_bp: Optional[int] = None
    respiratory_rate: Optional[int] = None
    oxygen_saturation: Optional[Decimal] = None
    pain_score: Optional[int] = None
    is_critical: bool
    notes: Optional[str] = None
    created_at: datetime
    patient: Optional[InpatientPatientRead] = None
    recorded_by: Optional[InpatientUserRead] = None


class SupplyUsageCreate(BaseModel):
    item_id: UUID
    quantity: Decimal = Field(gt=0)
    location_id: Optional[UUID] = None
    stock_lot_id: Optional[UUID] = None
    reason: Optional[str] = None
    notes: Optional[str] = None


class SupplyUsageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    admission_id: UUID
    patient_id: UUID
    ward_id: Optional[UUID] = None
    stock_location_id: Optional[UUID] = None
    item_id: UUID
    stock_lot_id: Optional[UUID] = None
    movement_id: Optional[UUID] = None
    quantity: Decimal
    reason: Optional[str] = None
    notes: Optional[str] = None
    used_by_id: Optional[UUID] = None
    used_at: datetime
    created_at: datetime
    item: Optional[InpatientItemRead] = None
    used_by: Optional[InpatientUserRead] = None


class AdmissionRead(AdmissionBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    admission_number: str
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[InpatientPatientRead] = None
    department: Optional[InpatientDepartmentRead] = None
    current_ward: Optional[WardRead] = None
    current_room: Optional[RoomRead] = None
    current_bed: Optional[BedRead] = None
    attending_physician: Optional[InpatientUserRead] = None
    primary_nurse: Optional[InpatientUserRead] = None
    bed_assignments: list[BedAssignmentRead] = Field(default_factory=list)
    care_team_assignments: list[CareTeamAssignmentRead] = Field(default_factory=list)


class BedBoardBed(BaseModel):
    id: UUID
    bed_number: str
    label: Optional[str] = None
    bed_type: str
    status: str
    is_icu: bool
    isolation: bool
    gender_restriction: Optional[str] = None
    admission: Optional[AdmissionRead] = None


class BedBoardRoom(BaseModel):
    id: UUID
    room_number: str
    name: Optional[str] = None
    room_type: str
    status: str
    is_icu: bool
    isolation_capable: bool
    beds: list[BedBoardBed]


class BedBoardWard(BaseModel):
    id: UUID
    name: str
    code: str
    department_id: Optional[UUID] = None
    is_icu: bool
    isolation_capable: bool
    status: str
    total_beds: int
    occupied_beds: int
    available_beds: int
    cleaning_beds: int
    out_of_service_beds: int
    occupancy_rate: float
    rooms: list[BedBoardRoom]


class OccupancySummary(BaseModel):
    total_beds: int
    occupied_beds: int
    available_beds: int
    cleaning_beds: int
    out_of_service_beds: int
    reserved_beds: int
    occupancy_rate: float


class InpatientDashboardRead(BaseModel):
    active_admissions: int
    pending_admissions: int
    transfer_queue: int
    discharge_queue: int
    icu_patients: int
    medication_due: int
    open_tasks: int
    overdue_tasks: int
    critical_vitals: int
    occupancy: OccupancySummary
    ward_occupancy: list[BedBoardWard]


class InpatientAuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: Optional[UUID] = None
    entity_type: str
    entity_id: Optional[str] = None
    action: str
    admission_id: Optional[UUID] = None
    patient_id: Optional[UUID] = None
    ward_id: Optional[UUID] = None
    bed_id: Optional[UUID] = None
    details: Optional[dict[str, Any]] = None
    created_at: datetime


TransferRequestRead.model_rebuild()
