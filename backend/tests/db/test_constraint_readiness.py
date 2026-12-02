from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import create_engine, text

from app.scripts.constraint_readiness import ConstraintReadinessIssue, run_constraint_readiness


def _issue(issues: list[ConstraintReadinessIssue], *, category: str) -> ConstraintReadinessIssue:
    matches = [issue for issue in issues if issue.category == category]
    assert len(matches) == 1
    return matches[0]


def _utc_iso(hour: int, minute: int = 0) -> str:
    return datetime(2026, 1, 1, hour, minute, tzinfo=timezone.utc).isoformat()


def test_constraint_readiness_detects_duplicate_visit_appointments() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                create table visits (
                    id text primary key,
                    hospital_id text,
                    appointment_id text
                )
                """
            )
        )
        connection.execute(
            text(
                """
                insert into visits (id, hospital_id, appointment_id)
                values
                    ('visit-1', 'hospital-a', 'appointment-1'),
                    ('visit-2', 'hospital-a', 'appointment-1'),
                    ('visit-3', 'hospital-b', 'appointment-1'),
                    ('visit-4', 'hospital-a', null)
                """
            )
        )

    with engine.connect() as connection:
        issues = run_constraint_readiness(connection)

    issue = _issue(issues, category="duplicate_visit_appointment")
    assert issue.count == 2
    assert issue.samples == [
        {
            "hospital_id": "hospital-a",
            "appointment_id": "appointment-1",
            "count": 2,
            "sample_ids": ["visit-1", "visit-2"],
        }
    ]


def test_constraint_readiness_detects_duplicate_default_hospital_memberships() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                create table user_hospital_memberships (
                    id text primary key,
                    user_id text,
                    hospital_id text,
                    is_default boolean
                )
                """
            )
        )
        connection.execute(
            text(
                """
                insert into user_hospital_memberships (id, user_id, hospital_id, is_default)
                values
                    ('membership-1', 'user-1', 'hospital-a', true),
                    ('membership-2', 'user-1', 'hospital-b', true),
                    ('membership-3', 'user-1', 'hospital-c', false),
                    ('membership-4', 'user-2', 'hospital-a', true),
                    ('membership-5', 'user-2', 'hospital-b', false),
                    ('membership-6', 'user-3', 'hospital-a', false),
                    ('membership-7', 'user-3', 'hospital-b', false)
                """
            )
        )

    with engine.connect() as connection:
        issues = run_constraint_readiness(connection)

    issue = _issue(issues, category="duplicate_default_hospital_membership")
    assert issue.count == 2
    assert issue.samples == [
        {
            "user_id": "user-1",
            "count": 2,
            "sample_ids": ["membership-1", "membership-2"],
        }
    ]


