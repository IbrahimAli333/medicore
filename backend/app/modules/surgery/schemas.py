from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SurgicalCaseType(str, Enum):
    elective = "elective"
    emergency = "emergency"


class SurgicalPriority(str, Enum):
    routine = "routine"
    urgent = "urgent"
    emergent = "emergent"
    stat = "stat"


class SurgicalCaseStatus(str, Enum):
    requested = "requested"
    scheduled = "scheduled"
    pre_op = "pre_op"
    patient_arriving = "patient_arriving"
    in_operation = "in_operation"
    closing = "closing"
    pacu = "pacu"
    completed = "completed"
    cancelled = "cancelled"


class PreOpStatus(str, Enum):
    not_started = "not_started"
    incomplete = "incomplete"
    ready = "ready"
    blocked = "blocked"


class PostOpStatus(str, Enum):
    not_started = "not_started"
    pacu = "pacu"
    inpatient_transfer = "inpatient_transfer"
    discharged = "discharged"
    completed = "completed"


class ORRoomType(str, Enum):
    operating_room = "operating_room"
    trauma_or = "trauma_or"
    hybrid_or = "hybrid_or"
    endoscopy = "endoscopy"
    procedure_room = "procedure_room"


class ORRoomStatus(str, Enum):
    available = "available"
    preparing = "preparing"
    patient_arriving = "patient_arriving"
    in_operation = "in_operation"
    closing = "closing"
    cleaning = "cleaning"
    out_of_service = "out_of_service"


class PACUStatus(str, Enum):
    assigned = "assigned"
    recovering = "recovering"
    ready_for_transfer = "ready_for_transfer"
    transferred_inpatient = "transferred_inpatient"
    discharged = "discharged"


class SurgicalComplicationSeverity(str, Enum):
    minor = "minor"
    moderate = "moderate"
    major = "major"
    critical = "critical"


