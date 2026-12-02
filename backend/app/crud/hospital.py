from __future__ import annotations

from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.hospital import Hospital, UserHospitalMembership


def get_hospital(db: Session, hospital_id: UUID) -> Optional[Hospital]:
    return db.get(Hospital, hospital_id)


def get_user_hospital_membership(
    db: Session,
    *,
    user_id: UUID,
    hospital_id: UUID,
) -> Optional[UserHospitalMembership]:
    return db.scalar(
        select(UserHospitalMembership)
        .options(selectinload(UserHospitalMembership.hospital))
        .join(Hospital)
        .where(
            UserHospitalMembership.user_id == user_id,
            UserHospitalMembership.hospital_id == hospital_id,
            UserHospitalMembership.is_active.is_(True),
            Hospital.is_active.is_(True),
        )
    )


def list_user_hospital_memberships(
    db: Session,
    *,
    user_id: UUID,
    active_only: bool = True,
) -> list[UserHospitalMembership]:
    statement = (
        select(UserHospitalMembership)
        .options(selectinload(UserHospitalMembership.hospital))
        .join(Hospital)
        .where(UserHospitalMembership.user_id == user_id)
    )
    if active_only:
        statement = statement.where(
            UserHospitalMembership.is_active.is_(True),
            Hospital.is_active.is_(True),
        )
    statement = statement.order_by(UserHospitalMembership.is_default.desc(), Hospital.name.asc())
    return list(
        db.scalars(statement).all()
    )
