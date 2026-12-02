from __future__ import annotations

import ast
import inspect
import textwrap
from decimal import Decimal
from types import SimpleNamespace
from typing import Callable
from uuid import UUID, uuid4

import pytest

from app.models.enums import CareSetting
from app.modules.emergency.repository import EmergencyRepository
from app.modules.emergency.schemas import (
    EDDisposition,
    EDDispositionPayload,
    EDEncounterStatus,
)
from app.modules.emergency.service import EmergencyService
from app.modules.imaging.repository import ImagingRepository
from app.modules.imaging.schemas import ImagingCriticalFindingCreate
from app.modules.imaging.service import ImagingService
from app.modules.billing.repository import BillingRepository
from app.modules.billing.service import BillingService
from app.modules.inpatient.repository import InpatientRepository
from app.modules.inpatient.schemas import (
    AdmissionCreate,
    AdmissionSource,
    AdmissionStatus,
    AdmitPatient,
    BedStatus,
    DischargePatient,
    TransferPatient,
)
from app.modules.inpatient.service import InpatientService
from app.modules.inventory.repository import InventoryRepository
from app.modules.inventory.service import InventoryService
from app.modules.insurance.repository import InsuranceRepository
from app.modules.insurance.schemas import (
    ClaimStatus,
    ClaimStatusUpdate,
    InsuranceClaimCreate,
    InsuranceClaimUpdate,
)
from app.modules.insurance.service import InsuranceService
from app.modules.laboratory.repository import LaboratoryRepository
from app.modules.laboratory.schemas import LabResultEntry, LabResultEntryBatch
from app.modules.laboratory.service import LaboratoryService
from app.modules.pharmacy.repository import PharmacyRepository
from app.modules.pharmacy.service import PharmacyService
from app.modules.surgery.repository import SurgeryRepository
from app.modules.surgery.schemas import (
    PACUDischargePayload,
    PACUStatus,
    PostOpStatus,
    SurgicalCaseStatus,
)
from app.modules.surgery.service import SurgeryService
from app.modules.visits.repository import VisitRepository
from app.modules.visits.schemas import VisitCreate, VisitUpdate
from app.modules.visits.service import VisitService


class _CommitCountingDb:
    def __init__(self) -> None:
        self.info: dict[str, object] = {}
        self.added: list[object] = []
        self.deleted: list[object] = []
        self.commits = 0
        self.flushes = 0
        self.refreshed: list[object] = []

    def add(self, obj: object) -> None:
        self.added.append(obj)

    def add_all(self, objects: list[object]) -> None:
        self.added.extend(objects)

    def delete(self, obj: object) -> None:
        self.deleted.append(obj)

    def flush(self) -> None:
        self.flushes += 1
        for obj in self.added:
            if getattr(obj, "id", None) is None:
                setattr(obj, "id", uuid4())

    def commit(self) -> None:
        self.commits += 1

    def refresh(self, obj: object) -> None:
        self.refreshed.append(obj)

    def get(self, _model: type[object], _key: object) -> None:
        return None

    def scalar(self, _statement: object) -> None:
        return None

    def scalars(self, _statement: object) -> list[object]:
        return []


class _CommitCallCounter(ast.NodeVisitor):
    def __init__(self) -> None:
        self.count = 0

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Attribute) and node.func.attr == "commit":
            self.count += 1
        self.generic_visit(node)


def _commit_call_count(target: Callable[..., object]) -> int:
    source = textwrap.dedent(inspect.getsource(target))
    tree = ast.parse(source)
    counter = _CommitCallCounter()
    counter.visit(tree)
    return counter.count


def _source(target: Callable[..., object]) -> str:
    return textwrap.dedent(inspect.getsource(target))


@pytest.mark.parametrize(
    ("repository_class", "expected_event_type"),
    [
        pytest.param(EmergencyRepository, "ed_audit", id="emergency-repository"),
        pytest.param(SurgeryRepository, "surgery_audit", id="surgery-repository"),
    ],
)
def test_existing_add_only_audit_repositories_do_not_commit_shared_session(
    repository_class: type[EmergencyRepository] | type[SurgeryRepository],
    expected_event_type: str,
) -> None:
    db = _CommitCountingDb()
    repository = repository_class(db)  # type: ignore[arg-type]

    event = repository.add_audit_event(
        actor_id=uuid4(),
        entity_type=expected_event_type,
        entity_id=str(uuid4()),
        action="unit_test",
    )

    assert event is db.added[-1]
    assert db.commits == 0


def test_imaging_audit_repository_commit_false_flushes_without_committing_shared_session() -> None:
    db = _CommitCountingDb()
    repository = ImagingRepository(db)  # type: ignore[arg-type]

    event = repository.add_audit_event(
        actor_id=uuid4(),
        entity_type="imaging_order",
        entity_id=str(uuid4()),
        action="unit_test",
        commit=False,
    )

    assert event is db.added[-1]
    assert db.flushes == 1
    assert db.commits == 0


