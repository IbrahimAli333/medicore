from __future__ import annotations

import inspect
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.modules.integrations.connector import ConnectorRecord, ReadOnlyConnector
from app.modules.integrations.models import IntegrationSyncRun
from app.modules.integrations.repository import IntegrationRepository
from app.modules.integrations.schemas import (
    CheckpointRead,
    ConnectionRead,
    CrosswalkRead,
    IntegrationConnectionCreate,
    StageRecordInput,
    StagedRejectionRead,
    SyncRunRead,
)
from app.modules.integrations.service import IntegrationService, sanitize_diagnostic
from app.modules.integrations.testing import InMemoryReadOnlyConnector


@pytest.mark.parametrize(
    "credential_value",
    [
        "Bearer synthetic-token-value",
        "api_key=synthetic-value",
        "header.payload.signature",
        "plain-unreferenced-value",
        "-----BEGIN " + "PRIVATE" + " KEY-----synthetic-----END " + "PRIVATE" + " KEY-----",
    ],
)
def test_connection_schema_rejects_credential_values(credential_value: str) -> None:
    with pytest.raises(ValidationError):
        IntegrationConnectionCreate(
            source_instance_id="promis-sandbox",
            credential_reference=credential_value,
        )


def test_connection_schema_accepts_only_opaque_lookup_reference() -> None:
    payload = IntegrationConnectionCreate(
        source_instance_id="promis-sandbox",
        credential_reference="ref:integrations/promis/sandbox",
    )

    assert payload.credential_reference == "ref:integrations/promis/sandbox"


@pytest.mark.parametrize("secret_field", ["api_key", "clientSecret", "authorization", "private-key"])
def test_staging_schema_rejects_nested_transport_secrets(secret_field: str) -> None:
    with pytest.raises(ValidationError, match="credential or authorization"):
        StageRecordInput(
            entity_type="patients",
            external_record_id="synthetic-patient-1",
            record_identity="synthetic-event-1",
            payload={"metadata": {secret_field: "synthetic-secret"}},
        )


def test_staging_schema_rejects_transport_secret_values_under_innocent_keys() -> None:
    with pytest.raises(ValidationError, match="credential or authorization values"):
        StageRecordInput(
            entity_type="patients",
            external_record_id="synthetic-patient-1",
            record_identity="synthetic-event-1",
            payload={"note": "Bearer synthetic-transport-token"},
        )


def test_diagnostics_redact_credentials_before_persistence_or_disclosure() -> None:
    sanitized = sanitize_diagnostic(
        "timeout Authorization: Bearer synthetic-bearer password=synthetic-password api_key=synthetic-key"
    )

    assert sanitized is not None
    assert "synthetic" not in sanitized
    assert sanitized.count("[REDACTED CREDENTIAL]") == 3


def test_admin_read_contracts_exclude_secrets_raw_payloads_and_source_identifiers() -> None:
    assert "credential_reference" not in ConnectionRead.model_fields
    assert "source_checkpoint" not in SyncRunRead.model_fields
    assert "cursor" not in CheckpointRead.model_fields
    assert "external_id" not in CrosswalkRead.model_fields
    assert "target_id" not in CrosswalkRead.model_fields
    assert "external_record_id" not in StagedRejectionRead.model_fields
    assert "payload" not in StagedRejectionRead.model_fields
    assert "payload_hash" not in StagedRejectionRead.model_fields


def test_connector_contract_has_extraction_capabilities_and_no_write_methods() -> None:
    expected = {
        "discover_capabilities",
        "extract_full",
        "extract_incremental",
        "record_identity",
        "test_health",
    }
    methods = {
        name
        for name, value in ReadOnlyConnector.__dict__.items()
        if callable(value) and not name.startswith("_")
    }

    assert methods == expected
    assert not methods.intersection({"create", "update", "delete", "void", "write", "push"})


def test_synthetic_connector_paginates_and_produces_deterministic_identity() -> None:
    first = ConnectorRecord(
        external_record_id="synthetic-1",
        payload={"synthetic": True},
        source_updated_at=datetime(2026, 8, 1, tzinfo=timezone.utc),
    )
    second = ConnectorRecord(external_record_id="synthetic-2", payload={"synthetic": True})
    connector = InMemoryReadOnlyConnector({"patients": [first, second]})

    page_one = connector.extract_full("patients", page_size=1)
    page_two = connector.extract_full("patients", page_token=page_one.next_page_token, page_size=1)

    assert page_one.records == (first,)
    assert page_two.records == (second,)
    assert page_two.next_page_token is None
    assert connector.record_identity("patients", first) == connector.record_identity("patients", first)
    assert connector.test_health().healthy is True


def test_integration_service_does_not_own_transaction_commit() -> None:
    source = inspect.getsource(IntegrationService)

    assert ".commit(" not in source


def test_sync_counter_updates_are_atomic_and_pending_gate_is_connection_scoped() -> None:
    service_source = inspect.getsource(IntegrationService)
    repository_source = inspect.getsource(IntegrationRepository)

    for counter_name in (
        "received_count",
        "accepted_count",
        "rejected_count",
        "duplicate_count",
        "reconciled_count",
    ):
        assert f".{counter_name} +=" not in service_source
    assert "update(IntegrationSyncRun)" in repository_source
    assert "IntegrationStagedRecord.source_connection_id == source_connection_id" in repository_source


def test_running_run_partial_unique_index_is_declared_on_the_model() -> None:
    running_index = next(
        index
        for index in IntegrationSyncRun.__table__.indexes
        if index.name == "uq_integration_sync_runs_hospital_source_running"
    )

    assert running_index.unique is True
    assert tuple(column.name for column in running_index.columns) == ("hospital_id", "source_connection_id")
    assert str(running_index.dialect_options["postgresql"]["where"]) == "state = 'running'"