class ORSummaryPatient(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str
    first_name: str
    middle_name: Optional[str] = None
    last_name: str
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    allergies: Optional[str] = None


class ORSummaryUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    role: str


class ORSummaryDepartment(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    care_setting: Optional[str] = None


class ORSummaryStockLocation(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str
    care_setting: Optional[str] = None
    location_type: str


class ORSummaryInventoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    item_code: str
    name: str
    item_type: str
    manufacturer: Optional[str] = None
    model_number: Optional[str] = None


class SurgeryStaffOptionRead(BaseModel):
    """Minimal active surgery staff identity exposed to assignment controls."""

    id: UUID
    full_name: str
    role: str


class SurgeryInventoryItemOptionRead(BaseModel):
    """Minimal active inventory item identity exposed to surgery workflows."""

    id: UUID
    item_code: str
    name: str


class SurgeryStockLocationOptionRead(BaseModel):
    """Minimal active operating-room stock location exposed to surgery workflows."""

    id: UUID
    name: str
    code: str


class SurgeryOptionsRead(BaseModel):
    staff: list[SurgeryStaffOptionRead] = Field(default_factory=list)
    inventory_items: list[SurgeryInventoryItemOptionRead] = Field(default_factory=list)
    stock_locations: list[SurgeryStockLocationOptionRead] = Field(default_factory=list)


class ORRoomBase(BaseModel):
    department_id: Optional[UUID] = None
    stock_location_id: Optional[UUID] = None
    room_number: str = Field(min_length=1, max_length=80)
    name: Optional[str] = Field(default=None, max_length=255)
    room_type: ORRoomType = ORRoomType.operating_room
    status: ORRoomStatus = ORRoomStatus.available
    turnover_minutes: int = Field(default=30, ge=0, le=240)
    out_of_service_reason: Optional[str] = None
    notes: Optional[str] = None


class ORRoomCreate(ORRoomBase):
    pass


class ORRoomUpdate(BaseModel):
    department_id: Optional[UUID] = None
    stock_location_id: Optional[UUID] = None
    room_number: Optional[str] = Field(default=None, min_length=1, max_length=80)
    name: Optional[str] = Field(default=None, max_length=255)
    room_type: Optional[ORRoomType] = None
    status: Optional[ORRoomStatus] = None
    turnover_minutes: Optional[int] = Field(default=None, ge=0, le=240)
    out_of_service_reason: Optional[str] = None
    notes: Optional[str] = None


class ORRoomStatusUpdate(BaseModel):
    status: ORRoomStatus
    out_of_service_reason: Optional[str] = None
    notes: Optional[str] = None


class ORRoomRead(ORRoomBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    department: Optional[ORSummaryDepartment] = None
    stock_location: Optional[ORSummaryStockLocation] = None
    active_case_id: Optional[UUID] = None
    active_case_number: Optional[str] = None
    active_patient_name: Optional[str] = None


class SurgicalChecklistRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    consent_signed: bool
    labs_complete: bool
    imaging_complete: bool
    anesthesia_clearance: bool
    blood_availability: bool
    allergies_reviewed: bool
    medication_holds: bool
    npo_confirmed: bool
    notes: Optional[str] = None
    completed_at: Optional[datetime] = None
    completed_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class SurgicalChecklistUpdate(BaseModel):
    consent_signed: Optional[bool] = None
    labs_complete: Optional[bool] = None
    imaging_complete: Optional[bool] = None
    anesthesia_clearance: Optional[bool] = None
    blood_availability: Optional[bool] = None
    allergies_reviewed: Optional[bool] = None
    medication_holds: Optional[bool] = None
    npo_confirmed: Optional[bool] = None
    notes: Optional[str] = None


class SurgicalCaseBase(BaseModel):
    patient_id: UUID
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    ed_encounter_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    room_id: Optional[UUID] = None
    case_type: SurgicalCaseType = SurgicalCaseType.elective
    procedure_type: str = Field(min_length=1, max_length=255)
    surgical_specialty: str = Field(min_length=1, max_length=120)
    priority: SurgicalPriority = SurgicalPriority.routine
    diagnosis: str = Field(min_length=1)
    scheduled_start_at: Optional[datetime] = None
    estimated_duration_minutes: int = Field(default=60, ge=1, le=1440)
    turnover_minutes: int = Field(default=30, ge=0, le=240)
    surgeon_id: Optional[UUID] = None
    assistant_surgeon_id: Optional[UUID] = None
    anesthesiologist_id: Optional[UUID] = None
    scrub_nurse_id: Optional[UUID] = None
    circulating_nurse_id: Optional[UUID] = None
    or_technician_id: Optional[UUID] = None
    metadata_json: Optional[dict[str, Any]] = None


class SurgicalCaseCreate(SurgicalCaseBase):
    pass


class SurgicalCaseUpdate(BaseModel):
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    ed_encounter_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    room_id: Optional[UUID] = None
    case_type: Optional[SurgicalCaseType] = None
    procedure_type: Optional[str] = Field(default=None, min_length=1, max_length=255)
    surgical_specialty: Optional[str] = Field(default=None, min_length=1, max_length=120)
    priority: Optional[SurgicalPriority] = None
    diagnosis: Optional[str] = Field(default=None, min_length=1)
    status: Optional[SurgicalCaseStatus] = None
    pre_op_status: Optional[PreOpStatus] = None
    post_op_status: Optional[PostOpStatus] = None
    scheduled_start_at: Optional[datetime] = None
    estimated_duration_minutes: Optional[int] = Field(default=None, ge=1, le=1440)
    turnover_minutes: Optional[int] = Field(default=None, ge=0, le=240)
    surgeon_id: Optional[UUID] = None
    assistant_surgeon_id: Optional[UUID] = None
    anesthesiologist_id: Optional[UUID] = None
    scrub_nurse_id: Optional[UUID] = None
    circulating_nurse_id: Optional[UUID] = None
    or_technician_id: Optional[UUID] = None
    intra_op_notes: Optional[str] = None
    procedure_summary: Optional[str] = None
    anesthesia_notes: Optional[str] = None
    post_op_instructions: Optional[str] = None
    metadata_json: Optional[dict[str, Any]] = None


class SurgerySchedulePayload(BaseModel):
    room_id: UUID
    scheduled_start_at: datetime
    estimated_duration_minutes: int = Field(ge=1, le=1440)
    turnover_minutes: Optional[int] = Field(default=None, ge=0, le=240)
    surgeon_id: Optional[UUID] = None
    assistant_surgeon_id: Optional[UUID] = None
    anesthesiologist_id: Optional[UUID] = None
    scrub_nurse_id: Optional[UUID] = None
    circulating_nurse_id: Optional[UUID] = None
    or_technician_id: Optional[UUID] = None


class SurgicalCaseStart(BaseModel):
    procedure_start_at: Optional[datetime] = None
    notes: Optional[str] = None


class SurgicalCaseEnd(BaseModel):
    procedure_end_at: Optional[datetime] = None
    intra_op_notes: Optional[str] = None
    procedure_summary: Optional[str] = None
    anesthesia_notes: Optional[str] = None
    post_op_instructions: Optional[str] = None
    send_to_pacu: bool = True
    pacu_bay: Optional[str] = Field(default=None, max_length=80)


class SurgicalCaseCancel(BaseModel):
    cancellation_reason: str = Field(min_length=3)


class PACUTransferPayload(BaseModel):
    pacu_bay: str = Field(min_length=1, max_length=80)
    recovery_status: PACUStatus = PACUStatus.recovering
    notes: Optional[str] = None


class PACUStatusUpdate(BaseModel):
    pacu_status: PACUStatus
    notes: Optional[str] = None


class PACUDischargePayload(BaseModel):
    destination: str = Field(default="inpatient", max_length=120)
    destination_department_id: Optional[UUID] = None
    attending_physician_id: Optional[UUID] = None
    primary_nurse_id: Optional[UUID] = None
    inpatient_bed_id: Optional[UUID] = None
    post_op_instructions: Optional[str] = None
    create_inpatient_admission: bool = False


class SurgicalSupplyUsageCreate(BaseModel):
    item_id: UUID
    quantity: Decimal = Field(gt=0)
    location_id: Optional[UUID] = None
    stock_lot_id: Optional[UUID] = None
    surgical_kit_code: Optional[str] = Field(default=None, max_length=120)
    is_implant: bool = False
    implant_name: Optional[str] = Field(default=None, max_length=255)
    implant_serial_number: Optional[str] = Field(default=None, max_length=120)
    implant_lot_number: Optional[str] = Field(default=None, max_length=120)
    implant_manufacturer: Optional[str] = Field(default=None, max_length=255)
    device_issue: Optional[str] = None
    reason: Optional[str] = None
    notes: Optional[str] = None

    @model_validator(mode="after")
    def implant_tracking_required(self) -> "SurgicalSupplyUsageCreate":
        if self.is_implant and not any([self.implant_serial_number, self.implant_lot_number]):
            raise ValueError("implant_serial_number or implant_lot_number is required for implant/device usage")
        return self


class SurgicalSupplyUsageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    patient_id: UUID
    item_id: UUID
    quantity: Decimal
    location_id: Optional[UUID] = None
    stock_lot_id: Optional[UUID] = None
    movement_ids: Optional[list[str]] = None
    surgical_kit_code: Optional[str] = None
    is_implant: bool
    implant_name: Optional[str] = None
    implant_serial_number: Optional[str] = None
    implant_lot_number: Optional[str] = None
    implant_manufacturer: Optional[str] = None
    device_issue: Optional[str] = None
    reason: Optional[str] = None
    notes: Optional[str] = None
    used_by_id: Optional[UUID] = None
    used_at: datetime
    created_at: datetime
    item: Optional[ORSummaryInventoryItem] = None
    location: Optional[ORSummaryStockLocation] = None


class AnesthesiaEventCreate(BaseModel):
    event_type: str = Field(min_length=1, max_length=80)
    event_time: Optional[datetime] = None
    medication: Optional[str] = Field(default=None, max_length=255)
    notes: Optional[str] = None
    vitals_json: Optional[dict[str, Any]] = None


class AnesthesiaEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    event_type: str
    event_time: datetime
    medication: Optional[str] = None
    notes: Optional[str] = None
    vitals_json: Optional[dict[str, Any]] = None
    recorded_by_id: Optional[UUID] = None
    created_at: datetime


class SurgicalComplicationCreate(BaseModel):
    complication_type: str = Field(min_length=1, max_length=120)
    severity: SurgicalComplicationSeverity = SurgicalComplicationSeverity.moderate
    description: str = Field(min_length=1)
    occurred_at: Optional[datetime] = None
    resolved: bool = False
    resolution_notes: Optional[str] = None


class SurgicalComplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    complication_type: str
    severity: SurgicalComplicationSeverity
    description: str
    occurred_at: datetime
    resolved: bool
    resolution_notes: Optional[str] = None
    recorded_by_id: Optional[UUID] = None
    created_at: datetime


class OperativeNotePayload(BaseModel):
    title: Optional[str] = Field(default=None, max_length=255)
    body: Optional[str] = None
    procedure_summary: Optional[str] = None
    anesthesia_notes: Optional[str] = None
    sign_immediately: bool = False

    @model_validator(mode="after")
    def content_required(self) -> "OperativeNotePayload":
        if not any([self.body, self.procedure_summary, self.anesthesia_notes]):
            raise ValueError("Operative note content is required")
        return self


class SurgicalTimerSummary(BaseModel):
    minutes_until_scheduled: Optional[int] = None
    delay_minutes: int = 0
    procedure_minutes: Optional[int] = None
    pacu_minutes: Optional[int] = None
    breached_thresholds: list[str] = Field(default_factory=list)


class SurgicalCaseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_number: str
    patient_id: UUID
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    ed_encounter_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    room_id: Optional[UUID] = None
    case_type: SurgicalCaseType
    procedure_type: str
    surgical_specialty: str
    priority: SurgicalPriority
    diagnosis: str
    status: SurgicalCaseStatus
    pre_op_status: PreOpStatus
    post_op_status: PostOpStatus
    cancellation_reason: Optional[str] = None
    scheduled_start_at: Optional[datetime] = None
    scheduled_end_at: Optional[datetime] = None
    estimated_duration_minutes: int
    turnover_minutes: int
    patient_arrival_at: Optional[datetime] = None
    procedure_start_at: Optional[datetime] = None
    procedure_end_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    surgeon_id: Optional[UUID] = None
    assistant_surgeon_id: Optional[UUID] = None
    anesthesiologist_id: Optional[UUID] = None
    scrub_nurse_id: Optional[UUID] = None
    circulating_nurse_id: Optional[UUID] = None
    or_technician_id: Optional[UUID] = None
    intra_op_notes: Optional[str] = None
    procedure_summary: Optional[str] = None
    anesthesia_notes: Optional[str] = None
    post_op_instructions: Optional[str] = None
    pacu_bay: Optional[str] = None
    pacu_status: Optional[PACUStatus] = None
    pacu_assigned_at: Optional[datetime] = None
    pacu_discharged_at: Optional[datetime] = None
    destination_department_id: Optional[UUID] = None
    destination: Optional[str] = None
    transferred_to_inpatient_at: Optional[datetime] = None
    inpatient_admission_id: Optional[UUID] = None
    metadata_json: Optional[dict[str, Any]] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[ORSummaryPatient] = None
    department: Optional[ORSummaryDepartment] = None
    destination_department: Optional[ORSummaryDepartment] = None
    room: Optional[ORRoomRead] = None
    surgeon: Optional[ORSummaryUser] = None
    assistant_surgeon: Optional[ORSummaryUser] = None
    anesthesiologist: Optional[ORSummaryUser] = None
    scrub_nurse: Optional[ORSummaryUser] = None
    circulating_nurse: Optional[ORSummaryUser] = None
    or_technician: Optional[ORSummaryUser] = None
    checklist: Optional[SurgicalChecklistRead] = None
    supply_usages: list[SurgicalSupplyUsageRead] = Field(default_factory=list)
    anesthesia_events: list[AnesthesiaEventRead] = Field(default_factory=list)
    complications: list[SurgicalComplicationRead] = Field(default_factory=list)
    timer_summary: Optional[SurgicalTimerSummary] = None


class SurgeryMetricRead(BaseModel):
    scheduled_today: int
    active_cases: int
    in_operation: int
    pre_op_incomplete: int
    pacu: int
    delayed: int
    cancelled_today: int
    total_rooms: int
    available_rooms: int
    room_occupancy_rate: float


class SurgeryDashboardRead(BaseModel):
    generated_at: datetime
    role_board: str
    metrics: SurgeryMetricRead
    rooms: list[ORRoomRead]
    scheduled_cases: list[SurgicalCaseRead]
    active_cases: list[SurgicalCaseRead]
    pacu_queue: list[SurgicalCaseRead]
    delayed_cases: list[SurgicalCaseRead]


class SurgeryAuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: Optional[UUID] = None
    entity_type: str
    entity_id: Optional[str] = None
    action: str
    case_id: Optional[UUID] = None
    patient_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    details: Optional[dict[str, Any]] = None
    created_at: datetime