def test_constraint_readiness_detects_duplicate_inventory_stock_lot_identities() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                create table inventory_stock_lots (
                    id text primary key,
                    hospital_id text,
                    item_id text,
                    department_id text,
                    location_id text,
                    lot_number text,
                    batch_number text,
                    serial_number text
                )
                """
            )
        )
        connection.execute(
            text(
                """
                insert into inventory_stock_lots (
                    id,
                    hospital_id,
                    item_id,
                    department_id,
                    location_id,
                    lot_number,
                    batch_number,
                    serial_number
                )
                values
                    ('lot-1', 'hospital-a', 'item-1', null, null, null, null, null),
                    ('lot-2', 'hospital-a', 'item-1', null, null, null, null, null),
                    ('lot-3', 'hospital-b', 'item-1', null, null, null, null, null),
                    ('lot-4', 'hospital-a', 'item-1', 'department-1', null, null, null, null)
                """
            )
        )

    with engine.connect() as connection:
        issues = run_constraint_readiness(connection)

    issue = _issue(issues, category="duplicate_inventory_stock_lot_identity")
    assert issue.count == 2
    assert issue.samples == [
        {
            "hospital_id": "hospital-a",
            "item_id": "item-1",
            "department_id": None,
            "location_id": None,
            "lot_number": None,
            "batch_number": None,
            "serial_number": None,
            "count": 2,
            "sample_ids": ["lot-1", "lot-2"],
        }
    ]


def test_constraint_readiness_detects_inpatient_cardinality_duplicates() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                create table inpatient_admissions (
                    id text primary key,
                    hospital_id text,
                    patient_id text,
                    current_bed_id text,
                    status text
                )
                """
            )
        )
        connection.execute(
            text(
                """
                create table inpatient_bed_assignments (
                    id text primary key,
                    hospital_id text,
                    admission_id text,
                    bed_id text,
                    is_active boolean
                )
                """
            )
        )
        connection.execute(
            text(
                """
                insert into inpatient_admissions (id, hospital_id, patient_id, current_bed_id, status)
                values
                    ('admission-1', 'hospital-a', 'patient-1', 'bed-1', 'pending'),
                    ('admission-2', 'hospital-a', 'patient-1', null, 'admitted'),
                    ('admission-3', 'hospital-a', 'patient-1', null, 'discharged'),
                    ('admission-4', 'hospital-a', 'patient-2', 'bed-2', 'admitted'),
                    ('admission-5', 'hospital-a', 'patient-3', 'bed-2', 'transferred'),
                    ('admission-6', 'hospital-b', 'patient-2', 'bed-2', 'admitted')
                """
            )
        )
        connection.execute(
            text(
                """
                insert into inpatient_bed_assignments (id, hospital_id, admission_id, bed_id, is_active)
                values
                    ('assignment-1', 'hospital-a', 'admission-1', 'bed-1', true),
                    ('assignment-2', 'hospital-a', 'admission-2', 'bed-1', true),
                    ('assignment-3', 'hospital-a', 'admission-3', 'bed-3', false),
                    ('assignment-4', 'hospital-a', 'admission-4', 'bed-4', true),
                    ('assignment-5', 'hospital-a', 'admission-4', 'bed-5', true),
                    ('assignment-6', 'hospital-b', 'admission-4', 'bed-4', true)
                """
            )
        )

    with engine.connect() as connection:
        issues = run_constraint_readiness(connection)

    assert _issue(issues, category="duplicate_open_inpatient_admission").count == 2
    assert _issue(issues, category="duplicate_active_inpatient_bed_admission").count == 2
    assert _issue(issues, category="duplicate_active_bed_assignment_by_bed").count == 2
    assert _issue(issues, category="duplicate_active_bed_assignment_by_admission").count == 2


