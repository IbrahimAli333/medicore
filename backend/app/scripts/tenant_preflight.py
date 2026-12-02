from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Connection

from app.core.config import settings

HARDENING_MIGRATION = Path(__file__).resolve().parents[2] / "alembic/versions/202605270006_tenant_architecture_hardening.py"
IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

AI_NOTIFICATION_TENANT_IDENTITY_TABLES: tuple[str, ...] = (
    "ai_assistant_sessions",
    "ai_assistant_messages",
    "ai_suggestions",
    "ai_audit_events",
)

AI_NOTIFICATION_TENANT_FKS: tuple[tuple[str, str, str], ...] = (
    ("ai_assistant_sessions", "patient_id", "patients"),
    ("ai_assistant_messages", "session_id", "ai_assistant_sessions"),
    ("ai_suggestions", "session_id", "ai_assistant_sessions"),
    ("ai_suggestions", "message_id", "ai_assistant_messages"),
    ("ai_suggestions", "patient_id", "patients"),
    ("ai_audit_events", "session_id", "ai_assistant_sessions"),
    ("ai_audit_events", "suggestion_id", "ai_suggestions"),
    ("ai_audit_events", "patient_id", "patients"),
)

AI_NOTIFICATION_USER_MEMBERSHIP_FKS: tuple[tuple[str, str], ...] = (
    ("ai_assistant_sessions", "requesting_user_id"),
    ("ai_suggestions", "requesting_user_id"),
    ("ai_suggestions", "accepted_by_id"),
    ("ai_suggestions", "rejected_by_id"),
    ("ai_audit_events", "actor_id"),
    ("notifications", "target_user_id"),
    ("notifications", "created_by_id"),
)

USER_NOTIFICATION_STATE_TENANT_IDENTITY_TABLES: tuple[str, ...] = ("user_notification_states",)

USER_NOTIFICATION_STATE_TENANT_FKS: tuple[tuple[str, str, str], ...] = (
    ("user_notification_states", "notification_id", "notifications"),
)

USER_NOTIFICATION_STATE_USER_MEMBERSHIP_FKS: tuple[tuple[str, str], ...] = (
    ("user_notification_states", "user_id"),
)

MODULE_AUDIT_TENANT_FKS: tuple[tuple[str, str, str], ...] = (
    ("billing_audit_events", "patient_id", "patients"),
    ("billing_audit_events", "invoice_id", "billing_invoices"),
    ("billing_audit_events", "payment_id", "billing_payments"),
    ("insurance_audit_events", "patient_id", "patients"),
    ("insurance_audit_events", "claim_id", "insurance_claims"),
    ("insurance_audit_events", "policy_id", "patient_insurance_policies"),
    ("lab_audit_events", "patient_id", "patients"),
    ("lab_audit_events", "order_id", "lab_orders"),
    ("lab_audit_events", "specimen_id", "lab_specimens"),
    ("lab_audit_events", "result_id", "lab_results"),
    ("imaging_audit_events", "patient_id", "patients"),
    ("imaging_audit_events", "order_id", "imaging_orders"),
    ("imaging_audit_events", "report_id", "imaging_reports"),
    ("imaging_audit_events", "critical_finding_id", "imaging_critical_findings"),
    ("pharmacy_audit_events", "patient_id", "patients"),
    ("pharmacy_audit_events", "order_id", "pharmacy_medication_orders"),
    ("pharmacy_audit_events", "medication_id", "pharmacy_medication_catalog"),
    ("pharmacy_audit_events", "warning_id", "pharmacy_medication_warnings"),
    ("pharmacy_audit_events", "dispense_id", "pharmacy_medication_dispenses"),
    ("pharmacy_audit_events", "administration_id", "pharmacy_medication_administrations"),
    ("inventory_audit_events", "item_id", "inventory_items"),
    ("inventory_audit_events", "stock_lot_id", "inventory_stock_lots"),
    ("inventory_audit_events", "movement_id", "inventory_stock_movements"),
    ("inventory_audit_events", "purchase_order_id", "inventory_purchase_orders"),
    ("inventory_audit_events", "transfer_id", "inventory_stock_transfers"),
    ("inventory_audit_events", "vendor_id", "inventory_vendors"),
    ("inpatient_audit_events", "admission_id", "inpatient_admissions"),
    ("inpatient_audit_events", "patient_id", "patients"),
    ("inpatient_audit_events", "ward_id", "inpatient_wards"),
    ("inpatient_audit_events", "bed_id", "inpatient_beds"),
    ("ed_audit_events", "encounter_id", "ed_encounters"),
    ("ed_audit_events", "patient_id", "patients"),
    ("ed_audit_events", "department_id", "departments"),
    ("surgery_audit_events", "case_id", "surgical_cases"),
    ("surgery_audit_events", "patient_id", "patients"),
    ("surgery_audit_events", "department_id", "departments"),
    ("clinical_audit_events", "patient_id", "patients"),
    ("clinical_audit_events", "visit_id", "visits"),
    ("clinical_audit_events", "admission_id", "inpatient_admissions"),
)

