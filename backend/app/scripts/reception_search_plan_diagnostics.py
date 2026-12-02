from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Iterable
from uuid import UUID

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection

from app.core.config import settings

IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
DEFAULT_QUERY_TEXT = "search"
DEFAULT_LIMIT = 100
DEFAULT_MAX_TOTAL_COST = 100_000.0
DEFAULT_MAX_PLAN_ROWS = 100_000
DEFAULT_MAX_SEQUENTIAL_SCAN_ROWS = 10_000
DEFAULT_MAX_SEQUENTIAL_SCAN_COST = 50_000.0
DEFAULT_STATEMENT_TIMEOUT_MS = 30_000
PLACEHOLDER_HOSPITAL_ID = "00000000-0000-0000-0000-000000000001"


@dataclass(frozen=True)
class PlanThresholds:
    max_total_cost: float = DEFAULT_MAX_TOTAL_COST
    max_plan_rows: int = DEFAULT_MAX_PLAN_ROWS
    max_sequential_scan_rows: int = DEFAULT_MAX_SEQUENTIAL_SCAN_ROWS
    max_sequential_scan_cost: float = DEFAULT_MAX_SEQUENTIAL_SCAN_COST


@dataclass(frozen=True)
class ReceptionSearchPlanIssue:
    category: str
    query: str
    relation_name: str | None
    node_type: str | None
    metric: str | None
    observed: float | int | str | None
    threshold: float | int | str | None
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QuerySpec:
    name: str
    sql: str
    params: dict[str, Any]


@dataclass(frozen=True)
class QueryContext:
    schema_name: str
    hospital_id: str
    q: str | None
    date_from: date | None
    date_to: date | None
    limit: int

    @property
    def search_pattern(self) -> str | None:
        if self.q is None:
            return None
        value = self.q.strip()
        if not value:
            return None
        return f"%{value}%"

    @property
    def date_from_datetime(self) -> datetime | None:
        if self.date_from is None:
            return None
        return datetime.combine(self.date_from, time.min, tzinfo=timezone.utc)

    @property
    def date_to_exclusive_datetime(self) -> datetime | None:
        if self.date_to is None:
            return None
        return datetime.combine(self.date_to + timedelta(days=1), time.min, tzinfo=timezone.utc)


def run_reception_search_plan_diagnostics(
    connection: Connection,
    *,
    hospital_id: str | None = None,
    q: str | None = DEFAULT_QUERY_TEXT,
    date_from: date | None = None,
    date_to: date | None = None,
    schema_name: str = "public",
    limit: int = DEFAULT_LIMIT,
    thresholds: PlanThresholds | None = None,
) -> list[ReceptionSearchPlanIssue]:
    thresholds = thresholds or PlanThresholds()
    if connection.dialect.name != "postgresql":
        return [
            ReceptionSearchPlanIssue(
                category="reception_search_plan_unavailable",
                query="all",
                relation_name=None,
                node_type=None,
                metric=None,
                observed=connection.dialect.name,
                threshold="postgresql",
                detail="Reception search plan diagnostics require PostgreSQL EXPLAIN (FORMAT JSON).",
            )
        ]

    issues: list[ReceptionSearchPlanIssue] = []
    try:
        resolved_hospital_id = hospital_id or _first_hospital_id(connection, schema_name=schema_name)
    except Exception as exc:  # pragma: no cover - exact catalog errors vary by platform.
        return [
            ReceptionSearchPlanIssue(
                category="reception_search_plan_unavailable",
                query="all",
                relation_name="hospitals",
                node_type=None,
                metric=None,
                observed=exc.__class__.__name__,
                threshold=None,
                detail=f"Could not resolve a hospital context for plan diagnostics: {exc}",
            )
        ]
    if resolved_hospital_id is None:
        resolved_hospital_id = PLACEHOLDER_HOSPITAL_ID
        issues.append(
            ReceptionSearchPlanIssue(
                category="reception_search_plan_missing_context",
                query="all",
                relation_name="hospitals",
                node_type=None,
                metric="hospital_id",
                observed=None,
                threshold="required",
                detail=(
                    "No --hospital-id was supplied and no hospital row was available; "
                    "plans used the placeholder default hospital id."
                ),
            )
        )

    context = QueryContext(
        schema_name=schema_name,
        hospital_id=resolved_hospital_id,
        q=q,
        date_from=date_from,
        date_to=date_to,
        limit=max(limit, 1),
    )
    for spec in _query_specs(context):
        try:
            explain_payload = _explain_json(connection, spec)
        except Exception as exc:  # pragma: no cover - exact DB errors vary by platform.
            issues.append(
                ReceptionSearchPlanIssue(
                    category="reception_search_plan_unavailable",
                    query=spec.name,
                    relation_name=None,
                    node_type=None,
                    metric=None,
                    observed=exc.__class__.__name__,
                    threshold=None,
                    detail=f"Could not collect EXPLAIN JSON for {spec.name}: {exc}",
                )
            )
            continue
        issues.extend(evaluate_explain_json(spec.name, explain_payload, thresholds=thresholds))

    return sorted(
        issues,
        key=lambda issue: (
            issue.category,
            issue.query,
            issue.relation_name or "",
            issue.node_type or "",
            issue.metric or "",
            str(issue.observed),
            str(issue.threshold),
        ),
    )


