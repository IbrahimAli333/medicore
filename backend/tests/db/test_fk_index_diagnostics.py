from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import create_engine, text

from app.scripts.fk_index_diagnostics import ForeignKeyIndexIssue, main, run_fk_index_diagnostics


def _run_diagnostic(statements: list[str]) -> list[ForeignKeyIndexIssue]:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

    try:
        with engine.connect() as connection:
            return run_fk_index_diagnostics(connection)
    finally:
        engine.dispose()


def _sqlite_url(path: Path) -> str:
    return f"sqlite+pysqlite:///{path}"


def test_single_column_fk_with_supporting_index_passes() -> None:
    issues = _run_diagnostic(
        [
            "create table parent_records (id text primary key)",
            """
            create table child_records (
                id text primary key,
                parent_id text,
                foreign key(parent_id) references parent_records(id)
            )
            """,
            "create index ix_child_records_parent_id on child_records(parent_id)",
        ]
    )

    assert issues == []


def test_single_column_fk_without_supporting_index_is_reported() -> None:
    issues = _run_diagnostic(
        [
            "create table parent_records (id text primary key)",
            """
            create table child_records (
                id text primary key,
                parent_id text,
                foreign key(parent_id) references parent_records(id)
            )
            """,
        ]
    )

    assert len(issues) == 1
    issue = issues[0]
    assert issue.category == "missing_foreign_key_index"
    assert issue.table == "child_records"
    assert issue.columns == ["parent_id"]
    assert issue.referenced_table == "parent_records"
    assert issue.constraint_name is None


def test_composite_fk_with_left_prefix_index_passes() -> None:
    issues = _run_diagnostic(
        [
            """
            create table parent_records (
                hospital_id text not null,
                id text not null,
                primary key(hospital_id, id)
            )
            """,
            """
            create table child_records (
                id text primary key,
                hospital_id text,
                parent_id text,
                created_at text,
                foreign key(hospital_id, parent_id) references parent_records(hospital_id, id)
            )
            """,
            "create index ix_child_records_parent on child_records(hospital_id, parent_id, created_at)",
        ]
    )

    assert issues == []


def test_composite_fk_with_wrong_order_or_non_prefix_index_is_reported() -> None:
    issues = _run_diagnostic(
        [
            """
            create table parent_records (
                hospital_id text not null,
                id text not null,
                primary key(hospital_id, id)
            )
            """,
            """
            create table wrong_order_child_records (
                id text primary key,
                hospital_id text,
                parent_id text,
                foreign key(hospital_id, parent_id) references parent_records(hospital_id, id)
            )
            """,
            """
            create table non_prefix_child_records (
                id text primary key,
                hospital_id text,
                parent_id text,
                created_at text,
                foreign key(hospital_id, parent_id) references parent_records(hospital_id, id)
            )
            """,
            "create index ix_wrong_order_child_records_parent on wrong_order_child_records(parent_id, hospital_id)",
            """
            create index ix_non_prefix_child_records_parent
            on non_prefix_child_records(created_at, hospital_id, parent_id)
            """,
        ]
    )

    assert [(issue.table, issue.columns) for issue in issues] == [
        ("non_prefix_child_records", ["hospital_id", "parent_id"]),
        ("wrong_order_child_records", ["hospital_id", "parent_id"]),
    ]
    assert "ix_non_prefix_child_records_parent" in issues[0].detail
    assert "ix_wrong_order_child_records_parent" in issues[1].detail


def test_json_output_returns_issues_and_nonzero_exit(tmp_path: Path, capsys) -> None:
    database_path = tmp_path / "fk_index_diagnostics.db"
    engine = create_engine(_sqlite_url(database_path))
    try:
        with engine.begin() as connection:
            connection.execute(text("create table parent_records (id text primary key)"))
            connection.execute(
                text(
                    """
                    create table child_records (
                        id text primary key,
                        parent_id text,
                        foreign key(parent_id) references parent_records(id)
                    )
                    """
                )
            )
    finally:
        engine.dispose()

    exit_code = main(["--database-url", _sqlite_url(database_path), "--json"])

    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert exit_code == 1
    assert captured.err == ""
    assert payload == [
        {
            "category": "missing_foreign_key_index",
            "columns": ["parent_id"],
            "constraint_name": None,
            "detail": (
                "No child-side index, unique constraint, or primary key has (parent_id) as its leftmost columns. "
                "Existing child-side candidates do not reference the foreign-key columns."
            ),
            "referenced_table": "parent_records",
            "table": "child_records",
        }
    ]
