from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AIMessageSender(str, Enum):
    user = "user"
    assistant = "assistant"
    system = "system"


class AISessionStatus(str, Enum):
    active = "active"
    closed = "closed"
    archived = "archived"


class AISuggestionStatus(str, Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"


class AINoteDraftType(str, Enum):
    soap_note_draft = "soap_note_draft"
    discharge_summary_draft = "discharge_summary_draft"
    operative_note_draft = "operative_note_draft"
    progress_note_summary = "progress_note_summary"
    nursing_handoff_summary = "nursing_handoff_summary"


class AIOperationalSummaryType(str, Enum):
    inventory_shortage_warning = "inventory_shortage_warning"
    bed_occupancy_summary = "bed_occupancy_summary"
    ed_bottleneck_summary = "ed_bottleneck_summary"
    or_scheduling_conflict_summary = "or_scheduling_conflict_summary"
    critical_alert_summary = "critical_alert_summary"
    billing_denial_trend_summary = "billing_denial_trend_summary"


class AIUserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    role: str


class AIPatientSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str
    first_name: str
    middle_name: Optional[str] = None
    last_name: str


class AIAssistantSessionCreate(BaseModel):
    patient_id: Optional[UUID] = None
    module_context: str = Field(default="clinical", min_length=1, max_length=80)
    title: Optional[str] = Field(default=None, max_length=255)


class AIAssistantMessageCreate(BaseModel):
    content: str = Field(min_length=1)
    metadata_json: Optional[dict[str, Any]] = None


class AINoteDraftRequest(BaseModel):
    patient_id: UUID
    draft_type: AINoteDraftType
    module_context: str = Field(default="clinical", min_length=1, max_length=80)
    session_id: Optional[UUID] = None
    visit_id: Optional[UUID] = None
    admission_id: Optional[UUID] = None
    surgical_case_id: Optional[UUID] = None
    prompt: Optional[str] = Field(default=None, max_length=4000)


class AIOperationalSummaryRequest(BaseModel):
    summary_type: AIOperationalSummaryType
    module_context: Optional[str] = Field(default=None, max_length=80)
    session_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    prompt: Optional[str] = Field(default=None, max_length=4000)


class AISuggestionDecision(BaseModel):
    review_note: Optional[str] = Field(default=None, max_length=2000)


class AISafetyRuleRead(BaseModel):
    key: str
    label: str
    description: str


class AIAssistantMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    sender: str
    content: str
    is_ai_generated: bool
    metadata_json: Optional[dict[str, Any]] = None
    created_at: datetime


class AISuggestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: Optional[UUID] = None
    message_id: Optional[UUID] = None
    requesting_user_id: UUID
    patient_id: Optional[UUID] = None
    module_context: str
    suggestion_type: str
    title: str
    content: str
    status: str
    accepted_by_id: Optional[UUID] = None
    accepted_at: Optional[datetime] = None
    rejected_by_id: Optional[UUID] = None
    rejected_at: Optional[datetime] = None
    review_note: Optional[str] = None
    safety_flags_json: Optional[dict[str, Any]] = None
    source_context_json: Optional[dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[AIPatientSummary] = None
    requesting_user: Optional[AIUserSummary] = None


class AIAssistantSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    requesting_user_id: UUID
    patient_id: Optional[UUID] = None
    module_context: str
    title: Optional[str] = None
    status: str
    safety_scope_json: Optional[dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime
    patient: Optional[AIPatientSummary] = None
    requesting_user: Optional[AIUserSummary] = None
    messages: list[AIAssistantMessageRead] = Field(default_factory=list)
    suggestions: list[AISuggestionRead] = Field(default_factory=list)


class AIAuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: Optional[UUID] = None
    session_id: Optional[UUID] = None
    suggestion_id: Optional[UUID] = None
    patient_id: Optional[UUID] = None
    module_context: str
    action: str
    details_json: Optional[dict[str, Any]] = None
    created_at: datetime
    actor: Optional[AIUserSummary] = None
    patient: Optional[AIPatientSummary] = None
