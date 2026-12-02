from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    func,
    select,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_priority_created", "priority", "created_at"),
        Index("ix_notifications_patient_created", "patient_id", "created_at"),
        Index("ix_notifications_module_created", "source_module", "created_at"),
        Index("ix_notifications_target_user_created", "target_user_id", "created_at"),
        Index("ix_notifications_target_department_created", "target_department_id", "created_at"),
        Index("ix_notifications_hospital_created", "hospital_id", "created_at"),
        Index(
            "ix_notifications_hospital_target_user_created",
            "hospital_id",
            "target_user_id",
            "created_at",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "target_user_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_notifications_target_user_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "created_by_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_notifications_created_by_id",
        ),
        UniqueConstraint("hospital_id", "dedupe_key", name="uq_notifications_hospital_dedupe_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    hospital_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("hospitals.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="info", index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="operational", index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    title_i18n: Mapped[Optional[dict[str, str]]] = mapped_column(JSONB, nullable=True)
    message_i18n: Mapped[Optional[dict[str, str]]] = mapped_column(JSONB, nullable=True)
    source_module: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    source_entity_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    source_entity_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    patient_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    target_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    target_staff_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staff_profiles.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    target_department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    target_roles: Mapped[Optional[list[str]]] = mapped_column(JSONB, nullable=True)
    broadcast: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    delivery_channels: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    dedupe_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    patient = relationship("Patient")
    hospital = relationship("Hospital")
    department = relationship("Department", foreign_keys=[department_id])
    target_department = relationship("Department", foreign_keys=[target_department_id])
    target_user = relationship("User", foreign_keys=[target_user_id])
    target_staff_profile = relationship("StaffProfile")
    created_by = relationship("User", foreign_keys=[created_by_id])
    states = relationship(
        "UserNotificationState",
        back_populates="notification",
        cascade="all, delete-orphan",
        foreign_keys="UserNotificationState.notification_id",
    )
    deliveries = relationship("NotificationDelivery", back_populates="notification", cascade="all, delete-orphan")


class UserNotificationState(Base):
    __tablename__ = "user_notification_states"
    __table_args__ = (
        UniqueConstraint("notification_id", "user_id", name="uq_user_notification_state_notification_user"),
        Index("ix_user_notification_states_user_read", "user_id", "read_at"),
        Index("ix_user_notification_states_user_archived", "user_id", "archived_at"),
        Index("ix_user_notification_states_user_dismissed", "user_id", "dismissed_at"),
        Index("ix_user_notification_states_hospital_user_read", "hospital_id", "user_id", "read_at"),
        Index("ix_user_notification_states_hospital_user_archived", "hospital_id", "user_id", "archived_at"),
        Index("ix_user_notification_states_hospital_user_dismissed", "hospital_id", "user_id", "dismissed_at"),
        Index("ix_user_notification_states_hospital_notification", "hospital_id", "notification_id"),
        ForeignKeyConstraint(
            ["hospital_id", "notification_id"],
            ["notifications.hospital_id", "notifications.id"],
            name="fk_tenant_user_notification_states_notification_id",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "user_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_user_notification_states_user_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    hospital_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("hospitals.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    notification_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("notifications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    dismissed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    hospital = relationship("Hospital")
    notification = relationship("Notification", back_populates="states", foreign_keys=[notification_id])
    user = relationship("User")


@event.listens_for(UserNotificationState, "before_insert")
def _populate_user_notification_state_hospital_id(_mapper, connection, target: UserNotificationState) -> None:
    if target.hospital_id is not None or target.notification_id is None:
        return
    target.hospital_id = connection.scalar(
        select(Notification.hospital_id).where(Notification.id == target.notification_id)
    )


class NotificationDelivery(Base):
    __tablename__ = "notification_deliveries"
    __table_args__ = (
        Index("ix_notification_deliveries_notification_channel", "notification_id", "channel"),
        Index("ix_notification_deliveries_channel_status", "channel", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    notification_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("notifications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    channel: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="queued", index=True)
    destination: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    provider_message_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    attempted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    notification = relationship("Notification", back_populates="deliveries")


class NotificationOutbox(Base):
    __tablename__ = "notification_outbox"
    __table_args__ = (
        Index("ix_notification_outbox_status_next_attempt", "status", "next_attempt_at"),
        Index("ix_notification_outbox_hospital_status", "hospital_id", "status"),
        Index(
            "ix_notification_outbox_hospital_status_next_attempt_created",
            "hospital_id",
            "status",
            "next_attempt_at",
            "created_at",
        ),
        Index("ix_notification_outbox_locked", "locked_at", "locked_by"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    hospital_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("hospitals.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    notification_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("notifications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    delivery_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("notification_deliveries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="queued", index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    locked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    locked_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    provider_message_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    hospital = relationship("Hospital")
    notification = relationship("Notification")
    delivery = relationship("NotificationDelivery")


class ActivityEvent(Base):
    __tablename__ = "activity_events"
    __table_args__ = (
        Index("ix_activity_events_module_created", "source_module", "created_at"),
        Index("ix_activity_events_patient_created", "patient_id", "created_at"),
        Index("ix_activity_events_department_created", "department_id", "created_at"),
        Index("ix_activity_events_priority_created", "priority", "created_at"),
        Index("ix_activity_events_hospital_created", "hospital_id", "created_at"),
        Index(
            "ix_activity_events_hospital_module_created",
            "hospital_id",
            "source_module",
            "created_at",
        ),
        Index(
            "ix_activity_events_hospital_entity_created",
            "hospital_id",
            "source_entity_type",
            "source_entity_id",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    hospital_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("hospitals.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="info", index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="operational", index=True)
    source_module: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    source_entity_type: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    source_entity_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    title_i18n: Mapped[Optional[dict[str, str]]] = mapped_column(JSONB, nullable=True)
    description_i18n: Mapped[Optional[dict[str, str]]] = mapped_column(JSONB, nullable=True)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    patient_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    actor = relationship("User", foreign_keys=[actor_id])
    hospital = relationship("Hospital")
    patient = relationship("Patient")
    department = relationship("Department")
