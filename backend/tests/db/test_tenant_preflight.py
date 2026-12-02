from __future__ import annotations

from sqlalchemy import create_engine, text

from app.scripts.tenant_preflight import TenantIntegrityIssue, _load_hardening_metadata, run_preflight


def _issue(
    issues: list[TenantIntegrityIssue],
    *,
    category: str,
    table: str,
    column: str,
) -> TenantIntegrityIssue:
    matches = [
        issue
        for issue in issues
        if issue.category == category and issue.table == table and issue.column == column
    ]
    assert len(matches) == 1
    return matches[0]


def test_tenant_preflight_uses_current_patient_payer_relationship() -> None:
    tenant_fks = _load_hardening_metadata()["tenant_fks"]

    assert ("patients", "insurance_provider_id", "insurance_providers") in tenant_fks
    assert ("patients", "insurance_company_id", "insurance_companies") not in tenant_fks


def test_tenant_preflight_detects_missing_and_invalid_hospital_ids() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("create table hospitals (id text primary key)"))
        connection.execute(text("create table patients (id text primary key, hospital_id text, insurance_company_id text)"))
        connection.execute(text("insert into hospitals (id) values ('hospital-a')"))
        connection.execute(
            text(
                """
                insert into patients (id, hospital_id)
                values
                    ('valid-patient', 'hospital-a'),
                    ('missing-hospital', null),
                    ('invalid-hospital', 'missing-hospital-id')
                """
            )
        )

    with engine.connect() as connection:
        issues = run_preflight(connection)

    assert _issue(issues, category="missing_hospital_id", table="patients", column="hospital_id").count == 1
    assert _issue(issues, category="invalid_hospital_id", table="patients", column="hospital_id").count == 1


def test_tenant_preflight_detects_cross_hospital_references() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("create table hospitals (id text primary key)"))
        connection.execute(text("create table patients (id text primary key, hospital_id text)"))
        connection.execute(
            text(
                """
                create table appointments (
                    id text primary key,
                    hospital_id text,
                    patient_id text,
                    doctor_id text
                )
                """
            )
        )
        connection.execute(
            text(
                """
                insert into hospitals (id)
                values ('hospital-a'), ('hospital-b')
                """
            )
        )
        connection.execute(text("insert into patients (id, hospital_id) values ('patient-b', 'hospital-b')"))
        connection.execute(
            text(
                """
                insert into appointments (id, hospital_id, patient_id)
                values ('appointment-a', 'hospital-a', 'patient-b')
                """
            )
        )

    with engine.connect() as connection:
        issues = run_preflight(connection)

    assert _issue(issues, category="cross_hospital_reference", table="appointments", column="patient_id").count == 1


def test_tenant_preflight_detects_missing_user_hospital_memberships() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("create table hospitals (id text primary key)"))
        connection.execute(
            text(
                """
                create table user_hospital_memberships (
                    user_id text,
                    hospital_id text
                )
                """
            )
        )
        connection.execute(
            text(
                """
                create table appointments (
                    id text primary key,
                    hospital_id text,
                    patient_id text,
                    doctor_id text
                )
                """
            )
        )
        connection.execute(text("insert into hospitals (id) values ('hospital-a'), ('hospital-b')"))
        connection.execute(
            text(
                """
                insert into user_hospital_memberships (user_id, hospital_id)
                values ('doctor-1', 'hospital-b')
                """
            )
        )
        connection.execute(
            text(
                """
                insert into appointments (id, hospital_id, doctor_id)
                values ('appointment-a', 'hospital-a', 'doctor-1')
                """
            )
        )

    with engine.connect() as connection:
        issues = run_preflight(connection)

    assert (
        _issue(
            issues,
            category="missing_hospital_membership",
            table="appointments",
            column="doctor_id",
        ).count
        == 1
    )


def test_tenant_preflight_detects_tenant_local_duplicate_keys() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("create table hospitals (id text primary key)"))
        connection.execute(
            text(
                """
                create table departments (
                    id text primary key,
                    hospital_id text,
                    code text
                )
                """
            )
        )
        connection.execute(text("insert into hospitals (id) values ('hospital-a')"))
        connection.execute(
            text(
                """
                insert into departments (id, hospital_id, code)
                values
                    ('department-1', 'hospital-a', 'RAD'),
                    ('department-2', 'hospital-a', 'RAD')
                """
            )
        )

    with engine.connect() as connection:
        issues = run_preflight(connection)

    assert (
        _issue(
            issues,
            category="tenant_unique_duplicate",
            table="departments",
            column="hospital_id, code",
        ).count
        == 2
    )


