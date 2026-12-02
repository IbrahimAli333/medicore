import app.db.base  # noqa: F401  — registers the full model graph first
from app.modules.emergency.models import (
    DEFAULT_ESCALATION_MINUTES,
    DEFAULT_TARGET_PROVIDER_MINUTES,
    DEFAULT_TARGET_TRIAGE_MINUTES,
    EDAcuityLevel,
)


def test_acuity_column_defaults_match_shared_constants() -> None:
    """Model defaults and the no-acuity repository fallbacks must not drift."""
    columns = EDAcuityLevel.__table__.columns
    assert columns["target_triage_minutes"].default.arg == DEFAULT_TARGET_TRIAGE_MINUTES
    assert columns["target_provider_minutes"].default.arg == DEFAULT_TARGET_PROVIDER_MINUTES
    assert columns["escalation_minutes"].default.arg == DEFAULT_ESCALATION_MINUTES


def test_repository_fallbacks_use_shared_constants() -> None:
    import inspect

    from app.modules.emergency import repository

    source = inspect.getsource(repository)
    assert "if acuity else DEFAULT_TARGET_TRIAGE_MINUTES" in source
    assert "if acuity else DEFAULT_TARGET_PROVIDER_MINUTES" in source
    assert "if acuity else DEFAULT_ESCALATION_MINUTES" in source
    # No stray numeric fallbacks left behind.
    assert "if acuity else 15" not in source
    assert "if acuity else 90" not in source
    assert "if acuity else 120" not in source
