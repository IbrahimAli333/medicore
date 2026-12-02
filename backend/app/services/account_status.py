"""Account activation that applies to sign-in, not just one hospital.

``users.is_active`` is checked at login and on every authenticated request, so
clearing it blocks the account everywhere. Deactivation also ends every
session of the account at once instead of waiting for tokens to expire.
"""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import Request
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.db.session import execute_tenant_bulk_dml
from app.models.hospital import UserHospitalMembership
from app.models.user import User
from app.services.audit import record_audit_log
from app.services.auth_sessions import revoke_other_auth_sessions

# Staff profile states that mean the person no longer works here.
DEACTIVATED_STAFF_STATUSES = frozenset({"suspended", "terminated"})


def staff_profile_is_deactivated(*, status: str, is_active: bool) -> bool:
    return not is_active or status in DEACTIVATED_STAFF_STATUSES


def set_account_active(
    db: Session,
    *,
    user_id: UUID,
    hospital_id: UUID,
    active: bool,
    actor_id: UUID,
    request: Optional[Request],
    source: str,
) -> int:
    """Set the account and its membership in ``hospital_id`` active or inactive.

    Returns how many sessions were ended. Uses UPDATE statements because the
    loaded ``User`` may carry a per-hospital view of ``is_active``.
    """
    db.execute(update(User).where(User.id == user_id).values(is_active=active))
    execute_tenant_bulk_dml(
        db,
        update(UserHospitalMembership)
        .where(
            UserHospitalMembership.user_id == user_id,
            UserHospitalMembership.hospital_id == hospital_id,
        )
        .values(is_active=active),
    )
    revoked = 0
    if not active:
        revoked = revoke_other_auth_sessions(db, user_id, keep_token_id=None, reason="account_deactivated")
    record_audit_log(
        db,
        actor_id=actor_id,
        hospital_id=hospital_id,
        action="reactivate_account" if active else "deactivate_account",
        entity_type="user",
        entity_id=user_id,
        request=request,
        details={"source": source, "sessions_revoked": revoked},
    )
    return revoked
