from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException, status
from pydantic import ValidationError

import app.db.base  # noqa: F401 - register SQLAlchemy relationships for isolated test runs.
from app.modules.billing.models import BillingInvoice, BillingLineItem
from app.modules.billing.schemas import (
    BillingAuditEventRead,
    BillingInvoiceCreate,
    BillingInvoiceRead,
    BillingInvoiceUpdate,
    BillingLineItemCreate,
    BillingLineItemRead,
    BillingLineItemUpdate,
    TariffRateUpdate,
)
from app.modules.billing.service import BillingService


def _line_item_payload(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "visit_id": uuid4(),
        "service_date": date(2026, 6, 8),
        "service_catalog_item_id": uuid4(),
        "tariff_plan_id": uuid4(),
        "quantity": Decimal("1.00"),
        "insurance_responsibility_amount": Decimal("40.00"),
        "patient_responsibility_amount": Decimal("60.00"),
    }
    data.update(overrides)
    return data


def _rate(*, version: int = 1, price: str = "100.00", start: date = date(2026, 1, 1)):
    catalog = SimpleNamespace(
        id=uuid4(), code="CONSULT", name="Clinical consultation", revenue_category="consultation", is_active=True
    )
    plan = SimpleNamespace(id=uuid4(), code="SELF-PAY", name="Self pay", currency="AZN", state="active")
    return SimpleNamespace(
        id=uuid4(),
        tariff_plan_id=plan.id,
        catalog_item_id=catalog.id,
        version=version,
        effective_from=datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc),
        effective_to=None,
        unit_price=Decimal(price),
        state="published",
        tariff_plan=plan,
        catalog_item=catalog,
    )


def _service_with_rates(rates: list[object]) -> BillingService:
    service = BillingService.__new__(BillingService)
    service.repository = SimpleNamespace(resolve_published_rate=lambda **_kwargs: rates)  # type: ignore[assignment]
    return service


@pytest.mark.parametrize(
    "forbidden_field",
    ["unit_price", "unitPrice", "service_code", "description", "revenue_category"],
)
def test_standard_line_create_rejects_client_owned_price_and_catalog_snapshots(forbidden_field: str) -> None:
    payload = _line_item_payload(**{forbidden_field: "100.00"})

    with pytest.raises(ValidationError) as exc_info:
        BillingLineItemCreate(**payload)

    assert "Extra inputs are not permitted" in str(exc_info.value)
    assert forbidden_field in str(exc_info.value)


def test_standard_line_update_rejects_direct_unit_price() -> None:
    with pytest.raises(ValidationError) as exc_info:
        BillingLineItemUpdate(unit_price=Decimal("1.00"))

    assert "unit_price" in str(exc_info.value)
    assert "Extra inputs are not permitted" in str(exc_info.value)


def test_server_resolves_rate_and_captures_immutable_snapshots() -> None:
    rate = _rate()
    payload = BillingLineItemCreate(
        **_line_item_payload(
            service_catalog_item_id=rate.catalog_item_id,
            tariff_plan_id=rate.tariff_plan_id,
        )
    )
    service = _service_with_rates([rate])

    line = service._build_line_item(invoice_id=uuid4(), payload=payload, actor_id=uuid4())

    assert line.unit_price == Decimal("100.00")
    assert line.total_amount == Decimal("100.0000")
    assert line.service_code == "CONSULT"
    assert line.description == "Clinical consultation"
    assert line.tariff_rate_id == rate.id
    assert line.catalog_code_snapshot == "CONSULT"
    assert line.catalog_name_snapshot == "Clinical consultation"
    assert line.tariff_code_snapshot == "SELF-PAY"
    assert line.tariff_version_snapshot == 1
    assert line.tariff_effective_from_snapshot == rate.effective_from


@pytest.mark.parametrize("invalid_kind", ["missing", "cross-tenant", "draft", "future", "retired"])
def test_invalid_or_cross_tenant_rate_references_are_rejected(invalid_kind: str) -> None:
    service = _service_with_rates([])

    with pytest.raises(HTTPException) as exc_info:
        service._resolve_rate(uuid4(), uuid4(), date(2026, 6, 8))

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert "No active published tariff rate" in str(exc_info.value.detail)


def test_ambiguous_effective_rates_are_rejected() -> None:
    service = _service_with_rates([_rate(), _rate(version=2)])

    with pytest.raises(HTTPException) as exc_info:
        service._resolve_rate(uuid4(), uuid4(), date(2026, 6, 8))

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT


def test_published_rate_financial_fields_are_not_editable() -> None:
    rate = _rate()
    repository = SimpleNamespace(get_tariff_rate=lambda _id: rate)
    service = BillingService.__new__(BillingService)
    service.repository = repository  # type: ignore[assignment]

    with pytest.raises(HTTPException) as exc_info:
        service.update_tariff_rate(
            rate.id,
            TariffRateUpdate(unit_price=Decimal("101.00")),
            uuid4(),
            SimpleNamespace(),  # type: ignore[arg-type]
        )

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT
    assert "create a new version" in str(exc_info.value.detail)


