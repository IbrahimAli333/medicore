from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Sequence

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Connection, RowMapping

from app.core.config import settings
from app.modules.appointments.service import appointment_duration_minutes
from app.modules.inpatient.repository import ACTIVE_ADMISSION_STATUSES
from app.modules.surgery.repository import TERMINAL_SURGERY_STATUSES

IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
DEFAULT_SAMPLE_LIMIT = 10
OPEN_ADMISSION_STATUSES = tuple(sorted(ACTIVE_ADMISSION_STATUSES | {"pending"}))
ACTIVE_BED_ADMISSION_STATUSES = tuple(sorted(ACTIVE_ADMISSION_STATUSES))
NON_BOOKING_APPOINTMENT_STATUSES = ("cancelled", "no_show")
SURGERY_STAFF_COLUMNS = (
    "surgeon_id",
    "assistant_surgeon_id",
    "anesthesiologist_id",
    "scrub_nurse_id",
    "circulating_nurse_id",
    "or_technician_id",
)


@dataclass(frozen=True)
class ConstraintReadinessIssue:
    category: str
    table: str
    count: int
    columns: list[str]
    detail: str
    samples: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class IntervalRecord:
    id: str
    hospital_id: str | None
    start: datetime
    end: datetime
    grouping_id: str | None
    staff_user_ids: frozenset[str] = frozenset()


class SchemaSnapshot:
    def __init__(self, connection: Connection) -> None:
        self.inspector = inspect(connection)
        self._tables: set[str] | None = None
        self._columns: dict[str, set[str]] = {}

    def has_table(self, table_name: str) -> bool:
        if self._tables is None:
            self._tables = set(self.inspector.get_table_names())
        return table_name in self._tables

    def columns(self, table_name: str) -> set[str]:
        if table_name not in self._columns:
            self._columns[table_name] = {column["name"] for column in self.inspector.get_columns(table_name)}
        return self._columns[table_name]


def run_constraint_readiness(
    connection: Connection,
    *,
    strict_schema: bool = False,
    sample_limit: int = DEFAULT_SAMPLE_LIMIT,
) -> list[ConstraintReadinessIssue]:
    sample_limit = max(sample_limit, 0)
    schema = SchemaSnapshot(connection)
    issues: list[ConstraintReadinessIssue] = []

    _check_duplicate_visit_appointments(connection, schema, issues, strict_schema=strict_schema, sample_limit=sample_limit)
    _check_duplicate_default_hospital_memberships(
        connection,
        schema,
        issues,
        strict_schema=strict_schema,
        sample_limit=sample_limit,
    )
    _check_duplicate_inventory_stock_lot_identities(
        connection,
        schema,
        issues,
        strict_schema=strict_schema,
        sample_limit=sample_limit,
    )
    _check_open_inpatient_admissions(connection, schema, issues, strict_schema=strict_schema, sample_limit=sample_limit)
    _check_active_inpatient_bed_admissions(connection, schema, issues, strict_schema=strict_schema, sample_limit=sample_limit)
    _check_active_bed_assignments_by_bed(connection, schema, issues, strict_schema=strict_schema, sample_limit=sample_limit)
    _check_active_bed_assignments_by_admission(connection, schema, issues, strict_schema=strict_schema, sample_limit=sample_limit)
    _check_appointment_provider_overlaps(connection, schema, issues, strict_schema=strict_schema, sample_limit=sample_limit)
    _check_surgery_overlaps(connection, schema, issues, strict_schema=strict_schema, sample_limit=sample_limit)

    return issues


def _check_duplicate_visit_appointments(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[ConstraintReadinessIssue],
    *,
    strict_schema: bool,
    sample_limit: int,
) -> None:
    _check_duplicate_groups(
        connection,
        schema,
        issues,
        category="duplicate_visit_appointment",
        table_name="visits",
        group_columns=("hospital_id", "appointment_id"),
        required_columns=("id", "hospital_id", "appointment_id"),
        where_sql="appointment_id is not null",
        detail=(
            "Rows would block a tenant-local unique rule for visits with a non-null appointment_id. "
            "Count is rows in duplicate groups."
        ),
        strict_schema=strict_schema,
        sample_limit=sample_limit,
    )


