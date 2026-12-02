from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.imaging.schemas import ImagingModality


class ClinicalNoteType(str, Enum):
    doctor_note = "doctor_note"
    nurse_note = "nurse_note"
    soap = "soap"
    progress = "progress"
    admission = "admission"
    discharge_summary = "discharge_summary"
    operative_procedure = "operative_procedure"
    consultation = "consultation"
    care_plan = "care_plan"


class ClinicalNoteStatus(str, Enum):
    draft = "draft"
    signed = "signed"
    amended = "amended"
    archived = "archived"


class ClinicalOrderType(str, Enum):
    medication = "medication"
    laboratory = "laboratory"
    imaging = "imaging"
    nursing = "nursing"
    diet_activity = "diet_activity"
    consultation = "consultation"


class ClinicalOrderStatus(str, Enum):
    ordered = "ordered"
    acknowledged = "acknowledged"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"


class ClinicalPriority(str, Enum):
    routine = "routine"
    urgent = "urgent"
    stat = "stat"


class CarePlanStatus(str, Enum):
    draft = "draft"
    active = "active"
    completed = "completed"
    cancelled = "cancelled"
    archived = "archived"


class CarePlanGoalStatus(str, Enum):
    active = "active"
    met = "met"
    not_met = "not_met"
    cancelled = "cancelled"


class DischargeDisposition(str, Enum):
    home = "home"
    transfer = "transfer"
    deceased = "deceased"
    rehab = "rehab"
    nursing_facility = "nursing_facility"


class ClinicalImagingOrderCreate(BaseModel):
    modality: ImagingModality
    priority: ClinicalPriority = ClinicalPriority.routine
    body_part: str = Field(min_length=1, max_length=120)
    study_description: str = Field(min_length=1, max_length=255)
    clinical_indication: str = Field(min_length=1)


class ClinicalUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    role: str


class ClinicalPatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str
    first_name: str
    middle_name: Optional[str] = None
    last_name: str
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    allergies: Optional[str] = None


class ClinicalDepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str


class ClinicalNoteBase(BaseModel):
    patient_id: UUID
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    note_type: ClinicalNoteType
    title: str = Field(min_length=1, max_length=255)
    body: Optional[str] = None
    subjective: Optional[str] = None
    objective: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    is_critical: bool = False
    attachments: Optional[list[dict[str, Any]]] = None
    references: Optional[dict[str, Any]] = None
    metadata: Optional[dict[str, Any]] = None

    @model_validator(mode="after")
    def validate_content(self):
        if self.note_type == ClinicalNoteType.soap:
            if not any([self.subjective, self.objective, self.assessment, self.plan]):
                raise ValueError("SOAP notes require at least one structured SOAP field")
        elif not any([self.body, self.subjective, self.objective, self.assessment, self.plan]):
            raise ValueError("Clinical note content is required")
        return self


class ClinicalNoteCreate(ClinicalNoteBase):
    pass


class ClinicalNoteUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    body: Optional[str] = None
    subjective: Optional[str] = None
    objective: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    is_critical: Optional[bool] = None
    attachments: Optional[list[dict[str, Any]]] = None
    references: Optional[dict[str, Any]] = None
    metadata: Optional[dict[str, Any]] = None


class ClinicalNoteSign(BaseModel):
    attestation: Optional[str] = Field(default=None, max_length=500)


class ClinicalNoteAmend(BaseModel):
    reason: str = Field(min_length=3)
    body: Optional[str] = None
    subjective: Optional[str] = None
    objective: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    is_critical: Optional[bool] = None


class ClinicalNoteAddendumCreate(BaseModel):
    content: str = Field(min_length=1)
    sign_immediately: bool = True
    metadata: Optional[dict[str, Any]] = None


class ClinicalNoteAddendumRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    note_id: UUID
    author_id: UUID
    content: str
    signed_at: Optional[datetime] = None
    metadata_json: Optional[dict[str, Any]] = None
    created_at: datetime
    author: Optional[ClinicalUserRead] = None


class ClinicalNoteRevisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    note_id: UUID
    actor_id: Optional[UUID] = None
    action: str
    previous_status: Optional[str] = None
    new_status: Optional[str] = None
    reason: Optional[str] = None
    snapshot_json: Optional[dict[str, Any]] = None
    created_at: datetime


class ClinicalNoteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    note_number: str
    patient_id: UUID
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    ward_id: Optional[UUID] = None
    bed_id: Optional[UUID] = None
    author_id: UUID
    author_staff_profile_id: Optional[UUID] = None
    note_type: str
    status: str
    title: str
    body: Optional[str] = None
    subjective: Optional[str] = None
    objective: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    is_critical: bool
    attachments_json: Optional[list[dict[str, Any]]] = None
    references_json: Optional[dict[str, Any]] = None
    signed_by_id: Optional[UUID] = None
    signed_at: Optional[datetime] = None
    amended_by_id: Optional[UUID] = None
    amended_at: Optional[datetime] = None
    archived_by_id: Optional[UUID] = None
    archived_at: Optional[datetime] = None
    metadata_json: Optional[dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime
    author: Optional[ClinicalUserRead] = None
    signed_by: Optional[ClinicalUserRead] = None
    addenda: list[ClinicalNoteAddendumRead] = Field(default_factory=list)
    revisions: list[ClinicalNoteRevisionRead] = Field(default_factory=list)
    limited_view: bool = False


class ClinicalOrderBase(BaseModel):
    patient_id: UUID
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    order_type: ClinicalOrderType
    priority: ClinicalPriority = ClinicalPriority.routine
    title: str = Field(min_length=1, max_length=255)
    instructions: Optional[str] = None
    clinical_indication: Optional[str] = None
    target_department_id: Optional[UUID] = None
    assigned_to_id: Optional[UUID] = None
    assigned_staff_profile_id: Optional[UUID] = None
    due_at: Optional[datetime] = None
    linked_medication_order_id: Optional[UUID] = None
    linked_lab_order_id: Optional[UUID] = None
    linked_imaging_order_id: Optional[UUID] = None
    linked_inpatient_task_id: Optional[UUID] = None
    imaging_order: Optional[ClinicalImagingOrderCreate] = None
    references: Optional[dict[str, Any]] = None
    metadata: Optional[dict[str, Any]] = None

    @model_validator(mode="after")
    def validate_imaging_bridge(self):
        if self.order_type == ClinicalOrderType.imaging:
            if self.linked_imaging_order_id and self.imaging_order:
                raise ValueError("Provide either linked_imaging_order_id or imaging_order, not both")
            if not self.linked_imaging_order_id and not self.imaging_order:
                raise ValueError("Imaging orders require imaging_order details")
        elif self.imaging_order:
            raise ValueError("imaging_order details are only valid for imaging orders")
        return self


class ClinicalOrderCreate(ClinicalOrderBase):
    pass


class ClinicalOrderUpdate(BaseModel):
    priority: Optional[ClinicalPriority] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    instructions: Optional[str] = None
    clinical_indication: Optional[str] = None
    target_department_id: Optional[UUID] = None
    assigned_to_id: Optional[UUID] = None
    assigned_staff_profile_id: Optional[UUID] = None
    due_at: Optional[datetime] = None
    references: Optional[dict[str, Any]] = None
    metadata: Optional[dict[str, Any]] = None


class ClinicalOrderAction(BaseModel):
    notes: Optional[str] = None
    cancel_reason: Optional[str] = None


class ClinicalOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_number: str
    patient_id: UUID
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    ordering_provider_id: UUID
    order_type: str
    status: str
    priority: str
    title: str
    instructions: Optional[str] = None
    clinical_indication: Optional[str] = None
    target_department_id: Optional[UUID] = None
    assigned_to_id: Optional[UUID] = None
    assigned_staff_profile_id: Optional[UUID] = None
    due_at: Optional[datetime] = None
    acknowledged_by_id: Optional[UUID] = None
    acknowledged_at: Optional[datetime] = None
    started_by_id: Optional[UUID] = None
    started_at: Optional[datetime] = None
    completed_by_id: Optional[UUID] = None
    completed_at: Optional[datetime] = None
    cancelled_by_id: Optional[UUID] = None
    cancelled_at: Optional[datetime] = None
    cancel_reason: Optional[str] = None
    linked_medication_order_id: Optional[UUID] = None
    linked_lab_order_id: Optional[UUID] = None
    linked_imaging_order_id: Optional[UUID] = None
    linked_inpatient_task_id: Optional[UUID] = None
    references_json: Optional[dict[str, Any]] = None
    metadata_json: Optional[dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime
    ordering_provider: Optional[ClinicalUserRead] = None
    target_department: Optional[ClinicalDepartmentRead] = None
    limited_view: bool = False


class CarePlanGoalCreate(BaseModel):
    description: str = Field(min_length=1)
    target_date: Optional[datetime] = None
    status: CarePlanGoalStatus = CarePlanGoalStatus.active


class CarePlanInterventionCreate(BaseModel):
    goal_id: Optional[UUID] = None
    description: str = Field(min_length=1)
    frequency: Optional[str] = Field(default=None, max_length=120)
    assigned_to_id: Optional[UUID] = None
    due_at: Optional[datetime] = None
    status: CarePlanGoalStatus = CarePlanGoalStatus.active


class CarePlanProgressCreate(BaseModel):
    goal_id: Optional[UUID] = None
    intervention_id: Optional[UUID] = None
    progress_note: str = Field(min_length=1)
    status: Optional[str] = Field(default=None, max_length=40)


class CarePlanCreate(BaseModel):
    patient_id: UUID
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    title: str = Field(min_length=1, max_length=255)
    diagnosis: Optional[str] = Field(default=None, max_length=255)
    summary: Optional[str] = None
    status: CarePlanStatus = CarePlanStatus.active
    assigned_to_id: Optional[UUID] = None
    assigned_staff_profile_id: Optional[UUID] = None
    next_reassessment_at: Optional[datetime] = None
    goals: list[CarePlanGoalCreate] = Field(default_factory=list)
    interventions: list[CarePlanInterventionCreate] = Field(default_factory=list)
    metadata: Optional[dict[str, Any]] = None


class CarePlanUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    diagnosis: Optional[str] = Field(default=None, max_length=255)
    summary: Optional[str] = None
    status: Optional[CarePlanStatus] = None
    assigned_to_id: Optional[UUID] = None
    assigned_staff_profile_id: Optional[UUID] = None
    next_reassessment_at: Optional[datetime] = None
    last_reassessed_at: Optional[datetime] = None
    metadata: Optional[dict[str, Any]] = None


class CarePlanGoalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    care_plan_id: UUID
    description: str
    target_date: Optional[datetime] = None
    status: str
    created_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class CarePlanInterventionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    care_plan_id: UUID
    goal_id: Optional[UUID] = None
    description: str
    frequency: Optional[str] = None
    assigned_to_id: Optional[UUID] = None
    status: str
    due_at: Optional[datetime] = None
    created_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class CarePlanProgressRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    care_plan_id: UUID
    goal_id: Optional[UUID] = None
    intervention_id: Optional[UUID] = None
    author_id: UUID
    progress_note: str
    status: Optional[str] = None
    created_at: datetime
    author: Optional[ClinicalUserRead] = None


class CarePlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    title: str
    diagnosis: Optional[str] = None
    summary: Optional[str] = None
    status: str
    assigned_to_id: Optional[UUID] = None
    assigned_staff_profile_id: Optional[UUID] = None
    next_reassessment_at: Optional[datetime] = None
    last_reassessed_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    metadata_json: Optional[dict[str, Any]] = None
    created_by_id: Optional[UUID] = None
    updated_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    goals: list[CarePlanGoalRead] = Field(default_factory=list)
    interventions: list[CarePlanInterventionRead] = Field(default_factory=list)
    progress_entries: list[CarePlanProgressRead] = Field(default_factory=list)
    limited_view: bool = False


class DischargeSummaryCreate(BaseModel):
    patient_id: UUID
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    note_id: Optional[UUID] = None
    disposition: DischargeDisposition
    summary: str = Field(min_length=1)
    discharge_instructions: Optional[str] = None
    follow_up_plan: Optional[str] = None
    medication_reconciliation: Optional[list[dict[str, Any]]] = None


class DischargeSummaryUpdate(BaseModel):
    note_id: Optional[UUID] = None
    disposition: Optional[DischargeDisposition] = None
    summary: Optional[str] = Field(default=None, min_length=1)
    discharge_instructions: Optional[str] = None
    follow_up_plan: Optional[str] = None
    medication_reconciliation: Optional[list[dict[str, Any]]] = None


class DischargeSummaryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    note_id: Optional[UUID] = None
    status: str
    disposition: str
    summary: Optional[str] = None
    discharge_instructions: Optional[str] = None
    follow_up_plan: Optional[str] = None
    medication_reconciliation: Optional[list[dict[str, Any]]] = None
    prepared_by_id: UUID
    signed_by_id: Optional[UUID] = None
    signed_at: Optional[datetime] = None
    archived_by_id: Optional[UUID] = None
    archived_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    prepared_by: Optional[ClinicalUserRead] = None
    signed_by: Optional[ClinicalUserRead] = None
    limited_view: bool = False


class ClinicalTimelineItem(BaseModel):
    id: UUID
    item_type: str
    status: str
    title: str
    occurred_at: datetime
    author_name: Optional[str] = None
    priority: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None


class ClinicalChartRead(BaseModel):
    patient: ClinicalPatientRead
    notes: list[ClinicalNoteRead]
    orders: list[ClinicalOrderRead]
    care_plans: list[CarePlanRead]
    discharge_summaries: list[DischargeSummaryRead]
    timeline: list[ClinicalTimelineItem]


class ClinicalDashboardRead(BaseModel):
    unsigned_notes: int
    active_orders: int
    consult_requests: int
    discharge_planning: int
    amended_notes: int
    overdue_care_plans: int


class ClinicalAuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: Optional[UUID] = None
    entity_type: str
    entity_id: Optional[str] = None
    action: str
    patient_id: Optional[UUID] = None
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    details: Optional[dict[str, Any]] = None
    created_at: datetime