@pytest.mark.parametrize(
    ("repository_class", "extra_kwargs"),
    [
        pytest.param(InpatientRepository, {"admission_id": uuid4()}, id="inpatient-audit-repository"),
        pytest.param(PharmacyRepository, {"order_id": uuid4()}, id="pharmacy-audit-repository"),
        pytest.param(LaboratoryRepository, {"order_id": uuid4()}, id="laboratory-audit-repository"),
        pytest.param(ImagingRepository, {"order_id": uuid4()}, id="imaging-audit-repository-default"),
        pytest.param(InsuranceRepository, {"claim_id": uuid4()}, id="insurance-audit-repository"),
    ],
)
def test_module_audit_repositories_flush_without_committing_shared_session(
    repository_class: type[object],
    extra_kwargs: dict[str, UUID],
) -> None:
    db = _CommitCountingDb()
    repository = repository_class(db)  # type: ignore[operator]

    event = repository.add_audit_event(
        actor_id=uuid4(),
        entity_type="transaction_boundary",
        entity_id=str(uuid4()),
        action="unit_test",
        **extra_kwargs,
    )

    assert event is db.added[-1]
    assert db.flushes >= 1
    assert db.commits == 0


def test_inventory_audit_repository_commit_false_flushes_without_committing_shared_session() -> None:
    db = _CommitCountingDb()
    repository = InventoryRepository(db)  # type: ignore[arg-type]

    event = repository.add_audit_event(
        actor_id=uuid4(),
        entity_type="inventory_stock_movement",
        entity_id=str(uuid4()),
        action="unit_test",
        movement_id=uuid4(),
        commit=False,
    )

    assert event is db.added[-1]
    assert db.flushes == 1
    assert db.commits == 0


@pytest.mark.parametrize(
    ("workflow_name", "target"),
    [
        pytest.param(
            "inpatient.create_admission",
            InpatientService.create_admission,
            id="inpatient-create-admission",
        ),
        pytest.param(
            "inpatient.admit_patient",
            InpatientService.admit_patient,
            id="inpatient-admit-patient",
        ),
        pytest.param(
            "inpatient.transfer_patient",
            InpatientService.transfer_patient,
            id="inpatient-transfer-patient",
        ),
        pytest.param(
            "inpatient.discharge_patient",
            InpatientService.discharge_patient,
            id="inpatient-discharge-patient",
        ),
        pytest.param(
            "emergency.disposition",
            EmergencyService.disposition,
            id="emergency-disposition",
        ),
        pytest.param("emergency._audit", EmergencyService._audit, id="emergency-audit-helper"),
        pytest.param(
            "surgery.discharge_from_pacu",
            SurgeryService.discharge_from_pacu,
            id="surgery-pacu-discharge",
        ),
        pytest.param("surgery._audit", SurgeryService._audit, id="surgery-audit-helper"),
        pytest.param(
            "pharmacy.create_order",
            PharmacyService.create_order,
            id="pharmacy-create-order",
        ),
        pytest.param(
            "pharmacy._generate_warnings",
            PharmacyService._generate_warnings,
            id="pharmacy-generate-warnings",
        ),
        pytest.param(
            "pharmacy.dispense_order",
            PharmacyService.dispense_order,
            id="pharmacy-dispense-order",
        ),
        pytest.param(
            "inventory.consume_linked_medication_stock",
            InventoryService.consume_linked_medication_stock,
            id="inventory-linked-medication-stock",
        ),
        pytest.param(
            "pharmacy.acknowledge_warning",
            PharmacyService.acknowledge_warning,
            id="pharmacy-acknowledge-warning",
        ),
        pytest.param(
            "pharmacy._sync_order_warning_flag",
            PharmacyService._sync_order_warning_flag,
            id="pharmacy-sync-warning-flag",
        ),
        pytest.param(
            "laboratory.enter_results",
            LaboratoryService.enter_results,
            id="laboratory-enter-results",
        ),
        pytest.param(
            "imaging.record_critical_finding",
            ImagingService.record_critical_finding,
            id="imaging-critical-finding",
        ),
        pytest.param(
            "visits.create_visit",
            VisitService.create_visit,
            id="visits-create-visit",
        ),
        pytest.param(
            "visits.update_visit",
            VisitService.update_visit,
            id="visits-update-visit",
        ),
        pytest.param(
            "visits.delete_visit",
            VisitService.delete_visit,
            id="visits-delete-visit",
        ),
        pytest.param("billing.create_invoice", BillingService.create_invoice, id="billing-create-invoice"),
        pytest.param("billing.create_line_item", BillingService.create_line_item, id="billing-create-line-item"),
        pytest.param("billing.update_line_item", BillingService.update_line_item, id="billing-update-line-item"),
        pytest.param(
            "billing.publish_tariff_rate",
            BillingService.publish_tariff_rate,
            id="billing-publish-tariff-rate",
        ),
    ],
)
def test_high_risk_service_workflows_do_not_commit_inside_request_boundary(
    workflow_name: str,
    target: Callable[..., object],
) -> None:
    commit_count = _commit_call_count(target)

    assert commit_count == 0, f"{workflow_name} still has {commit_count} direct commit() call(s)"


