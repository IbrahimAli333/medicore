import pytest
from fastapi import HTTPException, status

from app.modules.billing.schemas import InvoiceStatus
from app.modules.billing.service import reject_direct_invoice_status_update
from app.modules.clinical.service import validate_clinical_order_action_transition
from app.modules.emergency.service import validate_ed_action_source, validate_ed_status_transition
from app.modules.imaging.service import validate_imaging_report_finalize_status
from app.modules.insurance.schemas import ClaimStatus, InsuranceClaimUpdate
from app.modules.insurance.service import reject_direct_claim_status_update, validate_claim_status_transition
from app.modules.inpatient.service import reject_direct_admission_status_update, validate_transfer_request_pending
from app.modules.laboratory.service import validate_lab_order_action_status
from app.modules.pharmacy.service import validate_medication_order_cancellable
from app.modules.surgery.service import reject_direct_surgery_status_update, validate_surgery_case_action_source


def test_clinical_order_actions_require_acknowledgement_before_start_or_completion() -> None:
    assert validate_clinical_order_action_transition("ordered", "acknowledge") == "acknowledged"

    with pytest.raises(HTTPException) as exc_info:
        validate_clinical_order_action_transition("ordered", "complete")

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT


def test_inpatient_generic_update_rejects_admission_status_changes() -> None:
    with pytest.raises(HTTPException) as exc_info:
        reject_direct_admission_status_update({"status": "discharged"})

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_inpatient_transfer_request_actions_require_pending_state() -> None:
    validate_transfer_request_pending("pending", "completed")
    validate_transfer_request_pending("pending", "cancelled")

    with pytest.raises(HTTPException) as exc_info:
        validate_transfer_request_pending("completed", "cancelled")

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT


@pytest.mark.parametrize(
    ("current_status", "next_status"),
    [
        ("triaged", "waiting_provider"),
        ("with_provider", "discharged"),
        ("discharge_pending", "with_provider"),
    ],
)
def test_ed_status_transition_allows_expected_forward_paths(current_status: str, next_status: str) -> None:
    validate_ed_status_transition(current_status, next_status)


@pytest.mark.parametrize(
    ("current_status", "next_status"),
    [
        ("waiting_triage", "discharged"),
        ("discharged", "waiting_provider"),
        ("cancelled", "with_provider"),
    ],
)
def test_ed_status_transition_rejects_skips_and_terminal_reopen(current_status: str, next_status: str) -> None:
    with pytest.raises(HTTPException) as exc_info:
        validate_ed_status_transition(current_status, next_status)

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT


def test_ed_action_source_rejects_terminal_encounter_actions() -> None:
    with pytest.raises(HTTPException) as exc_info:
        validate_ed_action_source("admitted", {"waiting_provider"}, "assign provider to")

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT


def test_surgery_generic_update_rejects_status_fields() -> None:
    with pytest.raises(HTTPException) as exc_info:
        reject_direct_surgery_status_update({"status": "completed"})

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


@pytest.mark.parametrize("current_status", ["completed", "cancelled", "requested"])
def test_surgery_case_action_source_rejects_terminal_and_wrong_phase(current_status: str) -> None:
    with pytest.raises(HTTPException) as exc_info:
        validate_surgery_case_action_source(current_status, {"pacu"}, "discharge from PACU")

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT


@pytest.mark.parametrize(
    ("order_status", "action"),
    [
        ("requested", "results"),
        ("collected", "process"),
        ("processing", "verify"),
        ("resulted", "cancel"),
    ],
)
def test_lab_order_action_status_rejects_out_of_sequence_steps(order_status: str, action: str) -> None:
    with pytest.raises(HTTPException) as exc_info:
        validate_lab_order_action_status(order_status, action)

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT


def test_lab_order_action_status_allows_expected_pipeline_steps() -> None:
    validate_lab_order_action_status("requested", "collect")
    validate_lab_order_action_status("collected", "receive")
    validate_lab_order_action_status("in_lab", "process")
    validate_lab_order_action_status("processing", "results")
    validate_lab_order_action_status("result_pending", "verify")


@pytest.mark.parametrize("order_status", ["ordered", "verified", "dispensing"])
def test_pharmacy_cancellation_allows_pre_dispense_statuses(order_status: str) -> None:
    validate_medication_order_cancellable(order_status)


@pytest.mark.parametrize("order_status", ["dispensed", "administered", "cancelled", "expired"])
def test_pharmacy_cancellation_rejects_dispensed_and_terminal_orders(order_status: str) -> None:
    with pytest.raises(HTTPException) as exc_info:
        validate_medication_order_cancellable(order_status)

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT


def test_imaging_report_finalization_requires_completed_study() -> None:
    validate_imaging_report_finalize_status("completed")

    with pytest.raises(HTTPException) as exc_info:
        validate_imaging_report_finalize_status("scheduled")

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT


def test_insurance_claim_transition_rejects_terminal_reopen() -> None:
    validate_claim_status_transition("pending", ClaimStatus.submitted)
    validate_claim_status_transition("submitted", ClaimStatus.approved)

    with pytest.raises(HTTPException) as exc_info:
        validate_claim_status_transition("approved", ClaimStatus.submitted)

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT


def test_insurance_generic_update_rejects_claim_status_changes() -> None:
    with pytest.raises(HTTPException) as exc_info:
        reject_direct_claim_status_update(InsuranceClaimUpdate(status=ClaimStatus.denied))

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_billing_generic_invoice_status_changes_use_workflow_endpoints() -> None:
    reject_direct_invoice_status_update(InvoiceStatus.draft, allow_draft=True)

    with pytest.raises(HTTPException) as exc_info:
        reject_direct_invoice_status_update(InvoiceStatus.issued)

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