def test_overlapping_published_windows_are_rejected() -> None:
    existing = _rate()
    existing.effective_to = datetime(2027, 1, 1, tzinfo=timezone.utc)
    candidate = _rate(version=2, start=date(2026, 7, 1))
    candidate.state = "draft"
    candidate.tariff_plan = existing.tariff_plan
    candidate.catalog_item = existing.catalog_item
    candidate.tariff_plan_id = existing.tariff_plan_id
    candidate.catalog_item_id = existing.catalog_item_id
    repository = SimpleNamespace(
        get_tariff_rate=lambda _id: candidate,
        published_rates_for_pair=lambda *_args: [existing],
    )
    service = BillingService.__new__(BillingService)
    service.repository = repository  # type: ignore[assignment]

    with pytest.raises(HTTPException) as exc_info:
        service.publish_tariff_rate(candidate.id, uuid4(), SimpleNamespace())  # type: ignore[arg-type]

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT
    assert "cannot overlap" in str(exc_info.value.detail)


def test_new_rate_version_changes_future_lines_without_rewriting_old_snapshot() -> None:
    old_rate = _rate(price="100.00", start=date(2026, 1, 1))
    new_rate = _rate(version=2, price="125.00", start=date(2026, 7, 1))
    new_rate.tariff_plan = old_rate.tariff_plan
    new_rate.catalog_item = old_rate.catalog_item
    new_rate.tariff_plan_id = old_rate.tariff_plan_id
    new_rate.catalog_item_id = old_rate.catalog_item_id
    old_rate.effective_to = new_rate.effective_from

    def resolve(*, service_at: datetime, **_kwargs):
        return [new_rate] if service_at >= new_rate.effective_from else [old_rate]

    service = BillingService.__new__(BillingService)
    service.repository = SimpleNamespace(resolve_published_rate=resolve)  # type: ignore[assignment]
    common = {
        "visit_id": uuid4(),
        "service_catalog_item_id": old_rate.catalog_item_id,
        "tariff_plan_id": old_rate.tariff_plan_id,
        "quantity": Decimal("1.00"),
        "insurance_responsibility_amount": Decimal("0.00"),
        "patient_responsibility_amount": Decimal("0.00"),
    }
    old_line = service._build_line_item(
        invoice_id=uuid4(),
        payload=BillingLineItemCreate(service_date=date(2026, 6, 30), **common),
        actor_id=uuid4(),
    )
    old_snapshot = (old_line.unit_price, old_line.tariff_rate_id, old_line.tariff_version_snapshot)
    new_line = service._build_line_item(
        invoice_id=uuid4(),
        payload=BillingLineItemCreate(service_date=date(2026, 7, 1), **common),
        actor_id=uuid4(),
    )

    old_rate.unit_price = Decimal("999.00")
    old_rate.catalog_item.name = "Renamed catalog item"
    assert (old_line.unit_price, old_line.tariff_rate_id, old_line.tariff_version_snapshot) == old_snapshot
    assert old_line.catalog_name_snapshot == "Clinical consultation"
    assert new_line.unit_price == Decimal("125.00")
    assert new_line.tariff_version_snapshot == 2


@pytest.mark.parametrize("operation", ["create", "update"])
def test_issued_invoice_lines_cannot_be_added_or_modified(operation: str) -> None:
    invoice = SimpleNamespace(id=uuid4(), visit_id=uuid4(), patient_id=uuid4(), status="issued")
    line = SimpleNamespace(id=uuid4(), invoice_id=invoice.id)
    repository = SimpleNamespace(get_invoice=lambda _id: invoice, get_line_item=lambda _id: line)
    service = BillingService.__new__(BillingService)
    service.repository = repository  # type: ignore[assignment]
    payload = BillingLineItemCreate(**_line_item_payload(visit_id=invoice.visit_id))

    with pytest.raises(HTTPException) as exc_info:
        if operation == "create":
            service.create_line_item(invoice.id, payload, uuid4(), SimpleNamespace())  # type: ignore[arg-type]
        else:
            service.update_line_item(line.id, BillingLineItemUpdate(quantity=Decimal("2.00")), uuid4(), SimpleNamespace())  # type: ignore[arg-type]

    assert exc_info.value.status_code == status.HTTP_409_CONFLICT


