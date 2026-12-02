"""Import the hospital's price list (services and prices) from a CSV file.

The pilot has no catalog/tariff screen, so the price list is loaded with this
script. It goes through BillingService, so every item, plan and rate is
validated and audited as the named actor exactly as the API would.

CSV columns (header row required, UTF-8):
    code, name, revenue_category, unit_price[, item_type][, description]

Dry run by default: everything runs inside a transaction that is rolled back.
Pass --apply to commit. Re-running is safe: unchanged rows are skipped, a new
price for an existing code becomes a new rate version effective from
--effective-from and supersedes the previous one from that date.

    python -m app.scripts.import_price_list prices.csv --actor-email admin@hospital.az
    python -m app.scripts.import_price_list prices.csv --actor-email admin@hospital.az --apply
"""

from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, Request
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

import app.db.base  # noqa: F401 - register SQLAlchemy models before script execution.
from app.db.session import tenant_session
from app.models.enums import UserRole
from app.models.user import User
from app.modules.billing.models import ServiceCatalogItem, TariffPlan, TariffRate
from app.modules.billing.schemas import CatalogItemType, ServiceCatalogItemCreate, TariffPlanCreate, TariffRateCreate
from app.modules.billing.service import BillingService
from app.scripts.seed_staff import DEFAULT_HOSPITAL_ID

REQUIRED_COLUMNS = ("code", "name", "revenue_category", "unit_price")
IMPORT_ROLES = {UserRole.admin, UserRole.finance_staff}


@dataclass
class ImportSummary:
    items_created: int = 0
    rates_published: int = 0
    rates_repriced: int = 0
    unchanged: int = 0
    errors: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class PriceRow:
    line: int
    code: str
    name: str
    revenue_category: str
    unit_price: Decimal
    item_type: CatalogItemType
    description: str | None


def import_request() -> Request:
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/internal/ops/import-price-list",
            "raw_path": b"/internal/ops/import-price-list",
            "query_string": b"",
            "headers": [(b"user-agent", b"hospital-system-price-list-import/1")],
            "client": ("127.0.0.1", 0),
            "server": ("localhost", 80),
        }
    )


def read_rows(path: Path) -> tuple[list[PriceRow], list[str]]:
    rows: list[PriceRow] = []
    errors: list[str] = []
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = [column for column in REQUIRED_COLUMNS if column not in (reader.fieldnames or [])]
        if missing:
            return [], [f"missing column(s): {', '.join(missing)}"]
        seen: dict[str, int] = {}
        for line, raw in enumerate(reader, start=2):
            values = {key: (value or "").strip() for key, value in raw.items() if key}
            if not any(values.values()):
                continue
            code = values["code"]
            problems = [f"{column} is empty" for column in REQUIRED_COLUMNS if not values.get(column)]
            try:
                unit_price = Decimal(values["unit_price"].replace(",", "."))
                if unit_price <= 0 or unit_price != unit_price.quantize(Decimal("0.01")):
                    problems.append("unit_price must be positive with at most 2 decimals")
            except InvalidOperation:
                unit_price = Decimal("0")
                problems.append(f"unit_price {values['unit_price']!r} is not a number")
            try:
                item_type = CatalogItemType(values.get("item_type") or "service")
            except ValueError:
                item_type = CatalogItemType.service
                problems.append(f"item_type must be one of {', '.join(t.value for t in CatalogItemType)}")
            if code in seen:
                problems.append(f"code {code!r} repeats line {seen[code]}")
            seen.setdefault(code, line)
            if problems:
                errors.append(f"line {line}: " + "; ".join(problems))
                continue
            rows.append(
                PriceRow(
                    line=line,
                    code=code,
                    name=values["name"],
                    revenue_category=values["revenue_category"],
                    unit_price=unit_price,
                    item_type=item_type,
                    description=values.get("description") or None,
                )
            )
    return rows, errors


def _actor(db: Session, email: str) -> User:
    actor = db.scalar(select(User).where(User.email == email.strip().lower()))
    if actor is None or not actor.is_active:
        raise SystemExit(f"No active user {email!r}.")
    if actor.role not in IMPORT_ROLES:
        raise SystemExit(f"{email} is {actor.role.value}; the import needs an admin or finance_staff account.")
    return actor


def _current_rate(db: Session, plan_id: UUID, item_id: UUID, at: datetime) -> TariffRate | None:
    return db.scalar(
        select(TariffRate)
        .where(
            TariffRate.tariff_plan_id == plan_id,
            TariffRate.catalog_item_id == item_id,
            TariffRate.state == "published",
            TariffRate.effective_from <= at,
            (TariffRate.effective_to.is_(None)) | (TariffRate.effective_to > at),
        )
        .order_by(TariffRate.version.desc())
        .limit(1)
    )


