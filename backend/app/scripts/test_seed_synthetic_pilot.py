from __future__ import annotations

import pytest

from app.core.config import settings
from app.scripts.seed_synthetic_pilot import (
    APPOINTMENT_COUNT,
    FIRST_NAMES,
    LAST_NAMES,
    PATIENT_COUNT,
    SYNTHETIC_MARKER,
    refresh_synthetic_pilot_waits,
    seed_synthetic_pilot,
    synthetic_request,
)


def test_synthetic_seed_definitions_are_stable_and_obviously_fictional() -> None:
    assert SYNTHETIC_MARKER == "SYNTHETIC_PILOT_V1"
    assert PATIENT_COUNT >= APPOINTMENT_COUNT
    assert len(set(FIRST_NAMES)) == len(FIRST_NAMES)
    assert len(set(LAST_NAMES)) == len(LAST_NAMES)

    request = synthetic_request()
    assert request.client is not None
    assert request.client.host == "127.0.0.1"
    assert request.headers["user-agent"] == "hospital-system-synthetic-pilot-seed/1"


def test_synthetic_seed_refuses_production_before_database_access(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")

    with pytest.raises(RuntimeError, match="dev-only"):
        seed_synthetic_pilot()

    with pytest.raises(RuntimeError, match="dev-only"):
        refresh_synthetic_pilot_waits()