@pytest.mark.parametrize(
    ("method_name", "target"),
    [
        pytest.param(
            "create_provider",
            InsuranceRepository.create_provider,
            id="insurance-create-provider",
        ),
        pytest.param(
            "update_provider",
            InsuranceRepository.update_provider,
            id="insurance-update-provider",
        ),
        pytest.param(
            "create_policy",
            InsuranceRepository.create_policy,
            id="insurance-create-policy",
        ),
        pytest.param(
            "update_policy",
            InsuranceRepository.update_policy,
            id="insurance-update-policy",
        ),
        pytest.param(
            "create_authorization",
            InsuranceRepository.create_authorization,
            id="insurance-create-authorization",
        ),
        pytest.param(
            "update_authorization",
            InsuranceRepository.update_authorization,
            id="insurance-update-authorization",
        ),
        pytest.param(
            "create_claim",
            InsuranceRepository.create_claim,
            id="insurance-create-claim",
        ),
        pytest.param(
            "update_claim",
            InsuranceRepository.update_claim,
            id="insurance-update-claim",
        ),
        pytest.param("add_audit_event", InsuranceRepository.add_audit_event, id="insurance-add-audit-event"),
    ],
)
def test_insurance_repository_write_methods_do_not_commit_inside_request_boundary(
    method_name: str,
    target: Callable[..., object],
) -> None:
    commit_count = _commit_call_count(target)

    assert commit_count == 0, f"InsuranceRepository.{method_name} still has {commit_count} direct commit() call(s)"


@pytest.mark.parametrize(
    ("method_name", "target"),
    [
        pytest.param("create", VisitRepository.create, id="visits-create"),
        pytest.param("update", VisitRepository.update, id="visits-update"),
        pytest.param("delete", VisitRepository.delete, id="visits-delete"),
    ],
)
def test_visit_repository_write_methods_do_not_commit_inside_request_boundary(
    method_name: str,
    target: Callable[..., object],
) -> None:
    commit_count = _commit_call_count(target)

    assert commit_count == 0, f"VisitRepository.{method_name} still has {commit_count} direct commit() call(s)"


@pytest.mark.parametrize(
    ("method_name", "target"),
    [
        pytest.param("create_catalog_item", BillingRepository.create_catalog_item),
        pytest.param("create_tariff_plan", BillingRepository.create_tariff_plan),
        pytest.param("create_tariff_rate", BillingRepository.create_tariff_rate),
        pytest.param("create_line_item", BillingRepository.create_line_item),
        pytest.param("update_line_item", BillingRepository.update_line_item),
        pytest.param("add_audit_event", BillingRepository.add_audit_event),
    ],
)
def test_billing_repository_write_methods_do_not_commit_inside_request_boundary(
    method_name: str,
    target: Callable[..., object],
) -> None:
    assert _commit_call_count(target) == 0, f"BillingRepository.{method_name} contains an internal commit()"


def _insurance_claim_stub(*, status: str = "pending") -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        patient_id=uuid4(),
        policy_id=uuid4(),
        provider_id=uuid4(),
        appointment_id=None,
        visit_id=None,
        authorization_id=None,
        claim_number="CLM-TXN-1",
        status=status,
        denial_reason=None,
        notes=None,
        billed_amount=Decimal("100.00"),
        allowed_amount=Decimal("0.00"),
        payer_paid_amount=Decimal("0.00"),
        deductible_amount=Decimal("0.00"),
        copay_amount=Decimal("0.00"),
        coinsurance_amount=Decimal("0.00"),
        patient_responsibility_amount=Decimal("0.00"),
    )


def test_insurance_claim_create_failure_after_claim_write_does_not_precommit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = InsuranceService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    patient = SimpleNamespace(id=uuid4())
    provider = SimpleNamespace(id=uuid4())
    policy = SimpleNamespace(id=uuid4(), patient_id=patient.id, provider_id=provider.id)
    payload = InsuranceClaimCreate(
        patient_id=patient.id,
        policy_id=policy.id,
        billed_amount=Decimal("125.00"),
    )

    monkeypatch.setattr(service, "_validate_patient", lambda *args, **kwargs: patient)
    monkeypatch.setattr(service, "_validate_policy_for_patient", lambda *args, **kwargs: policy)
    monkeypatch.setattr(service, "_validate_provider", lambda *args, **kwargs: provider)
    monkeypatch.setattr(service, "_validate_appointment", lambda *args, **kwargs: None)
    monkeypatch.setattr(service, "_validate_visit", lambda *args, **kwargs: None)
    monkeypatch.setattr(service, "_generate_claim_number", lambda: "CLM-TXN-1")
    monkeypatch.setattr(service, "_audit", lambda *args, **kwargs: None)

    def fail_after_claim_write(*args: object, **kwargs: object) -> None:
        raise RuntimeError("claim notification failed")

    monkeypatch.setattr("app.modules.insurance.service.record_claim_update", fail_after_claim_write)

    with pytest.raises(RuntimeError, match="claim notification failed"):
        service.create_claim(payload, actor_id, request=None)  # type: ignore[arg-type]

    assert db.flushes >= 1
    assert db.commits == 0