def evaluate_explain_json(
    query_name: str,
    explain_payload: Any,
    *,
    thresholds: PlanThresholds,
) -> list[ReceptionSearchPlanIssue]:
    root = _extract_root_plan(explain_payload)
    if root is None:
        return [
            ReceptionSearchPlanIssue(
                category="reception_search_plan_unavailable",
                query=query_name,
                relation_name=None,
                node_type=None,
                metric=None,
                observed=None,
                threshold="Plan",
                detail="EXPLAIN JSON did not include a root Plan object.",
            )
        ]

    issues: list[ReceptionSearchPlanIssue] = []
    root_total_cost = _float_metric(root, "Total Cost")
    if root_total_cost is not None and root_total_cost > thresholds.max_total_cost:
        issues.append(
            ReceptionSearchPlanIssue(
                category="reception_search_plan_high_cost",
                query=query_name,
                relation_name=_relation_name(root),
                node_type=_node_type(root),
                metric="total_cost",
                observed=root_total_cost,
                threshold=thresholds.max_total_cost,
                detail="Root plan total cost exceeds the configured warning threshold.",
            )
        )

    for node in _walk_plan_nodes(root):
        plan_rows = _int_metric(node, "Plan Rows")
        total_cost = _float_metric(node, "Total Cost")
        node_type = _node_type(node)
        relation_name = _relation_name(node)

        if plan_rows is not None and plan_rows > thresholds.max_plan_rows:
            issues.append(
                ReceptionSearchPlanIssue(
                    category="reception_search_plan_large_estimated_rows",
                    query=query_name,
                    relation_name=relation_name,
                    node_type=node_type,
                    metric="plan_rows",
                    observed=plan_rows,
                    threshold=thresholds.max_plan_rows,
                    detail="Plan node estimated rows exceed the configured warning threshold.",
                )
            )

        if not _is_sequential_scan(node_type):
            continue
        exceeds_row_threshold = plan_rows is not None and plan_rows >= thresholds.max_sequential_scan_rows
        exceeds_cost_threshold = total_cost is not None and total_cost >= thresholds.max_sequential_scan_cost
        if exceeds_row_threshold or exceeds_cost_threshold:
            observed_parts: list[str] = []
            if plan_rows is not None:
                observed_parts.append(f"rows={plan_rows}")
            if total_cost is not None:
                observed_parts.append(f"cost={total_cost}")
            issues.append(
                ReceptionSearchPlanIssue(
                    category="reception_search_plan_sequential_scan",
                    query=query_name,
                    relation_name=relation_name,
                    node_type=node_type,
                    metric="seq_scan_rows_or_cost",
                    observed=", ".join(observed_parts),
                    threshold=(
                        f"rows>={thresholds.max_sequential_scan_rows} "
                        f"or cost>={thresholds.max_sequential_scan_cost}"
                    ),
                    detail="Sequential scan node exceeds the configured row or cost warning threshold.",
                )
            )

    return sorted(
        issues,
        key=lambda issue: (
            issue.category,
            issue.query,
            issue.relation_name or "",
            issue.node_type or "",
            issue.metric or "",
            str(issue.observed),
        ),
    )


def _query_specs(context: QueryContext) -> tuple[QuerySpec, ...]:
    return (
        _patients_query(context),
        _visits_query(context),
        _inpatient_admissions_query(context),
        _billing_invoices_query(context),
        _billing_summary_attachment_query(context),
        _insurance_summary_attachment_query(context),
    )