def _check_duplicate_default_hospital_memberships(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[ConstraintReadinessIssue],
    *,
    strict_schema: bool,
    sample_limit: int,
) -> None:
    _check_duplicate_groups(
        connection,
        schema,
        issues,
        category="duplicate_default_hospital_membership",
        table_name="user_hospital_memberships",
        group_columns=("user_id",),
        required_columns=("id", "user_id", "is_default"),
        where_sql="is_default is true",
        detail=(
            "Rows would block the one default hospital membership per user rule. "
            "Count is rows in duplicate groups."
        ),
        strict_schema=strict_schema,
        sample_limit=sample_limit,
    )


def _check_duplicate_inventory_stock_lot_identities(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[ConstraintReadinessIssue],
    *,
    strict_schema: bool,
    sample_limit: int,
) -> None:
    _check_duplicate_groups(
        connection,
        schema,
        issues,
        category="duplicate_inventory_stock_lot_identity",
        table_name="inventory_stock_lots",
        group_columns=(
            "hospital_id",
            "item_id",
            "department_id",
            "location_id",
            "lot_number",
            "batch_number",
            "serial_number",
        ),
        required_columns=(
            "id",
            "hospital_id",
            "item_id",
            "department_id",
            "location_id",
            "lot_number",
            "batch_number",
            "serial_number",
        ),
        where_sql="1 = 1",
        detail=(
            "Rows would block the inventory stock-lot identity rule with NULLS NOT DISTINCT. "
            "Count is rows in duplicate groups."
        ),
        strict_schema=strict_schema,
        sample_limit=sample_limit,
    )


def _check_open_inpatient_admissions(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[ConstraintReadinessIssue],
    *,
    strict_schema: bool,
    sample_limit: int,
) -> None:
    _check_duplicate_groups(
        connection,
        schema,
        issues,
        category="duplicate_open_inpatient_admission",
        table_name="inpatient_admissions",
        group_columns=("hospital_id", "patient_id"),
        required_columns=("id", "hospital_id", "patient_id", "status"),
        where_sql=f"status in ({_bind_names('open_status', OPEN_ADMISSION_STATUSES)})",
        where_params=_bind_values("open_status", OPEN_ADMISSION_STATUSES),
        detail=(
            "Rows would block one open admission per hospital/patient. "
            "Includes pending, admitted, and transferred because app code treats pending as blocking."
        ),
        strict_schema=strict_schema,
        sample_limit=sample_limit,
    )


def _check_active_inpatient_bed_admissions(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[ConstraintReadinessIssue],
    *,
    strict_schema: bool,
    sample_limit: int,
) -> None:
    _check_duplicate_groups(
        connection,
        schema,
        issues,
        category="duplicate_active_inpatient_bed_admission",
        table_name="inpatient_admissions",
        group_columns=("hospital_id", "current_bed_id"),
        required_columns=("id", "hospital_id", "current_bed_id", "status"),
        where_sql=(
            "current_bed_id is not null "
            f"and status in ({_bind_names('active_bed_status', ACTIVE_BED_ADMISSION_STATUSES)})"
        ),
        where_params=_bind_values("active_bed_status", ACTIVE_BED_ADMISSION_STATUSES),
        detail=(
            "Rows would block one admitted/transferred admission per hospital/current_bed_id. "
            "Count is rows in duplicate groups."
        ),
        strict_schema=strict_schema,
        sample_limit=sample_limit,
    )