@pytest.mark.parametrize(
    "workflow_name",
    [
        pytest.param("update", id="insurance-update-claim-before-notification"),
        pytest.param("submit", id="insurance-submit-claim-before-notification"),
        pytest.param("status", id="insurance-status-claim-before-notification"),
    ],
)
def test_insurance_claim_workflow_failure_after_claim_write_does_not_precommit(
    workflow_name: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = InsuranceService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    claim = _insurance_claim_stub(status="submitted" if workflow_name == "status" else "pending")

    monkeypatch.setattr(service, "get_claim", lambda *args, **kwargs: claim)
    monkeypatch.setattr(service, "_audit", lambda *args, **kwargs: None)

    def fail_after_claim_write(*args: object, **kwargs: object) -> None:
        raise RuntimeError("claim notification failed")

    monkeypatch.setattr("app.modules.insurance.service.record_claim_update", fail_after_claim_write)

    with pytest.raises(RuntimeError, match="claim notification failed"):
        if workflow_name == "update":
            service.update_claim(
                claim.id,
                InsuranceClaimUpdate(notes="adjusted"),
                actor_id,
                request=None,  # type: ignore[arg-type]
            )
        elif workflow_name == "submit":
            service.submit_claim(claim.id, actor_id, request=None)  # type: ignore[arg-type]
        else:
            service.update_claim_status(
                claim.id,
                ClaimStatusUpdate(
                    status=ClaimStatus.approved,
                    allowed_amount=Decimal("100.00"),
                    payer_paid_amount=Decimal("80.00"),
                ),
                actor_id,
                request=None,  # type: ignore[arg-type]
            )

    assert db.flushes >= 1
    assert db.commits == 0


def _inpatient_patient_stub(patient_id: UUID | None = None) -> SimpleNamespace:
    return SimpleNamespace(id=patient_id or uuid4(), gender=None)


def _inpatient_admission_stub(
    *,
    status: str = AdmissionStatus.pending.value,
    patient_id: UUID | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        patient_id=patient_id or uuid4(),
        admission_number="IP-TXN-1",
        status=status,
        current_ward_id=None,
        current_room_id=None,
        current_bed_id=None,
        department_id=None,
        isolation_required=False,
        is_icu=False,
        admitted_at=None,
        discharged_at=None,
        discharge_disposition=None,
        discharge_notes=None,
        notes=None,
        updated_by_id=None,
    )


def _inpatient_bed_stub(*, status: str = BedStatus.available.value) -> SimpleNamespace:
    ward_id = uuid4()
    room_id = uuid4()
    ward = SimpleNamespace(
        id=ward_id,
        department_id=None,
        status="active",
        is_active=True,
        gender_restriction=None,
        isolation_capable=False,
        is_icu=False,
    )
    room = SimpleNamespace(
        id=room_id,
        ward_id=ward_id,
        status="active",
        gender_restriction=None,
        isolation_capable=False,
        is_icu=False,
    )
    return SimpleNamespace(
        id=uuid4(),
        ward_id=ward_id,
        room_id=room_id,
        ward=ward,
        room=room,
        status=status,
        gender_restriction=None,
        isolation=False,
        is_icu=False,
        updated_by_id=None,
    )


def test_inpatient_create_admission_failure_after_admission_write_does_not_precommit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = InpatientService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    patient = _inpatient_patient_stub()
    payload = AdmissionCreate(
        patient_id=patient.id,
        attending_physician_id=uuid4(),
        admission_reason="Observation",
        admission_source=AdmissionSource.ambulator,
    )

    monkeypatch.setattr("app.modules.inpatient.service.can_access_patient", lambda *args, **kwargs: True)
    monkeypatch.setattr(service, "_validate_patient", lambda *args, **kwargs: patient)
    monkeypatch.setattr(service, "_validate_visit", lambda *args, **kwargs: None)
    monkeypatch.setattr(service, "_validate_appointment", lambda *args, **kwargs: None)
    monkeypatch.setattr(service, "_validate_user", lambda *args, **kwargs: SimpleNamespace(id=actor_id))
    monkeypatch.setattr(service, "_validate_department", lambda *args, **kwargs: None)
    monkeypatch.setattr(service, "_generate_admission_number", lambda: "IP-TXN-1")

    def fail_after_admission_write(*args: object, **kwargs: object) -> None:
        raise RuntimeError("admission audit failed")

    monkeypatch.setattr(service, "_audit", fail_after_admission_write)

    with pytest.raises(RuntimeError, match="admission audit failed"):
        service.create_admission(payload, SimpleNamespace(id=actor_id), request=None)  # type: ignore[arg-type]

    assert db.flushes >= 1
    assert db.commits == 0


def test_inpatient_admit_failure_after_bed_assignment_does_not_precommit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = InpatientService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    patient = _inpatient_patient_stub()
    admission = _inpatient_admission_stub(patient_id=patient.id)
    bed = _inpatient_bed_stub()

    monkeypatch.setattr(service, "_get_scoped_admission", lambda *args, **kwargs: admission)
    monkeypatch.setattr(service, "_validate_patient", lambda *args, **kwargs: patient)
    monkeypatch.setattr(service, "_validate_bed", lambda *args, **kwargs: bed)

    def fail_after_bed_assignment(*args: object, **kwargs: object) -> None:
        raise RuntimeError("admit audit failed")

    monkeypatch.setattr(service, "_audit", fail_after_bed_assignment)

    with pytest.raises(RuntimeError, match="admit audit failed"):
        service.admit_patient(
            admission.id,
            AdmitPatient(bed_id=bed.id, assignment_reason="Admit"),
            SimpleNamespace(id=actor_id),
            request=None,  # type: ignore[arg-type]
        )

    assert admission.current_bed_id == bed.id
    assert bed.status == BedStatus.occupied.value
    assert db.flushes >= 1
    assert db.commits == 0


def test_inpatient_transfer_failure_after_bed_assignment_does_not_precommit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = InpatientService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    patient = _inpatient_patient_stub()
    admission = _inpatient_admission_stub(status=AdmissionStatus.admitted.value, patient_id=patient.id)
    admission.current_ward_id = uuid4()
    admission.current_room_id = uuid4()
    admission.current_bed_id = uuid4()
    bed = _inpatient_bed_stub()

    monkeypatch.setattr(service, "_get_scoped_admission", lambda *args, **kwargs: admission)
    monkeypatch.setattr(service, "_validate_patient", lambda *args, **kwargs: patient)
    monkeypatch.setattr(service, "_validate_bed", lambda *args, **kwargs: bed)

    def fail_after_bed_assignment(*args: object, **kwargs: object) -> None:
        raise RuntimeError("transfer audit failed")

    monkeypatch.setattr(service, "_audit", fail_after_bed_assignment)

    with pytest.raises(RuntimeError, match="transfer audit failed"):
        service.transfer_patient(
            admission.id,
            TransferPatient(bed_id=bed.id, reason="Step-down"),
            SimpleNamespace(id=actor_id),
            request=None,  # type: ignore[arg-type]
        )

    assert admission.current_bed_id == bed.id
    assert admission.status == AdmissionStatus.transferred.value
    assert bed.status == BedStatus.occupied.value
    assert db.flushes >= 1
    assert db.commits == 0


def test_inpatient_discharge_failure_after_discharge_write_does_not_precommit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = InpatientService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    patient_id = uuid4()
    admission = _inpatient_admission_stub(status=AdmissionStatus.admitted.value, patient_id=patient_id)
    bed = _inpatient_bed_stub(status=BedStatus.occupied.value)
    admission.current_ward_id = bed.ward_id
    admission.current_room_id = bed.room_id
    admission.current_bed_id = bed.id

    monkeypatch.setattr(service, "_get_scoped_admission", lambda *args, **kwargs: admission)
    monkeypatch.setattr(db, "get", lambda _model, key: bed if key == bed.id else None)

    def fail_after_discharge_write(*args: object, **kwargs: object) -> None:
        raise RuntimeError("discharge audit failed")

    monkeypatch.setattr(service, "_audit", fail_after_discharge_write)

    with pytest.raises(RuntimeError, match="discharge audit failed"):
        service.discharge_patient(
            admission.id,
            DischargePatient(disposition="home", bed_status=BedStatus.cleaning),
            SimpleNamespace(id=actor_id),
            request=None,  # type: ignore[arg-type]
        )

    assert admission.status == AdmissionStatus.discharged.value
    assert bed.status == BedStatus.cleaning.value
    assert db.flushes >= 1
    assert db.commits == 0


def _ed_encounter_stub(*, status: str = EDEncounterStatus.with_provider.value) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        encounter_number="ED-TXN-1",
        patient_id=uuid4(),
        department_id=uuid4(),
        visit_id=None,
        status=status,
        disposition=None,
        disposition_notes=None,
        destination_department_id=None,
        destination=None,
        disposition_decided_at=None,
        last_staff_contact_at=None,
        discharged_at=None,
        admitted_at=None,
        transferred_at=None,
        inpatient_admission_id=None,
        assigned_provider_id=uuid4(),
        primary_nurse_id=None,
        chief_complaint="Observation",
        infectious_isolation=False,
        room_id=None,
        updated_by_id=None,
    )