def _patients_query(context: QueryContext) -> QuerySpec:
    patients = _table(context.schema_name, "patients")
    params = _base_params(context)
    predicates = [
        "p.hospital_id = cast(:hospital_id as uuid)",
        "p.is_deleted is false",
        *_date_predicates("p.created_at", context, params),
        _patient_search_predicate("p", context),
    ]
    sql = f"""
        select p.id
        from {patients} as p
        where {_and(predicates)}
        order by p.created_at desc, p.id desc
        limit :limit
    """
    return QuerySpec(name="patients", sql=sql, params=params)


def _visits_query(context: QueryContext) -> QuerySpec:
    patients = _table(context.schema_name, "patients")
    visits = _table(context.schema_name, "visits")
    params = _base_params(context)
    entry_date = "coalesce(v.admitted_at, v.created_at)"
    predicates = [
        "v.hospital_id = cast(:hospital_id as uuid)",
        "p.hospital_id = cast(:hospital_id as uuid)",
        "p.is_deleted is false",
        *_date_predicates(entry_date, context, params),
        _visit_search_predicate(context),
    ]
    sql = f"""
        select v.id
        from {visits} as v
        join {patients} as p on p.id = v.patient_id
        where {_and(predicates)}
        order by {entry_date} desc, v.created_at desc, v.id desc
        limit :limit
    """
    return QuerySpec(name="visits_join_patients", sql=sql, params=params)


def _inpatient_admissions_query(context: QueryContext) -> QuerySpec:
    admissions = _table(context.schema_name, "inpatient_admissions")
    patients = _table(context.schema_name, "patients")
    params = _base_params(context)
    entry_date = "coalesce(a.admitted_at, a.created_at)"
    predicates = [
        "a.hospital_id = cast(:hospital_id as uuid)",
        "p.hospital_id = cast(:hospital_id as uuid)",
        "p.is_deleted is false",
        *_date_predicates(entry_date, context, params),
        _admission_search_predicate(context),
    ]
    sql = f"""
        select a.id
        from {admissions} as a
        join {patients} as p on p.id = a.patient_id
        where {_and(predicates)}
        order by {entry_date} desc, a.created_at desc, a.id desc
        limit :limit
    """
    return QuerySpec(name="inpatient_admissions_join_patients", sql=sql, params=params)


def _billing_invoices_query(context: QueryContext) -> QuerySpec:
    invoices = _table(context.schema_name, "billing_invoices")
    patients = _table(context.schema_name, "patients")
    visits = _table(context.schema_name, "visits")
    claims = _table(context.schema_name, "insurance_claims")
    params = _base_params(context)
    predicates = [
        "i.hospital_id = cast(:hospital_id as uuid)",
        "p.hospital_id = cast(:hospital_id as uuid)",
        "v.hospital_id = cast(:hospital_id as uuid)",
        "(c.id is null or c.hospital_id = cast(:hospital_id as uuid))",
        "p.is_deleted is false",
        *_date_predicates("i.created_at", context, params),
        _invoice_search_predicate(context),
    ]
    sql = f"""
        select i.id
        from {invoices} as i
        join {patients} as p on p.id = i.patient_id
        join {visits} as v on v.id = i.visit_id
        left join {claims} as c on c.id = i.insurance_claim_id
        where {_and(predicates)}
        order by i.created_at desc, i.id desc
        limit :limit
    """
    return QuerySpec(name="billing_invoices_join_patients_visits_claims", sql=sql, params=params)


def _billing_summary_attachment_query(context: QueryContext) -> QuerySpec:
    patients = _table(context.schema_name, "patients")
    visits = _table(context.schema_name, "visits")
    invoices = _table(context.schema_name, "billing_invoices")
    params = _base_params(context)
    patient_predicates = [
        "p.hospital_id = cast(:hospital_id as uuid)",
        "p.is_deleted is false",
        _patient_search_predicate("p", context),
    ]
    visit_predicates = [
        "v.hospital_id = cast(:hospital_id as uuid)",
        _visit_search_predicate(context),
    ]
    sql = f"""
        with matched_patients as (
            select p.id
            from {patients} as p
            where {_and(patient_predicates)}
            order by p.created_at desc, p.id desc
            limit :limit
        ),
        matched_visits as (
            select v.id
            from {visits} as v
            join {patients} as p on p.id = v.patient_id
            where {_and(visit_predicates + ["p.hospital_id = cast(:hospital_id as uuid)", "p.is_deleted is false"])}
            order by coalesce(v.admitted_at, v.created_at) desc, v.created_at desc, v.id desc
            limit :limit
        )
        select i.id
        from {invoices} as i
        where i.hospital_id = cast(:hospital_id as uuid)
          and (
            i.patient_id in (select id from matched_patients)
            or i.visit_id in (select id from matched_visits)
          )
        order by i.created_at desc, i.id desc
        limit :limit
    """
    return QuerySpec(name="billing_summary_attachment", sql=sql, params=params)


