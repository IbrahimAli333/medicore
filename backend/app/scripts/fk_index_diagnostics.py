from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from typing import Any, Iterable

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Connection

from app.core.config import settings


@dataclass(frozen=True)
class ForeignKeyIndexIssue:
    category: str
    table: str
    columns: list[str]
    referenced_table: str
    constraint_name: str | None
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class IndexCandidate:
    name: str
    columns: tuple[str, ...]
    source: str


class SchemaSnapshot:
    def __init__(self, connection: Connection) -> None:
        self.inspector = inspect(connection)
        self._tables: list[str] | None = None
        self._columns: dict[str, set[str]] = {}
        self._foreign_keys: dict[str, list[dict[str, Any]]] = {}
        self._index_candidates: dict[str, list[IndexCandidate]] = {}

    def tables(self) -> list[str]:
        if self._tables is None:
            self._tables = sorted(self.inspector.get_table_names())
        return self._tables

    def has_table(self, table_name: str) -> bool:
        return table_name in self.tables()

    def columns(self, table_name: str) -> set[str]:
        if table_name not in self._columns:
            self._columns[table_name] = {column["name"] for column in self.inspector.get_columns(table_name)}
        return self._columns[table_name]

    def foreign_keys(self, table_name: str) -> list[dict[str, Any]]:
        if table_name not in self._foreign_keys:
            self._foreign_keys[table_name] = self.inspector.get_foreign_keys(table_name)
        return self._foreign_keys[table_name]

    def index_candidates(self, table_name: str) -> list[IndexCandidate]:
        if table_name not in self._index_candidates:
            self._index_candidates[table_name] = _index_candidates(self.inspector, table_name)
        return self._index_candidates[table_name]


def run_fk_index_diagnostics(
    connection: Connection,
    *,
    strict_schema: bool = False,
) -> list[ForeignKeyIndexIssue]:
    schema = SchemaSnapshot(connection)
    issues: list[ForeignKeyIndexIssue] = []

    for table_name in schema.tables():
        for foreign_key in schema.foreign_keys(table_name):
            columns = _string_tuple(foreign_key.get("constrained_columns") or ())
            referenced_table = str(foreign_key.get("referred_table") or "")
            constraint_name = foreign_key.get("name")
            if constraint_name is not None:
                constraint_name = str(constraint_name)

            if not _foreign_key_can_be_checked(
                schema,
                issues,
                table_name,
                columns,
                referenced_table,
                constraint_name,
                strict_schema=strict_schema,
            ):
                continue

            candidates = schema.index_candidates(table_name)
            if _has_supporting_index(candidates, columns):
                continue

            issues.append(
                ForeignKeyIndexIssue(
                    category="missing_foreign_key_index",
                    table=table_name,
                    columns=list(columns),
                    referenced_table=referenced_table,
                    constraint_name=constraint_name,
                    detail=_missing_index_detail(columns, candidates),
                )
            )

    return sorted(
        issues,
        key=lambda issue: (
            issue.category,
            issue.table,
            issue.columns,
            issue.referenced_table,
            issue.constraint_name or "",
        ),
    )


def _foreign_key_can_be_checked(
    schema: SchemaSnapshot,
    issues: list[ForeignKeyIndexIssue],
    table_name: str,
    columns: tuple[str, ...],
    referenced_table: str,
    constraint_name: str | None,
    *,
    strict_schema: bool,
) -> bool:
    if not columns:
        _schema_issue(
            issues,
            strict_schema,
            table_name=table_name,
            columns=[],
            referenced_table=referenced_table,
            constraint_name=constraint_name,
            detail="Foreign key metadata does not include constrained child columns.",
        )
        return False

    missing_columns = [column for column in columns if column not in schema.columns(table_name)]
    if missing_columns:
        _schema_issue(
            issues,
            strict_schema,
            table_name=table_name,
            columns=missing_columns,
            referenced_table=referenced_table,
            constraint_name=constraint_name,
            detail="Foreign key constrained child columns are missing from the table.",
        )
        return False

    if referenced_table and not schema.has_table(referenced_table):
        _schema_issue(
            issues,
            strict_schema,
            table_name=table_name,
            columns=list(columns),
            referenced_table=referenced_table,
            constraint_name=constraint_name,
            detail="Foreign key referenced table is missing.",
        )
        return False

    return True


def _schema_issue(
    issues: list[ForeignKeyIndexIssue],
    strict_schema: bool,
    *,
    table_name: str,
    columns: Iterable[str],
    referenced_table: str,
    constraint_name: str | None,
    detail: str,
) -> None:
    if strict_schema:
        issues.append(
            ForeignKeyIndexIssue(
                category="schema_missing",
                table=table_name,
                columns=list(columns),
                referenced_table=referenced_table,
                constraint_name=constraint_name,
                detail=detail,
            )
        )