def _check_active_bed_assignments_by_bed(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[ConstraintReadinessIssue],
    *,
    strict_schema: bool,
    sample_limit: int,
) -> None:
    _check_duplicate_groups(
        connection,
        schema,
        issues,
        category="duplicate_active_bed_assignment_by_bed",
        table_name="inpatient_bed_assignments",
        group_columns=("hospital_id", "bed_id"),
        required_columns=("id", "hospital_id", "bed_id", "is_active"),
        where_sql="is_active = true",
        detail="Rows would block one active inpatient bed assignment per hospital/bed.",
        strict_schema=strict_schema,
        sample_limit=sample_limit,
    )


def _check_active_bed_assignments_by_admission(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[ConstraintReadinessIssue],
    *,
    strict_schema: bool,
    sample_limit: int,
) -> None:
    _check_duplicate_groups(
        connection,
        schema,
        issues,
        category="duplicate_active_bed_assignment_by_admission",
        table_name="inpatient_bed_assignments",
        group_columns=("hospital_id", "admission_id"),
        required_columns=("id", "hospital_id", "admission_id", "is_active"),
        where_sql="is_active = true",
        detail="Rows would block one active inpatient bed assignment per hospital/admission.",
        strict_schema=strict_schema,
        sample_limit=sample_limit,
    )


def _check_appointment_provider_overlaps(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[ConstraintReadinessIssue],
    *,
    strict_schema: bool,
    sample_limit: int,
) -> None:
    columns = ("id", "hospital_id", "doctor_id", "appointment_datetime", "status", "notes")
    if not _table_has_columns(schema, issues, "appointments", columns, strict_schema=strict_schema):
        return

    rows = connection.execute(
        text(
            f"""
            select id, hospital_id, doctor_id, appointment_datetime, notes
            from {_q("appointments")}
            where doctor_id is not null
              and appointment_datetime is not null
              and status not in ({_bind_names("appointment_status", NON_BOOKING_APPOINTMENT_STATUSES)})
            order by hospital_id, doctor_id, appointment_datetime, id
            """
        ),
        _bind_values("appointment_status", NON_BOOKING_APPOINTMENT_STATUSES),
    ).mappings()

    active_by_provider: dict[tuple[str | None, str | None], list[IntervalRecord]] = {}
    conflict_count = 0
    samples: list[dict[str, Any]] = []

    for row in rows:
        start = _coerce_datetime(row["appointment_datetime"])
        if start is None:
            continue
        duration = appointment_duration_minutes(row["notes"])
        record = IntervalRecord(
            id=_stringify(row["id"]),
            hospital_id=_optional_string(row["hospital_id"]),
            grouping_id=_optional_string(row["doctor_id"]),
            start=_normalize_to_utc(start),
            end=_normalize_to_utc(start + timedelta(minutes=duration)),
        )
        key = (record.hospital_id, record.grouping_id)
        active = [candidate for candidate in active_by_provider.get(key, []) if candidate.end > record.start]
        for candidate in active:
            if _overlaps(record.start, record.end, candidate.start, candidate.end):
                conflict_count += 1
                if len(samples) < sample_limit:
                    samples.append(
                        {
                            "hospital_id": record.hospital_id,
                            "doctor_id": record.grouping_id,
                            "appointment_pair": [candidate.id, record.id],
                        }
                    )
        active.append(record)
        active_by_provider[key] = active

    if conflict_count:
        issues.append(
            ConstraintReadinessIssue(
                category="appointment_provider_overlap",
                table="appointments",
                columns=["hospital_id", "doctor_id", "appointment_datetime", "notes"],
                count=conflict_count,
                samples=samples,
                detail=(
                    "Overlapping non-cancelled/non-no_show provider appointments. "
                    "Count is overlapping appointment pairs; duration parsing uses AppointmentService durationMinutes behavior."
                ),
            )
        )


