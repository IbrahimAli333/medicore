from __future__ import annotations

import inspect
import textwrap
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException, status
from pydantic import ValidationError

import app.db.base  # noqa: F401 - register SQLAlchemy relationships for isolated test runs.
from app.modules.insurance.models import InsuranceClaim
from app.modules.insurance.schemas import (
    AuthorizationStatus,
    InsuranceAuditEventRead,
    InsuranceAuthorizationCreate,
    InsuranceAuthorizationUpdate,
    InsuranceAuthorizationRead,
    InsuranceClaimCreate,
    InsuranceClaimRead,
    InsuranceClaimUpdate,
    PatientInsurancePolicyCreate,
    PatientInsurancePolicyUpdate,
)
from app.modules.insurance.router import create_claim, submit_claim, update_claim, update_claim_status
from app.modules.insurance.service import InsuranceService


def _route_source(target: object) -> str:
    return textwrap.dedent(inspect.getsource(target))


def _policy_payload(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "patient_id": uuid4(),
        "provider_id": uuid4(),
        "plan_name": "Gold HMO",
        "policy_number": "POL-100",
        "coverage_start": date(2026, 1, 1),
        "coverage_end": date(2026, 12, 31),
    }
    data.update(overrides)
    return data


def _claim_payload(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "patient_id": uuid4(),
        "policy_id": uuid4(),
        "billed_amount": Decimal("100.00"),
        "allowed_amount": Decimal("80.00"),
        "payer_paid_amount": Decimal("40.00"),
        "patient_responsibility_amount": Decimal("50.00"),
        "deductible_amount": Decimal("0.00"),
        "copay_amount": Decimal("0.00"),
        "coinsurance_amount": Decimal("0.00"),
    }
    data.update(overrides)
    return data


def _authorization_payload(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "policy_id": uuid4(),
        "patient_id": uuid4(),
        "service_type": "MRI",
        "status": AuthorizationStatus.pending,
        "requested_at": datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc),
        "approved_at": None,
        "expires_at": None,
    }
    data.update(overrides)
    return data


def _claim_record(**overrides: object) -> SimpleNamespace:
    data = _claim_payload(**overrides)
    return SimpleNamespace(**data)


def test_policy_create_rejects_coverage_end_before_start() -> None:
    with pytest.raises(ValidationError) as exc_info:
        PatientInsurancePolicyCreate(
            **_policy_payload(
                coverage_start=date(2026, 6, 1),
                coverage_end=date(2026, 5, 31),
            )
        )

    assert "coverage_end cannot be before coverage_start" in str(exc_info.value)


def test_policy_partial_update_rejects_merged_end_before_existing_start() -> None:
    policy = SimpleNamespace(coverage_start=date(2026, 6, 1), coverage_end=date(2026, 12, 31))

    with pytest.raises(HTTPException) as exc_info:
        InsuranceService._validate_policy_update_coverage_dates(
            policy,  # type: ignore[arg-type]
            PatientInsurancePolicyUpdate(coverage_end=date(2026, 5, 31)),
        )

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert exc_info.value.detail == "coverage_end cannot be before coverage_start"


def test_policy_partial_update_rejects_merged_start_after_existing_end() -> None:
    policy = SimpleNamespace(coverage_start=date(2026, 1, 1), coverage_end=date(2026, 6, 30))

    with pytest.raises(HTTPException) as exc_info:
        InsuranceService._validate_policy_update_coverage_dates(
            policy,  # type: ignore[arg-type]
            PatientInsurancePolicyUpdate(coverage_start=date(2026, 7, 1)),
        )

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert exc_info.value.detail == "coverage_end cannot be before coverage_start"


def test_policy_partial_update_allows_clearing_coverage_end() -> None:
    policy = SimpleNamespace(coverage_start=date(2026, 1, 1), coverage_end=date(2026, 6, 30))

    InsuranceService._validate_policy_update_coverage_dates(
        policy,  # type: ignore[arg-type]
        PatientInsurancePolicyUpdate(coverage_end=None),
    )