def _index_candidates(inspector: Any, table_name: str) -> list[IndexCandidate]:
    candidates: list[IndexCandidate] = []

    primary_key = inspector.get_pk_constraint(table_name) or {}
    primary_key_columns = _string_tuple(primary_key.get("constrained_columns") or ())
    if primary_key_columns:
        candidates.append(
            IndexCandidate(
                name=str(primary_key.get("name") or "<primary key>"),
                columns=primary_key_columns,
                source="primary_key",
            )
        )

    for constraint in inspector.get_unique_constraints(table_name):
        columns = _string_tuple(constraint.get("column_names") or ())
        if not columns:
            continue
        candidates.append(
            IndexCandidate(
                name=str(constraint.get("name") or "<unique constraint>"),
                columns=columns,
                source="unique_constraint",
            )
        )

    for index in inspector.get_indexes(table_name):
        columns = _string_tuple(index.get("column_names") or ())
        if not columns:
            continue
        candidates.append(
            IndexCandidate(
                name=str(index.get("name") or "<unnamed index>"),
                columns=columns,
                source="index",
            )
        )

    return sorted(candidates, key=lambda candidate: (candidate.source, candidate.name, candidate.columns))


def _string_tuple(values: Iterable[Any]) -> tuple[str, ...]:
    columns: list[str] = []
    for value in values:
        if not isinstance(value, str):
            return ()
        columns.append(value)
    return tuple(columns)


def _has_supporting_index(candidates: Iterable[IndexCandidate], columns: tuple[str, ...]) -> bool:
    return any(_is_leftmost_prefix(candidate.columns, columns) for candidate in candidates)


def _is_leftmost_prefix(index_columns: tuple[str, ...], columns: tuple[str, ...]) -> bool:
    return len(index_columns) >= len(columns) and index_columns[: len(columns)] == columns


def _missing_index_detail(columns: tuple[str, ...], candidates: list[IndexCandidate]) -> str:
    expected = _format_columns(columns)
    if not candidates:
        return f"No child-side index, unique constraint, or primary key has {expected} as its leftmost columns."

    relevant_candidates = _nearest_candidates(columns, candidates)
    if not relevant_candidates:
        return (
            f"No child-side index, unique constraint, or primary key has {expected} as its leftmost columns. "
            "Existing child-side candidates do not reference the foreign-key columns."
        )

    existing = "; ".join(_format_candidate(candidate) for candidate in relevant_candidates[:5])
    omitted_count = len(relevant_candidates) - 5
    if omitted_count > 0:
        existing = f"{existing}; {omitted_count} more candidate(s) omitted"
    return (
        f"No child-side index, unique constraint, or primary key has {expected} as its leftmost columns. "
        f"Nearest existing child-side candidates: {existing}."
    )


def _nearest_candidates(columns: tuple[str, ...], candidates: list[IndexCandidate]) -> list[IndexCandidate]:
    column_set = set(columns)
    relevant_candidates = [candidate for candidate in candidates if column_set.intersection(candidate.columns)]
    return sorted(relevant_candidates, key=lambda candidate: _candidate_sort_key(columns, candidate))


def _candidate_sort_key(columns: tuple[str, ...], candidate: IndexCandidate) -> tuple[int, int, str, str]:
    overlap_count = len(set(candidate.columns).intersection(columns))
    shared_leading_columns = 0
    for expected_column, index_column in zip(columns, candidate.columns):
        if expected_column != index_column:
            break
        shared_leading_columns += 1
    return (-overlap_count, -shared_leading_columns, candidate.source, candidate.name)


def _format_candidate(candidate: IndexCandidate) -> str:
    return f"{candidate.name} [{candidate.source}] {_format_columns(candidate.columns)}"


def _format_columns(columns: Iterable[str]) -> str:
    return f"({', '.join(columns)})"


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


def _format_issue(issue: ForeignKeyIndexIssue) -> str:
    constraint = ""
    if issue.constraint_name:
        constraint = f" [{issue.constraint_name}]"
    return (
        f"- {issue.category}: {issue.table}{_format_columns(issue.columns)} -> "
        f"{issue.referenced_table}{constraint}. {issue.detail}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only foreign-key child-side index diagnostics.")
    parser.add_argument(
        "--database-url",
        default=settings.DATABASE_URL,
        help="SQLAlchemy database URL. Defaults to DATABASE_URL from app settings.",
    )
    parser.add_argument(
        "--strict-schema",
        action="store_true",
        help="Also fail when inspected foreign key metadata references missing tables or columns.",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    args = parser.parse_args(argv)

    engine = create_engine(args.database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            transaction = _begin_read_only_transaction(connection)
            try:
                issues = run_fk_index_diagnostics(connection, strict_schema=args.strict_schema)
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
        print(f"Foreign-key index diagnostics found {len(issues)} issue(s):", file=sys.stderr)
        for issue in issues:
            print(_format_issue(issue), file=sys.stderr)
    else:
        print("Foreign-key index diagnostics passed: every foreign key has a supporting child-side index.")

    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
