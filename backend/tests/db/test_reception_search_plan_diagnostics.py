from __future__ import annotations

import json
import os

import pytest
from sqlalchemy import create_engine

from app.scripts.reception_search_plan_diagnostics import (
    PLACEHOLDER_HOSPITAL_ID,
    PlanThresholds,
    evaluate_explain_json,
    main,
    run_reception_search_plan_diagnostics,
)


def _payload(plan: dict) -> list[dict]:
    return [{"Plan": plan}]


def test_explain_json_below_thresholds_returns_no_issues() -> None:
    plan = {
        "Node Type": "Limit",
        "Plan Rows": 100,
        "Total Cost": 42.0,
        "Plans": [
            {
                "Node Type": "Index Scan",
                "Relation Name": "patients",
                "Plan Rows": 100,
                "Total Cost": 20.0,
            }
        ],
    }

    issues = evaluate_explain_json(
        "patients",
        json.dumps(_payload(plan)),
        thresholds=PlanThresholds(
            max_total_cost=100.0,
            max_plan_rows=1_000,
            max_sequential_scan_rows=500,
            max_sequential_scan_cost=100.0,
        ),
    )

    assert issues == []


def test_explain_json_generates_stable_cost_row_and_seq_scan_issues() -> None:
    plan = {
        "Node Type": "Limit",
        "Plan Rows": 100,
        "Total Cost": 250.0,
        "Plans": [
            {
                "Node Type": "Hash Join",
                "Plan Rows": 1_500,
                "Total Cost": 220.0,
                "Plans": [
                    {
                        "Node Type": "Seq Scan",
                        "Relation Name": "patients",
                        "Plan Rows": 150,
                        "Total Cost": 75.0,
                    }
                ],
            }
        ],
    }

    issues = evaluate_explain_json(
        "visits_join_patients",
        _payload(plan),
        thresholds=PlanThresholds(
            max_total_cost=100.0,
            max_plan_rows=1_000,
            max_sequential_scan_rows=100,
            max_sequential_scan_cost=50.0,
        ),
    )

    assert [issue.to_dict() for issue in issues] == [
        {
            "category": "reception_search_plan_high_cost",
            "detail": "Root plan total cost exceeds the configured warning threshold.",
            "metric": "total_cost",
            "node_type": "Limit",
            "observed": 250.0,
            "query": "visits_join_patients",
            "relation_name": None,
            "threshold": 100.0,
        },
        {
            "category": "reception_search_plan_large_estimated_rows",
            "detail": "Plan node estimated rows exceed the configured warning threshold.",
            "metric": "plan_rows",
            "node_type": "Hash Join",
            "observed": 1500,
            "query": "visits_join_patients",
            "relation_name": None,
            "threshold": 1000,
        },
        {
            "category": "reception_search_plan_sequential_scan",
            "detail": "Sequential scan node exceeds the configured row or cost warning threshold.",
            "metric": "seq_scan_rows_or_cost",
            "node_type": "Seq Scan",
            "observed": "rows=150, cost=75.0",
            "query": "visits_join_patients",
            "relation_name": "patients",
            "threshold": "rows>=100 or cost>=50.0",
        },
    ]


def test_explain_json_missing_plan_is_reported_as_unavailable() -> None:
    issues = evaluate_explain_json("patients", [], thresholds=PlanThresholds())

    assert [issue.to_dict() for issue in issues] == [
        {
            "category": "reception_search_plan_unavailable",
            "detail": "EXPLAIN JSON did not include a root Plan object.",
            "metric": None,
            "node_type": None,
            "observed": None,
            "query": "patients",
            "relation_name": None,
            "threshold": "Plan",
        }
    ]


def test_reception_search_plan_diagnostics_reports_non_postgresql_unavailable() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    try:
        with engine.connect() as connection:
            issues = run_reception_search_plan_diagnostics(connection)
    finally:
        engine.dispose()

    assert [issue.to_dict() for issue in issues] == [
        {
            "category": "reception_search_plan_unavailable",
            "detail": "Reception search plan diagnostics require PostgreSQL EXPLAIN (FORMAT JSON).",
            "metric": None,
            "node_type": None,
            "observed": "sqlite",
            "query": "all",
            "relation_name": None,
            "threshold": "postgresql",
        }
    ]


def test_reception_search_plan_diagnostics_help_includes_cli_arguments(capsys) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])

    captured = capsys.readouterr()
    assert exc_info.value.code == 0
    assert "--database-url" in captured.out
    assert "--hospital-id" in captured.out
    assert "--q" in captured.out
    assert "--date-from" in captured.out
    assert "--max-total-cost" in captured.out
    assert "--max-sequential-scan-rows" in captured.out


def test_reception_search_plan_diagnostics_smoke_against_test_database() -> None:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            if connection.dialect.name != "postgresql":
                pytest.skip("reception search plan diagnostics require PostgreSQL")
            issues = run_reception_search_plan_diagnostics(
                connection,
                hospital_id=PLACEHOLDER_HOSPITAL_ID,
                thresholds=PlanThresholds(
                    max_total_cost=1_000_000_000.0,
                    max_plan_rows=1_000_000_000,
                    max_sequential_scan_rows=1_000_000_000,
                    max_sequential_scan_cost=1_000_000_000.0,
                ),
            )
    finally:
        engine.dispose()

    assert issues == []
