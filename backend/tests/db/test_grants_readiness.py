from __future__ import annotations

from app.scripts.grants_readiness import (
    DefaultPrivileges,
    GrantsSnapshot,
    RelationPrivileges,
    RoleAttributes,
    RolePrivileges,
    SchemaObject,
    evaluate_grants_readiness,
)

EXPECTED_CATEGORIES = {
    "default_runtime_privilege_forbidden",
    "default_runtime_privilege_missing",
    "migration_database_connect_missing",
    "migration_role_forbidden_attribute",
    "migration_role_missing",
    "migration_schema_create_missing",
    "migration_schema_usage_missing",
    "object_owner_mismatch",
    "owner_role_missing",
    "public_database_create_granted",
    "public_default_privilege_granted",
    "public_object_privilege_granted",
    "public_schema_create_granted",
    "runtime_database_connect_missing",
    "runtime_object_owner",
    "runtime_object_privilege_forbidden",
    "runtime_object_privilege_missing",
    "runtime_role_forbidden_attribute",
    "runtime_role_missing",
    "runtime_schema_create_granted",
    "runtime_schema_usage_missing",
    "schema_missing",
}


def _role(name: str, *, exists: bool = True, **attributes: bool) -> RoleAttributes:
    return RoleAttributes(name=name, exists=exists, **attributes)


def _clean_snapshot(
    *,
    runtime_role: RoleAttributes | None = None,
    migration_role: RoleAttributes | None = None,
    owner_role: RoleAttributes | None = None,
    runtime_privileges: RolePrivileges | None = None,
    migration_privileges: RolePrivileges | None = None,
    schema_exists: bool = True,
    public_database_create: bool = False,
    public_schema_create: bool = False,
    schema_objects: tuple[SchemaObject, ...] = (
        SchemaObject(object_type="table", object_name="public.patients", owner="hospital_migration"),
    ),
    relation_privileges: tuple[RelationPrivileges, ...] | None = None,
    default_privileges: tuple[DefaultPrivileges, ...] | None = None,
) -> GrantsSnapshot:
    runtime_role = runtime_role or _role("hospital_runtime")
    migration_role = migration_role or _role("hospital_migration")
    if runtime_privileges is None and runtime_role.exists:
        runtime_privileges = RolePrivileges(database_connect=True, schema_usage=True, schema_create=False)
    if migration_privileges is None and migration_role.exists:
        migration_privileges = RolePrivileges(database_connect=True, schema_usage=True, schema_create=True)
    if relation_privileges is None:
        relation_privileges = _clean_relation_privileges() if schema_exists and runtime_role.exists else ()
    if default_privileges is None:
        default_privileges = (
            _clean_default_privileges(migration_role=migration_role, owner_role=owner_role)
            if schema_exists and runtime_role.exists
            else ()
        )

    return GrantsSnapshot(
        schema_name="public",
        schema_exists=schema_exists,
        runtime_role=runtime_role,
        migration_role=migration_role,
        owner_role=owner_role,
        runtime_privileges=runtime_privileges,
        migration_privileges=migration_privileges,
        public_database_create=public_database_create,
        public_schema_create=public_schema_create,
        schema_objects=schema_objects,
        relation_privileges=relation_privileges,
        default_privileges=default_privileges,
    )


def _clean_relation_privileges() -> tuple[RelationPrivileges, ...]:
    return (
        RelationPrivileges(
            object_type="table",
            object_name="public.audit_logs",
            runtime_privileges=("SELECT", "INSERT"),
            public_privileges=(),
        ),
        RelationPrivileges(
            object_type="table",
            object_name="public.patients",
            runtime_privileges=("SELECT", "INSERT", "UPDATE", "DELETE"),
            public_privileges=(),
        ),
        RelationPrivileges(
            object_type="view",
            object_name="public.patient_summary",
            runtime_privileges=("SELECT",),
            public_privileges=(),
        ),
        RelationPrivileges(
            object_type="sequence",
            object_name="public.patients_id_seq",
            runtime_privileges=("USAGE",),
            public_privileges=(),
        ),
    )


