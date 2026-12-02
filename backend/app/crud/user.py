import secrets
from functools import lru_cache
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from app.core.security import get_password_hash, verify_password
from app.db.session import list_user_memberships_across_tenants
from app.models.hospital import UserHospitalMembership
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate


def get_user(db: Session, user_id: UUID) -> Optional[User]:
    return db.scalar(select(User).where(User.id == user_id))


def _apply_membership_view(user: User, membership: UserHospitalMembership) -> User:
    set_committed_value(user, "role", membership.role)
    set_committed_value(user, "is_active", membership.is_active)
    return user


def get_user_membership(
    db: Session,
    *,
    user_id: UUID,
    hospital_id: UUID,
) -> Optional[UserHospitalMembership]:
    return db.scalar(
        select(UserHospitalMembership).where(
            UserHospitalMembership.user_id == user_id,
            UserHospitalMembership.hospital_id == hospital_id,
        )
    )


def get_user_in_hospital(db: Session, *, user_id: UUID, hospital_id: UUID) -> Optional[User]:
    row = db.execute(
        select(User, UserHospitalMembership)
        .join(UserHospitalMembership, UserHospitalMembership.user_id == User.id)
        .where(
            User.id == user_id,
            UserHospitalMembership.hospital_id == hospital_id,
        )
    ).first()
    if row is None:
        return None
    return _apply_membership_view(row[0], row[1])


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.scalar(select(User).where(User.email == email.lower()))


def get_users(db: Session, skip: int = 0, limit: int = 100) -> list[User]:
    return list(db.scalars(select(User).offset(skip).limit(limit)).all())


def get_users_in_hospital(db: Session, *, hospital_id: UUID, skip: int = 0, limit: int = 100) -> list[User]:
    rows = db.execute(
        select(User, UserHospitalMembership)
            .join(UserHospitalMembership, UserHospitalMembership.user_id == User.id)
            .where(UserHospitalMembership.hospital_id == hospital_id)
            .order_by(User.full_name.asc(), User.email.asc())
            .offset(skip)
            .limit(limit)
    )
    return [_apply_membership_view(user, membership) for user, membership in rows.all()]


def create_user(
    db: Session,
    obj_in: UserCreate,
    *,
    hospital_id: Optional[UUID] = None,
    must_change_password: bool = False,
) -> User:
    user = User(
        email=str(obj_in.email).lower(),
        hashed_password=get_password_hash(obj_in.password),
        full_name=obj_in.full_name,
        role=obj_in.role,
        is_active=obj_in.is_active if hospital_id is None else True,
        must_change_password=must_change_password,
    )
    db.add(user)
    if hospital_id is not None:
        db.add(
            UserHospitalMembership(
                user=user,
                hospital_id=hospital_id,
                role=obj_in.role,
                is_active=obj_in.is_active,
                is_default=True,
            )
        )
    db.flush()
    db.refresh(user)
    if hospital_id is not None:
        membership = get_user_membership(db, user_id=user.id, hospital_id=hospital_id)
        if membership is not None:
            return _apply_membership_view(user, membership)
    return user


def add_user_hospital_membership(db: Session, *, user: User, obj_in: UserCreate, hospital_id: UUID) -> User:
    existing_memberships = list_user_memberships_across_tenants(db, user_id=user.id)
    is_default = not bool(existing_memberships)
    membership = UserHospitalMembership(
        user_id=user.id,
        hospital_id=hospital_id,
        role=obj_in.role,
        is_active=obj_in.is_active,
        is_default=is_default,
    )
    db.add(membership)
    db.flush()
    db.refresh(user)
    db.refresh(membership)
    return _apply_membership_view(user, membership)


def update_user(db: Session, user: User, obj_in: UserUpdate) -> User:
    update_data = obj_in.model_dump(exclude_unset=True)
    password = update_data.pop("password", None)
    if password:
        user.hashed_password = get_password_hash(password)
    for field, value in update_data.items():
        setattr(user, field, value)
    db.add(user)
    db.flush()
    db.refresh(user)
    return user


def update_user_membership(
    db: Session,
    *,
    user: User,
    membership: UserHospitalMembership,
    obj_in: UserUpdate,
) -> User:
    update_data = obj_in.model_dump(exclude_unset=True)
    password = update_data.pop("password", None)
    role = update_data.pop("role", None)
    is_active = update_data.pop("is_active", None)
    if password:
        # Account-management resets hand out a temporary password; the owner
        # changes their own through /auth/change-password instead.
        user.hashed_password = get_password_hash(password)
        user.must_change_password = True
    for field, value in update_data.items():
        setattr(user, field, value)
    if role is not None:
        membership.role = role
    if is_active is not None:
        membership.is_active = is_active
    db.add(user)
    db.add(membership)
    db.flush()
    db.refresh(user)
    db.refresh(membership)
    return _apply_membership_view(user, membership)


def change_own_password(db: Session, user: User, new_password: str) -> User:
    user.hashed_password = get_password_hash(new_password)
    user.must_change_password = False
    db.add(user)
    db.flush()
    db.refresh(user)
    return user


@lru_cache(maxsize=1)
def _dummy_password_hash() -> str:
    return get_password_hash(secrets.token_urlsafe(32))


def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
    user = get_user_by_email(db, email)
    if user is None:
        # Spend the same bcrypt time as a real check, so response time does not
        # reveal whether an account exists for this email.
        verify_password(password, _dummy_password_hash())
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user