MODULE_AUDIT_USER_MEMBERSHIP_FKS: tuple[tuple[str, str], ...] = (
    ("billing_audit_events", "actor_id"),
    ("insurance_audit_events", "actor_id"),
    ("lab_audit_events", "actor_id"),
    ("imaging_audit_events", "actor_id"),
    ("pharmacy_audit_events", "actor_id"),
    ("inventory_audit_events", "actor_id"),
    ("inpatient_audit_events", "actor_id"),
    ("ed_audit_events", "actor_id"),
    ("surgery_audit_events", "actor_id"),
    ("clinical_audit_events", "actor_id"),
)

# The preflight starts from the original tenant-hardening migration metadata,
# then applies head-state replacements for relationships superseded by later
# migrations. This keeps strict-schema checks useful after a legacy column is
# intentionally renamed or consolidated.
TENANT_FK_HEAD_REPLACEMENTS: dict[
    tuple[str, str, str], tuple[str, str, str]
] = {
    ("patients", "insurance_company_id", "insurance_companies"): (
        "patients",
        "insurance_provider_id",
        "insurance_providers",
    ),
}


@dataclass(frozen=True)
class TenantIntegrityIssue:
    category: str
    table: str
    count: int
    column: str | None = None
    referenced_table: str | None = None
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class SchemaSnapshot:
    def __init__(self, connection: Connection) -> None:
        self.inspector = inspect(connection)
        self._tables: set[str] | None = None
        self._columns: dict[str, set[str]] = {}

    def has_table(self, table_name: str) -> bool:
        if self._tables is None:
            self._tables = set(self.inspector.get_table_names())
        return table_name in self._tables

    def has_columns(self, table_name: str, *column_names: str) -> bool:
        columns = self.columns(table_name)
        return all(column_name in columns for column_name in column_names)

    def columns(self, table_name: str) -> set[str]:
        if table_name not in self._columns:
            self._columns[table_name] = {column["name"] for column in self.inspector.get_columns(table_name)}
        return self._columns[table_name]


def run_preflight(
    connection: Connection,
    *,
    strict_schema: bool = False,
    include_candidate_gaps: bool = False,
) -> list[TenantIntegrityIssue]:
    metadata = _load_hardening_metadata()
    schema = SchemaSnapshot(connection)
    issues: list[TenantIntegrityIssue] = []

    if not schema.has_table("hospitals"):
        return _schema_issue(issues, strict_schema, "hospitals", "table is required for tenant preflight")

    _check_hospital_ids(
        connection,
        schema,
        issues,
        metadata["tenant_identity_tables"],
        strict_schema=strict_schema,
    )
    _check_hospital_ids(
        connection,
        schema,
        issues,
        AI_NOTIFICATION_TENANT_IDENTITY_TABLES,
        strict_schema=strict_schema,
    )
    _check_hospital_ids(
        connection,
        schema,
        issues,
        USER_NOTIFICATION_STATE_TENANT_IDENTITY_TABLES,
        strict_schema=strict_schema,
    )
    _check_tenant_foreign_keys(
        connection,
        schema,
        issues,
        metadata["tenant_fks"],
        strict_schema=strict_schema,
    )
    _check_tenant_foreign_keys(
        connection,
        schema,
        issues,
        AI_NOTIFICATION_TENANT_FKS,
        strict_schema=strict_schema,
        detail="Rows would fail the composite tenant foreign key added by 202606120002.",
    )
    _check_tenant_foreign_keys(
        connection,
        schema,
        issues,
        USER_NOTIFICATION_STATE_TENANT_FKS,
        strict_schema=strict_schema,
        detail="Rows would fail the composite tenant foreign key added by 202606120004.",
    )
    _check_user_membership_foreign_keys(
        connection,
        schema,
        issues,
        metadata["user_membership_fks"],
        strict_schema=strict_schema,
    )
    _check_user_membership_foreign_keys(
        connection,
        schema,
        issues,
        AI_NOTIFICATION_USER_MEMBERSHIP_FKS,
        strict_schema=strict_schema,
        detail="Rows would fail the membership-scoped foreign key added by 202606120002.",
    )
    _check_user_membership_foreign_keys(
        connection,
        schema,
        issues,
        USER_NOTIFICATION_STATE_USER_MEMBERSHIP_FKS,
        strict_schema=strict_schema,
        detail="Rows would fail the membership-scoped foreign key added by 202606120004.",
    )
    _check_tenant_foreign_keys(
        connection,
        schema,
        issues,
        MODULE_AUDIT_TENANT_FKS,
        strict_schema=strict_schema,
        detail="Rows would fail the composite tenant foreign key added by 202606120003.",
    )
    _check_user_membership_foreign_keys(
        connection,
        schema,
        issues,
        MODULE_AUDIT_USER_MEMBERSHIP_FKS,
        strict_schema=strict_schema,
        detail="Rows would fail the membership-scoped foreign key added by 202606120003.",
    )
    _check_tenant_local_uniques(
        connection,
        schema,
        issues,
        metadata["tenant_local_uniques"],
        strict_schema=strict_schema,
    )

    return issues