def _clean_default_privileges(
    *,
    migration_role: RoleAttributes,
    owner_role: RoleAttributes | None,
) -> tuple[DefaultPrivileges, ...]:
    creator_roles = [migration_role.name] if migration_role.exists else []
    if owner_role is not None and owner_role.exists and owner_role.name not in creator_roles:
        creator_roles.append(owner_role.name)
    return tuple(
        default_privilege
        for creator_role in creator_roles
        for default_privilege in (
            DefaultPrivileges(
                creator_role=creator_role,
                object_type="table",
                schema_name="public",
                runtime_privileges=("SELECT", "INSERT", "UPDATE", "DELETE"),
                public_privileges=(),
            ),
            DefaultPrivileges(
                creator_role=creator_role,
                object_type="sequence",
                schema_name="public",
                runtime_privileges=("USAGE",),
                public_privileges=(),
            ),
        )
    )


def _categories(issues) -> list[str]:
    return [issue.category for issue in issues]


def test_grants_readiness_clean_snapshot_passes() -> None:
    assert evaluate_grants_readiness(_clean_snapshot()) == []


def test_grants_readiness_reports_missing_runtime_object_privileges() -> None:
    issues = evaluate_grants_readiness(
        _clean_snapshot(
            relation_privileges=(
                RelationPrivileges(
                    object_type="table",
                    object_name="public.audit_logs",
                    runtime_privileges=("SELECT",),
                    public_privileges=(),
                ),
                RelationPrivileges(
                    object_type="table",
                    object_name="public.patients",
                    runtime_privileges=("SELECT", "INSERT", "UPDATE"),
                    public_privileges=(),
                ),
                RelationPrivileges(
                    object_type="view",
                    object_name="public.patient_summary",
                    runtime_privileges=(),
                    public_privileges=(),
                ),
                RelationPrivileges(
                    object_type="sequence",
                    object_name="public.patients_id_seq",
                    runtime_privileges=(),
                    public_privileges=(),
                ),
            )
        )
    )

    missing = {issue.object_name: issue.detail for issue in issues}

    assert _categories(issues) == [
        "runtime_object_privilege_missing",
        "runtime_object_privilege_missing",
        "runtime_object_privilege_missing",
        "runtime_object_privilege_missing",
    ]
    assert missing == {
        "public.audit_logs": "Runtime role must have object privilege(s): INSERT.",
        "public.patients": "Runtime role must have object privilege(s): DELETE.",
        "public.patient_summary": "Runtime role must have object privilege(s): SELECT.",
        "public.patients_id_seq": "Runtime role must have object privilege(s): USAGE.",
    }


def test_grants_readiness_reports_forbidden_runtime_object_privileges() -> None:
    issues = evaluate_grants_readiness(
        _clean_snapshot(
            relation_privileges=(
                RelationPrivileges(
                    object_type="table",
                    object_name="public.audit_logs",
                    runtime_privileges=("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE"),
                    public_privileges=(),
                ),
                RelationPrivileges(
                    object_type="view",
                    object_name="public.patient_summary",
                    runtime_privileges=("SELECT", "UPDATE"),
                    public_privileges=(),
                ),
                RelationPrivileges(
                    object_type="sequence",
                    object_name="public.patients_id_seq",
                    runtime_privileges=("USAGE", "UPDATE"),
                    public_privileges=(),
                ),
            )
        )
    )

    forbidden = {issue.object_name: issue.detail for issue in issues}

    assert _categories(issues) == [
        "runtime_object_privilege_forbidden",
        "runtime_object_privilege_forbidden",
        "runtime_object_privilege_forbidden",
    ]
    assert forbidden == {
        "public.audit_logs": (
            "Runtime role has forbidden object privilege(s): UPDATE, DELETE, TRUNCATE."
        ),
        "public.patient_summary": "Runtime role has forbidden object privilege(s): UPDATE.",
        "public.patients_id_seq": "Runtime role has forbidden object privilege(s): UPDATE.",
    }


def test_grants_readiness_reports_unsafe_public_object_privileges() -> None:
    issues = evaluate_grants_readiness(
        _clean_snapshot(
            relation_privileges=(
                RelationPrivileges(
                    object_type="table",
                    object_name="public.patients",
                    runtime_privileges=("SELECT", "INSERT", "UPDATE", "DELETE"),
                    public_privileges=("SELECT",),
                ),
                RelationPrivileges(
                    object_type="view",
                    object_name="public.patient_summary",
                    runtime_privileges=("SELECT",),
                    public_privileges=("SELECT",),
                ),
                RelationPrivileges(
                    object_type="sequence",
                    object_name="public.patients_id_seq",
                    runtime_privileges=("USAGE",),
                    public_privileges=("UPDATE", "USAGE"),
                ),
            )
        )
    )

    public_grants = {issue.object_name: issue.detail for issue in issues}

    assert _categories(issues) == [
        "public_object_privilege_granted",
        "public_object_privilege_granted",
        "public_object_privilege_granted",
    ]
    assert public_grants == {
        "public.patients": "PUBLIC has unsafe object privilege(s): SELECT.",
        "public.patient_summary": "PUBLIC has unsafe object privilege(s): SELECT.",
        "public.patients_id_seq": "PUBLIC has unsafe object privilege(s): UPDATE, USAGE.",
    }