def test_tenant_preflight_detects_ai_tenant_refs_and_memberships_by_default() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("create table hospitals (id text primary key)"))
        connection.execute(text("create table patients (id text primary key, hospital_id text)"))
        connection.execute(
            text(
                """
                create table user_hospital_memberships (
                    user_id text,
                    hospital_id text
                )
                """
            )
        )
        connection.execute(
            text(
                """
                create table ai_assistant_sessions (
                    id text primary key,
                    hospital_id text,
                    requesting_user_id text,
                    patient_id text
                )
                """
            )
        )
        connection.execute(text("insert into hospitals (id) values ('hospital-a'), ('hospital-b')"))
        connection.execute(text("insert into patients (id, hospital_id) values ('patient-b', 'hospital-b')"))
        connection.execute(
            text(
                """
                insert into user_hospital_memberships (user_id, hospital_id)
                values ('requester-1', 'hospital-b')
                """
            )
        )
        connection.execute(
            text(
                """
                insert into ai_assistant_sessions (id, hospital_id, requesting_user_id, patient_id)
                values ('session-a', 'hospital-a', 'requester-1', 'patient-b')
                """
            )
        )

    with engine.connect() as connection:
        issues = run_preflight(connection)
        candidate_issues = run_preflight(connection, include_candidate_gaps=True)

    assert (
        _issue(
            issues,
            category="cross_hospital_reference",
            table="ai_assistant_sessions",
            column="patient_id",
        ).count
        == 1
    )
    assert (
        _issue(
            issues,
            category="missing_hospital_membership",
            table="ai_assistant_sessions",
            column="requesting_user_id",
        ).count
        == 1
    )
    assert candidate_issues == issues


def test_tenant_preflight_detects_module_audit_refs_and_actor_memberships_by_default() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("create table hospitals (id text primary key)"))
        connection.execute(text("create table patients (id text primary key, hospital_id text)"))
        connection.execute(
            text(
                """
                create table user_hospital_memberships (
                    user_id text,
                    hospital_id text
                )
                """
            )
        )
        connection.execute(
            text(
                """
                create table billing_audit_events (
                    id text primary key,
                    hospital_id text,
                    actor_id text,
                    patient_id text
                )
                """
            )
        )
        connection.execute(text("insert into hospitals (id) values ('hospital-a'), ('hospital-b')"))
        connection.execute(text("insert into patients (id, hospital_id) values ('patient-b', 'hospital-b')"))
        connection.execute(
            text(
                """
                insert into user_hospital_memberships (user_id, hospital_id)
                values ('actor-1', 'hospital-b')
                """
            )
        )
        connection.execute(
            text(
                """
                insert into billing_audit_events (id, hospital_id, actor_id, patient_id)
                values ('audit-a', 'hospital-a', 'actor-1', 'patient-b')
                """
            )
        )

    with engine.connect() as connection:
        issues = run_preflight(connection)
        candidate_issues = run_preflight(connection, include_candidate_gaps=True)

    assert (
        _issue(
            issues,
            category="cross_hospital_reference",
            table="billing_audit_events",
            column="patient_id",
        ).count
        == 1
    )
    assert candidate_issues == issues
    assert (
        _issue(
            issues,
            category="missing_hospital_membership",
            table="billing_audit_events",
            column="actor_id",
        ).count
        == 1
    )


def test_tenant_preflight_detects_notification_and_state_memberships_by_default() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("create table hospitals (id text primary key)"))
        connection.execute(
            text(
                """
                create table user_hospital_memberships (
                    user_id text,
                    hospital_id text
                )
                """
            )
        )
        connection.execute(
            text(
                """
                create table notifications (
                    id text primary key,
                    hospital_id text,
                    target_user_id text,
                    created_by_id text
                )
                """
            )
        )
        connection.execute(
            text(
                """
                create table user_notification_states (
                    id text primary key,
                    hospital_id text,
                    notification_id text,
                    user_id text
                )
                """
            )
        )
        connection.execute(text("insert into hospitals (id) values ('hospital-a'), ('hospital-b')"))
        connection.execute(
            text(
                """
                insert into user_hospital_memberships (user_id, hospital_id)
                values
                    ('target-user', 'hospital-b'),
                    ('state-user', 'hospital-b')
                """
            )
        )
        connection.execute(
            text(
                """
                insert into notifications (id, hospital_id, target_user_id, created_by_id)
                values ('notification-a', 'hospital-a', 'target-user', 'creator-user')
                """
            )
        )
        connection.execute(
            text(
                """
                insert into user_notification_states (id, hospital_id, notification_id, user_id)
                values
                    ('state-a', 'hospital-a', 'notification-a', 'state-user'),
                    ('state-b', 'hospital-b', 'notification-a', 'state-user')
                """
            )
        )

    with engine.connect() as connection:
        issues = run_preflight(connection)
        candidate_issues = run_preflight(connection, include_candidate_gaps=True)

    assert (
        _issue(
            issues,
            category="missing_hospital_membership",
            table="notifications",
            column="target_user_id",
        ).count
        == 1
    )
    assert (
        _issue(
            issues,
            category="missing_hospital_membership",
            table="notifications",
            column="created_by_id",
        ).count
        == 1
    )
    assert (
        _issue(
            issues,
            category="cross_hospital_reference",
            table="user_notification_states",
            column="notification_id",
        ).count
        == 1
    )
    assert (
        _issue(
            issues,
            category="missing_hospital_membership",
            table="user_notification_states",
            column="user_id",
        ).count
        == 1
    )
    assert candidate_issues == issues
