from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, Index, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.tenant import TenantScopedMixin


class AIAssistantSession(TenantScopedMixin, Base):
    __tablename__ = "ai_assistant_sessions"
    __table_args__ = (
        UniqueConstraint("hospital_id", "id", name="uq_ai_assistant_sessions_hospital_identity"),
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_tenant_ai_assistant_sessions_patient_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "requesting_user_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_ai_assistant_sessions_requesting_user_id",
        ),
        Index("ix_ai_sessions_user_created", "requesting_user_id", "created_at"),
        Index("ix_ai_sessions_patient_module", "patient_id", "module_context"),
        Index("ix_ai_sessions_status_updated", "status", "updated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    requesting_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    module_context: Mapped[str] = mapped_column(String(80), nullable=False, default="clinical", index=True)
    title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="active", index=True)
    safety_scope_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    requesting_user = relationship("User", foreign_keys=[requesting_user_id])
    patient = relationship("Patient", foreign_keys=[patient_id])
    messages = relationship(
        "AIAssistantMessage",
        back_populates="session",
        cascade="all, delete-orphan",
        foreign_keys="AIAssistantMessage.session_id",
    )
    suggestions = relationship("AISuggestion", back_populates="session", foreign_keys="AISuggestion.session_id")
    audit_events = relationship("AIAuditEvent", back_populates="session", foreign_keys="AIAuditEvent.session_id")


class AIAssistantMessage(TenantScopedMixin, Base):
    __tablename__ = "ai_assistant_messages"
    __table_args__ = (
        UniqueConstraint("hospital_id", "id", name="uq_ai_assistant_messages_hospital_identity"),
        ForeignKeyConstraint(
            ["hospital_id", "session_id"],
            ["ai_assistant_sessions.hospital_id", "ai_assistant_sessions.id"],
            name="fk_tenant_ai_assistant_messages_session_id",
        ),
        Index("ix_ai_messages_session_created", "session_id", "created_at"),
        Index("ix_ai_messages_sender_created", "sender", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_assistant_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sender: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_ai_generated: Mapped[bool] = mapped_column(nullable=False, default=False, index=True)
    metadata_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    session = relationship("AIAssistantSession", back_populates="messages", foreign_keys=[session_id])


class AISuggestion(TenantScopedMixin, Base):
    __tablename__ = "ai_suggestions"
    __table_args__ = (
        UniqueConstraint("hospital_id", "id", name="uq_ai_suggestions_hospital_identity"),
        ForeignKeyConstraint(
            ["hospital_id", "session_id"],
            ["ai_assistant_sessions.hospital_id", "ai_assistant_sessions.id"],
            name="fk_tenant_ai_suggestions_session_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "message_id"],
            ["ai_assistant_messages.hospital_id", "ai_assistant_messages.id"],
            name="fk_tenant_ai_suggestions_message_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_tenant_ai_suggestions_patient_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "requesting_user_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_ai_suggestions_requesting_user_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "accepted_by_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_ai_suggestions_accepted_by_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "rejected_by_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_ai_suggestions_rejected_by_id",
        ),
        Index("ix_ai_suggestions_user_status", "requesting_user_id", "status"),
        Index("ix_ai_suggestions_patient_type", "patient_id", "suggestion_type"),
        Index("ix_ai_suggestions_module_status", "module_context", "status"),
        Index("ix_ai_suggestions_created", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_assistant_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    message_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_assistant_messages.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    requesting_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    module_context: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    suggestion_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending", index=True)
    accepted_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    rejected_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    rejected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    review_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    safety_flags_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    source_context_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    session = relationship("AIAssistantSession", back_populates="suggestions", foreign_keys=[session_id])
    message = relationship("AIAssistantMessage", foreign_keys=[message_id])
    requesting_user = relationship("User", foreign_keys=[requesting_user_id])
    patient = relationship("Patient", foreign_keys=[patient_id])
    accepted_by = relationship("User", foreign_keys=[accepted_by_id])
    rejected_by = relationship("User", foreign_keys=[rejected_by_id])
    audit_events = relationship("AIAuditEvent", back_populates="suggestion", foreign_keys="AIAuditEvent.suggestion_id")


class AIAuditEvent(TenantScopedMixin, Base):
    __tablename__ = "ai_audit_events"
    __table_args__ = (
        UniqueConstraint("hospital_id", "id", name="uq_ai_audit_events_hospital_identity"),
        ForeignKeyConstraint(
            ["hospital_id", "actor_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_ai_audit_events_actor_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "session_id"],
            ["ai_assistant_sessions.hospital_id", "ai_assistant_sessions.id"],
            name="fk_tenant_ai_audit_events_session_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "suggestion_id"],
            ["ai_suggestions.hospital_id", "ai_suggestions.id"],
            name="fk_tenant_ai_audit_events_suggestion_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "patient_id"],
            ["patients.hospital_id", "patients.id"],
            name="fk_tenant_ai_audit_events_patient_id",
        ),
        Index("ix_ai_audit_events_action_created", "action", "created_at"),
        Index("ix_ai_audit_events_actor_created", "actor_id", "created_at"),
        Index("ix_ai_audit_events_session_created", "session_id", "created_at"),
        Index("ix_ai_audit_events_suggestion_created", "suggestion_id", "created_at"),
        Index("ix_ai_audit_events_patient_created", "patient_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_assistant_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    suggestion_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_suggestions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    patient_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    module_context: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    details_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    actor = relationship("User", foreign_keys=[actor_id])
    session = relationship("AIAssistantSession", back_populates="audit_events", foreign_keys=[session_id])
    suggestion = relationship("AISuggestion", back_populates="audit_events", foreign_keys=[suggestion_id])
    patient = relationship("Patient", foreign_keys=[patient_id])