def test_constraint_readiness_detects_appointment_provider_overlaps_with_service_duration_parsing() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                create table appointments (
                    id text primary key,
                    hospital_id text,
                    doctor_id text,
                    appointment_datetime text,
                    status text,
                    notes text
                )
                """
            )
        )
        connection.execute(
            text(
                """
                insert into appointments (id, hospital_id, doctor_id, appointment_datetime, status, notes)
                values
                    ('appointment-1', 'hospital-a', 'doctor-1', :ten, 'scheduled', '{"durationMinutes": 60}'),
                    ('appointment-2', 'hospital-a', 'doctor-1', :ten_thirty, 'scheduled', null),
                    ('appointment-3', 'hospital-a', 'doctor-1', :eleven, 'scheduled', null),
                    ('appointment-4', 'hospital-a', 'doctor-1', :ten_fifteen, 'cancelled', '{"durationMinutes": 60}'),
                    ('appointment-5', 'hospital-a', 'doctor-2', :ten_fifteen, 'scheduled', '{"durationMinutes": 60}'),
                    ('appointment-6', 'hospital-a', 'doctor-1', :noon, 'scheduled', '{"durationMinutes": 999}'),
                    ('appointment-7', 'hospital-a', 'doctor-1', :noon_twenty, 'scheduled', null)
                """
            ),
            {
                "ten": _utc_iso(10),
                "ten_fifteen": _utc_iso(10, 15),
                "ten_thirty": _utc_iso(10, 30),
                "eleven": _utc_iso(11),
                "noon": _utc_iso(12),
                "noon_twenty": _utc_iso(12, 20),
            },
        )

    with engine.connect() as connection:
        issues = run_constraint_readiness(connection)

    issue = _issue(issues, category="appointment_provider_overlap")
    assert issue.count == 2
    assert issue.samples == [
        {
            "hospital_id": "hospital-a",
            "doctor_id": "doctor-1",
            "appointment_pair": ["appointment-1", "appointment-2"],
        },
        {
            "hospital_id": "hospital-a",
            "doctor_id": "doctor-1",
            "appointment_pair": ["appointment-6", "appointment-7"],
        },
    ]


def test_constraint_readiness_detects_surgery_room_and_staff_overlaps() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                create table surgical_cases (
                    id text primary key,
                    hospital_id text,
                    room_id text,
                    status text,
                    scheduled_start_at text,
                    scheduled_end_at text,
                    surgeon_id text,
                    assistant_surgeon_id text,
                    anesthesiologist_id text,
                    scrub_nurse_id text,
                    circulating_nurse_id text,
                    or_technician_id text
                )
                """
            )
        )
        connection.execute(
            text(
                """
                insert into surgical_cases (
                    id,
                    hospital_id,
                    room_id,
                    status,
                    scheduled_start_at,
                    scheduled_end_at,
                    surgeon_id,
                    assistant_surgeon_id,
                    anesthesiologist_id,
                    scrub_nurse_id,
                    circulating_nurse_id,
                    or_technician_id
                )
                values
                    ('case-1', 'hospital-a', 'room-1', 'scheduled', :ten, :eleven, 'user-1', null, null, 'user-2', null, null),
                    ('case-2', 'hospital-a', 'room-1', 'pre_op', :ten_thirty, :eleven_thirty, null, null, 'user-1', null, null, null),
                    ('case-3', 'hospital-a', 'room-1', 'scheduled', :eleven_thirty, :noon, null, null, null, null, null, null),
                    ('case-4', 'hospital-a', 'room-1', 'cancelled', :ten_fifteen, :ten_forty_five, 'user-1', null, null, null, null, null),
                    ('case-5', 'hospital-a', 'room-2', 'scheduled', :ten_fifteen, :ten_forty_five, null, null, null, 'user-2', null, null),
                    ('case-6', 'hospital-b', 'room-1', 'scheduled', :ten_thirty, :eleven_thirty, 'user-1', null, null, null, null, null)
                """
            ),
            {
                "ten": _utc_iso(10),
                "ten_fifteen": _utc_iso(10, 15),
                "ten_thirty": _utc_iso(10, 30),
                "ten_forty_five": _utc_iso(10, 45),
                "eleven": _utc_iso(11),
                "eleven_thirty": _utc_iso(11, 30),
                "noon": _utc_iso(12),
            },
        )

    with engine.connect() as connection:
        issues = run_constraint_readiness(connection)

    room_issue = _issue(issues, category="surgery_room_overlap")
    staff_issue = _issue(issues, category="surgery_staff_overlap")
    assert room_issue.count == 1
    assert room_issue.samples == [
        {
            "hospital_id": "hospital-a",
            "room_id": "room-1",
            "case_pair": ["case-1", "case-2"],
        }
    ]
    assert staff_issue.count == 2
    assert staff_issue.samples == [
        {
            "hospital_id": "hospital-a",
            "user_id": "user-2",
            "case_pair": ["case-1", "case-5"],
        },
        {
            "hospital_id": "hospital-a",
            "user_id": "user-1",
            "case_pair": ["case-1", "case-2"],
        },
    ]


def test_constraint_readiness_strict_schema_reports_missing_columns() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("create table visits (id text primary key, hospital_id text)"))

    with engine.connect() as connection:
        issues = run_constraint_readiness(connection, strict_schema=True)

    schema_issues = [issue for issue in issues if issue.category == "schema_missing"]
    assert any(issue.table == "visits" and issue.columns == ["appointment_id"] for issue in schema_issues)
    assert any(issue.table == "appointments" and issue.detail == "table is missing" for issue in schema_issues)