def _insurance_summary_attachment_query(context: QueryContext) -> QuerySpec:
    patients = _table(context.schema_name, "patients")
    visits = _table(context.schema_name, "visits")
    claims = _table(context.schema_name, "insurance_claims")
    policies = _table(context.schema_name, "patient_insurance_policies")
    authorizations = _table(context.schema_name, "insurance_authorizations")
    params = _base_params(context)
    patient_predicates = [
        "p.hospital_id = cast(:hospital_id as uuid)",
        "p.is_deleted is false",
        _patient_search_predicate("p", context),
    ]
    visit_predicates = [
        "v.hospital_id = cast(:hospital_id as uuid)",
        _visit_search_predicate(context),
    ]
    sql = f"""
        with matched_patients as (
            select p.id
            from {patients} as p
            where {_and(patient_predicates)}
            order by p.created_at desc, p.id desc
            limit :limit
        ),
        matched_visits as (
            select v.id
            from {visits} as v
            join {patients} as p on p.id = v.patient_id
            where {_and(visit_predicates + ["p.hospital_id = cast(:hospital_id as uuid)", "p.is_deleted is false"])}
            order by coalesce(v.admitted_at, v.created_at) desc, v.created_at desc, v.id desc
            limit :limit
        )
        select attachment_id
        from (
            select c.id as attachment_id, c.created_at as attachment_created_at
            from {claims} as c
            where c.hospital_id = cast(:hospital_id as uuid)
              and (
                c.patient_id in (select id from matched_patients)
                or c.visit_id in (select id from matched_visits)
              )

            union all

            select pol.id as attachment_id, pol.created_at as attachment_created_at
            from {policies} as pol
            where pol.hospital_id = cast(:hospital_id as uuid)
              and pol.patient_id in (select id from matched_patients)

            union all

            select auth.id as attachment_id, auth.created_at as attachment_created_at
            from {authorizations} as auth
            where auth.hospital_id = cast(:hospital_id as uuid)
              and (
                auth.patient_id in (select id from matched_patients)
                or auth.visit_id in (select id from matched_visits)
              )
        ) as attachment_rows
        order by attachment_created_at desc, attachment_id desc
        limit :limit
    """
    return QuerySpec(name="insurance_summary_attachment", sql=sql, params=params)


def _base_params(context: QueryContext) -> dict[str, Any]:
    params: dict[str, Any] = {
        "hospital_id": context.hospital_id,
        "limit": context.limit,
    }
    if context.search_pattern is not None:
        params["search"] = context.search_pattern
    if context.date_from_datetime is not None:
        params["date_from"] = context.date_from_datetime
    if context.date_to_exclusive_datetime is not None:
        params["date_to"] = context.date_to_exclusive_datetime
    return params


def _date_predicates(column_sql: str, context: QueryContext, params: dict[str, Any]) -> list[str]:
    predicates: list[str] = []
    if context.date_from_datetime is not None:
        params["date_from"] = context.date_from_datetime
        predicates.append(f"{column_sql} >= cast(:date_from as timestamptz)")
    if context.date_to_exclusive_datetime is not None:
        params["date_to"] = context.date_to_exclusive_datetime
        predicates.append(f"{column_sql} < cast(:date_to as timestamptz)")
    return predicates


def _patient_search_predicate(alias: str, context: QueryContext) -> str:
    if context.search_pattern is None:
        return "true"
    return _or(
        [
            f"{alias}.medical_record_number ilike :search",
            f"{alias}.first_name ilike :search",
            f"{alias}.middle_name ilike :search",
            f"{alias}.last_name ilike :search",
            f"{alias}.phone ilike :search",
            f"{alias}.email ilike :search",
        ]
    )


