from __future__ import annotations

import argparse
import base64
import json
from collections.abc import Iterable, Mapping
from datetime import date, datetime, time, timezone
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import Column, MetaData, String, Table, func, inspect, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.sql.schema import Column as SQLAlchemyColumn
from sqlalchemy.sql.schema import Table as SQLAlchemyTable
from sqlalchemy.sql.sqltypes import Date, DateTime, LargeBinary, Numeric, Time

import app.db.base  # noqa: F401 - register SQLAlchemy models before snapshotting.
from app.core.config import settings
from app.db.session import Base, engine

SNAPSHOT_VERSION = 1
DEFAULT_SCHEMA = "public"
DEFAULT_SEED_DIR = Path(__file__).resolve().parents[2] / "seed"
PRODUCTION_ENVIRONMENTS = {"production", "prod"}
ALEMBIC_VERSION_TABLE = Table(
    "alembic_version",
    MetaData(),
    Column("version_num", String(32), primary_key=True),
)


class SeedSnapshotError(RuntimeError):
    pass


def ensure_non_production(*, allow_production: bool) -> None:
    if allow_production:
        return
    if settings.ENVIRONMENT.lower() in PRODUCTION_ENVIRONMENTS:
        raise SeedSnapshotError(
            "Seed snapshots can contain sensitive hospital data. "
            "Refusing to run in production without --allow-production."
        )


def table_identity(table: SQLAlchemyTable) -> tuple[str, str]:
    return (table.schema or DEFAULT_SCHEMA, table.name)


def table_file_name(schema: str, table_name: str) -> str:
    if schema == DEFAULT_SCHEMA:
        return f"{table_name}.json"
    return f"{schema}.{table_name}.json"


def list_snapshot_tables() -> list[SQLAlchemyTable]:
    tables = list(Base.metadata.sorted_tables)
    if not any(table.name == ALEMBIC_VERSION_TABLE.name for table in tables):
        tables.insert(0, ALEMBIC_VERSION_TABLE)
    return tables


def _column_python_type(column: SQLAlchemyColumn) -> type | None:
    try:
        return column.type.python_type
    except NotImplementedError:
        return None


def serialize_snapshot_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bytes):
        return {
            "__seed_type": "base64",
            "value": base64.b64encode(value).decode("ascii"),
        }
    return value


def deserialize_snapshot_value(column: SQLAlchemyColumn, value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, Mapping) and value.get("__seed_type") == "base64":
        encoded = value.get("value")
        if not isinstance(encoded, str):
            raise SeedSnapshotError(f"Invalid base64 seed value for column {column.name}.")
        return base64.b64decode(encoded)

    python_type = _column_python_type(column)
    if python_type is UUID and isinstance(value, str):
        return UUID(value)
    if python_type is datetime and isinstance(value, str):
        return datetime.fromisoformat(value)
    if isinstance(column.type, DateTime) and isinstance(value, str):
        return datetime.fromisoformat(value)
    if python_type is date and isinstance(value, str):
        return date.fromisoformat(value)
    if isinstance(column.type, Date) and not isinstance(column.type, DateTime) and isinstance(value, str):
        return date.fromisoformat(value)
    if python_type is time and isinstance(value, str):
        return time.fromisoformat(value)
    if isinstance(column.type, Time) and isinstance(value, str):
        return time.fromisoformat(value)
    if python_type is Decimal and isinstance(value, str):
        return Decimal(value)
    if isinstance(column.type, Numeric) and isinstance(value, str):
        return Decimal(value)
    if isinstance(column.type, LargeBinary):
        if isinstance(value, str):
            return value.encode("utf-8")
        return value
    if isinstance(python_type, type) and issubclass(python_type, Enum):
        return python_type(value)
    return value