def test_emergency_disposition_failure_after_admission_and_encounter_write_does_not_precommit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = EmergencyService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    encounter = _ed_encounter_stub()
    admission = SimpleNamespace(id=uuid4())

    monkeypatch.setattr(service, "_get_scoped_encounter", lambda *args, **kwargs: encounter)
    monkeypatch.setattr(service, "_create_inpatient_admission", lambda *args, **kwargs: admission)

    def fail_after_encounter_write(*args: object, **kwargs: object) -> None:
        raise RuntimeError("ed disposition audit failed")

    monkeypatch.setattr(service, "_audit", fail_after_encounter_write)

    with pytest.raises(RuntimeError, match="ed disposition audit failed"):
        service.disposition(
            encounter.id,
            EDDispositionPayload(
                disposition=EDDisposition.admit_inpatient,
                finalize=True,
                notes="Admit for observation",
            ),
            SimpleNamespace(id=actor_id),
            request=None,  # type: ignore[arg-type]
        )

    assert encounter.inpatient_admission_id == admission.id
    assert encounter.status == EDEncounterStatus.admitted.value
    assert db.flushes >= 1
    assert db.commits == 0


def _surgical_case_stub(*, status: str = SurgicalCaseStatus.pacu.value) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        case_number="OR-TXN-1",
        patient_id=uuid4(),
        department_id=uuid4(),
        visit_id=None,
        status=status,
        inpatient_admission_id=None,
        transferred_to_inpatient_at=None,
        post_op_status=PostOpStatus.pacu.value,
        pacu_status=PACUStatus.recovering.value,
        pacu_discharged_at=None,
        closed_at=None,
        destination_department_id=None,
        destination=None,
        post_op_instructions=None,
        updated_by_id=None,
    )