def _visit_search_predicate(context: QueryContext) -> str:
    if context.search_pattern is None:
        return "true"
    return _or(
        [
            "v.reason_for_visit ilike :search",
            "v.notes ilike :search",
            "v.visit_type ilike :search",
            "v.service_type ilike :search",
            "p.medical_record_number ilike :search",
            "p.first_name ilike :search",
            "p.middle_name ilike :search",
            "p.last_name ilike :search",
        ]
    )


def _admission_search_predicate(context: QueryContext) -> str:
    if context.search_pattern is None:
        return "true"
    return _or(
        [
            "a.admission_number ilike :search",
            "a.admission_reason ilike :search",
            "p.medical_record_number ilike :search",
            "p.first_name ilike :search",
            "p.middle_name ilike :search",
            "p.last_name ilike :search",
        ]
    )


def _invoice_search_predicate(context: QueryContext) -> str:
    if context.search_pattern is None:
        return "true"
    return _or(
        [
            "i.invoice_number ilike :search",
            "p.medical_record_number ilike :search",
            "p.first_name ilike :search",
            "p.middle_name ilike :search",
            "p.last_name ilike :search",
            "c.claim_number ilike :search",
        ]
    )


def _explain_json(connection: Connection, spec: QuerySpec) -> Any:
    return connection.execute(text(f"explain (format json) {spec.sql}"), spec.params).scalar_one()


def _first_hospital_id(connection: Connection, *, schema_name: str) -> str | None:
    row = connection.execute(
        text(
            f"""
            select id::text
            from {_table(schema_name, "hospitals")}
            order by id
            limit 1
            """
        )
    ).first()
    if row is None:
        return None
    return str(row[0])


def _extract_root_plan(explain_payload: Any) -> dict[str, Any] | None:
    payload = explain_payload
    if isinstance(payload, str):
        payload = json.loads(payload)
    if isinstance(payload, tuple) and payload:
        payload = payload[0]
    if isinstance(payload, list) and payload:
        first = payload[0]
        if isinstance(first, dict) and isinstance(first.get("Plan"), dict):
            return first["Plan"]
    if isinstance(payload, dict) and isinstance(payload.get("Plan"), dict):
        return payload["Plan"]
    return None


def _walk_plan_nodes(plan: dict[str, Any]) -> Iterable[dict[str, Any]]:
    yield plan
    for child in plan.get("Plans", []) or []:
        if isinstance(child, dict):
            yield from _walk_plan_nodes(child)


def _node_type(node: dict[str, Any]) -> str | None:
    value = node.get("Node Type")
    return str(value) if value is not None else None


def _relation_name(node: dict[str, Any]) -> str | None:
    value = node.get("Relation Name")
    return str(value) if value is not None else None


def _float_metric(node: dict[str, Any], key: str) -> float | None:
    value = node.get(key)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int_metric(node: dict[str, Any], key: str) -> int | None:
    value = node.get(key)
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _is_sequential_scan(node_type: str | None) -> bool:
    return node_type is not None and node_type.endswith("Seq Scan")


def _table(schema_name: str, table_name: str) -> str:
    return f"{_q(schema_name)}.{_q(table_name)}"


def _q(identifier: str) -> str:
    if not IDENTIFIER_RE.match(identifier):
        raise ValueError(f"Unsafe SQL identifier: {identifier}")
    return f'"{identifier}"'


def _and(predicates: Iterable[str]) -> str:
    return "\n          and ".join(f"({predicate})" for predicate in predicates if predicate)


def _or(predicates: Iterable[str]) -> str:
    return "(" + "\n           or ".join(f"({predicate})" for predicate in predicates if predicate) + ")"


def _begin_read_only_transaction(connection: Connection, *, statement_timeout_ms: int):
    transaction = connection.begin()
    if connection.dialect.name == "postgresql":
        connection.execute(text("set transaction read only"))
        timeout = max(statement_timeout_ms, 1)
        connection.execute(text(f"set local statement_timeout = '{timeout}ms'"))
    elif connection.dialect.name == "sqlite":
        connection.execute(text("pragma query_only = on"))
    return transaction


def _end_read_only_transaction(connection: Connection, transaction) -> None:
    try:
        transaction.commit()
    finally:
        if connection.dialect.name == "sqlite":
            connection.execute(text("pragma query_only = off"))