def _clean_snapshot_dir(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for path in output_dir.glob("*.json"):
        path.unlink()


def _snapshot_payload(
    table: SQLAlchemyTable,
    rows: list[dict[str, Any]],
    *,
    exported_at: datetime,
    mode: str,
) -> dict[str, Any]:
    schema, table_name = table_identity(table)
    columns = [column.name for column in table.columns]
    return {
        "version": SNAPSHOT_VERSION,
        "schema": schema,
        "table": table_name,
        "columns": columns,
        "row_count": len(rows),
        "exported_at": exported_at.isoformat(),
        "mode": mode,
        "rows": rows,
    }


def _write_table_snapshot(output_dir: Path, payload: Mapping[str, Any]) -> Path:
    schema = str(payload["schema"])
    table_name = str(payload["table"])
    output_path = output_dir / table_file_name(schema, table_name)
    output_path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    return output_path


def _serialize_row(table: SQLAlchemyTable, row: Mapping[str, Any]) -> dict[str, Any]:
    return {column.name: serialize_snapshot_value(row[column.name]) for column in table.columns}


def _deserialize_row(
    table: SQLAlchemyTable,
    row: Mapping[str, Any],
    columns: Iterable[str],
) -> dict[str, Any]:
    return {
        column_name: deserialize_snapshot_value(table.c[column_name], row.get(column_name))
        for column_name in columns
    }


def export_metadata_snapshot(output_dir: Path = DEFAULT_SEED_DIR) -> list[Path]:
    _clean_snapshot_dir(output_dir)
    exported_at = datetime.now(timezone.utc)
    written: list[Path] = []
    for table in list_snapshot_tables():
        payload = _snapshot_payload(table, [], exported_at=exported_at, mode="metadata_only")
        written.append(_write_table_snapshot(output_dir, payload))
    return written


def _available_tables(connection) -> set[tuple[str, str]]:
    inspector = inspect(connection)
    return {(DEFAULT_SCHEMA, table_name) for table_name in inspector.get_table_names(schema=None)}


def _reflect_table(connection, schema: str, table_name: str) -> SQLAlchemyTable:
    metadata = MetaData()
    reflected_schema = None if schema == DEFAULT_SCHEMA else schema
    return Table(table_name, metadata, autoload_with=connection, schema=reflected_schema)


def _tables_for_export(connection) -> list[SQLAlchemyTable]:
    available = _available_tables(connection)
    metadata_tables = {table_identity(table): table for table in list_snapshot_tables()}
    ordered: list[SQLAlchemyTable] = []

    for table in list_snapshot_tables():
        identity = table_identity(table)
        if identity not in available:
            continue
        ordered.append(_reflect_table(connection, *identity))

    extras = sorted(available - set(metadata_tables))
    ordered.extend(_reflect_table(connection, schema, table_name) for schema, table_name in extras)
    return ordered


def _select_table_rows(connection, table: SQLAlchemyTable) -> list[dict[str, Any]]:
    statement = select(table)
    primary_key_columns = list(table.primary_key.columns)
    if primary_key_columns:
        statement = statement.order_by(*primary_key_columns)
    rows = connection.execute(statement).mappings().all()
    return [_serialize_row(table, row) for row in rows]


def export_database_snapshot(
    output_dir: Path = DEFAULT_SEED_DIR,
    *,
    allow_production: bool = False,
) -> list[Path]:
    ensure_non_production(allow_production=allow_production)
    exported_at = datetime.now(timezone.utc)
    payloads: list[dict[str, Any]] = []
    with engine.connect() as connection:
        for table in _tables_for_export(connection):
            rows = _select_table_rows(connection, table)
            payloads.append(_snapshot_payload(table, rows, exported_at=exported_at, mode="database"))

    _clean_snapshot_dir(output_dir)
    written: list[Path] = []
    for payload in payloads:
        written.append(_write_table_snapshot(output_dir, payload))
    return written


def _load_snapshot_file(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("version") != SNAPSHOT_VERSION:
        raise SeedSnapshotError(f"{path} has unsupported snapshot version {payload.get('version')!r}.")
    if not isinstance(payload.get("schema"), str) or not isinstance(payload.get("table"), str):
        raise SeedSnapshotError(f"{path} is missing a valid schema/table.")
    if not isinstance(payload.get("columns"), list) or not all(
        isinstance(column_name, str) for column_name in payload.get("columns", [])
    ):
        raise SeedSnapshotError(f"{path} is missing a valid columns array.")
    if not isinstance(payload.get("rows"), list):
        raise SeedSnapshotError(f"{path} is missing a valid rows array.")
    if payload.get("row_count") != len(payload["rows"]):
        raise SeedSnapshotError(f"{path} row_count does not match rows length.")
    return payload


def _load_snapshot_payloads(input_dir: Path) -> dict[tuple[str, str], dict[str, Any]]:
    payloads: dict[tuple[str, str], dict[str, Any]] = {}
    for path in sorted(input_dir.glob("*.json")):
        payload = _load_snapshot_file(path)
        identity = (payload["schema"], payload["table"])
        if identity in payloads:
            raise SeedSnapshotError(f"Duplicate seed snapshot for {identity[0]}.{identity[1]}.")
        payloads[identity] = payload
    if not payloads:
        raise SeedSnapshotError(f"No table JSON files found in {input_dir}.")
    return payloads


def _validate_loadable_payloads(
    payloads: Mapping[tuple[str, str], Mapping[str, Any]],
    *,
    allow_metadata_only: bool,
) -> None:
    if allow_metadata_only:
        return

    non_database_snapshots = [
        f"{schema}.{table_name}"
        for (schema, table_name), payload in payloads.items()
        if payload.get("mode") != "database"
    ]
    if non_database_snapshots:
        preview = ", ".join(non_database_snapshots[:5])
        suffix = "..." if len(non_database_snapshots) > 5 else ""
        raise SeedSnapshotError(
            "Refusing to load non-database seed snapshots. "
            "Run `make seed-export` with PostgreSQL running to capture row data first, "
            "or pass --allow-metadata-only if intentionally loading empty table files. "
            f"Non-database snapshots: {preview}{suffix}"
        )


def _ordered_snapshot_identities(payloads: Mapping[tuple[str, str], Mapping[str, Any]]) -> list[tuple[str, str]]:
    metadata_order = [table_identity(table) for table in list_snapshot_tables()]
    ordered = [identity for identity in metadata_order if identity in payloads]
    ordered.extend(sorted(set(payloads) - set(ordered)))
    return ordered


def _truncate_tables(connection, tables: Iterable[SQLAlchemyTable]) -> None:
    quoted_tables = [connection.dialect.identifier_preparer.format_table(table) for table in tables]
    if not quoted_tables:
        return
    connection.execute(text(f"TRUNCATE TABLE {', '.join(quoted_tables)} RESTART IDENTITY CASCADE"))


def _validate_snapshot_columns(table: SQLAlchemyTable, payload: Mapping[str, Any]) -> list[str]:
    columns = [str(column_name) for column_name in payload["columns"]]
    missing_columns = [column_name for column_name in columns if column_name not in table.c]
    if missing_columns:
        schema, table_name = table_identity(table)
        raise SeedSnapshotError(
            f"{schema}.{table_name} seed snapshot contains columns that do not exist "
            f"in the current database: {', '.join(missing_columns)}"
        )
    return columns


def _reset_postgresql_sequences(connection, tables: Iterable[SQLAlchemyTable]) -> None:
    if connection.dialect.name != "postgresql":
        return

    for table in tables:
        schema, table_name = table_identity(table)
        qualified_table_name = f"{schema}.{table_name}"
        for column in table.columns:
            sequence_name = connection.execute(
                text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
                {"table_name": qualified_table_name, "column_name": column.name},
            ).scalar_one_or_none()
            if sequence_name is None:
                continue

            max_value = connection.execute(select(func.max(column))).scalar_one_or_none()
            if max_value is None:
                connection.execute(
                    text("SELECT setval(CAST(:sequence_name AS regclass), 1, false)"),
                    {"sequence_name": sequence_name},
                )
                continue

            connection.execute(
                text(
                    "SELECT setval("
                    "CAST(:sequence_name AS regclass), "
                    "CAST(:sequence_value AS bigint), "
                    "true"
                    ")"
                ),
                {"sequence_name": sequence_name, "sequence_value": max_value},
            )


def load_database_snapshot(
    input_dir: Path = DEFAULT_SEED_DIR,
    *,
    replace: bool = False,
    allow_production: bool = False,
    allow_metadata_only: bool = False,
) -> int:
    ensure_non_production(allow_production=allow_production)
    payloads = _load_snapshot_payloads(input_dir)
    _validate_loadable_payloads(payloads, allow_metadata_only=allow_metadata_only)
    ordered_identities = _ordered_snapshot_identities(payloads)
    inserted_rows = 0

    with engine.begin() as connection:
        tables = [_reflect_table(connection, schema, table_name) for schema, table_name in ordered_identities]
        if replace:
            _truncate_tables(connection, reversed(tables))

        for table in tables:
            payload = payloads[table_identity(table)]
            columns = _validate_snapshot_columns(table, payload)
            rows = [_deserialize_row(table, row, columns) for row in payload["rows"]]
            if not rows:
                continue
            connection.execute(table.insert(), rows)
            inserted_rows += len(rows)

        _reset_postgresql_sequences(connection, tables)

    return inserted_rows


def _path_arg(value: str) -> Path:
    return Path(value).expanduser().resolve()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Export or load one JSON seed file per database table.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    export_parser = subparsers.add_parser("export", help="Export the current database into table JSON files.")
    export_parser.add_argument("--output", type=_path_arg, default=DEFAULT_SEED_DIR, help="Seed folder to write.")
    export_parser.add_argument(
        "--metadata-only",
        action="store_true",
        help="Create empty table files from SQLAlchemy metadata without connecting to the database.",
    )
    export_parser.add_argument(
        "--allow-production",
        action="store_true",
        help="Allow exporting while ENVIRONMENT is production.",
    )

    load_parser = subparsers.add_parser("load", help="Load table JSON files into the configured database.")
    load_parser.add_argument("--input", type=_path_arg, default=DEFAULT_SEED_DIR, help="Seed folder to read.")
    load_parser.add_argument(
        "--replace",
        action="store_true",
        help="Truncate snapshot tables before loading rows.",
    )
    load_parser.add_argument(
        "--allow-production",
        action="store_true",
        help="Allow loading while ENVIRONMENT is production.",
    )
    load_parser.add_argument(
        "--allow-metadata-only",
        action="store_true",
        help="Allow loading metadata-only table files. This is usually only useful for empty reset workflows.",
    )

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "export":
            if args.metadata_only:
                written = export_metadata_snapshot(args.output)
            else:
                written = export_database_snapshot(args.output, allow_production=args.allow_production)
            print(f"Wrote {len(written)} table seed files to {args.output}")
            return

        if args.command == "load":
            inserted_rows = load_database_snapshot(
                args.input,
                replace=args.replace,
                allow_production=args.allow_production,
                allow_metadata_only=args.allow_metadata_only,
            )
            print(f"Loaded {inserted_rows} rows from {args.input}")
            return
    except SeedSnapshotError as exc:
        parser.exit(2, f"seed snapshot error: {exc}\n")
    except SQLAlchemyError as exc:
        parser.exit(1, f"database error: {exc}\n")

    raise SeedSnapshotError(f"Unsupported command: {args.command}")


if __name__ == "__main__":
    main()