def test_surgery_pacu_discharge_failure_after_admission_and_case_write_does_not_precommit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = SurgeryService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    case = _surgical_case_stub()
    admission = SimpleNamespace(id=uuid4())

    monkeypatch.setattr(service, "_get_scoped_case", lambda *args, **kwargs: case)
    monkeypatch.setattr(service, "_create_inpatient_admission", lambda *args, **kwargs: admission)
    monkeypatch.setattr(service, "_emit_surgery_event", lambda *args, **kwargs: None)

    def fail_after_case_write(*args: object, **kwargs: object) -> None:
        raise RuntimeError("pacu discharge audit failed")

    monkeypatch.setattr(service, "_audit", fail_after_case_write)

    with pytest.raises(RuntimeError, match="pacu discharge audit failed"):
        service.discharge_from_pacu(
            case.id,
            PACUDischargePayload(
                create_inpatient_admission=True,
                post_op_instructions="Transfer to ward",
            ),
            SimpleNamespace(id=actor_id),
            request=None,  # type: ignore[arg-type]
        )

    assert case.inpatient_admission_id == admission.id
    assert case.status == SurgicalCaseStatus.completed.value
    assert case.post_op_status == PostOpStatus.inpatient_transfer.value
    assert case.pacu_status == PACUStatus.transferred_inpatient.value
    assert db.flushes >= 1
    assert db.commits == 0


@pytest.mark.parametrize(
    ("workflow_name", "target", "later_markers"),
    [
        pytest.param(
            "inpatient.admit_patient",
            InpatientService.admit_patient,
            ("self._audit(", "record_inpatient_admission("),
            id="inpatient-admit-before-audit-activity",
        ),
        pytest.param(
            "inpatient.transfer_patient",
            InpatientService.transfer_patient,
            ("self._audit(", "record_inpatient_transfer("),
            id="inpatient-transfer-before-audit-activity",
        ),
        pytest.param(
            "emergency.disposition",
            EmergencyService.disposition,
            ("self._audit(",),
            id="emergency-disposition-before-audit",
        ),
        pytest.param(
            "surgery.discharge_from_pacu",
            SurgeryService.discharge_from_pacu,
            ("self._emit_surgery_event(", "self._audit("),
            id="surgery-pacu-before-event-audit",
        ),
        pytest.param(
            "pharmacy.create_order",
            PharmacyService.create_order,
            ("self._generate_warnings(", "self._audit("),
            id="pharmacy-order-before-warning-audit",
        ),
        pytest.param(
            "pharmacy._generate_warnings",
            PharmacyService._generate_warnings,
            ("record_medication_warning(",),
            id="pharmacy-warnings-before-notification",
        ),
        pytest.param(
            "pharmacy.dispense_order",
            PharmacyService.dispense_order,
            ("InventoryService(self.db).consume_linked_medication_stock(", "self._audit("),
            id="pharmacy-dispense-before-inventory-audit",
        ),
        pytest.param(
            "laboratory.enter_results",
            LaboratoryService.enter_results,
            ("self._audit(", "record_lab_critical_result("),
            id="laboratory-results-before-critical-activity",
        ),
        pytest.param(
            "imaging.record_critical_finding",
            ImagingService.record_critical_finding,
            ("self._audit(", "record_imaging_critical_finding("),
            id="imaging-critical-before-critical-activity",
        ),
        pytest.param(
            "visits.create_visit",
            VisitService.create_visit,
            ("record_audit_log(", "record_patient_check_in("),
            id="visits-create-before-audit-activity",
        ),
        pytest.param(
            "visits.update_visit",
            VisitService.update_visit,
            ("record_audit_log(",),
            id="visits-update-before-audit",
        ),
        pytest.param(
            "visits.delete_visit",
            VisitService.delete_visit,
            ("record_audit_log(",),
            id="visits-delete-before-audit",
        ),
    ],
)
def test_high_risk_workflows_do_not_commit_before_downstream_side_effects(
    workflow_name: str,
    target: Callable[..., object],
    later_markers: tuple[str, ...],
) -> None:
    source = _source(target)
    commit_position = source.find(".commit(")

    assert commit_position == -1, f"{workflow_name} still commits before request teardown"
    for marker in later_markers:
        assert marker in source, f"{workflow_name} no longer contains expected rollback marker {marker}"


def test_imaging_critical_finding_failure_after_domain_write_does_not_precommit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = ImagingService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    order = SimpleNamespace(
        id=uuid4(),
        status="completed",
        report=None,
        patient_id=uuid4(),
        order_number="IMG-TXN-1",
        has_critical_finding=False,
        updated_by_id=None,
    )
    payload = ImagingCriticalFindingCreate(
        finding="Large pneumothorax",
        notified_to="Attending physician",
        read_back_confirmed=True,
    )

    monkeypatch.setattr(service, "_validate_user", lambda *args, **kwargs: SimpleNamespace(id=actor_id))
    monkeypatch.setattr(service, "get_order", lambda *args, **kwargs: order)

    def fail_after_domain_write(*args: object, **kwargs: object) -> None:
        raise RuntimeError("critical finding audit failed")

    monkeypatch.setattr(service, "_audit", fail_after_domain_write)

    with pytest.raises(RuntimeError, match="critical finding audit failed"):
        service.record_critical_finding(order.id, payload, actor_id, request=None)  # type: ignore[arg-type]

    assert db.commits == 0


def test_laboratory_critical_result_failure_after_result_write_does_not_precommit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = LaboratoryService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    order_test = SimpleNamespace(
        id=uuid4(),
        test_code="K",
        critical_low=None,
        critical_high=Decimal("6.0"),
        reference_low=Decimal("3.5"),
        reference_high=Decimal("5.1"),
        reference_text=None,
    )
    order = SimpleNamespace(
        id=uuid4(),
        status="processing",
        tests=[order_test],
        results=[],
        patient_id=uuid4(),
        order_number="LAB-TXN-1",
        has_critical_result=False,
        updated_by_id=None,
    )
    payload = LabResultEntryBatch(results=[LabResultEntry(order_test_id=order_test.id, value="6.8")])

    monkeypatch.setattr(service, "_validate_user", lambda *args, **kwargs: SimpleNamespace(id=actor_id))
    monkeypatch.setattr(service, "get_order", lambda *args, **kwargs: order)

    def fail_after_result_write(*args: object, **kwargs: object) -> None:
        raise RuntimeError("lab result audit failed")

    monkeypatch.setattr(service, "_audit", fail_after_result_write)

    with pytest.raises(RuntimeError, match="lab result audit failed"):
        service.enter_results(order.id, payload, actor_id, request=None)  # type: ignore[arg-type]

    assert db.commits == 0


