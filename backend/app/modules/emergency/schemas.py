from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AcuitySystem(str, Enum):
    esi = "ESI"


class EDArrivalMode(str, Enum):
    walk_in = "walk_in"
    ambulance = "ambulance"


class EDEncounterStatus(str, Enum):
    arrived = "arrived"
    waiting_triage = "waiting_triage"
    in_triage = "in_triage"
    triaged = "triaged"
    waiting_provider = "waiting_provider"
    with_provider = "with_provider"
    lab_imaging_pending = "lab_imaging_pending"
    admission_pending = "admission_pending"
    discharge_pending = "discharge_pending"
    discharged = "discharged"
    admitted = "admitted"
    transferred = "transferred"
    left_without_being_seen = "left_without_being_seen"
    cancelled = "cancelled"


class EDRoomType(str, Enum):
    exam_room = "exam_room"
    trauma_bay = "trauma_bay"
    resuscitation = "resuscitation"
    observation_bed = "observation_bed"
    hallway_bed = "hallway_bed"
    fast_track = "fast_track"


class EDRoomStatus(str, Enum):
    available = "available"
    occupied = "occupied"
    cleaning = "cleaning"
    maintenance = "maintenance"
    out_of_service = "out_of_service"
    reserved = "reserved"


class EDDisposition(str, Enum):
    discharge = "discharge"
    admit_inpatient = "admit_inpatient"
    transfer_icu = "transfer_icu"
    transfer_or = "transfer_or"
    transfer_external = "transfer_external"
    left_without_being_seen = "left_without_being_seen"


class EDQueueName(str, Enum):
    waiting_room = "waiting_room"
    triage = "triage"
    provider = "provider"
    lab_imaging_pending = "lab_imaging_pending"
    admission = "admission"
    discharge = "discharge"
    critical = "critical"


class EDEscalationType(str, Enum):
    critical_wait_time = "critical_wait_time"
    door_to_provider_delay = "door_to_provider_delay"
    door_to_lab_delay = "door_to_lab_delay"
    door_to_imaging_delay = "door_to_imaging_delay"
    unattended_critical = "unattended_critical"
    trauma_arrival = "trauma_arrival"
    sepsis_flag = "sepsis_flag"
    stroke_flag = "stroke_flag"
    icu_escalation = "icu_escalation"
    overcrowding = "overcrowding"


class EDEscalationStatus(str, Enum):
    open = "open"
    resolved = "resolved"