def _load_hardening_metadata() -> dict[str, Any]:
    spec = importlib.util.spec_from_file_location("tenant_architecture_hardening", HARDENING_MIGRATION)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load hardening migration at {HARDENING_MIGRATION}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    historical_tenant_fks = tuple(module.TENANT_FKS)
    return {
        "tenant_identity_tables": tuple(module.TENANT_IDENTITY_TABLES),
        "tenant_fks": tuple(
            TENANT_FK_HEAD_REPLACEMENTS.get(relationship, relationship)
            for relationship in historical_tenant_fks
        ),
        "user_membership_fks": tuple(module.USER_MEMBERSHIP_FKS),
        "tenant_local_uniques": tuple(module.TENANT_LOCAL_UNIQUES),
    }


def _check_hospital_ids(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[TenantIntegrityIssue],
    table_names: Iterable[str],
    *,
    strict_schema: bool,
) -> None:
    for table_name in table_names:
        if not _table_has_columns(
            schema,
            issues,
            table_name,
            ("hospital_id",),
            strict_schema=strict_schema,
        ):
            continue

        missing_count = _scalar_count(
            connection,
            f"""
            select count(*)
            from {_q(table_name)}
            where {_q("hospital_id")} is null
            """,
        )
        if missing_count:
            issues.append(
                TenantIntegrityIssue(
                    category="missing_hospital_id",
                    table=table_name,
                    column="hospital_id",
                    count=missing_count,
                    detail="Rows must be assigned to a hospital before tenant hardening constraints are applied.",
                )
            )

        invalid_count = _scalar_count(
            connection,
            f"""
            select count(*)
            from {_q(table_name)} as child
            left join {_q("hospitals")} as hospital
              on child.{_q("hospital_id")} = hospital.{_q("id")}
            where child.{_q("hospital_id")} is not null
              and hospital.{_q("id")} is null
            """,
        )
        if invalid_count:
            issues.append(
                TenantIntegrityIssue(
                    category="invalid_hospital_id",
                    table=table_name,
                    column="hospital_id",
                    referenced_table="hospitals",
                    count=invalid_count,
                    detail="Rows reference a hospital_id that does not exist in hospitals.",
                )
            )


def _check_tenant_foreign_keys(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[TenantIntegrityIssue],
    relationships: Iterable[tuple[str, str, str]],
    *,
    strict_schema: bool,
    detail: str = "Rows would fail the composite tenant foreign key added by 202605270006.",
) -> None:
    for child_table, child_column, parent_table in relationships:
        if parent_table == "hospitals":
            continue
        if not _table_has_columns(
            schema,
            issues,
            child_table,
            ("hospital_id", child_column),
            strict_schema=strict_schema,
        ):
            continue
        if not _table_has_columns(
            schema,
            issues,
            parent_table,
            ("id", "hospital_id"),
            strict_schema=strict_schema,
        ):
            continue

        count = _scalar_count(
            connection,
            f"""
            select count(*)
            from {_q(child_table)} as child
            left join {_q(parent_table)} as parent
              on child.{_q(child_column)} = parent.{_q("id")}
            where child.{_q(child_column)} is not null
              and (
                child.{_q("hospital_id")} is null
                or parent.{_q("id")} is null
                or parent.{_q("hospital_id")} is null
                or child.{_q("hospital_id")} <> parent.{_q("hospital_id")}
              )
            """,
        )
        if count:
            issues.append(
                TenantIntegrityIssue(
                    category="cross_hospital_reference",
                    table=child_table,
                    column=child_column,
                    referenced_table=parent_table,
                    count=count,
                    detail=detail,
                )
            )