@pytest.mark.parametrize(
    "failure_site",
    [
        pytest.param("audit", id="audit-failure"),
        pytest.param("activity", id="activity-failure"),
    ],
)
def test_visit_create_failure_after_visit_and_appointment_write_does_not_precommit(
    failure_site: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = VisitService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    patient_id = uuid4()
    appointment_id = uuid4()
    appointment = SimpleNamespace(
        id=appointment_id,
        patient_id=patient_id,
        doctor_id=uuid4(),
        department_id=uuid4(),
        care_setting=CareSetting.ambulator,
        status="scheduled",
        updated_by_id=None,
    )
    payload = VisitCreate(
        patient_id=patient_id,
        appointment_id=appointment_id,
        reason_for_visit="Check-in with transaction audit",
        status="checked_in",
    )

    def get_object(model: type[object], object_id: object) -> object | None:
        return {
            ("Patient", patient_id): SimpleNamespace(id=patient_id),
            ("User", actor_id): SimpleNamespace(id=actor_id),
            ("Appointment", appointment_id): appointment,
        }.get((model.__name__, object_id))

    db.get = get_object  # type: ignore[method-assign]
    monkeypatch.setattr("app.modules.visits.service.can_access_patient", lambda *args, **kwargs: True)
    monkeypatch.setattr(service, "_validate_doctor", lambda *args, **kwargs: None)
    monkeypatch.setattr(service, "_validate_department", lambda *args, **kwargs: None)

    if failure_site == "audit":
        monkeypatch.setattr(
            "app.modules.visits.service.record_audit_log",
            lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("visit audit failed")),
        )
        monkeypatch.setattr("app.modules.visits.service.record_patient_check_in", lambda *args, **kwargs: None)
        expected_message = "visit audit failed"
    else:
        monkeypatch.setattr("app.modules.visits.service.record_audit_log", lambda *args, **kwargs: None)
        monkeypatch.setattr(
            "app.modules.visits.service.record_patient_check_in",
            lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("visit activity failed")),
        )
        expected_message = "visit activity failed"

    with pytest.raises(RuntimeError, match=expected_message):
        service.create_visit(payload, actor_id, request=None)  # type: ignore[arg-type]

    assert appointment.status == "checked_in"
    assert db.flushes >= 1
    assert db.commits == 0


def test_visit_update_failure_after_visit_write_does_not_precommit(monkeypatch: pytest.MonkeyPatch) -> None:
    db = _CommitCountingDb()
    service = VisitService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    visit = SimpleNamespace(
        id=uuid4(),
        patient_id=uuid4(),
        status="checked_in",
        admitted_at=None,
        discharged_at=None,
        triaged_at=None,
        seen_at=None,
        vitals_captured_at=None,
    )

    monkeypatch.setattr(service, "get_visit", lambda *args, **kwargs: visit)
    monkeypatch.setattr(
        "app.modules.visits.service.record_audit_log",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("visit update audit failed")),
    )

    with pytest.raises(RuntimeError, match="visit update audit failed"):
        service.update_visit(
            visit.id,
            VisitUpdate(status="triaged"),
            actor_id,
            request=None,  # type: ignore[arg-type]
        )

    assert visit.status == "triaged"
    assert db.flushes >= 1
    assert db.commits == 0


def test_visit_delete_failure_after_visit_delete_does_not_precommit(monkeypatch: pytest.MonkeyPatch) -> None:
    db = _CommitCountingDb()
    service = VisitService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    visit = SimpleNamespace(id=uuid4())

    monkeypatch.setattr(service, "get_visit", lambda *args, **kwargs: visit)
    monkeypatch.setattr(
        "app.modules.visits.service.record_audit_log",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("visit delete audit failed")),
    )

    with pytest.raises(RuntimeError, match="visit delete audit failed"):
        service.delete_visit(
            visit.id,
            actor_id,
            request=None,  # type: ignore[arg-type]
        )

    assert db.deleted == [visit]
    assert db.flushes >= 1
    assert db.commits == 0


