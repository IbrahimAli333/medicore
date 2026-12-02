from typing import Any, Optional, Union
from uuid import UUID

from fastapi import Request
from sqlalchemy.orm import Session

from app.db.session import get_session_tenant, system_session
from app.models.audit_log import AuditLog

SYSTEM_AUDIT_ACTIONS = frozenset(
    {
        "login_failure",
        "login_success",
        "logout",
        "bootstrap_admin",
        "access_denied",
        "password_change",
        "password_change_failure",
    }
)
SYSTEM_AUDIT_ENTITY_TYPES = frozenset({"auth", "access_control", "hospital"})


def record_audit_log(
    db: Session,
    *,
    actor_id: Optional[UUID],
    hospital_id: Optional[UUID] = None,
    action: str,
    entity_type: str,
    entity_id: Optional[Union[str, UUID]] = None,
    request: Optional[Request] = None,
    details: Optional[dict[str, Any]] = None,
) -> AuditLog:
    resolved_hospital_id = hospital_id or get_session_tenant(db)
    if (
        resolved_hospital_id is None
        and action not in SYSTEM_AUDIT_ACTIONS
        and entity_type not in SYSTEM_AUDIT_ENTITY_TYPES
    ):
        raise ValueError("hospital_id is required for tenant audit events")

    audit_log = AuditLog(
        hospital_id=resolved_hospital_id,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id else None,
        ip_address=request.client.host if request and request.client else None,
        user_agent=request.headers.get("user-agent") if request else None,
        details=details,
    )
    db.add(audit_log)
    db.flush()
    db.refresh(audit_log)
    return audit_log


def record_durable_audit_log(
    *,
    actor_id: Optional[UUID],
    hospital_id: Optional[UUID] = None,
    action: str,
    entity_type: str,
    entity_id: Optional[Union[str, UUID]] = None,
    request: Optional[Request] = None,
    details: Optional[dict[str, Any]] = None,
) -> None:
    """Write a single audit row in its own transaction for events that must survive caller rollback."""
    with system_session() as audit_db:
        try:
            record_audit_log(
                audit_db,
                actor_id=actor_id,
                hospital_id=hospital_id,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                request=request,
                details=details,
            )
            audit_db.commit()
        except Exception:
            audit_db.rollback()
            raise
