"""One-time first-admin setup for a fresh install.

A fresh install may already hold users (the dev staff seed, or accounts
imported before go-live), so "no users yet" cannot be the test for setup.
Setup is open until an admin exists or ``system_setup_state`` records that it
was completed, and it closes permanently once it has run: deactivating or
deleting every admin later does not reopen it.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import exists, select, text
from sqlalchemy.orm import Session

from app.crud.user import create_user, get_user_by_email
from app.db.session import admin_membership_exists_in_any_hospital
from app.models.enums import UserRole
from app.models.hospital import Hospital, UserHospitalMembership
from app.models.system_setup import SETUP_STATE_ID, SystemSetupState
from app.models.user import User
from app.schemas.user import UserCreate

# Serializes concurrent setup requests; any constant unique to this lock works.
SETUP_ADVISORY_LOCK_KEY = 0x4D43_0001
SETUP_COMPLETE_DETAIL = "Initial admin already exists"
EMAIL_TAKEN_DETAIL = "A user with this email already exists; choose a different email for the first admin"


def admin_exists(db: Session) -> bool:
    if db.scalar(select(exists().where(User.role == UserRole.admin))):
        return True
    # Memberships are tenant-scoped; the any-hospital check goes through a reviewed helper.
    return admin_membership_exists_in_any_hospital(db)


def setup_completed(db: Session) -> bool:
    return db.get(SystemSetupState, SETUP_STATE_ID) is not None


def setup_open(db: Session) -> bool:
    return not setup_completed(db) and not admin_exists(db)


def create_first_admin(db: Session, payload: UserCreate) -> tuple[User, Hospital | None]:
    """Create the first admin and close setup, in the caller's transaction."""
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": SETUP_ADVISORY_LOCK_KEY})
    if not setup_open(db):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=SETUP_COMPLETE_DETAIL)
    # Never promote an existing (for example seeded) account: its password may be known.
    if get_user_by_email(db, str(payload.email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=EMAIL_TAKEN_DETAIL)

    admin_payload = payload.model_copy(update={"role": UserRole.admin, "is_active": True})
    user = create_user(db, admin_payload)
    default_hospital = db.scalar(select(Hospital).order_by(Hospital.created_at.asc()).limit(1))
    if default_hospital:
        db.add(
            UserHospitalMembership(
                user_id=user.id,
                hospital_id=default_hospital.id,
                role=UserRole.admin,
                is_active=True,
                is_default=True,
            )
        )
    db.add(
        SystemSetupState(
            id=SETUP_STATE_ID,
            first_admin_completed_at=datetime.now(timezone.utc),
            first_admin_user_id=user.id,
        )
    )
    db.flush()
    db.refresh(user)
    return user, default_hospital