def test_pharmacy_order_warning_generation_failure_after_order_write_does_not_precommit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = PharmacyService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    patient = SimpleNamespace(id=uuid4())
    medication = SimpleNamespace(
        id=uuid4(),
        code="MED-TXN",
        name="Transaction Medicine",
        generic_name="transactionine",
        route="oral",
        controlled_substance=False,
        controlled_schedule=None,
        high_alert=False,
    )
    payload = SimpleNamespace(
        patient_id=patient.id,
        visit_id=None,
        admission_id=None,
        prescribing_provider_id=None,
        department_id=None,
        medication_id=medication.id,
        priority=SimpleNamespace(value="routine"),
        dose="10",
        dose_unit="mg",
        route=None,
        frequency="daily",
        quantity=None,
        days_supply=None,
        refills_allowed=0,
        instructions=None,
        diagnosis=None,
        ordered_at=None,
        start_at=None,
        expires_at=None,
        next_due_at=None,
    )

    monkeypatch.setattr(service, "_validate_patient", lambda *args, **kwargs: patient)
    monkeypatch.setattr(service, "_validate_visit", lambda *args, **kwargs: None)
    monkeypatch.setattr(service, "_validate_admission", lambda *args, **kwargs: None)
    monkeypatch.setattr(service, "_active_admission_for_order", lambda *args, **kwargs: None)
    monkeypatch.setattr(service, "_validate_medication", lambda *args, **kwargs: medication)
    monkeypatch.setattr(service, "_validate_user", lambda *args, **kwargs: SimpleNamespace(id=actor_id))
    monkeypatch.setattr(service, "_validate_department", lambda *args, **kwargs: None)
    monkeypatch.setattr(service, "_generate_order_number", lambda: "RX-TXN-1")

    def fail_after_order_write(*args: object, **kwargs: object) -> None:
        raise RuntimeError("warning generation failed")

    monkeypatch.setattr(service, "_generate_warnings", fail_after_order_write)

    with pytest.raises(RuntimeError, match="warning generation failed"):
        service.create_order(payload, actor_id, request=None)  # type: ignore[arg-type]

    assert db.commits == 0


def test_pharmacy_warning_ack_failure_after_acknowledgement_write_does_not_precommit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = PharmacyService(db)  # type: ignore[arg-type]
    warning = SimpleNamespace(
        id=uuid4(),
        order_id=uuid4(),
        patient_id=uuid4(),
        warning_type="allergy",
        acknowledged_at=None,
        acknowledged_by_id=None,
        acknowledged_by=None,
        notes=None,
    )

    monkeypatch.setattr(service.repository, "get_warning", lambda *args, **kwargs: warning)

    def fail_after_acknowledgement_write(*args: object, **kwargs: object) -> None:
        raise RuntimeError("warning flag sync failed")

    monkeypatch.setattr(service, "_sync_order_warning_flag", fail_after_acknowledgement_write)

    with pytest.raises(RuntimeError, match="warning flag sync failed"):
        service.acknowledge_warning(
            warning.id,
            SimpleNamespace(notes="reviewed"),
            uuid4(),
            request=None,  # type: ignore[arg-type]
        )

    assert db.commits == 0


def test_inventory_linked_medication_stock_flushes_stock_and_audit_without_precommit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    db.info["hospital_id"] = uuid4()
    service = InventoryService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    item = SimpleNamespace(id=uuid4())
    movement = SimpleNamespace(
        id=None,
        item_id=item.id,
        stock_lot_id=uuid4(),
        quantity=Decimal("1.00"),
    )

    monkeypatch.setattr(service.repository, "get_item_by_medication", lambda *args, **kwargs: item)
    monkeypatch.setattr(service, "_alert_low_stock_if_needed", lambda *args, **kwargs: None)

    def consume_from_lots(**kwargs: object) -> list[SimpleNamespace]:
        assert kwargs["reference_type"] == "pharmacy_order"
        db.add(movement)
        return [movement]

    monkeypatch.setattr(service, "_consume_from_lots", consume_from_lots)

    movements = service.consume_linked_medication_stock(
        medication_id=uuid4(),
        quantity_text="1 tablet",
        department_id=uuid4(),
        actor_id=actor_id,
        request=None,
        reference_id=uuid4(),
    )

    assert movements == [movement]
    assert db.flushes >= 3
    assert db.commits == 0


def test_pharmacy_dispense_failure_after_dispense_write_does_not_precommit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = _CommitCountingDb()
    service = PharmacyService(db)  # type: ignore[arg-type]
    actor_id = uuid4()
    order = SimpleNamespace(
        id=uuid4(),
        patient_id=uuid4(),
        medication_id=uuid4(),
        department_id=uuid4(),
        order_number="RX-TXN-DISPENSE",
        medication_name="Transaction Medicine",
        status="verified",
        refills_remaining=0,
        dispenses=[],
    )
    payload = SimpleNamespace(
        quantity_dispensed="1 tablet",
        days_supply=1,
        lot_number=None,
        expiration_date=None,
        dispensed_at=None,
        notes=None,
    )

    class FakeInventoryService:
        def __init__(self, db_session: _CommitCountingDb) -> None:
            self.db = db_session

        def consume_linked_medication_stock(self, **_kwargs: object) -> list[object]:
            self.db.flush()
            return []

    monkeypatch.setattr("app.modules.pharmacy.service.InventoryService", FakeInventoryService)
    monkeypatch.setattr(service, "_validate_user", lambda *args, **kwargs: SimpleNamespace(id=actor_id))
    monkeypatch.setattr(service, "get_order", lambda *args, **kwargs: order)

    def fail_after_dispense_write(*args: object, **kwargs: object) -> None:
        raise RuntimeError("pharmacy dispense audit failed")

    monkeypatch.setattr(service, "_audit", fail_after_dispense_write)

    with pytest.raises(RuntimeError, match="pharmacy dispense audit failed"):
        service.dispense_order(
            order.id,
            payload,  # type: ignore[arg-type]
            actor_id,
            request=None,  # type: ignore[arg-type]
        )

    assert order.status == "dispensed"
    assert db.flushes >= 2
    assert db.commits == 0
