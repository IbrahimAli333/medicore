from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import app.db.base  # noqa: F401 - register SQLAlchemy relationships for isolated test runs.
from app.models.enums import UserRole
from app.models.hospital import UserHospitalMembership
from app.models.user import User
from app.modules.staff.models import StaffProfile
from app.modules.staff.repository import StaffRepository


class _ScalarResult:
    def __init__(self, rows=None) -> None:
        self._rows = rows or []

    def all(self):
        return self._rows


class _CaptureDb:
    def __init__(self) -> None:
        self.statement = None

    def scalars(self, statement):
        self.statement = statement
        return _ScalarResult()

    def scalar(self, statement):
        self.statement = statement
        return 0


def test_staff_role_filter_is_bound_to_staff_profile_hospital() -> None:
    db = _CaptureDb()

    StaffRepository(db).list(role="doctor")

    sql = str(db.statement.compile(compile_kwargs={"literal_binds": True}))
    assert "user_hospital_memberships.hospital_id = staff_profiles.hospital_id" in sql
    assert "user_hospital_memberships.is_active IS true" in sql


def test_staff_count_uses_same_role_filter_scope() -> None:
    db = _CaptureDb()

    StaffRepository(db).count(role="doctor")

    sql = str(db.statement.compile(compile_kwargs={"literal_binds": True}))
    assert "user_hospital_memberships.hospital_id = staff_profiles.hospital_id" in sql
    assert "user_hospital_memberships.is_active IS true" in sql


class _MembershipViewDb:
    def __init__(self, staff: StaffProfile, membership: UserHospitalMembership) -> None:
        self._staff = staff
        self._membership = membership
        self.statements = []

    def scalars(self, statement):
        self.statements.append(statement)
        if len(self.statements) == 1:
            return _ScalarResult([self._staff])
        return _ScalarResult([self._membership])


def test_staff_list_uses_hospital_membership_role_for_embedded_user() -> None:
    now = datetime.now(timezone.utc)
    hospital_id = uuid4()
    user_id = uuid4()
    user = User(
        id=user_id,
        email="scoped-staff@example.com",
        hashed_password="hashed",
        full_name="Scoped Staff",
        role=UserRole.admin,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    staff = StaffProfile(
        id=uuid4(),
        hospital_id=hospital_id,
        user_id=user_id,
        employee_id="EMP-SCOPED",
        status="active",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    staff.user = user
    membership = UserHospitalMembership(
        id=uuid4(),
        user_id=user_id,
        hospital_id=hospital_id,
        role=UserRole.nurse,
        is_active=False,
        is_default=True,
        created_at=now,
    )

    result = StaffRepository(_MembershipViewDb(staff, membership)).list()

    assert result[0].user.role == UserRole.nurse
    assert result[0].user.is_active is False