def _check_user_membership_foreign_keys(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[TenantIntegrityIssue],
    relationships: Iterable[tuple[str, str]],
    *,
    strict_schema: bool,
    detail: str = (
        "Referenced users must have a membership row in the same hospital before membership-scoped FKs are applied."
    ),
) -> None:
    if not _table_has_columns(
        schema,
        issues,
        "user_hospital_memberships",
        ("hospital_id", "user_id"),
        strict_schema=strict_schema,
    ):
        return

    for child_table, child_column in relationships:
        if not _table_has_columns(
            schema,
            issues,
            child_table,
            ("hospital_id", child_column),
            strict_schema=strict_schema,
        ):
            continue

        count = _scalar_count(
            connection,
            f"""
            select count(*)
            from {_q(child_table)} as child
            left join {_q("user_hospital_memberships")} as membership
              on child.{_q("hospital_id")} = membership.{_q("hospital_id")}
             and child.{_q(child_column)} = membership.{_q("user_id")}
            where child.{_q(child_column)} is not null
              and membership.{_q("user_id")} is null
            """,
        )
        if count:
            issues.append(
                TenantIntegrityIssue(
                    category="missing_hospital_membership",
                    table=child_table,
                    column=child_column,
                    referenced_table="user_hospital_memberships",
                    count=count,
                    detail=detail,
                )
            )


def _check_tenant_local_uniques(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[TenantIntegrityIssue],
    constraints: Iterable[tuple[str, str, tuple[str, ...]]],
    *,
    strict_schema: bool,
) -> None:
    for table_name, constraint_name, columns in constraints:
        if not _table_has_columns(schema, issues, table_name, columns, strict_schema=strict_schema):
            continue

        group_columns = ", ".join(f"row_data.{_q(column)}" for column in columns)
        null_predicate = " and ".join(f"{_q(column)} is not null" for column in columns)
        duplicate_rows = _scalar_count(
            connection,
            f"""
            select coalesce(sum(duplicate_count), 0)
            from (
                select count(*) as duplicate_count
                from {_q(table_name)} as row_data
                where {null_predicate}
                group by {group_columns}
                having count(*) > 1
            ) as duplicate_groups
            """,
        )
        if duplicate_rows:
            issues.append(
                TenantIntegrityIssue(
                    category="tenant_unique_duplicate",
                    table=table_name,
                    column=", ".join(columns),
                    count=duplicate_rows,
                    detail=f"Rows would fail tenant-local unique constraint {constraint_name}.",
                )
            )


def _table_has_columns(
    schema: SchemaSnapshot,
    issues: list[TenantIntegrityIssue],
    table_name: str,
    columns: Iterable[str],
    *,
    strict_schema: bool,
) -> bool:
    if not schema.has_table(table_name):
        _schema_issue(issues, strict_schema, table_name, "table is missing")
        return False

    missing_columns = [column for column in columns if column not in schema.columns(table_name)]
    if missing_columns:
        for column in missing_columns:
            _schema_issue(issues, strict_schema, table_name, "column is missing", column=column)
        return False
    return True


def _schema_issue(
    issues: list[TenantIntegrityIssue],
    strict_schema: bool,
    table_name: str,
    detail: str,
    *,
    column: str | None = None,
) -> list[TenantIntegrityIssue]:
    if strict_schema:
        issues.append(
            TenantIntegrityIssue(
                category="schema_missing",
                table=table_name,
                column=column,
                count=0,
                detail=detail,
            )
        )
    return issues


def _scalar_count(connection: Connection, sql: str) -> int:
    return int(connection.execute(text(sql)).scalar() or 0)


def _q(identifier: str) -> str:
    if not IDENTIFIER_RE.match(identifier):
        raise ValueError(f"Unsafe SQL identifier: {identifier}")
    return f'"{identifier}"'


def _format_issue(issue: TenantIntegrityIssue) -> str:
    target = issue.table
    if issue.column:
        target = f"{target}.{issue.column}"
    if issue.referenced_table:
        target = f"{target} -> {issue.referenced_table}"
    return f"- {issue.category}: {target}: {issue.count} row(s). {issue.detail}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate tenant data before applying hardening migrations.")
    parser.add_argument(
        "--database-url",
        default=settings.DATABASE_URL,
        help="SQLAlchemy database URL. Defaults to DATABASE_URL from app settings.",
    )
    parser.add_argument(
        "--strict-schema",
        action="store_true",
        help="Also fail when tables/columns expected by the hardening migration are missing.",
    )
    parser.add_argument(
        "--include-candidate-gaps",
        action="store_true",
        help="Also run read-only candidate diagnostics for future tenant-integrity hardening gaps.",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    args = parser.parse_args(argv)

    engine = create_engine(args.database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            issues = run_preflight(
                connection,
                strict_schema=args.strict_schema,
                include_candidate_gaps=args.include_candidate_gaps,
            )
    finally:
        engine.dispose()

    if args.json:
        print(json.dumps([issue.to_dict() for issue in issues], indent=2, sort_keys=True))
    elif issues:
        print(f"Tenant preflight failed with {len(issues)} issue(s):", file=sys.stderr)
        for issue in issues:
            print(_format_issue(issue), file=sys.stderr)
    else:
        print("Tenant preflight passed: no tenant-integrity issues found.")

    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