def test_grants_readiness_reports_default_privilege_issues() -> None:
    issues = evaluate_grants_readiness(
        _clean_snapshot(
            owner_role=_role("hospital_owner"),
            default_privileges=(
                DefaultPrivileges(
                    creator_role="hospital_migration",
                    object_type="table",
                    schema_name="public",
                    runtime_privileges=("SELECT", "INSERT"),
                    public_privileges=("SELECT",),
                ),
                DefaultPrivileges(
                    creator_role="hospital_migration",
                    object_type="sequence",
                    schema_name="public",
                    runtime_privileges=("USAGE", "UPDATE"),
                    public_privileges=("USAGE",),
                ),
                DefaultPrivileges(
                    creator_role="hospital_owner",
                    object_type="table",
                    schema_name="public",
                    runtime_privileges=(),
                    public_privileges=(),
                ),
                DefaultPrivileges(
                    creator_role="hospital_owner",
                    object_type="sequence",
                    schema_name="public",
                    runtime_privileges=("USAGE",),
                    public_privileges=(),
                ),
            ),
        )
    )

    assert _categories(issues) == [
        "default_runtime_privilege_forbidden",
        "default_runtime_privilege_missing",
        "default_runtime_privilege_missing",
        "public_default_privilege_granted",
        "public_default_privilege_granted",
    ]
    assert [(issue.subject, issue.object_type, issue.detail) for issue in issues] == [
        (
            "hospital_migration",
            "default_sequence_privileges",
            (
                "Future sequences created by this role grant runtime role hospital_runtime forbidden "
                "privilege(s): UPDATE."
            ),
        ),
        (
            "hospital_migration",
            "default_table_privileges",
            (
                "Future tables created by this role must grant runtime role hospital_runtime "
                "privilege(s): UPDATE, DELETE."
            ),
        ),
        (
            "hospital_owner",
            "default_table_privileges",
            (
                "Future tables created by this role must grant runtime role hospital_runtime "
                "privilege(s): SELECT, INSERT, UPDATE, DELETE."
            ),
        ),
        (
            "hospital_migration",
            "default_sequence_privileges",
            "Future sequences created by this role grant PUBLIC unsafe privilege(s): USAGE.",
        ),
        (
            "hospital_migration",
            "default_table_privileges",
            "Future tables created by this role grant PUBLIC unsafe privilege(s): SELECT.",
        ),
    ]


def test_grants_readiness_reports_missing_schema_and_roles() -> None:
    issues = evaluate_grants_readiness(
        _clean_snapshot(
            schema_exists=False,
            runtime_role=_role("missing_runtime", exists=False),
            migration_role=_role("missing_migration", exists=False),
            owner_role=_role("missing_owner", exists=False),
            runtime_privileges=None,
            migration_privileges=None,
            schema_objects=(),
        )
    )

    assert _categories(issues) == [
        "migration_role_missing",
        "owner_role_missing",
        "runtime_role_missing",
        "schema_missing",
    ]


def test_grants_readiness_reports_runtime_role_privilege_and_ownership_issues() -> None:
    issues = evaluate_grants_readiness(
        _clean_snapshot(
            runtime_role=_role("hospital_runtime", superuser=True, createdb=True, bypassrls=True),
            runtime_privileges=RolePrivileges(database_connect=False, schema_usage=False, schema_create=True),
            public_database_create=True,
            public_schema_create=True,
            schema_objects=(
                SchemaObject(object_type="table", object_name="public.patients", owner="hospital_runtime"),
            ),
        )
    )

    assert _categories(issues) == [
        "object_owner_mismatch",
        "public_database_create_granted",
        "public_schema_create_granted",
        "runtime_database_connect_missing",
        "runtime_object_owner",
        "runtime_role_forbidden_attribute",
        "runtime_role_forbidden_attribute",
        "runtime_role_forbidden_attribute",
        "runtime_schema_create_granted",
        "runtime_schema_usage_missing",
    ]
    assert [issue.object_name for issue in issues if issue.category == "runtime_role_forbidden_attribute"] == [
        "BYPASSRLS",
        "CREATEDB",
        "SUPERUSER",
    ]


