from __future__ import annotations

from app.modules.appointments.repository import AppointmentRepository


class _ExecuteResult:
    def all(self):
        return []


class _CaptureDb:
    info: dict[str, object]

    def __init__(self) -> None:
        self.info = {}
        self.statement = None

    def execute(self, statement):
        self.statement = statement
        return _ExecuteResult()


def test_scheduling_provider_role_join_is_bound_to_staff_profile_hospital() -> None:
    db = _CaptureDb()

    AppointmentRepository(db).list_scheduling_providers()

    sql = str(db.statement.compile(compile_kwargs={"literal_binds": True}))
    assert "user_hospital_memberships.hospital_id = staff_profiles.hospital_id" in sql
    assert "user_hospital_memberships.is_active IS true" in sql