def _check_surgery_overlaps(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[ConstraintReadinessIssue],
    *,
    strict_schema: bool,
    sample_limit: int,
) -> None:
    columns = (
        "id",
        "hospital_id",
        "room_id",
        "status",
        "scheduled_start_at",
        "scheduled_end_at",
        *SURGERY_STAFF_COLUMNS,
    )
    if not _table_has_columns(schema, issues, "surgical_cases", columns, strict_schema=strict_schema):
        return

    rows = connection.execute(
        text(
            f"""
            select id,
                   hospital_id,
                   room_id,
                   scheduled_start_at,
                   scheduled_end_at,
                   {", ".join(_q(column) for column in SURGERY_STAFF_COLUMNS)}
            from {_q("surgical_cases")}
            where scheduled_start_at is not null
              and scheduled_end_at is not null
              and status not in ({_bind_names("terminal_status", tuple(sorted(TERMINAL_SURGERY_STATUSES)))})
            order by hospital_id, scheduled_start_at, scheduled_end_at, id
            """
        ),
        _bind_values("terminal_status", tuple(sorted(TERMINAL_SURGERY_STATUSES))),
    ).mappings()

    cases = [_surgical_interval_record(row) for row in rows]
    cases = [case for case in cases if case is not None]
    _append_room_overlap_issue(issues, cases, sample_limit=sample_limit)
    _append_staff_overlap_issue(issues, cases, sample_limit=sample_limit)


def _append_room_overlap_issue(
    issues: list[ConstraintReadinessIssue],
    cases: Sequence[IntervalRecord],
    *,
    sample_limit: int,
) -> None:
    active_by_room: dict[tuple[str | None, str | None], list[IntervalRecord]] = {}
    conflict_count = 0
    samples: list[dict[str, Any]] = []

    for case in cases:
        if case.grouping_id is None:
            continue
        key = (case.hospital_id, case.grouping_id)
        active = [candidate for candidate in active_by_room.get(key, []) if candidate.end > case.start]
        for candidate in active:
            if _overlaps(case.start, case.end, candidate.start, candidate.end):
                conflict_count += 1
                if len(samples) < sample_limit:
                    samples.append(
                        {
                            "hospital_id": case.hospital_id,
                            "room_id": case.grouping_id,
                            "case_pair": [candidate.id, case.id],
                        }
                    )
        active.append(case)
        active_by_room[key] = active

    if conflict_count:
        issues.append(
            ConstraintReadinessIssue(
                category="surgery_room_overlap",
                table="surgical_cases",
                columns=["hospital_id", "room_id", "scheduled_start_at", "scheduled_end_at", "status"],
                count=conflict_count,
                samples=samples,
                detail=(
                    "Overlapping non-terminal scheduled surgery cases in the same OR room. "
                    "Count is overlapping case pairs."
                ),
            )
        )


def _append_staff_overlap_issue(
    issues: list[ConstraintReadinessIssue],
    cases: Sequence[IntervalRecord],
    *,
    sample_limit: int,
) -> None:
    active_by_staff: dict[tuple[str | None, str], list[IntervalRecord]] = {}
    conflict_count = 0
    samples: list[dict[str, Any]] = []

    for case in cases:
        for user_id in sorted(case.staff_user_ids):
            key = (case.hospital_id, user_id)
            active = [candidate for candidate in active_by_staff.get(key, []) if candidate.end > case.start]
            for candidate in active:
                if _overlaps(case.start, case.end, candidate.start, candidate.end):
                    conflict_count += 1
                    if len(samples) < sample_limit:
                        samples.append(
                            {
                                "hospital_id": case.hospital_id,
                                "user_id": user_id,
                                "case_pair": [candidate.id, case.id],
                            }
                        )
            active.append(case)
            active_by_staff[key] = active

    if conflict_count:
        issues.append(
            ConstraintReadinessIssue(
                category="surgery_staff_overlap",
                table="surgical_cases",
                columns=[
                    "hospital_id",
                    "scheduled_start_at",
                    "scheduled_end_at",
                    *SURGERY_STAFF_COLUMNS,
                ],
                count=conflict_count,
                samples=samples,
                detail=(
                    "Overlapping non-terminal scheduled surgery cases sharing a team member. "
                    "Count is overlapping case/user pairs."
                ),
            )
        )


