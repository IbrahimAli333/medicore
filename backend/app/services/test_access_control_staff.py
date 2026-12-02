from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import app.db.base  # noqa: F401 - register SQLAlchemy models for isolated tests.
from app.db.session import set_session_tenant
from app.models.enums import UserRole
from app.models.user import User
from app.services.access_control import get_active_staff_profile_for_user


class _CaptureDb:
    def __init__(self, user: User) -> None:
        self.info = {}
        self.user = user
        self.statement = None
        self.scalar_called = False

    def get(self, model, object_id):
        if model is User and object_id == self.user.id:
            return self.user
        return None

    def scalar(self, statement):
        self.scalar_called = True
        self.statement = statement
        return object()


def _user(role: UserRole) -> User:
    now = datetime.now(timezone.utc)
    return User(
        id=uuid4(),
        email="doctor@example.com",
        hashed_password="hashed",
        full_name="Scoped Doctor",
        role=role,
        is_active=True,
        created_at=now,
        updated_at=now,
    )


def test_active_staff_user_lookup_is_bound_to_active_hospital_membership() -> None:
    db = _CaptureDb(_user(UserRole.doctor))
    set_session_tenant(db, uuid4())

    get_active_staff_profile_for_user(db, db.user.id, roles={UserRole.doctor})

    sql = str(db.statement.compile(compile_kwargs={"literal_binds": False}))
    assert "user_hospital_memberships.hospital_id = staff_profiles.hospital_id" in sql
    assert "staff_profiles.status = :status_1" in sql
    assert "staff_profiles.is_active IS true" in sql
    assert "user_hospital_memberships.is_active IS true" in sql
    assert "user_hospital_memberships.role IN" in sql


def test_active_staff_user_lookup_rejects_wrong_global_role_without_tenant() -> None:
    db = _CaptureDb(_user(UserRole.nurse))

    result = get_active_staff_profile_for_user(db, db.user.id, roles={UserRole.doctor})

    assert result is None
    assert db.scalar_called is False