def import_price_list_in_session(
    db: Session,
    rows: list[PriceRow],
    *,
    actor: User,
    plan_code: str,
    plan_name: str,
    currency: str,
    effective_from: date,
) -> ImportSummary:
    summary = ImportSummary()
    service = BillingService(db)
    request = import_request()
    starts_at = datetime.combine(effective_from, time.min, tzinfo=timezone.utc)

    plan = db.scalar(select(TariffPlan).where(TariffPlan.code == plan_code))
    if plan is None:
        plan = service.create_tariff_plan(
            TariffPlanCreate(code=plan_code, name=plan_name, currency=currency), actor.id, request
        )
        summary.notes.append(f"created tariff plan {plan_code}")
    if plan.state == "draft":
        plan = service.activate_tariff_plan(plan.id, actor.id, request)
    if plan.state != "active":
        summary.errors.append(f"tariff plan {plan_code} is {plan.state}; it must be active")
        return summary
    if plan.currency != currency:
        summary.errors.append(f"tariff plan {plan_code} is in {plan.currency}, not {currency}")
        return summary

    for row in rows:
        try:
            with db.begin_nested():
                item = db.scalar(select(ServiceCatalogItem).where(ServiceCatalogItem.code == row.code))
                if item is None:
                    item = service.create_catalog_item(
                        ServiceCatalogItemCreate(
                            code=row.code,
                            name=row.name,
                            revenue_category=row.revenue_category,
                            item_type=row.item_type,
                            description=row.description,
                        ),
                        actor.id,
                        request,
                    )
                    summary.items_created += 1
                elif not item.is_active:
                    raise ValueError(f"catalog item {row.code} exists but is inactive")
                elif item.name != row.name:
                    summary.notes.append(f"line {row.line}: {row.code} keeps existing name {item.name!r}")

                current = _current_rate(db, plan.id, item.id, starts_at)
                if current is not None and current.unit_price == row.unit_price:
                    summary.unchanged += 1
                    continue
                rate = service.create_tariff_rate(
                    TariffRateCreate(
                        tariff_plan_id=plan.id,
                        catalog_item_id=item.id,
                        effective_from=starts_at,
                        unit_price=row.unit_price,
                    ),
                    actor.id,
                    request,
                )
                service.publish_tariff_rate(rate.id, actor.id, request)
                if current is None:
                    summary.rates_published += 1
                else:
                    summary.rates_repriced += 1
                    summary.notes.append(
                        f"line {row.line}: {row.code} {current.unit_price} -> {row.unit_price} from {effective_from}"
                    )
        except HTTPException as exc:
            summary.errors.append(f"line {row.line} ({row.code}): {exc.detail}")
        except (ValidationError, ValueError) as exc:
            summary.errors.append(f"line {row.line} ({row.code}): {exc}")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--actor-email", required=True, help="admin or finance_staff account the changes are audited under")
    parser.add_argument("--plan-code", default="STANDARD")
    parser.add_argument("--plan-name", default="Standard price list")
    parser.add_argument("--currency", default="AZN")
    parser.add_argument("--effective-from", type=date.fromisoformat, default=date.today())
    parser.add_argument("--hospital-id", type=UUID, default=DEFAULT_HOSPITAL_ID)
    parser.add_argument("--apply", action="store_true", help="commit the import (default is a dry run)")
    args = parser.parse_args(argv)

    rows, errors = read_rows(args.csv_path)
    if errors:
        print("The CSV has problems; nothing was imported:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1

    with tenant_session(args.hospital_id) as db:
        actor = _actor(db, args.actor_email)
        summary = import_price_list_in_session(
            db,
            rows,
            actor=actor,
            plan_code=args.plan_code,
            plan_name=args.plan_name,
            currency=args.currency,
            effective_from=args.effective_from,
        )
        if summary.errors or not args.apply:
            db.rollback()
        else:
            db.commit()

    mode = "APPLIED" if args.apply and not summary.errors else "DRY RUN (rolled back)"
    print(f"{mode}: {len(rows)} rows from {args.csv_path}")
    print(f"  new services:     {summary.items_created}")
    print(f"  new prices:       {summary.rates_published}")
    print(f"  changed prices:   {summary.rates_repriced}")
    print(f"  unchanged:        {summary.unchanged}")
    for note in summary.notes:
        print(f"  note: {note}")
    if summary.errors:
        print("Errors (nothing was committed):", file=sys.stderr)
        for error in summary.errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
