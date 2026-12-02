from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import Permission
from app.models.user import User
from app.modules.ai_assistant.models import AIAssistantMessage, AIAssistantSession, AIAuditEvent, AISuggestion
from app.modules.ai_assistant.schemas import (
    AIAssistantMessageCreate,
    AIAssistantMessageRead,
    AIAssistantSessionCreate,
    AIAssistantSessionRead,
    AIAuditEventRead,
    AINoteDraftRequest,
    AIOperationalSummaryRequest,
    AISafetyRuleRead,
    AISessionStatus,
    AISuggestionDecision,
    AISuggestionRead,
    AISuggestionStatus,
)
from app.modules.ai_assistant.service import AIAssistantService
from app.modules.common.pagination import pagination_params

router = APIRouter(prefix="/ai-assistant", tags=["ai-assistant"])


@router.get("/safety-rules", response_model=list[AISafetyRuleRead])
def safety_rules(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.ai_view)),
) -> list[AISafetyRuleRead]:
    return AIAssistantService(db).safety_rules()


@router.get("/sessions", response_model=list[AIAssistantSessionRead])
def list_sessions(
    request: Request,
    pagination: tuple[int, int] = Depends(pagination_params),
    patient_id: Optional[UUID] = None,
    module_context: Optional[str] = None,
    status_filter: Optional[AISessionStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.ai_view)),
) -> list[AIAssistantSession]:
    skip, limit = pagination
    return AIAssistantService(db).list_sessions(
        current_user=current_user,
        request=request,
        skip=skip,
        limit=limit,
        patient_id=patient_id,
        module_context=module_context,
        status_filter=status_filter.value if status_filter else None,
    )


@router.post("/sessions", response_model=AIAssistantSessionRead, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: AIAssistantSessionCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.ai_use)),
) -> AIAssistantSession:
    return AIAssistantService(db).create_session(payload, current_user, request)


@router.get("/sessions/{session_id}", response_model=AIAssistantSessionRead)
def get_session(
    session_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.ai_view)),
) -> AIAssistantSession:
    return AIAssistantService(db).get_session(session_id, current_user, request)


@router.post("/sessions/{session_id}/messages", response_model=AIAssistantMessageRead, status_code=status.HTTP_201_CREATED)
def add_message(
    session_id: UUID,
    payload: AIAssistantMessageCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.ai_use)),
) -> AIAssistantMessage:
    return AIAssistantService(db).add_message(session_id, payload, current_user, request)


@router.get("/suggestions", response_model=list[AISuggestionRead])
def list_suggestions(
    request: Request,
    pagination: tuple[int, int] = Depends(pagination_params),
    patient_id: Optional[UUID] = None,
    module_context: Optional[str] = None,
    suggestion_type: Optional[str] = None,
    status_filter: Optional[AISuggestionStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.ai_view)),
) -> list[AISuggestion]:
    skip, limit = pagination
    return AIAssistantService(db).list_suggestions(
        current_user=current_user,
        request=request,
        skip=skip,
        limit=limit,
        patient_id=patient_id,
        module_context=module_context,
        suggestion_type=suggestion_type,
        status_filter=status_filter.value if status_filter else None,
    )


@router.post("/note-drafts", response_model=AISuggestionRead, status_code=status.HTTP_201_CREATED)
def generate_note_draft(
    payload: AINoteDraftRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.ai_use)),
) -> AISuggestion:
    return AIAssistantService(db).generate_note_draft(payload, current_user, request)


@router.post("/operational-summaries", response_model=AISuggestionRead, status_code=status.HTTP_201_CREATED)
def generate_operational_summary(
    payload: AIOperationalSummaryRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.ai_use)),
) -> AISuggestion:
    return AIAssistantService(db).generate_operational_summary(payload, current_user, request)


@router.post("/suggestions/{suggestion_id}/accept", response_model=AISuggestionRead)
def accept_suggestion(
    suggestion_id: UUID,
    payload: AISuggestionDecision,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.ai_use)),
) -> AISuggestion:
    return AIAssistantService(db).accept_suggestion(suggestion_id, payload, current_user, request)


@router.post("/suggestions/{suggestion_id}/reject", response_model=AISuggestionRead)
def reject_suggestion(
    suggestion_id: UUID,
    payload: AISuggestionDecision,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.ai_use)),
) -> AISuggestion:
    return AIAssistantService(db).reject_suggestion(suggestion_id, payload, current_user, request)


@router.get("/audit-events", response_model=list[AIAuditEventRead])
def list_audit_events(
    request: Request,
    pagination: tuple[int, int] = Depends(pagination_params),
    patient_id: Optional[UUID] = None,
    module_context: Optional[str] = None,
    action: Optional[str] = None,
    created_from: Optional[datetime] = None,
    created_to: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.ai_manage)),
) -> list[AIAuditEvent]:
    skip, limit = pagination
    return AIAssistantService(db).list_audit_events(
        current_user=current_user,
        request=request,
        skip=skip,
        limit=limit,
        patient_id=patient_id,
        module_context=module_context,
        action=action,
        created_from=created_from,
        created_to=created_to,
    )