class EDSummaryPatient(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str
    first_name: str
    middle_name: Optional[str] = None
    last_name: str
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    allergies: Optional[str] = None


class EDSummaryUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    role: str


class EDStaffOptionRead(EDSummaryUser):
    """Minimal active ED staff identity exposed to assignment controls."""

    pass


class EDSummaryDepartment(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    care_setting: Optional[str] = None


class EDSummaryStockLocation(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str
    care_setting: Optional[str] = None
    location_type: str


class EDSummaryInventoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    item_code: str
    name: str
    item_type: str


class EDAcuityLevelBase(BaseModel):
    system: AcuitySystem = AcuitySystem.esi
    level: int = Field(ge=1, le=5)
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    description: Optional[str] = None
    color_token: str = Field(default="neutral", min_length=1, max_length=40)
    target_triage_minutes: int = Field(default=10, ge=0, le=240)
    target_provider_minutes: int = Field(default=60, ge=0, le=480)
    escalation_minutes: int = Field(default=90, ge=0, le=720)
    is_critical: bool = False
    is_active: bool = True


class EDAcuityLevelCreate(EDAcuityLevelBase):
    pass


class EDAcuityLevelUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=1, max_length=40)
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = None
    color_token: Optional[str] = Field(default=None, min_length=1, max_length=40)
    target_triage_minutes: Optional[int] = Field(default=None, ge=0, le=240)
    target_provider_minutes: Optional[int] = Field(default=None, ge=0, le=480)
    escalation_minutes: Optional[int] = Field(default=None, ge=0, le=720)
    is_critical: Optional[bool] = None
    is_active: Optional[bool] = None


class EDAcuityLevelRead(EDAcuityLevelBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class EDRoomBase(BaseModel):
    department_id: Optional[UUID] = None
    stock_location_id: Optional[UUID] = None
    room_number: str = Field(min_length=1, max_length=80)
    name: Optional[str] = Field(default=None, max_length=255)
    room_type: EDRoomType = EDRoomType.exam_room
    status: EDRoomStatus = EDRoomStatus.available
    trauma_capable: bool = False
    isolation_capable: bool = False
    telemetry_capable: bool = False
    hallway: bool = False
    out_of_service_reason: Optional[str] = None
    notes: Optional[str] = None


class EDRoomCreate(EDRoomBase):
    pass


class EDRoomUpdate(BaseModel):
    department_id: Optional[UUID] = None
    stock_location_id: Optional[UUID] = None
    room_number: Optional[str] = Field(default=None, min_length=1, max_length=80)
    name: Optional[str] = Field(default=None, max_length=255)
    room_type: Optional[EDRoomType] = None
    status: Optional[EDRoomStatus] = None
    trauma_capable: Optional[bool] = None
    isolation_capable: Optional[bool] = None
    telemetry_capable: Optional[bool] = None
    hallway: Optional[bool] = None
    out_of_service_reason: Optional[str] = None
    notes: Optional[str] = None


class EDRoomRead(EDRoomBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    department: Optional[EDSummaryDepartment] = None
    stock_location: Optional[EDSummaryStockLocation] = None
    active_encounter_id: Optional[UUID] = None
    active_patient_name: Optional[str] = None


class EDTimerSummary(BaseModel):
    wait_minutes: int
    door_to_provider_minutes: Optional[int] = None
    door_to_lab_minutes: Optional[int] = None
    door_to_imaging_minutes: Optional[int] = None
    unattended_minutes: Optional[int] = None
    breached_thresholds: list[str] = Field(default_factory=list)


class EDEncounterBase(BaseModel):
    patient_id: UUID
    visit_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    arrival_mode: EDArrivalMode = EDArrivalMode.walk_in
    ambulance_unit: Optional[str] = Field(default=None, max_length=120)
    chief_complaint: str = Field(min_length=1)
    trauma_flag: bool = False
    infectious_isolation: bool = False
    sepsis_flag: bool = False
    stroke_flag: bool = False
    assigned_provider_id: Optional[UUID] = None
    primary_nurse_id: Optional[UUID] = None
    arrived_at: Optional[datetime] = None
    metadata_json: Optional[dict[str, Any]] = None

    @model_validator(mode="after")
    def ambulance_unit_when_ambulance(self) -> "EDEncounterBase":
        if self.arrival_mode == EDArrivalMode.ambulance and self.ambulance_unit is not None:
            self.ambulance_unit = self.ambulance_unit.strip() or None
        return self


class EDEncounterCreate(EDEncounterBase):
    pass


class EDEncounterUpdate(BaseModel):
    department_id: Optional[UUID] = None
    ambulance_unit: Optional[str] = Field(default=None, max_length=120)
    chief_complaint: Optional[str] = Field(default=None, min_length=1)
    trauma_flag: Optional[bool] = None
    infectious_isolation: Optional[bool] = None
    sepsis_flag: Optional[bool] = None
    stroke_flag: Optional[bool] = None
    primary_nurse_id: Optional[UUID] = None
    metadata_json: Optional[dict[str, Any]] = None


class EDTriageAssessment(BaseModel):
    acuity_level_id: Optional[UUID] = None
    acuity_score: Optional[int] = Field(default=None, ge=1, le=5)
    chief_complaint: Optional[str] = Field(default=None, min_length=1)
    triage_notes: Optional[str] = None
    trauma_flag: Optional[bool] = None
    infectious_isolation: Optional[bool] = None
    sepsis_flag: Optional[bool] = None
    stroke_flag: Optional[bool] = None
    triage_started_at: Optional[datetime] = None
    triaged_at: Optional[datetime] = None

    @model_validator(mode="after")
    def acuity_required(self) -> "EDTriageAssessment":
        if not self.acuity_level_id and self.acuity_score is None:
            raise ValueError("acuity_level_id or acuity_score is required")
        return self


class EDProviderAssignment(BaseModel):
    provider_id: UUID
    primary_nurse_id: Optional[UUID] = None
    provider_seen_at: Optional[datetime] = None


class EDRoomAssignmentCreate(BaseModel):
    room_id: UUID
    reason: Optional[str] = None


class EDStatusUpdate(BaseModel):
    status: EDEncounterStatus
    notes: Optional[str] = None
    last_staff_contact_at: Optional[datetime] = None


class EDDispositionPayload(BaseModel):
    disposition: EDDisposition
    destination_department_id: Optional[UUID] = None
    destination: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = None
    attending_physician_id: Optional[UUID] = None
    primary_nurse_id: Optional[UUID] = None
    inpatient_bed_id: Optional[UUID] = None
    finalize: bool = False


class EDSupplyUsageCreate(BaseModel):
    item_id: UUID
    quantity: Decimal = Field(gt=0)
    location_id: Optional[UUID] = None
    stock_lot_id: Optional[UUID] = None
    reason: Optional[str] = None
    notes: Optional[str] = None


class EDSupplyUsageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    encounter_id: UUID
    patient_id: UUID
    item_id: UUID
    quantity: Decimal
    location_id: Optional[UUID] = None
    stock_lot_id: Optional[UUID] = None
    movement_ids: Optional[list[str]] = None
    reason: Optional[str] = None
    notes: Optional[str] = None
    used_by_id: Optional[UUID] = None
    used_at: datetime
    created_at: datetime
    item: Optional[EDSummaryInventoryItem] = None
    location: Optional[EDSummaryStockLocation] = None


class EDRoomAssignmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    encounter_id: UUID
    patient_id: UUID
    room_id: UUID
    previous_room_id: Optional[UUID] = None
    reason: Optional[str] = None
    assigned_by_id: Optional[UUID] = None
    assigned_at: datetime
    released_at: Optional[datetime] = None
    is_active: bool
    created_at: datetime
    room: Optional[EDRoomRead] = None
    previous_room: Optional[EDRoomRead] = None
    assigned_by: Optional[EDSummaryUser] = None


class EDEncounterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    encounter_number: str
    patient_id: UUID
    visit_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    arrival_mode: EDArrivalMode
    ambulance_unit: Optional[str] = None
    status: EDEncounterStatus
    acuity_level_id: Optional[UUID] = None
    acuity_score: Optional[int] = None
    chief_complaint: str
    triage_notes: Optional[str] = None
    trauma_flag: bool
    infectious_isolation: bool
    sepsis_flag: bool
    stroke_flag: bool
    room_id: Optional[UUID] = None
    assigned_provider_id: Optional[UUID] = None
    triage_nurse_id: Optional[UUID] = None
    primary_nurse_id: Optional[UUID] = None
    disposition: Optional[str] = None
    disposition_notes: Optional[str] = None
    inpatient_admission_id: Optional[UUID] = None
    destination_department_id: Optional[UUID] = None
    destination: Optional[str] = None
    arrived_at: datetime
    triage_started_at: Optional[datetime] = None
    triaged_at: Optional[datetime] = None
    provider_assigned_at: Optional[datetime] = None
    provider_seen_at: Optional[datetime] = None
    first_lab_ordered_at: Optional[datetime] = None
    first_imaging_ordered_at: Optional[datetime] = None
    disposition_decided_at: Optional[datetime] = None
    discharged_at: Optional[datetime] = None
    admitted_at: Optional[datetime] = None
    transferred_at: Optional[datetime] = None
    last_staff_contact_at: Optional[datetime] = None
    metadata_json: Optional[dict[str, Any]] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[EDSummaryPatient] = None
    department: Optional[EDSummaryDepartment] = None
    destination_department: Optional[EDSummaryDepartment] = None
    acuity_level: Optional[EDAcuityLevelRead] = None
    room: Optional[EDRoomRead] = None
    assigned_provider: Optional[EDSummaryUser] = None
    triage_nurse: Optional[EDSummaryUser] = None
    primary_nurse: Optional[EDSummaryUser] = None
    timer_summary: Optional[EDTimerSummary] = None


class EDEscalationEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    encounter_id: Optional[UUID] = None
    patient_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    alert_type: EDEscalationType
    priority: str
    threshold_minutes: Optional[int] = None
    observed_minutes: Optional[int] = None
    message: str
    status: EDEscalationStatus
    dedupe_key: str
    resolved_by_id: Optional[UUID] = None
    resolved_at: Optional[datetime] = None
    metadata_json: Optional[dict[str, Any]] = None
    created_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    encounter: Optional[EDEncounterRead] = None


class EDQueueBundle(BaseModel):
    waiting_room: list[EDEncounterRead]
    triage_queue: list[EDEncounterRead]
    provider_queue: list[EDEncounterRead]
    lab_imaging_pending_queue: list[EDEncounterRead]
    admission_queue: list[EDEncounterRead]
    discharge_queue: list[EDEncounterRead]
    critical_patient_queue: list[EDEncounterRead]


class EDMetricRead(BaseModel):
    active: int
    waiting: int
    triage: int
    provider: int
    lab_imaging_pending: int
    admission: int
    discharge: int
    critical: int
    ambulance_en_route_or_arrived: int
    occupied_rooms: int
    total_rooms: int
    room_occupancy_rate: float
    average_wait_minutes: int


class EDDashboardRead(BaseModel):
    generated_at: datetime
    role_board: str
    metrics: EDMetricRead
    queues: EDQueueBundle
    rooms: list[EDRoomRead]
    acuity_levels: list[EDAcuityLevelRead]
    escalations: list[EDEscalationEventRead]


class EDAuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: Optional[UUID] = None
    entity_type: str
    entity_id: Optional[str] = None
    action: str
    encounter_id: Optional[UUID] = None
    patient_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    details: Optional[dict[str, Any]] = None
    created_at: datetime
