from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import Session, selectinload

from app.models.user import User
from app.modules.ai_assistant.models import AIAssistantMessage, AIAssistantSession, AIAuditEvent, AISuggestion


class AIAssistantRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _session_options(self):
        return (
            selectinload(AIAssistantSession.requesting_user),
            selectinload(AIAssistantSession.patient),
            selectinload(AIAssistantSession.messages),
            selectinload(AIAssistantSession.suggestions).selectinload(AISuggestion.patient),
            selectinload(AIAssistantSession.suggestions).selectinload(AISuggestion.requesting_user),
        )

    def _suggestion_options(self):
        return (
            selectinload(AISuggestion.patient),
            selectinload(AISuggestion.requesting_user),
            selectinload(AISuggestion.accepted_by),
            selectinload(AISuggestion.rejected_by),
        )

    def _audit_options(self):
        return (
            selectinload(AIAuditEvent.actor),
            selectinload(AIAuditEvent.patient),
        )

    def get_session(self, session_id: UUID) -> Optional[AIAssistantSession]:
        return self.db.scalar(
            select(AIAssistantSession)
            .options(*self._session_options())
            .where(AIAssistantSession.id == session_id)
        )

    def list_sessions(
        self,
        *,
        skip: int,
        limit: int,
        current_user: User,
        manage_all: bool,
        patient_id: Optional[UUID] = None,
        module_context: Optional[str] = None,
        status_filter: Optional[str] = None,
    ) -> list[AIAssistantSession]:
        statement: Select = select(AIAssistantSession).options(*self._session_options())
        if not manage_all:
            statement = statement.where(AIAssistantSession.requesting_user_id == current_user.id)
        if patient_id:
            statement = statement.where(AIAssistantSession.patient_id == patient_id)
        if module_context:
            statement = statement.where(AIAssistantSession.module_context == module_context)
        if status_filter:
            statement = statement.where(AIAssistantSession.status == status_filter)
        return list(
            self.db.scalars(
                statement.order_by(AIAssistantSession.updated_at.desc())
                .offset(skip)
                .limit(limit)
            )
            .unique()
            .all()
        )

    def list_suggestions(
        self,
        *,
        skip: int,
        limit: int,
        current_user: User,
        manage_all: bool,
        patient_id: Optional[UUID] = None,
        module_context: Optional[str] = None,
        suggestion_type: Optional[str] = None,
        status_filter: Optional[str] = None,
    ) -> list[AISuggestion]:
        statement: Select = select(AISuggestion).options(*self._suggestion_options())
        if not manage_all:
            statement = statement.where(AISuggestion.requesting_user_id == current_user.id)
        if patient_id:
            statement = statement.where(AISuggestion.patient_id == patient_id)
        if module_context:
            statement = statement.where(AISuggestion.module_context == module_context)
        if suggestion_type:
            statement = statement.where(AISuggestion.suggestion_type == suggestion_type)
        if status_filter:
            statement = statement.where(AISuggestion.status == status_filter)
        return list(
            self.db.scalars(
                statement.order_by(AISuggestion.created_at.desc())
                .offset(skip)
                .limit(limit)
            )
            .unique()
            .all()
        )

    def get_suggestion(self, suggestion_id: UUID) -> Optional[AISuggestion]:
        return self.db.scalar(
            select(AISuggestion)
            .options(*self._suggestion_options())
            .where(AISuggestion.id == suggestion_id)
        )

    def list_audit_events(
        self,
        *,
        skip: int,
        limit: int,
        patient_id: Optional[UUID] = None,
        module_context: Optional[str] = None,
        action: Optional[str] = None,
        created_from: Optional[datetime] = None,
        created_to: Optional[datetime] = None,
    ) -> list[AIAuditEvent]:
        statement: Select = select(AIAuditEvent).options(*self._audit_options())
        if patient_id:
            statement = statement.where(AIAuditEvent.patient_id == patient_id)
        if module_context:
            statement = statement.where(AIAuditEvent.module_context == module_context)
        if action:
            statement = statement.where(AIAuditEvent.action == action)
        if created_from:
            statement = statement.where(AIAuditEvent.created_at >= created_from)
        if created_to:
            statement = statement.where(AIAuditEvent.created_at <= created_to)
        return list(
            self.db.scalars(
                statement.order_by(AIAuditEvent.created_at.desc())
                .offset(skip)
                .limit(limit)
            )
            .unique()
            .all()
        )

    def add_message(
        self,
        *,
        session_id: UUID,
        sender: str,
        content: str,
        is_ai_generated: bool,
        metadata_json: Optional[dict[str, object]] = None,
    ) -> AIAssistantMessage:
        message = AIAssistantMessage(
            session_id=session_id,
            sender=sender,
            content=content,
            is_ai_generated=is_ai_generated,
            metadata_json=metadata_json,
        )
        self.db.add(message)
        return message

    def add_audit_event(
        self,
        *,
        actor_id: Optional[UUID],
        action: str,
        module_context: str,
        session_id: Optional[UUID] = None,
        suggestion_id: Optional[UUID] = None,
        patient_id: Optional[UUID] = None,
        details: Optional[dict[str, object]] = None,
    ) -> AIAuditEvent:
        event = AIAuditEvent(
            actor_id=actor_id,
            session_id=session_id,
            suggestion_id=suggestion_id,
            patient_id=patient_id,
            module_context=module_context,
            action=action,
            details_json=details,
        )
        self.db.add(event)
        return event