def test_authorization_create_rejects_approved_at_before_requested_at() -> None:
    with pytest.raises(ValidationError) as exc_info:
        InsuranceAuthorizationCreate(
            **_authorization_payload(
                approved_at=datetime(2026, 6, 8, 11, 59, tzinfo=timezone.utc),
            )
        )

    assert "approved_at cannot be before requested_at" in str(exc_info.value)


def test_authorization_create_rejects_expires_at_before_approved_at() -> None:
    with pytest.raises(ValidationError) as exc_info:
        InsuranceAuthorizationCreate(
            **_authorization_payload(
                approved_at=datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc),
                expires_at=datetime(2026, 6, 9, 11, 59, tzinfo=timezone.utc),
            )
        )

    assert "expires_at cannot be before approved_at" in str(exc_info.value)


def test_authorization_create_rejects_expires_at_before_requested_at() -> None:
    with pytest.raises(ValidationError) as exc_info:
        InsuranceAuthorizationCreate(
            **_authorization_payload(
                requested_at=datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc),
                expires_at=datetime(2026, 6, 8, 11, 59, tzinfo=timezone.utc),
            )
        )

    assert "expires_at cannot be before requested_at" in str(exc_info.value)


def test_authorization_create_allows_pending_without_approved_or_expires_at() -> None:
    authorization = InsuranceAuthorizationCreate(**_authorization_payload())

    assert authorization.approved_at is None
    assert authorization.expires_at is None


def test_authorization_update_rejects_merged_approved_before_requested_at() -> None:
    authorization = SimpleNamespace(
        requested_at=datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc),
        approved_at=None,
        expires_at=None,
    )

    with pytest.raises(HTTPException) as exc_info:
        InsuranceService._validate_authorization_update_dates(
            authorization,  # type: ignore[arg-type]
            InsuranceAuthorizationUpdate(approved_at=datetime(2026, 6, 8, 11, 59, tzinfo=timezone.utc)),
        )

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert exc_info.value.detail == "approved_at cannot be before requested_at"


def test_authorization_update_rejects_merged_expires_before_approved_at() -> None:
    authorization = SimpleNamespace(
        requested_at=datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc),
        approved_at=datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc),
        expires_at=datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc),
    )

    with pytest.raises(HTTPException) as exc_info:
        InsuranceService._validate_authorization_update_dates(
            authorization,  # type: ignore[arg-type]
            InsuranceAuthorizationUpdate(expires_at=datetime(2026, 6, 9, 11, 59, tzinfo=timezone.utc)),
        )

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert exc_info.value.detail == "expires_at cannot be before approved_at"


def test_authorization_update_rejects_merged_expires_before_requested_at() -> None:
    authorization = SimpleNamespace(
        requested_at=datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc),
        approved_at=None,
        expires_at=None,
    )

    with pytest.raises(HTTPException) as exc_info:
        InsuranceService._validate_authorization_update_dates(
            authorization,  # type: ignore[arg-type]
            InsuranceAuthorizationUpdate(expires_at=datetime(2026, 6, 8, 11, 59, tzinfo=timezone.utc)),
        )

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert exc_info.value.detail == "expires_at cannot be before requested_at"


def test_authorization_update_allows_clearing_approved_and_expires_at() -> None:
    authorization = SimpleNamespace(
        requested_at=datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc),
        approved_at=datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc),
        expires_at=datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc),
    )

    InsuranceService._validate_authorization_update_dates(
        authorization,  # type: ignore[arg-type]
        InsuranceAuthorizationUpdate(
            status=AuthorizationStatus.pending,
            approved_at=None,
            expires_at=None,
        ),
    )


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"billed_amount": Decimal("0.00")}, "billed_amount must be greater than zero"),
        ({"allowed_amount": Decimal("100.01")}, "allowed_amount cannot exceed billed_amount"),
        ({"payer_paid_amount": Decimal("80.01")}, "payer_paid_amount cannot exceed allowed_amount"),
        (
            {"payer_paid_amount": Decimal("60.00"), "patient_responsibility_amount": Decimal("50.00")},
            "payer paid and patient responsibility cannot exceed billed_amount",
        ),
        (
            {"deductible_amount": Decimal("70.00"), "copay_amount": Decimal("31.00")},
            "patient responsibility components cannot exceed billed_amount",
        ),
    ],
)
def test_claim_create_rejects_invalid_money_invariants(
    overrides: dict[str, Decimal],
    message: str,
) -> None:
    with pytest.raises(ValidationError) as exc_info:
        InsuranceClaimCreate(**_claim_payload(**overrides))

    assert message in str(exc_info.value)


