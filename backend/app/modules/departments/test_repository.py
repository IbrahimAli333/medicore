from __future__ import annotations

from app.modules.departments.repository import DepartmentRepository


class _CaptureDb:
    def __init__(self) -> None:
        self.statement = None

    def scalar(self, statement):
        self.statement = statement
        return 0


def test_department_count_uses_list_filters() -> None:
    db = _CaptureDb()

    DepartmentRepository(db).count(q="card", is_active=True)

    sql = str(db.statement.compile(compile_kwargs={"literal_binds": True}))
    assert "departments.is_deleted IS false" in sql
    assert "departments.is_active IS true" in sql
    assert "departments.name" in sql
    assert "%card%" in sql
