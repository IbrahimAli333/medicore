from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import UserRole


class NotificationPriority(str, Enum):
    info = "info"
    warning = "warning"
    critical = "critical"


class NotificationChannel(str, Enum):
    in_app = "in_app"
    email = "email"
    sms = "sms"
    push = "push"
    pager = "pager"


class NotificationDeliveryStatus(str, Enum):
    queued = "queued"
    processing = "processing"
    delivered = "delivered"
    failed = "failed"
    skipped = "skipped"
    dead_letter = "dead_letter"


class NotificationStateAction(str, Enum):
    read = "read"
    unread = "unread"
    dismiss = "dismiss"
    archive = "archive"


class LocalizedText(BaseModel):
    en: str = Field(min_length=1, max_length=500)
    az: str = Field(min_length=1, max_length=500)
    ru: str = Field(min_length=1, max_length=500)


class NotificationCreate(BaseModel):
    event_type: str = Field(min_length=1, max_length=120)
    priority: NotificationPriority = NotificationPriority.info
    category: str = Field(default="operational", min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=255)
    message: str = Field(min_length=1)
    title_i18n: Optional[LocalizedText] = None
    message_i18n: Optional[LocalizedText] = None
    source_module: Optional[str] = Field(default=None, max_length=80)
    source_entity_type: Optional[str] = Field(default=None, max_length=120)
    source_entity_id: Optional[str] = Field(default=None, max_length=120)
    patient_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    target_user_id: Optional[UUID] = None
    target_staff_profile_id: Optional[UUID] = None
    target_department_id: Optional[UUID] = None
    target_roles: list[UserRole] = Field(default_factory=list)
    broadcast: bool = False
    delivery_channels: list[NotificationChannel] = Field(default_factory=lambda: [NotificationChannel.in_app])
    dedupe_key: Optional[str] = Field(default=None, max_length=255)
    metadata_json: Optional[dict[str, Any]] = None
    expires_at: Optional[datetime] = None

    @model_validator(mode="after")
    def validate_target(self) -> "NotificationCreate":
        has_target = any(
            [
                self.broadcast,
                self.target_user_id,
                self.target_staff_profile_id,
                self.target_department_id,
                self.target_roles,
            ]
        )
        if not has_target:
            raise ValueError("At least one target or broadcast=true is required")
        return self


class ActivityEventCreate(BaseModel):
    event_type: str = Field(min_length=1, max_length=120)
    priority: NotificationPriority = NotificationPriority.info
    category: str = Field(default="operational", min_length=1, max_length=80)
    source_module: str = Field(min_length=1, max_length=80)
    source_entity_type: Optional[str] = Field(default=None, max_length=120)
    source_entity_id: Optional[str] = Field(default=None, max_length=120)
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    title_i18n: Optional[LocalizedText] = None
    description_i18n: Optional[LocalizedText] = None
    actor_id: Optional[UUID] = None
    patient_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    metadata_json: Optional[dict[str, Any]] = None


class NotificationDeliveryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    channel: str
    status: str
    destination: Optional[str] = None
    provider_message_id: Optional[str] = None
    error: Optional[str] = None
    attempted_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    created_at: datetime


class NotificationRead(BaseModel):
    id: UUID
    hospital_id: UUID
    event_type: str
    priority: NotificationPriority
    category: str
    title: str
    message: str
    title_i18n: Optional[dict[str, str]] = None
    message_i18n: Optional[dict[str, str]] = None
    source_module: Optional[str] = None
    source_entity_type: Optional[str] = None
    source_entity_id: Optional[str] = None
    patient_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    target_user_id: Optional[UUID] = None
    target_staff_profile_id: Optional[UUID] = None
    target_department_id: Optional[UUID] = None
    target_roles: list[str] = Field(default_factory=list)
    broadcast: bool
    delivery_channels: list[str] = Field(default_factory=list)
    metadata_json: Optional[dict[str, Any]] = None
    expires_at: Optional[datetime] = None
    created_by_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    read_at: Optional[datetime] = None
    dismissed_at: Optional[datetime] = None
    archived_at: Optional[datetime] = None
    is_read: bool = False
    is_dismissed: bool = False
    is_archived: bool = False
    deliveries: list[NotificationDeliveryRead] = Field(default_factory=list)


class NotificationUnreadCount(BaseModel):
    unread: int
    critical: int


class NotificationBulkUpdate(BaseModel):
    notification_ids: list[UUID] = Field(default_factory=list)
    priority: Optional[NotificationPriority] = None
    source_module: Optional[str] = Field(default=None, max_length=80)
    patient_id: Optional[UUID] = None


class ActivityEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    hospital_id: UUID
    event_type: str
    priority: NotificationPriority
    category: str
    source_module: str
    source_entity_type: Optional[str] = None
    source_entity_id: Optional[str] = None
    title: str
    description: str
    title_i18n: Optional[dict[str, str]] = None
    description_i18n: Optional[dict[str, str]] = None
    actor_id: Optional[UUID] = None
    patient_id: Optional[UUID] = None
    department_id: Optional[UUID] = None
    metadata_json: Optional[dict[str, Any]] = None
    created_at: datetime


class NotificationOutboxRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    hospital_id: UUID
    notification_id: UUID
    delivery_id: UUID
    event_type: str
    channel: str
    status: NotificationDeliveryStatus
    payload: dict[str, Any]
    attempts: int
    max_attempts: int
    next_attempt_at: datetime
    locked_at: Optional[datetime] = None
    locked_by: Optional[str] = None
    provider_message_id: Optional[str] = None
    error: Optional[str] = None
    delivered_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