def _check_duplicate_groups(
    connection: Connection,
    schema: SchemaSnapshot,
    issues: list[ConstraintReadinessIssue],
    *,
    category: str,
    table_name: str,
    group_columns: tuple[str, ...],
    required_columns: tuple[str, ...],
    where_sql: str,
    detail: str,
    strict_schema: bool,
    sample_limit: int,
    where_params: dict[str, Any] | None = None,
) -> None:
    if not _table_has_columns(schema, issues, table_name, required_columns, strict_schema=strict_schema):
        return

    params = dict(where_params or {})
    group_select = ", ".join(_q(column) for column in group_columns)
    group_by = ", ".join(_q(column) for column in group_columns)
    count = int(
        connection.execute(
            text(
                f"""
                select coalesce(sum(duplicate_count), 0)
                from (
                    select count(*) as duplicate_count
                    from {_q(table_name)}
                    where {where_sql}
                    group by {group_by}
                    having count(*) > 1
                ) as duplicate_groups
                """
            ),
            params,
        ).scalar()
        or 0
    )
    if not count:
        return

    sample_rows = (
        connection.execute(
            text(
                f"""
                select {group_select}, count(*) as duplicate_count
                from {_q(table_name)}
                where {where_sql}
                group by {group_by}
                having count(*) > 1
                order by duplicate_count desc, {group_by}
                limit :sample_limit
                """
            ),
            {**params, "sample_limit": sample_limit},
        )
        .mappings()
        .all()
    )
    samples = [
        _duplicate_group_sample(
            connection,
            table_name=table_name,
            group_columns=group_columns,
            group_row=row,
            where_sql=where_sql,
            where_params=params,
            sample_limit=sample_limit,
        )
        for row in sample_rows
    ]
    issues.append(
        ConstraintReadinessIssue(
            category=category,
            table=table_name,
            columns=list(group_columns),
            count=count,
            samples=samples,
            detail=detail,
        )
    )


def _duplicate_group_sample(
    connection: Connection,
    *,
    table_name: str,
    group_columns: tuple[str, ...],
    group_row: RowMapping,
    where_sql: str,
    where_params: dict[str, Any],
    sample_limit: int,
) -> dict[str, Any]:
    predicates: list[str] = []
    params: dict[str, Any] = dict(where_params)
    sample: dict[str, Any] = {"count": int(group_row["duplicate_count"])}
    for index, column in enumerate(group_columns):
        value = group_row[column]
        sample[column] = _optional_string(value)
        if value is None:
            predicates.append(f"{_q(column)} is null")
        else:
            param_name = f"group_value_{index}"
            predicates.append(f"{_q(column)} = :{param_name}")
            params[param_name] = value

    ids = (
        connection.execute(
            text(
                f"""
                select id
                from {_q(table_name)}
                where {where_sql}
                  and {" and ".join(predicates)}
                order by id
                limit :sample_limit
                """
            ),
            {**params, "sample_limit": sample_limit},
        )
        .scalars()
        .all()
    )
    sample["sample_ids"] = [_stringify(value) for value in ids]
    return sample


def _surgical_interval_record(row: RowMapping) -> IntervalRecord | None:
    start = _coerce_datetime(row["scheduled_start_at"])
    end = _coerce_datetime(row["scheduled_end_at"])
    if start is None or end is None:
        return None
    start_utc = _normalize_to_utc(start)
    end_utc = _normalize_to_utc(end)
    if end_utc <= start_utc:
        return None
    staff_user_ids = frozenset(
        _stringify(row[column])
        for column in SURGERY_STAFF_COLUMNS
        if row[column] is not None
    )
    return IntervalRecord(
        id=_stringify(row["id"]),
        hospital_id=_optional_string(row["hospital_id"]),
        grouping_id=_optional_string(row["room_id"]),
        start=start_utc,
        end=end_utc,
        staff_user_ids=staff_user_ids,
    )


