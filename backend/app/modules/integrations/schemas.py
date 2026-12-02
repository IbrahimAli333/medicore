from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SourceSystem(str, Enum):
    promis = "promis"


class ConnectionEnvironment(str, Enum):
    sandbox = "sandbox"
    production = "production"


class ConnectionState(str, Enum):
    enabled = "enabled"
    disabled = "disabled"


class SyncMode(str, Enum):
    full = "full"
    incremental = "incremental"


class SyncState(str, Enum):
    running = "running"
    success = "success"
    partial = "partial"
    failure = "failure"


class ProcessingStatus(str, Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"


class RejectionClassification(str, Enum):
    invalid_shape = "invalid_shape"
    invalid_reference = "invalid_reference"
    tenant_mismatch = "tenant_mismatch"
    identity_conflict = "identity_conflict"
    unsupported_semantics = "unsupported_semantics"
    processing_error = "processing_error"


class CrosswalkState(str, Enum):
    active = "active"
    merged = "merged"
    retired = "retired"


class ResolutionState(str, Enum):
    open = "open"
    resolved = "resolved"
    accepted = "accepted"


_DOMAIN_PATTERN = r"^[a-z][a-z0-9_.-]{0,99}$"
_SECRET_KEY_PARTS = (
    "api_key",
    "apikey",
    "password",
    "client_secret",
    "private_key",
    "access_token",
    "refresh_token",
    "authorization",
    "bearer_token",
)
_RAW_CREDENTIAL_PATTERNS = (
    re.compile(r"(?i)^bearer\s+"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)(?:password|api[_-]?key|client[_-]?secret|access[_-]?token)\s*[:=]"),
    re.compile(r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$"),
    re.compile(r"(?i)^(?:sk|secret|token|apikey)[-_][A-Za-z0-9_-]{8,}$"),
)


def _reject_secret_material(value: Any, *, path: str = "payload") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", str(key).strip()).lower().replace("-", "_")
            if any(part in normalized for part in _SECRET_KEY_PARTS):
                raise ValueError(f"{path} must not contain credential or authorization fields")
            _reject_secret_material(child, path=f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _reject_secret_material(child, path=f"{path}[{index}]")
    elif isinstance(value, str) and any(pattern.search(value) for pattern in _RAW_CREDENTIAL_PATTERNS):
        raise ValueError(f"{path} must not contain credential or authorization values")


def validate_credential_reference(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    candidate = value.strip()
    if not candidate:
        return None
    if any(character.isspace() for character in candidate):
        raise ValueError("credential_reference must be an opaque secret-manager reference, not credential material")
    if any(pattern.search(candidate) for pattern in _RAW_CREDENTIAL_PATTERNS):
        raise ValueError("credential_reference must not contain a credential value")
    if not re.fullmatch(r"ref:[A-Za-z0-9][A-Za-z0-9._/-]{0,507}", candidate):
        raise ValueError("credential_reference must use the opaque ref:<lookup-name> format")
    return candidate


class IntegrationConnectionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_system: SourceSystem = SourceSystem.promis
    source_instance_id: str = Field(min_length=1, max_length=255)
    environment: ConnectionEnvironment = ConnectionEnvironment.sandbox
    state: ConnectionState = ConnectionState.disabled
    credential_reference: Optional[str] = Field(default=None, max_length=512)

    @field_validator("credential_reference")
    @classmethod
    def credential_is_reference_only(cls, value: Optional[str]) -> Optional[str]:
        return validate_credential_reference(value)


class BeginSyncRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: SyncMode
    requested_domains: list[str] = Field(min_length=1, max_length=100)
    source_checkpoint: Optional[str] = Field(default=None, max_length=4096)
    correlation_id: Optional[UUID] = None

    @field_validator("requested_domains")
    @classmethod
    def domains_are_stable_and_unique(cls, value: list[str]) -> list[str]:
        normalized = [domain.strip().lower() for domain in value]
        if any(not re.fullmatch(_DOMAIN_PATTERN, domain) for domain in normalized):
            raise ValueError("requested_domains contains an invalid domain identifier")
        if len(set(normalized)) != len(normalized):
            raise ValueError("requested_domains must not contain duplicates")
        return normalized


class StageRecordInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_type: str = Field(pattern=_DOMAIN_PATTERN)
    external_record_id: str = Field(min_length=1, max_length=2048)
    record_identity: str = Field(min_length=1, max_length=255)
    source_version: Optional[str] = Field(default=None, max_length=255)
    source_sequence: Optional[str] = Field(default=None, max_length=255)
    source_cursor: Optional[str] = Field(default=None, max_length=4096)
    source_updated_at: Optional[datetime] = None
    source_event_id: Optional[str] = Field(default=None, max_length=255)
    payload: dict[str, Any]

    @field_validator("payload")
    @classmethod
    def payload_has_no_transport_secrets(cls, value: dict[str, Any]) -> dict[str, Any]:
        _reject_secret_material(value)
        return value


class ReconciliationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_count: int = Field(ge=0)
    imported_count: int = Field(ge=0)
    source_amount_total: Optional[Decimal] = None
    imported_amount_total: Optional[Decimal] = None
    resolution_state: ResolutionState = ResolutionState.open
    resolution_summary: Optional[str] = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def amount_totals_are_paired(self) -> "ReconciliationInput":
        if (self.source_amount_total is None) != (self.imported_amount_total is None):
            raise ValueError("source and imported amount totals must be provided together")
        return self


class CompleteDomain(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_type: str = Field(pattern=_DOMAIN_PATTERN)
    success: bool
    checkpoint: Optional[str] = Field(default=None, max_length=4096)
    source_watermark_at: Optional[datetime] = None
    reconciliation: Optional[ReconciliationInput] = None

    @model_validator(mode="after")
    def successful_domain_has_checkpoint(self) -> "CompleteDomain":
        if self.success and self.checkpoint is None:
            raise ValueError("successful domain completion requires an opaque checkpoint")
        return self


class CompleteSyncRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: SyncState
    error_summary: Optional[str] = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def terminal_state_only(self) -> "CompleteSyncRun":
        if self.state == SyncState.running:
            raise ValueError("sync completion requires a terminal state")
        return self


class CrosswalkCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_type: str = Field(pattern=_DOMAIN_PATTERN)
    external_id: str = Field(min_length=1, max_length=2048)
    target_id: UUID


class ConnectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_system: str
    source_instance_id: str
    mode: str
    state: str
    environment: str
    credential_configured: bool
    created_at: datetime
    updated_at: datetime


class SyncRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_connection_id: UUID
    correlation_id: UUID
    mode: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    requested_domains: list[str]
    completed_domains: list[str]
    received_count: int
    accepted_count: int
    rejected_count: int
    duplicate_count: int
    reconciled_count: int
    state: str
    error_summary: Optional[str] = None


class CheckpointRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_connection_id: UUID
    entity_type: str
    has_cursor: bool
    source_watermark_at: Optional[datetime] = None
    last_successful_run_id: UUID
    advanced_at: datetime


class CrosswalkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_connection_id: UUID
    entity_type: str
    external_id_fingerprint: str
    target_id_fingerprint: str
    state: str
    successor_crosswalk_id: Optional[UUID] = None
    created_at: datetime
    confirmed_at: datetime
    merged_at: Optional[datetime] = None
    retired_at: Optional[datetime] = None


class ReconciliationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_connection_id: UUID
    sync_run_id: UUID
    entity_type: str
    source_count: int
    imported_count: int
    count_difference: int
    source_amount_total: Optional[Decimal] = None
    imported_amount_total: Optional[Decimal] = None
    amount_difference: Optional[Decimal] = None
    resolution_state: str
    resolution_summary: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None


class StagedRejectionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_connection_id: UUID
    sync_run_id: UUID
    entity_type: str
    processing_status: str
    rejection_classification: Optional[str] = None
    ingested_at: datetime
    processed_at: Optional[datetime] = None


class ConnectionStateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: ConnectionState


class ConnectionHealthRead(BaseModel):
    source_connection_id: UUID
    healthy: bool
    message: Optional[str] = None


class StagedRecordRead(BaseModel):
    """Staged source rows including their normalized payload.

    Unlike the other admin read models this deliberately exposes the payload:
    it is the surface through which staff inspect what the source system sent before any
    downstream mapping exists.  It is gated on ``admin_settings.manage``.
    """

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_connection_id: UUID
    sync_run_id: UUID
    entity_type: str
    external_record_id: str
    source_version: Optional[str] = None
    source_sequence: Optional[str] = None
    source_updated_at: Optional[datetime] = None
    ingested_at: datetime
    processing_status: str
    rejection_classification: Optional[str] = None
    payload: dict[str, Any]
