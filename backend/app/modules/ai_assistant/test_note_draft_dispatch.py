from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.modules.ai_assistant.schemas import AINoteDraftType
from app.modules.ai_assistant.service import AIAssistantService


def _service() -> AIAssistantService:
    return AIAssistantService.__new__(AIAssistantService)


def _patient() -> SimpleNamespace:
    return SimpleNamespace(
        first_name="Ada",
        last_name="Lovelace",
        medical_record_number="MRN-TEST-1",
        allergies=None,
    )


def test_every_declared_draft_type_has_an_explicit_branch() -> None:
    service = _service()
    for draft_type in AINoteDraftType:
        payload = SimpleNamespace(draft_type=draft_type, prompt="test prompt")
        title, body = service._compose_note_draft(payload, _patient(), {})
        assert title
        assert "AI-GENERATED DRAFT" in body


def test_unknown_draft_type_raises_422_instead_of_falling_through() -> None:
    service = _service()
    payload = SimpleNamespace(draft_type="not_a_real_draft_type", prompt="test prompt")
    with pytest.raises(HTTPException) as exc_info:
        service._compose_note_draft(payload, _patient(), {})
    assert exc_info.value.status_code == 422
    assert "Unsupported note draft type" in exc_info.value.detail