def _table_has_columns(
    schema: SchemaSnapshot,
    issues: list[ConstraintReadinessIssue],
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
            _schema_issue(issues, strict_schema, table_name, "column is missing", columns=[column])
        return False
    return True


def _schema_issue(
    issues: list[ConstraintReadinessIssue],
    strict_schema: bool,
    table_name: str,
    detail: str,
    *,
    columns: list[str] | None = None,
) -> None:
    if strict_schema:
        issues.append(
            ConstraintReadinessIssue(
                category="schema_missing",
                table=table_name,
                columns=columns or [],
                count=0,
                samples=[],
                detail=detail,
            )
        )


def _begin_read_only_transaction(connection: Connection):
    transaction = connection.begin()
    if connection.dialect.name == "postgresql":
        connection.execute(text("set transaction read only"))
    elif connection.dialect.name == "sqlite":
        connection.execute(text("pragma query_only = on"))
    return transaction


def _end_read_only_transaction(connection: Connection, transaction) -> None:
    try:
        transaction.commit()
    finally:
        if connection.dialect.name == "sqlite":
            connection.execute(text("pragma query_only = off"))


def _q(identifier: str) -> str:
    if not IDENTIFIER_RE.match(identifier):
        raise ValueError(f"Unsafe SQL identifier: {identifier}")
    return f'"{identifier}"'


def _bind_names(prefix: str, values: Sequence[str]) -> str:
    return ", ".join(f":{prefix}_{index}" for index, _ in enumerate(values))


def _bind_values(prefix: str, values: Sequence[str]) -> dict[str, str]:
    return {f"{prefix}_{index}": value for index, value in enumerate(values)}


def _coerce_datetime(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        normalized = value.replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(normalized)
        except ValueError:
            return None
    return None


def _normalize_to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _overlaps(start: datetime, end: datetime, other_start: datetime, other_end: datetime) -> bool:
    return start < other_end and other_start < end


def _optional_string(value: Any) -> str | None:
    if value is None:
        return None
    return _stringify(value)


def _stringify(value: Any) -> str:
    return str(value)


def _format_issue(issue: ConstraintReadinessIssue) -> str:
    columns = ", ".join(issue.columns)
    target = f"{issue.table}({columns})" if columns else issue.table
    sample_text = ""
    if issue.samples:
        sample_text = f" Samples: {json.dumps(issue.samples, sort_keys=True)}"
    return f"- {issue.category}: {target}: {issue.count} conflict row(s)/pair(s). {issue.detail}{sample_text}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only database constraint readiness diagnostics.")
    parser.add_argument(
        "--database-url",
        default=settings.DATABASE_URL,
        help="SQLAlchemy database URL. Defaults to DATABASE_URL from app settings.",
    )
    parser.add_argument(
        "--strict-schema",
        action="store_true",
        help="Also fail when tables/columns expected by the diagnostics are missing.",
    )
    parser.add_argument(
        "--sample-limit",
        type=int,
        default=DEFAULT_SAMPLE_LIMIT,
        help="Maximum number of sample groups or pairs to include per issue.",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    args = parser.parse_args(argv)

    engine = create_engine(args.database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            transaction = _begin_read_only_transaction(connection)
            try:
                issues = run_constraint_readiness(
                    connection,
                    strict_schema=args.strict_schema,
                    sample_limit=max(args.sample_limit, 0),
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
        print(f"Constraint readiness diagnostics found {len(issues)} issue(s):", file=sys.stderr)
        for issue in issues:
            print(_format_issue(issue), file=sys.stderr)
    else:
        print("Constraint readiness diagnostics passed: no race-prone cardinality or scheduling issues found.")

    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