def test_claim_update_rejects_zero_billed_amount() -> None:
    with pytest.raises(ValidationError) as exc_info:
        InsuranceClaimUpdate(billed_amount=Decimal("0.00"))

    assert "billed_amount must be greater than zero" in str(exc_info.value)


def test_claim_update_rejects_merged_patient_responsibility_above_billed() -> None:
    claim = _claim_record(
        billed_amount=Decimal("100.00"),
        allowed_amount=Decimal("80.00"),
        payer_paid_amount=Decimal("40.00"),
        patient_responsibility_amount=Decimal("40.00"),
    )

    with pytest.raises(HTTPException) as exc_info:
        InsuranceService._validate_claim_update_money(
            claim,  # type: ignore[arg-type]
            InsuranceClaimUpdate(patient_responsibility_amount=Decimal("60.01")),
        )

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert "cannot exceed billed_amount" in str(exc_info.value.detail)


def test_claim_update_rejects_merged_payer_paid_above_allowed() -> None:
    claim = _claim_record(
        billed_amount=Decimal("100.00"),
        allowed_amount=Decimal("80.00"),
        payer_paid_amount=Decimal("40.00"),
        patient_responsibility_amount=Decimal("20.00"),
    )

    with pytest.raises(HTTPException) as exc_info:
        InsuranceService._validate_claim_update_money(
            claim,  # type: ignore[arg-type]
            InsuranceClaimUpdate(payer_paid_amount=Decimal("80.01")),
        )

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert exc_info.value.detail == "payer_paid_amount cannot exceed allowed_amount"


def test_claim_submit_rejects_existing_zero_billed_amount() -> None:
    claim = _claim_record(
        billed_amount=Decimal("0.00"),
        allowed_amount=Decimal("0.00"),
        payer_paid_amount=Decimal("0.00"),
        patient_responsibility_amount=Decimal("0.00"),
    )

    with pytest.raises(HTTPException) as exc_info:
        InsuranceService._validate_existing_claim_money(claim)  # type: ignore[arg-type]

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert exc_info.value.detail == "billed_amount must be greater than zero"


def test_claim_workflow_routes_require_claim_submit_permission() -> None:
    for target in (submit_claim, update_claim_status):
        source = _route_source(target)
        assert "require_permissions(Permission.insurance_claim_submit)" in source
        assert "require_permissions(Permission.insurance_manage)" not in source

    for target in (create_claim, update_claim):
        assert "require_permissions(Permission.insurance_manage)" in _route_source(target)


def test_authorization_contract_exposes_non_uuid_visit_reference() -> None:
    assert "visit_reference" in InsuranceAuthorizationRead.model_fields


def test_claim_contract_exposes_human_workflow_references_and_audit_actor() -> None:
    assert "appointment_reference" in InsuranceClaimRead.model_fields
    assert "visit_reference" in InsuranceClaimRead.model_fields
    assert "actor" in InsuranceAuditEventRead.model_fields

    claim = SimpleNamespace(
        appointment=SimpleNamespace(
            appointment_datetime=datetime(2026, 8, 10, 8, 0, tzinfo=timezone.utc),
        ),
        visit=SimpleNamespace(
            admitted_at=datetime(2026, 8, 11, 9, 30, tzinfo=timezone.utc),
            created_at=datetime(2026, 8, 11, 9, 20, tzinfo=timezone.utc),
        ),
        patient=SimpleNamespace(medical_record_number="SYN-PILOT-001"),
    )

    assert InsuranceClaim.appointment_reference.fget(claim) == "APT-20260810-SYN-PILOT-001"
    assert InsuranceClaim.visit_reference.fget(claim) == "VIS-20260811-SYN-PILOT-001"
