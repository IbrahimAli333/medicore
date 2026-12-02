from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api import deps as deps_module
from app.db.session import get_db
from app.main import app
from app.models.enums import UserRole
from app.models.hospital import Hospital
from app.models.user import User
from app.modules.visits.repository import VisitRepository
from app.modules.visits.service import VisitService


class DummySession:
    info: dict[str, object]

    def __init__(self) -> None:
        self.info = {}


class RecordingScalars:
    def all(self) -> list[object]:
        return []


class RecordingSession:
    statement: object | None

    def __init__(self) -> None:
        self.statement = None

    def scalars(self, statement) -> RecordingScalars:
        self.statement = statement
        return RecordingScalars()


def _test_hospital() -> Hospital:
    return Hospital(
        id=uuid4(),
        name="Test Hospital",
        short_name="Test",
        timezone="UTC",
        country="US",
        is_active=True,
    )


def _test_user(role: UserRole = UserRole.admin) -> User:
    now = datetime.now(timezone.utc)
    return User(
        id=uuid4(),
        email=f"{role.value}-{uuid4()}@example.com",
        hashed_password="hashed",
        full_name=f"{role.value} user",
        role=role,
        is_active=True,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def visit_route_overrides():
    session = DummySession()
    hospital = _test_hospital()
    user = _test_user()
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[deps_module.get_current_user] = lambda: user
    app.dependency_overrides[deps_module.get_current_hospital] = lambda: hospital
    yield
    app.dependency_overrides.clear()


def test_visit_list_route_accepts_repeated_status_params(
    visit_route_overrides,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_list_visits(self, **kwargs):
        captured.update(kwargs)
        return []

    monkeypatch.setattr(VisitService, "list_visits", fake_list_visits)

    response = TestClient(app).get(
        "/api/v1/visits",
        params=[("status", "checked_in"), ("status", "triaged")],
    )

    assert response.status_code == 200
    assert captured["status_filter"] == ["checked_in", "triaged"]


def test_visit_repository_filters_multiple_statuses_with_in_predicate() -> None:
    session = RecordingSession()

    VisitRepository(session).list(status=["checked_in", "triaged"])

    assert session.statement is not None
    compiled = str(session.statement.compile(compile_kwargs={"literal_binds": True}))
    assert "visits.status IN ('checked_in', 'triaged')" in compiled