def _date_arg(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected YYYY-MM-DD") from exc


def _uuid_arg(value: str) -> str:
    try:
        return str(UUID(value))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected UUID") from exc


def _non_negative_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected a number") from exc
    if parsed < 0:
        raise argparse.ArgumentTypeError("expected a non-negative number")
    return parsed


def _non_negative_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected an integer") from exc
    if parsed < 0:
        raise argparse.ArgumentTypeError("expected a non-negative integer")
    return parsed


def _positive_int(value: str) -> int:
    parsed = _non_negative_int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return parsed


def _format_issue(issue: ReceptionSearchPlanIssue) -> str:
    target = issue.query
    if issue.relation_name:
        target = f"{target} {issue.relation_name}"
    if issue.node_type:
        target = f"{target} [{issue.node_type}]"
    metric = ""
    if issue.metric:
        metric = f" {issue.metric}={issue.observed} threshold={issue.threshold}."
    return f"- {issue.category}: {target}.{metric} {issue.detail}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only PostgreSQL EXPLAIN diagnostics for Global Reception Search query plans."
    )
    parser.add_argument(
        "--database-url",
        default=settings.DATABASE_URL,
        help="SQLAlchemy database URL. Defaults to DATABASE_URL from app settings.",
    )
    parser.add_argument(
        "--hospital-id",
        type=_uuid_arg,
        help="Hospital UUID to use for tenant-scoped plan checks. Defaults to the first hospital row if available.",
    )
    parser.add_argument(
        "--q",
        default=DEFAULT_QUERY_TEXT,
        help="Non-PHI query text used for ILIKE search predicates. Defaults to a synthetic token.",
    )
    parser.add_argument("--date-from", type=_date_arg, help="Optional lower entry-date bound, YYYY-MM-DD.")
    parser.add_argument("--date-to", type=_date_arg, help="Optional upper entry-date bound, YYYY-MM-DD.")
    parser.add_argument("--schema", default="public", help="Application schema to inspect. Defaults to public.")
    parser.add_argument("--limit", type=_positive_int, default=DEFAULT_LIMIT, help="Representative page fetch limit.")
    parser.add_argument(
        "--max-total-cost",
        type=_non_negative_float,
        default=DEFAULT_MAX_TOTAL_COST,
        help="Warn when a root plan Total Cost exceeds this value.",
    )
    parser.add_argument(
        "--max-plan-rows",
        type=_non_negative_int,
        default=DEFAULT_MAX_PLAN_ROWS,
        help="Warn when any plan node estimated rows exceeds this value.",
    )
    parser.add_argument(
        "--max-sequential-scan-rows",
        type=_non_negative_int,
        default=DEFAULT_MAX_SEQUENTIAL_SCAN_ROWS,
        help="Warn when a sequential scan node estimated rows is at least this value.",
    )
    parser.add_argument(
        "--max-sequential-scan-cost",
        type=_non_negative_float,
        default=DEFAULT_MAX_SEQUENTIAL_SCAN_COST,
        help="Warn when a sequential scan node Total Cost is at least this value.",
    )
    parser.add_argument(
        "--statement-timeout-ms",
        type=_positive_int,
        default=DEFAULT_STATEMENT_TIMEOUT_MS,
        help="Local statement timeout for collecting plans. Defaults to 30000.",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    args = parser.parse_args(argv)

    thresholds = PlanThresholds(
        max_total_cost=args.max_total_cost,
        max_plan_rows=args.max_plan_rows,
        max_sequential_scan_rows=args.max_sequential_scan_rows,
        max_sequential_scan_cost=args.max_sequential_scan_cost,
    )

    engine = create_engine(args.database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            transaction = _begin_read_only_transaction(
                connection,
                statement_timeout_ms=args.statement_timeout_ms,
            )
            try:
                issues = run_reception_search_plan_diagnostics(
                    connection,
                    hospital_id=args.hospital_id,
                    q=args.q,
                    date_from=args.date_from,
                    date_to=args.date_to,
                    schema_name=args.schema,
                    limit=args.limit,
                    thresholds=thresholds,
                )
            except Exception:
                transaction.rollback()
                raise
            else:
                _end_read_only_transaction(connection, transaction)
    finally:
        engine.dispose()

    if args.json:
        print(json.dumps([issue.to_dict() for issue in issues], indent=2, sort_keys=True))
    elif issues:
        print(f"Reception search plan diagnostics found {len(issues)} issue(s):", file=sys.stderr)
        for issue in issues:
            print(_format_issue(issue), file=sys.stderr)
    else:
        print("Reception search plan diagnostics passed: no configured query-plan warning thresholds were crossed.")

    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
