from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.scripts import run_notification_outbox as worker


def test_retention_defaults_to_90_days_and_rejects_nonsense() -> None:
    assert Settings().LOGIN_FAILURE_RETENTION_DAYS == 90
    assert Settings(LOGIN_FAILURE_RETENTION_DAYS=30).LOGIN_FAILURE_RETENTION_DAYS == 30
    with pytest.raises(ValidationError):
        Settings(LOGIN_FAILURE_RETENTION_DAYS=0)


def test_worker_purges_at_most_once_per_interval(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []
    monkeypatch.setattr(worker, "purge_login_failures", lambda: calls.append(1) or 3)

    first = worker.purge_login_failures_if_due(None, interval=3600, now=100.0)
    skipped = worker.purge_login_failures_if_due(first, interval=3600, now=100.0 + 3599)
    again = worker.purge_login_failures_if_due(skipped, interval=3600, now=100.0 + 3600)

    assert (first, skipped, again) == (100.0, 100.0, 3700.0)
    assert len(calls) == 2


def test_worker_survives_a_failed_purge(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    def broken() -> int:
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(worker, "purge_login_failures", broken)

    assert worker.purge_login_failures_if_due(None, interval=3600, now=50.0) is None
    assert "login_failure_retention_purge_failed" in caplog.text


def test_worker_loop_runs_the_purge(monkeypatch: pytest.MonkeyPatch) -> None:
    purges: list[int] = []
    monkeypatch.setattr(worker, "run_once", lambda **_kwargs: 0)
    monkeypatch.setattr(worker, "purge_login_failures", lambda: purges.append(1) or 0)
    monkeypatch.setattr(worker.logging, "basicConfig", lambda **_kwargs: None)

    assert worker.main(["--once"]) == 0
    assert purges == [1]
