from __future__ import annotations

import asyncio
from contextlib import contextmanager
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

import app.db.base  # noqa: F401 - register every model so User/Patient relationships resolve when run alone.

from app.models.enums import UserRole
from app.models.hospital import Hospital
from app.models.user import User
from app.modules.notifications import router as notifications_router


def _user(role: UserRole = UserRole.admin) -> User:
    now = datetime.now(timezone.utc)
    return User(
        id=uuid4(),
        email=f"{role.value}-{uuid4()}@example.com",
        hashed_password="hashed",
        full_name="Stream User",
        role=role,
        is_active=True,
        created_at=now,
        updated_at=now,
    )


def _hospital() -> Hospital:
    return Hospital(
        id=uuid4(),
        name="Stream Hospital",
        short_name="Stream",
        timezone="UTC",
        country="US",
        is_active=True,
    )


async def _assert_stream_closes_after_connect(response) -> None:
    iterator = response.body_iterator
    assert await iterator.__anext__() == ": connected\n\n"
    with pytest.raises(StopAsyncIteration):
        await asyncio.wait_for(iterator.__anext__(), timeout=0.5)


@pytest.mark.parametrize("change", ["role", "removed"])
def test_notification_stream_closes_when_membership_changes(monkeypatch: pytest.MonkeyPatch, change: str) -> None:
    user = _user()
    hospital = _hospital()
    state = {"slept": False}
    polls: list[UserRole] = []

    class FakeAccessDb:
        def scalar(self, _statement):
            if not state["slept"]:
                return SimpleNamespace(role=UserRole.admin, is_active=True, hospital_id=hospital.id)
            if change == "role":
                return SimpleNamespace(role=UserRole.receptionist, is_active=True, hospital_id=hospital.id)
            return None

    class FakeStreamDb:
        def get(self, _model, user_id):
            return user if user_id == user.id else None

    class FakeNotificationService:
        def __init__(self, _db) -> None:
            pass

        def stream_events(self, *, current_user, hospital_id, created_after):
            polls.append(current_user.role)
            return []

    @contextmanager
    def fake_system_session():
        yield FakeAccessDb()

    @contextmanager
    def fake_tenant_session(_hospital_id, *, role, is_active):
        user.role = role
        yield FakeStreamDb()

    async def fake_sleep(_seconds: int) -> None:
        state["slept"] = True

    monkeypatch.setattr(notifications_router, "system_session", fake_system_session)
    monkeypatch.setattr(notifications_router, "tenant_session", fake_tenant_session)
    monkeypatch.setattr(notifications_router, "NotificationService", FakeNotificationService)
    monkeypatch.setattr(notifications_router.asyncio, "sleep", fake_sleep)

    response = asyncio.run(notifications_router.stream_events(current_hospital=hospital, current_user=user))

    asyncio.run(_assert_stream_closes_after_connect(response))
    assert polls == [UserRole.admin]
