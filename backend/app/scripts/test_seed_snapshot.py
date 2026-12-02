import json
from datetime import date, datetime, time, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import Column, Integer, MetaData, String, Table
from sqlalchemy.exc import SQLAlchemyError

from app.scripts import seed_snapshot
from app.models.enums import UserRole
from app.scripts.seed_snapshot import (
    SeedSnapshotError,
    _deserialize_row,
    _load_snapshot_file,
    _validate_snapshot_columns,
    export_database_snapshot,
    export_metadata_snapshot,
    load_database_snapshot,
    serialize_snapshot_value,
)


def test_metadata_snapshot_writes_one_json_file_per_table(tmp_path) -> None:
    written = export_metadata_snapshot(tmp_path)

    assert written
    assert len(written) == len({path.name for path in written})
    assert all(path.suffix == ".json" for path in written)
    assert (tmp_path / "alembic_version.json").exists()
    assert (tmp_path / "hospitals.json").exists()
    assert (tmp_path / "patients.json").exists()

    hospital_snapshot = json.loads((tmp_path / "hospitals.json").read_text(encoding="utf-8"))
    assert hospital_snapshot["schema"] == "public"
    assert hospital_snapshot["table"] == "hospitals"
    assert hospital_snapshot["mode"] == "metadata_only"
    assert hospital_snapshot["row_count"] == 0
    assert hospital_snapshot["rows"] == []
    assert "id" in hospital_snapshot["columns"]


def test_snapshot_serializer_preserves_seed_scalar_values() -> None:
    identifier = uuid4()
    moment = datetime(2026, 6, 2, 8, 30, tzinfo=timezone.utc)

    assert serialize_snapshot_value(identifier) == str(identifier)
    assert serialize_snapshot_value(moment) == "2026-06-02T08:30:00+00:00"
    assert serialize_snapshot_value(date(2026, 6, 2)) == "2026-06-02"
    assert serialize_snapshot_value(time(8, 30)) == "08:30:00"
    assert serialize_snapshot_value(Decimal("125.50")) == "125.50"
    assert serialize_snapshot_value(UserRole.admin) == "admin"
    assert serialize_snapshot_value(b"seed") == {
        "__seed_type": "base64",
        "value": "c2VlZA==",
    }


def test_load_refuses_metadata_only_snapshots_before_connecting(tmp_path) -> None:
    export_metadata_snapshot(tmp_path)

    with pytest.raises(SeedSnapshotError, match="metadata"):
        load_database_snapshot(tmp_path)


def test_database_export_keeps_existing_seed_files_when_database_is_unreachable(
    tmp_path,
    monkeypatch,
) -> None:
    existing_snapshot = tmp_path / "hospitals.json"
    existing_snapshot.write_text("keep me\n", encoding="utf-8")

    class OfflineEngine:
        def connect(self):
            raise SQLAlchemyError("offline")

    monkeypatch.setattr(seed_snapshot, "engine", OfflineEngine())

    with pytest.raises(SQLAlchemyError, match="offline"):
        export_database_snapshot(tmp_path)

    assert existing_snapshot.read_text(encoding="utf-8") == "keep me\n"


def test_load_snapshot_file_validates_row_count(tmp_path) -> None:
    snapshot_path = tmp_path / "example.json"
    snapshot_path.write_text(
        json.dumps(
            {
                "version": 1,
                "schema": "public",
                "table": "example",
                "columns": ["id"],
                "row_count": 2,
                "exported_at": "2026-06-02T00:00:00+00:00",
                "mode": "database",
                "rows": [{"id": 1}],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(SeedSnapshotError, match="row_count"):
        _load_snapshot_file(snapshot_path)


def test_deserialize_row_uses_snapshot_columns_only() -> None:
    table = Table(
        "example",
        MetaData(),
        Column("id", Integer),
        Column("name", String),
        Column("server_default_column", String),
    )

    assert _deserialize_row(table, {"id": 1, "name": "Ada"}, ["id", "name"]) == {
        "id": 1,
        "name": "Ada",
    }


def test_validate_snapshot_columns_rejects_columns_missing_from_database() -> None:
    table = Table("example", MetaData(), Column("id", Integer))

    with pytest.raises(SeedSnapshotError, match="missing"):
        _validate_snapshot_columns(table, {"columns": ["id", "missing"]})
