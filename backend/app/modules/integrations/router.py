from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.db.session import get_db
from app.models.enums import Permission
from app.models.user import User
from app.modules.integrations.schemas import (
    CheckpointRead,
    ConnectionHealthRead,
    ConnectionRead,
    ConnectionState,
    ConnectionStateUpdate,
    CrosswalkRead,
    CrosswalkState,
    IntegrationConnectionCreate,
    ProcessingStatus,
    ReconciliationRead,
    ResolutionState,
    StagedRecordRead,
    StagedRejectionRead,
    SyncRunRead,
    SyncState,
)
from app.modules.integrations.service import IntegrationService

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("/sources", response_model=list[ConnectionRead])
def list_sources(
    state_filter: Optional[ConnectionState] = Query(default=None, alias="state"),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.admin_settings_view)),
):
    return IntegrationService(db).list_connections(
        state=state_filter.value if state_filter else None,
        limit=limit,
    )


@router.get("/sync-runs", response_model=list[SyncRunRead])
def list_sync_runs(
    source_connection_id: Optional[UUID] = None,
    state_filter: Optional[SyncState] = Query(default=None, alias="state"),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.admin_settings_view)),
):
    return IntegrationService(db).list_runs(
        source_connection_id=source_connection_id,
        state=state_filter.value if state_filter else None,
        limit=limit,
    )


@router.get("/checkpoints", response_model=list[CheckpointRead])
def list_checkpoints(
    source_connection_id: Optional[UUID] = None,
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.admin_settings_view)),
):
    return IntegrationService(db).list_checkpoints(source_connection_id=source_connection_id, limit=limit)


@router.get("/crosswalks", response_model=list[CrosswalkRead])
def list_crosswalks(
    source_connection_id: Optional[UUID] = None,
    entity_type: Optional[str] = Query(default=None, pattern=r"^[a-z][a-z0-9_.-]{0,99}$"),
    state_filter: Optional[CrosswalkState] = Query(default=None, alias="state"),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.admin_settings_view)),
):
    return IntegrationService(db).list_crosswalks(
        source_connection_id=source_connection_id,
        entity_type=entity_type,
        state=state_filter.value if state_filter else None,
        limit=limit,
    )


@router.get("/reconciliations", response_model=list[ReconciliationRead])
def list_reconciliations(
    source_connection_id: Optional[UUID] = None,
    entity_type: Optional[str] = Query(default=None, pattern=r"^[a-z][a-z0-9_.-]{0,99}$"),
    state_filter: Optional[ResolutionState] = Query(default=None, alias="state"),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.admin_settings_view)),
):
    return IntegrationService(db).list_reconciliations(
        source_connection_id=source_connection_id,
        entity_type=entity_type,
        resolution_state=state_filter.value if state_filter else None,
        limit=limit,
    )


@router.get("/rejections", response_model=list[StagedRejectionRead])
def list_rejections(
    source_connection_id: Optional[UUID] = None,
    entity_type: Optional[str] = Query(default=None, pattern=r"^[a-z][a-z0-9_.-]{0,99}$"),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.admin_settings_view)),
):
    return IntegrationService(db).list_rejections(
        source_connection_id=source_connection_id,
        entity_type=entity_type,
        limit=limit,
    )


# --------------------------------------------------------------------------- source management


@router.post("/sources", response_model=ConnectionRead, status_code=status.HTTP_201_CREATED)
def create_source(
    payload: IntegrationConnectionCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.admin_settings_manage)),
):
    return IntegrationService(db).create_connection(payload, actor_id=current_user.id, request=request)


@router.post("/sources/{source_id}/state", response_model=ConnectionRead)
def update_source_state(
    source_id: UUID,
    payload: ConnectionStateUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.admin_settings_manage)),
):
    return IntegrationService(db).set_connection_state(
        source_id, payload.state, actor_id=current_user.id, request=request
    )


@router.get("/sources/{source_id}/records", response_model=list[StagedRecordRead])
def list_source_records(
    source_id: UUID,
    entity_type: Optional[str] = Query(default=None, pattern=r"^[a-z][a-z0-9_.-]{0,99}$"),
    status_filter: Optional[ProcessingStatus] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.admin_settings_manage)),
):
    """Inspect what the source sent (normalized payload included)."""
    service = IntegrationService(db)
    if service.repository.get_connection(source_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration source not found")
    return service.repository.list_staged_records(
        source_connection_id=source_id,
        entity_type=entity_type,
        processing_status=status_filter.value if status_filter else None,
        limit=limit,
        offset=offset,
    )