def test_invoice_recalculation_is_deterministic() -> None:
    invoice = SimpleNamespace(
        id=uuid4(),
        status="draft",
        line_items=[
            SimpleNamespace(
                is_void=False,
                status="active",
                total_amount=Decimal("100.00"),
                insurance_responsibility_amount=Decimal("40.00"),
                patient_responsibility_amount=Decimal("60.00"),
            )
        ],
        payments=[],
        updated_by_id=None,
    )
    db = SimpleNamespace(add=lambda _obj: None, flush=lambda: None)
    service = BillingService.__new__(BillingService)
    service.db = db  # type: ignore[assignment]
    service.repository = SimpleNamespace(get_invoice=lambda _id: invoice)  # type: ignore[assignment]

    first = service._recalculate_invoice(invoice, uuid4())
    first_values = (first.subtotal_amount, first.patient_responsibility_amount, first.balance_amount)
    second = service._recalculate_invoice(invoice, uuid4())

    assert (second.subtotal_amount, second.patient_responsibility_amount, second.balance_amount) == first_values


def test_legacy_line_with_null_provenance_remains_readable() -> None:
    now = datetime.now(timezone.utc)
    legacy = SimpleNamespace(
        id=uuid4(),
        invoice_id=uuid4(),
        visit_id=uuid4(),
        service_date=date(2025, 1, 1),
        service_catalog_item_id=None,
        tariff_plan_id=None,
        tariff_rate_id=None,
        service_code="LEGACY",
        cpt_code=None,
        description="Historical manual charge",
        revenue_category=None,
        catalog_code_snapshot=None,
        catalog_name_snapshot=None,
        tariff_code_snapshot=None,
        tariff_version_snapshot=None,
        tariff_effective_from_snapshot=None,
        quantity=Decimal("1.00"),
        unit_price=Decimal("75.00"),
        total_amount=Decimal("75.00"),
        insurance_responsibility_amount=Decimal("0.00"),
        patient_responsibility_amount=Decimal("75.00"),
        status="active",
        is_void=False,
        created_by_id=None,
        updated_by_id=None,
        created_at=now,
        updated_at=now,
    )

    result = BillingLineItemRead.model_validate(legacy)

    assert result.unit_price == Decimal("75.00")
    assert result.tariff_rate_id is None


def test_price_resolution_audit_event_is_emitted(monkeypatch: pytest.MonkeyPatch) -> None:
    rate = _rate()
    captured: list[dict[str, object]] = []
    service = _service_with_rates([rate])
    service.db = SimpleNamespace()  # type: ignore[assignment]
    service.repository.add_audit_event = lambda **kwargs: captured.append(kwargs)  # type: ignore[attr-defined]
    monkeypatch.setattr("app.modules.billing.service.record_audit_log", lambda *_args, **_kwargs: None)

    result = service.resolve_price(
        catalog_item_id=rate.catalog_item_id,
        tariff_plan_id=rate.tariff_plan_id,
        service_date=date(2026, 6, 8),
        actor_id=uuid4(),
        request=SimpleNamespace(),  # type: ignore[arg-type]
    )

    assert result.tariff_rate_id == rate.id
    assert captured[0]["action"] == "resolve_billing_price"
    assert captured[0]["entity_id"] == str(rate.id)


def test_billing_invoice_create_rejects_due_date_before_issue_date() -> None:
    visit_id = uuid4()

    with pytest.raises(ValidationError) as exc_info:
        BillingInvoiceCreate(
            patient_id=uuid4(),
            visit_id=visit_id,
            issue_date=date(2026, 6, 8),
            due_date=date(2026, 6, 7),
            line_items=[BillingLineItemCreate(**_line_item_payload(visit_id=visit_id))],
        )

    assert "due_date cannot be before issue_date" in str(exc_info.value)


def test_billing_invoice_update_rejects_due_date_before_existing_issue_date() -> None:
    invoice = SimpleNamespace(issue_date=date(2026, 6, 8), due_date=date(2026, 6, 30))

    with pytest.raises(HTTPException) as exc_info:
        BillingService._validate_invoice_update_dates(invoice, BillingInvoiceUpdate(due_date=date(2026, 6, 7)))  # type: ignore[arg-type]

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert exc_info.value.detail == "due_date cannot be before issue_date"


def test_billing_invoice_update_allows_clearing_due_date() -> None:
    invoice = SimpleNamespace(issue_date=date(2026, 6, 8), due_date=date(2026, 6, 30))
    BillingService._validate_invoice_update_dates(invoice, BillingInvoiceUpdate(due_date=None))  # type: ignore[arg-type]


def test_billing_read_contract_exposes_human_visit_reference_and_audit_actor() -> None:
    assert "visit_reference" in BillingInvoiceRead.model_fields
    assert "actor" in BillingAuditEventRead.model_fields

    invoice = SimpleNamespace(
        visit=SimpleNamespace(
            admitted_at=datetime(2026, 8, 11, 9, 30, tzinfo=timezone.utc),
            created_at=datetime(2026, 8, 11, 9, 20, tzinfo=timezone.utc),
        ),
        patient=SimpleNamespace(medical_record_number="SYN-PILOT-001"),
    )

    assert BillingInvoice.visit_reference.fget(invoice) == "VIS-20260811-SYN-PILOT-001"