def test_grants_readiness_reports_migration_privileges_unless_exception_flag_is_set() -> None:
    snapshot = _clean_snapshot(
        migration_role=_role("hospital_migration", superuser=True, createrole=True, replication=True),
        migration_privileges=RolePrivileges(database_connect=False, schema_usage=False, schema_create=False),
    )

    strict_issues = evaluate_grants_readiness(snapshot)
    allowed_issues = evaluate_grants_readiness(
        snapshot,
        allow_migration_managed_platform_privileges=True,
    )

    assert _categories(strict_issues) == [
        "migration_database_connect_missing",
        "migration_role_forbidden_attribute",
        "migration_role_forbidden_attribute",
        "migration_role_forbidden_attribute",
        "migration_schema_create_missing",
        "migration_schema_usage_missing",
    ]
    assert [issue.object_name for issue in strict_issues if issue.category == "migration_role_forbidden_attribute"] == [
        "CREATEROLE",
        "REPLICATION",
        "SUPERUSER",
    ]
    assert _categories(allowed_issues) == [
        "migration_database_connect_missing",
        "migration_schema_create_missing",
        "migration_schema_usage_missing",
    ]


def test_grants_readiness_accepts_migration_or_owner_role_object_ownership() -> None:
    issues = evaluate_grants_readiness(
        _clean_snapshot(
            owner_role=_role("hospital_owner"),
            schema_objects=(
                SchemaObject(object_type="table", object_name="public.patients", owner="hospital_migration"),
                SchemaObject(object_type="sequence", object_name="public.patients_id_seq", owner="hospital_owner"),
                SchemaObject(object_type="function", object_name="public.audit_guard()", owner="other_owner"),
            ),
        )
    )

    assert _categories(issues) == ["object_owner_mismatch"]
    assert issues[0].object_name == "public.audit_guard()"
    assert "hospital_migration, hospital_owner" in issues[0].detail


def test_grants_readiness_issue_categories_are_stable_and_covered() -> None:
    scenarios = [
        _clean_snapshot(
            schema_exists=False,
            runtime_role=_role("missing_runtime", exists=False),
            migration_role=_role("missing_migration", exists=False),
            owner_role=_role("missing_owner", exists=False),
            runtime_privileges=None,
            migration_privileges=None,
            schema_objects=(),
        ),
        _clean_snapshot(
            runtime_role=_role(
                "hospital_runtime",
                superuser=True,
                createdb=True,
                createrole=True,
                replication=True,
                bypassrls=True,
            ),
            runtime_privileges=RolePrivileges(database_connect=False, schema_usage=False, schema_create=True),
            public_database_create=True,
            public_schema_create=True,
            schema_objects=(
                SchemaObject(object_type="table", object_name="public.patients", owner="hospital_runtime"),
            ),
        ),
        _clean_snapshot(
            migration_role=_role(
                "hospital_migration",
                superuser=True,
                createdb=True,
                createrole=True,
                replication=True,
                bypassrls=True,
            ),
            migration_privileges=RolePrivileges(database_connect=False, schema_usage=False, schema_create=False),
        ),
        _clean_snapshot(
            relation_privileges=(
                RelationPrivileges(
                    object_type="sequence",
                    object_name="public.patients_id_seq",
                    runtime_privileges=(),
                    public_privileges=(),
                ),
            )
        ),
        _clean_snapshot(
            relation_privileges=(
                RelationPrivileges(
                    object_type="table",
                    object_name="public.audit_logs",
                    runtime_privileges=("SELECT", "INSERT", "UPDATE"),
                    public_privileges=("SELECT",),
                ),
            )
        ),
        _clean_snapshot(
            default_privileges=(
                DefaultPrivileges(
                    creator_role="hospital_migration",
                    object_type="table",
                    schema_name="public",
                    runtime_privileges=("SELECT",),
                    public_privileges=("SELECT",),
                ),
                DefaultPrivileges(
                    creator_role="hospital_migration",
                    object_type="sequence",
                    schema_name="public",
                    runtime_privileges=("USAGE", "UPDATE"),
                    public_privileges=(),
                ),
            )
        ),
    ]

    covered_categories = {
        issue.category
        for scenario in scenarios
        for issue in evaluate_grants_readiness(scenario)
    }

    assert covered_categories == EXPECTED_CATEGORIES
