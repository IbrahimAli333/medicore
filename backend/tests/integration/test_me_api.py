from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.api.v1.endpoints import me as me_endpoint
from app.models.enums import UserRole


def test_me_hospitals_returns_membership_role_and_active_state(monkeypatch: pytest.MonkeyPatch) -> None:
    now = datetime.now(timezone.utc)
    expected_user_id = uuid4()
    hospital_id = uuid4()
    membership = SimpleNamespace(
        hospital_id=hospital_id,
        role=UserRole.nurse,
        is_default=True,
        is_active=False,
        hospital=SimpleNamespace(
            id=hospital_id,
            name="Inactive Membership Hospital",
            short_name="IMH",
            timezone="UTC",
            country="US",
            is_active=True,
            created_at=now,
            updated_at=now,
        ),
    )
    calls: list[bool] = []

    def fake_list_memberships(_db, *, user_id: object, active_only: bool = True):
        assert user_id == expected_user_id
        calls.append(active_only)
        return [membership]

    monkeypatch.setattr(me_endpoint, "list_user_hospital_memberships", fake_list_memberships)

    db = SimpleNamespace(scalars=lambda _statement: SimpleNamespace(all=lambda: []))
    hospitals = me_endpoint.list_my_hospitals(db=db, current_user=SimpleNamespace(id=expected_user_id))

    assert calls == [False]
    assert hospitals[0].id == hospital_id
    assert hospitals[0].role == UserRole.nurse
    assert hospitals[0].is_default is True
    assert hospitals[0].membership_is_active is False
    assert hospitals[0].assigned_modules == []
    assert hospitals[0].staff_care_setting is None
