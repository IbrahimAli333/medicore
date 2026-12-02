from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, RowMapping

from app.core.config import settings

FORBIDDEN_ROLE_ATTRIBUTES: tuple[tuple[str, str], ...] = (
    ("superuser", "SUPERUSER"),
    ("createdb", "CREATEDB"),
    ("createrole", "CREATEROLE"),
    ("replication", "REPLICATION"),
    ("bypassrls", "BYPASSRLS"),
)

TABLE_OBJECT_TYPES = frozenset({"table", "partitioned_table", "foreign_table"})
VIEW_OBJECT_TYPES = frozenset({"view", "materialized_view"})
SEQUENCE_OBJECT_TYPES = frozenset({"sequence"})
TABLE_DML_PRIVILEGES = ("SELECT", "INSERT", "UPDATE", "DELETE")
AUDIT_TABLE_REQUIRED_PRIVILEGES = ("SELECT", "INSERT")
AUDIT_TABLE_FORBIDDEN_PRIVILEGES = ("UPDATE", "DELETE", "TRUNCATE")
VIEW_REQUIRED_PRIVILEGES = ("SELECT",)
VIEW_FORBIDDEN_PRIVILEGES = ("INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")
SEQUENCE_REQUIRED_PRIVILEGES = ("USAGE",)
SEQUENCE_FORBIDDEN_PRIVILEGES = ("UPDATE",)


@dataclass(frozen=True)
class GrantsReadinessIssue:
    category: str
    subject: str
    object_type: str
    object_name: str | None
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RoleAttributes:
    name: str
    exists: bool
    superuser: bool = False
    createdb: bool = False
    createrole: bool = False
    replication: bool = False
    bypassrls: bool = False


@dataclass(frozen=True)
class RolePrivileges:
    database_connect: bool
    schema_usage: bool
    schema_create: bool


@dataclass(frozen=True)
class SchemaObject:
    object_type: str
    object_name: str
    owner: str


@dataclass(frozen=True)
class RelationPrivileges:
    object_type: str
    object_name: str
    runtime_privileges: tuple[str, ...]
    public_privileges: tuple[str, ...]


@dataclass(frozen=True)
class DefaultPrivileges:
    creator_role: str
    object_type: str
    schema_name: str
    runtime_privileges: tuple[str, ...]
    public_privileges: tuple[str, ...]


@dataclass(frozen=True)
class GrantsSnapshot:
    schema_name: str
    schema_exists: bool
    runtime_role: RoleAttributes
    migration_role: RoleAttributes
    owner_role: RoleAttributes | None
    runtime_privileges: RolePrivileges | None
    migration_privileges: RolePrivileges | None
    public_database_create: bool
    public_schema_create: bool
    schema_objects: tuple[SchemaObject, ...]
    relation_privileges: tuple[RelationPrivileges, ...] = ()
    default_privileges: tuple[DefaultPrivileges, ...] = ()


def run_grants_readiness(
    connection: Connection,
    *,
    runtime_role: str,
    migration_role: str,
    schema_name: str = "public",
    owner_role: str | None = None,
    allow_migration_managed_platform_privileges: bool = False,
) -> list[GrantsReadinessIssue]:
    if connection.dialect.name != "postgresql":
        raise RuntimeError("grants_readiness requires a PostgreSQL database connection.")

    snapshot = _collect_snapshot(
        connection,
        runtime_role=runtime_role,
        migration_role=migration_role,
        schema_name=schema_name,
        owner_role=owner_role,
    )
    return evaluate_grants_readiness(
        snapshot,
        allow_migration_managed_platform_privileges=allow_migration_managed_platform_privileges,
    )


def evaluate_grants_readiness(
    snapshot: GrantsSnapshot,
    *,
    allow_migration_managed_platform_privileges: bool = False,
) -> list[GrantsReadinessIssue]:
    issues: list[GrantsReadinessIssue] = []

    if not snapshot.schema_exists:
        issues.append(
            GrantsReadinessIssue(
                category="schema_missing",
                subject=snapshot.schema_name,
                object_type="schema",
                object_name=snapshot.schema_name,
                detail="Application schema does not exist.",
            )
        )

    _check_role_exists(
        issues,
        role=snapshot.runtime_role,
        missing_category="runtime_role_missing",
    )
    _check_role_exists(
        issues,
        role=snapshot.migration_role,
        missing_category="migration_role_missing",
    )
    if snapshot.owner_role is not None:
        _check_role_exists(
            issues,
            role=snapshot.owner_role,
            missing_category="owner_role_missing",
        )

    if snapshot.runtime_role.exists:
        _check_forbidden_attributes(
            issues,
            role=snapshot.runtime_role,
            category="runtime_role_forbidden_attribute",
        )
        _check_runtime_privileges(issues, snapshot)
        _check_runtime_ownership(issues, snapshot)
        _check_runtime_relation_privileges(issues, snapshot)

    if snapshot.migration_role.exists:
        if not allow_migration_managed_platform_privileges:
            _check_forbidden_attributes(
                issues,
                role=snapshot.migration_role,
                category="migration_role_forbidden_attribute",
            )
        _check_migration_privileges(issues, snapshot)

    if snapshot.public_database_create:
        issues.append(
            GrantsReadinessIssue(
                category="public_database_create_granted",
                subject="PUBLIC",
                object_type="database",
                object_name=None,
                detail="PUBLIC has CREATE on the current database.",
            )
        )

    if snapshot.schema_exists and snapshot.public_schema_create:
        issues.append(
            GrantsReadinessIssue(
                category="public_schema_create_granted",
                subject="PUBLIC",
                object_type="schema",
                object_name=snapshot.schema_name,
                detail="PUBLIC has CREATE on the application schema.",
            )
        )

    _check_schema_object_ownership(issues, snapshot)
    _check_public_object_privileges(issues, snapshot)
    _check_default_privileges(issues, snapshot)

    return sorted(
        issues,
        key=lambda issue: (
            issue.category,
            issue.subject,
            issue.object_type,
            issue.object_name or "",
            issue.detail,
        ),
    )


def _check_role_exists(
    issues: list[GrantsReadinessIssue],
    *,
    role: RoleAttributes,
    missing_category: str,
) -> None:
    if role.exists:
        return
    issues.append(
        GrantsReadinessIssue(
            category=missing_category,
            subject=role.name,
            object_type="role",
            object_name=role.name,
            detail="Role does not exist.",
        )
    )


def _check_forbidden_attributes(
    issues: list[GrantsReadinessIssue],
    *,
    role: RoleAttributes,
    category: str,
) -> None:
    for attribute_name, label in FORBIDDEN_ROLE_ATTRIBUTES:
        if not bool(getattr(role, attribute_name)):
            continue
        issues.append(
            GrantsReadinessIssue(
                category=category,
                subject=role.name,
                object_type="role_attribute",
                object_name=label,
                detail=f"Role has forbidden {label} privilege.",
            )
        )


def _check_runtime_privileges(issues: list[GrantsReadinessIssue], snapshot: GrantsSnapshot) -> None:
    privileges = snapshot.runtime_privileges
    if privileges is None:
        return
    role_name = snapshot.runtime_role.name
    if not privileges.database_connect:
        issues.append(
            GrantsReadinessIssue(
                category="runtime_database_connect_missing",
                subject=role_name,
                object_type="database",
                object_name=None,
                detail="Runtime role must have CONNECT on the current database.",
            )
        )
    if snapshot.schema_exists and not privileges.schema_usage:
        issues.append(
            GrantsReadinessIssue(
                category="runtime_schema_usage_missing",
                subject=role_name,
                object_type="schema",
                object_name=snapshot.schema_name,
                detail="Runtime role must have USAGE on the application schema.",
            )
        )
    if snapshot.schema_exists and privileges.schema_create:
        issues.append(
            GrantsReadinessIssue(
                category="runtime_schema_create_granted",
                subject=role_name,
                object_type="schema",
                object_name=snapshot.schema_name,
                detail="Runtime role must not have CREATE on the application schema.",
            )
        )


def _check_migration_privileges(issues: list[GrantsReadinessIssue], snapshot: GrantsSnapshot) -> None:
    privileges = snapshot.migration_privileges
    if privileges is None:
        return
    role_name = snapshot.migration_role.name
    if not privileges.database_connect:
        issues.append(
            GrantsReadinessIssue(
                category="migration_database_connect_missing",
                subject=role_name,
                object_type="database",
                object_name=None,
                detail="Migration role must have CONNECT on the current database.",
            )
        )
    if snapshot.schema_exists and not privileges.schema_usage:
        issues.append(
            GrantsReadinessIssue(
                category="migration_schema_usage_missing",
                subject=role_name,
                object_type="schema",
                object_name=snapshot.schema_name,
                detail="Migration role must have USAGE on the application schema.",
            )
        )
    if snapshot.schema_exists and not privileges.schema_create:
        issues.append(
            GrantsReadinessIssue(
                category="migration_schema_create_missing",
                subject=role_name,
                object_type="schema",
                object_name=snapshot.schema_name,
                detail="Migration role must have CREATE on the application schema.",
            )
        )


def _check_runtime_ownership(issues: list[GrantsReadinessIssue], snapshot: GrantsSnapshot) -> None:
    if not snapshot.schema_exists:
        return
    role_name = snapshot.runtime_role.name
    for schema_object in snapshot.schema_objects:
        if schema_object.owner != role_name:
            continue
        issues.append(
            GrantsReadinessIssue(
                category="runtime_object_owner",
                subject=role_name,
                object_type=schema_object.object_type,
                object_name=schema_object.object_name,
                detail="Runtime role must not own application schema objects.",
            )
        )


def _check_schema_object_ownership(issues: list[GrantsReadinessIssue], snapshot: GrantsSnapshot) -> None:
    if not snapshot.schema_exists:
        return

    allowed_owners: set[str] = set()
    if snapshot.migration_role.exists:
        allowed_owners.add(snapshot.migration_role.name)
    if snapshot.owner_role is not None and snapshot.owner_role.exists:
        allowed_owners.add(snapshot.owner_role.name)
    if not allowed_owners:
        return

    expected = ", ".join(sorted(allowed_owners))
    for schema_object in snapshot.schema_objects:
        if schema_object.owner in allowed_owners:
            continue
        issues.append(
            GrantsReadinessIssue(
                category="object_owner_mismatch",
                subject=schema_object.owner,
                object_type=schema_object.object_type,
                object_name=schema_object.object_name,
                detail=f"Application schema object must be owned by migration/owner role: {expected}.",
            )
        )


def _check_runtime_relation_privileges(issues: list[GrantsReadinessIssue], snapshot: GrantsSnapshot) -> None:
    if not snapshot.schema_exists:
        return

    role_name = snapshot.runtime_role.name
    for relation in snapshot.relation_privileges:
        required_privileges, forbidden_privileges = _runtime_relation_privilege_expectations(relation)
        missing_privileges = _missing_privileges(required_privileges, relation.runtime_privileges)
        if missing_privileges:
            issues.append(
                GrantsReadinessIssue(
                    category="runtime_object_privilege_missing",
                    subject=role_name,
                    object_type=relation.object_type,
                    object_name=relation.object_name,
                    detail=(
                        "Runtime role must have object privilege(s): "
                        f"{_format_privilege_list(missing_privileges)}."
                    ),
                )
            )

        granted_forbidden_privileges = _granted_privileges(forbidden_privileges, relation.runtime_privileges)
        if granted_forbidden_privileges:
            issues.append(
                GrantsReadinessIssue(
                    category="runtime_object_privilege_forbidden",
                    subject=role_name,
                    object_type=relation.object_type,
                    object_name=relation.object_name,
                    detail=(
                        "Runtime role has forbidden object privilege(s): "
                        f"{_format_privilege_list(granted_forbidden_privileges)}."
                    ),
                )
            )


def _check_public_object_privileges(issues: list[GrantsReadinessIssue], snapshot: GrantsSnapshot) -> None:
    if not snapshot.schema_exists:
        return

    for relation in snapshot.relation_privileges:
        if not relation.public_privileges:
            continue
        issues.append(
            GrantsReadinessIssue(
                category="public_object_privilege_granted",
                subject="PUBLIC",
                object_type=relation.object_type,
                object_name=relation.object_name,
                detail=(
                    "PUBLIC has unsafe object privilege(s): "
                    f"{_format_privilege_list(relation.public_privileges)}."
                ),
            )
        )


def _check_default_privileges(issues: list[GrantsReadinessIssue], snapshot: GrantsSnapshot) -> None:
    if not snapshot.schema_exists or not snapshot.runtime_role.exists:
        return

    role_name = snapshot.runtime_role.name
    for default_privileges in snapshot.default_privileges:
        object_type = f"default_{default_privileges.object_type}_privileges"
        required_privileges, forbidden_privileges = _default_privilege_expectations(default_privileges)
        missing_privileges = _missing_privileges(required_privileges, default_privileges.runtime_privileges)
        if missing_privileges:
            issues.append(
                GrantsReadinessIssue(
                    category="default_runtime_privilege_missing",
                    subject=default_privileges.creator_role,
                    object_type=object_type,
                    object_name=default_privileges.schema_name,
                    detail=(
                        f"Future {default_privileges.object_type}s created by this role must grant "
                        f"runtime role {role_name} privilege(s): {_format_privilege_list(missing_privileges)}."
                    ),
                )
            )

        granted_forbidden_privileges = _granted_privileges(
            forbidden_privileges,
            default_privileges.runtime_privileges,
        )
        if granted_forbidden_privileges:
            issues.append(
                GrantsReadinessIssue(
                    category="default_runtime_privilege_forbidden",
                    subject=default_privileges.creator_role,
                    object_type=object_type,
                    object_name=default_privileges.schema_name,
                    detail=(
                        f"Future {default_privileges.object_type}s created by this role grant runtime role "
                        f"{role_name} forbidden privilege(s): "
                        f"{_format_privilege_list(granted_forbidden_privileges)}."
                    ),
                )
            )

        if default_privileges.public_privileges:
            issues.append(
                GrantsReadinessIssue(
                    category="public_default_privilege_granted",
                    subject=default_privileges.creator_role,
                    object_type=object_type,
                    object_name=default_privileges.schema_name,
                    detail=(
                        f"Future {default_privileges.object_type}s created by this role grant PUBLIC unsafe "
                        f"privilege(s): {_format_privilege_list(default_privileges.public_privileges)}."
                    ),
                )
            )


def _runtime_relation_privilege_expectations(
    relation: RelationPrivileges,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if relation.object_type in TABLE_OBJECT_TYPES:
        if _is_immutable_audit_table(relation.object_name):
            return AUDIT_TABLE_REQUIRED_PRIVILEGES, AUDIT_TABLE_FORBIDDEN_PRIVILEGES
        return TABLE_DML_PRIVILEGES, ()
    if relation.object_type in VIEW_OBJECT_TYPES:
        return VIEW_REQUIRED_PRIVILEGES, VIEW_FORBIDDEN_PRIVILEGES
    if relation.object_type in SEQUENCE_OBJECT_TYPES:
        return SEQUENCE_REQUIRED_PRIVILEGES, SEQUENCE_FORBIDDEN_PRIVILEGES
    return (), ()


def _default_privilege_expectations(
    default_privileges: DefaultPrivileges,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    if default_privileges.object_type == "table":
        return TABLE_DML_PRIVILEGES, ()
    if default_privileges.object_type == "sequence":
        return SEQUENCE_REQUIRED_PRIVILEGES, SEQUENCE_FORBIDDEN_PRIVILEGES
    return (), ()


def _is_immutable_audit_table(object_name: str) -> bool:
    table_name = object_name.rsplit(".", maxsplit=1)[-1]
    return table_name == "audit_logs" or table_name.endswith("_audit_events")


def _missing_privileges(required_privileges: tuple[str, ...], granted_privileges: tuple[str, ...]) -> tuple[str, ...]:
    granted = set(granted_privileges)
    return tuple(privilege for privilege in required_privileges if privilege not in granted)


def _granted_privileges(expected_privileges: tuple[str, ...], granted_privileges: tuple[str, ...]) -> tuple[str, ...]:
    granted = set(granted_privileges)
    return tuple(privilege for privilege in expected_privileges if privilege in granted)


def _format_privilege_list(privileges: tuple[str, ...]) -> str:
    return ", ".join(privileges)


def _collect_snapshot(
    connection: Connection,
    *,
    runtime_role: str,
    migration_role: str,
    schema_name: str,
    owner_role: str | None,
) -> GrantsSnapshot:
    runtime_attributes = _fetch_role_attributes(connection, runtime_role)
    migration_attributes = _fetch_role_attributes(connection, migration_role)
    owner_attributes = _fetch_role_attributes(connection, owner_role) if owner_role is not None else None
    schema_exists = _schema_exists(connection, schema_name)

    runtime_privileges = (
        _fetch_role_privileges(connection, runtime_role, schema_name=schema_name, schema_exists=schema_exists)
        if runtime_attributes.exists
        else None
    )
    migration_privileges = (
        _fetch_role_privileges(connection, migration_role, schema_name=schema_name, schema_exists=schema_exists)
        if migration_attributes.exists
        else None
    )
    relation_privileges = (
        _fetch_relation_privileges(connection, runtime_role, schema_name)
        if schema_exists and runtime_attributes.exists
        else ()
    )
    default_privilege_creator_roles = _default_privilege_creator_roles(
        migration_role=migration_attributes,
        owner_role=owner_attributes,
    )
    default_privileges = (
        _fetch_default_privileges(
            connection,
            runtime_role=runtime_role,
            creator_roles=default_privilege_creator_roles,
            schema_name=schema_name,
        )
        if schema_exists and runtime_attributes.exists and default_privilege_creator_roles
        else ()
    )

    return GrantsSnapshot(
        schema_name=schema_name,
        schema_exists=schema_exists,
        runtime_role=runtime_attributes,
        migration_role=migration_attributes,
        owner_role=owner_attributes,
        runtime_privileges=runtime_privileges,
        migration_privileges=migration_privileges,
        public_database_create=_public_has_database_create(connection),
        public_schema_create=_public_has_schema_create(connection, schema_name) if schema_exists else False,
        schema_objects=_fetch_schema_objects(connection, schema_name) if schema_exists else (),
        relation_privileges=relation_privileges,
        default_privileges=default_privileges,
    )


def _fetch_role_attributes(connection: Connection, role_name: str) -> RoleAttributes:
    row = connection.execute(
        text(
            """
            select
              rolname,
              rolsuper,
              rolcreatedb,
              rolcreaterole,
              rolreplication,
              rolbypassrls
            from pg_roles
            where rolname = :role_name
            """
        ),
        {"role_name": role_name},
    ).mappings().one_or_none()
    if row is None:
        return RoleAttributes(name=role_name, exists=False)
    return _role_attributes_from_row(row)


def _role_attributes_from_row(row: RowMapping) -> RoleAttributes:
    return RoleAttributes(
        name=str(row["rolname"]),
        exists=True,
        superuser=bool(row["rolsuper"]),
        createdb=bool(row["rolcreatedb"]),
        createrole=bool(row["rolcreaterole"]),
        replication=bool(row["rolreplication"]),
        bypassrls=bool(row["rolbypassrls"]),
    )


def _schema_exists(connection: Connection, schema_name: str) -> bool:
    return bool(
        connection.execute(
            text("select exists (select 1 from pg_namespace where nspname = :schema_name)"),
            {"schema_name": schema_name},
        ).scalar()
    )


def _fetch_role_privileges(
    connection: Connection,
    role_name: str,
    *,
    schema_name: str,
    schema_exists: bool,
) -> RolePrivileges:
    database_connect = bool(
        connection.execute(
            text("select has_database_privilege(:role_name, current_database(), 'CONNECT')"),
            {"role_name": role_name},
        ).scalar()
    )
    if not schema_exists:
        return RolePrivileges(database_connect=database_connect, schema_usage=False, schema_create=False)

    row = connection.execute(
        text(
            """
            select
              has_schema_privilege(:role_name, :schema_name, 'USAGE') as schema_usage,
              has_schema_privilege(:role_name, :schema_name, 'CREATE') as schema_create
            """
        ),
        {"role_name": role_name, "schema_name": schema_name},
    ).mappings().one()
    return RolePrivileges(
        database_connect=database_connect,
        schema_usage=bool(row["schema_usage"]),
        schema_create=bool(row["schema_create"]),
    )


def _default_privilege_creator_roles(
    *,
    migration_role: RoleAttributes,
    owner_role: RoleAttributes | None,
) -> tuple[str, ...]:
    creator_roles: list[str] = []
    if migration_role.exists:
        creator_roles.append(migration_role.name)
    if owner_role is not None and owner_role.exists and owner_role.name not in creator_roles:
        creator_roles.append(owner_role.name)
    return tuple(creator_roles)


def _fetch_relation_privileges(
    connection: Connection,
    runtime_role: str,
    schema_name: str,
) -> tuple[RelationPrivileges, ...]:
    rows = connection.execute(
        text(
            """
            select
              case relation_data.relkind
                when 'r' then 'table'
                when 'p' then 'partitioned_table'
                when 'S' then 'sequence'
                when 'v' then 'view'
                when 'm' then 'materialized_view'
                when 'f' then 'foreign_table'
                else 'relation'
              end as object_type,
              relation_data.relname as object_name,
              case
                when relation_data.relkind = 'S' then array(
                  select privileges.privilege
                  from (
                    values
                      (1, 'USAGE'::text),
                      (2, 'SELECT'::text),
                      (3, 'UPDATE'::text)
                  ) privileges(sort_order, privilege)
                  where has_sequence_privilege(:runtime_role, relation_data.oid, privileges.privilege)
                  order by privileges.sort_order
                )
                else array(
                  select privileges.privilege
                  from (
                    values
                      (1, 'SELECT'::text),
                      (2, 'INSERT'::text),
                      (3, 'UPDATE'::text),
                      (4, 'DELETE'::text),
                      (5, 'TRUNCATE'::text),
                      (6, 'REFERENCES'::text),
                      (7, 'TRIGGER'::text)
                  ) privileges(sort_order, privilege)
                  where has_table_privilege(:runtime_role, relation_data.oid, privileges.privilege)
                  order by privileges.sort_order
                )
              end as runtime_privileges,
              array(
                select public_acl.privilege_type
                from (
                  select distinct acl.privilege_type::text as privilege_type
                  from aclexplode(
                    coalesce(
                      relation_data.relacl,
                      acldefault(
                        case
                          when relation_data.relkind = 'S' then 'S'::"char"
                          else 'r'::"char"
                        end,
                        relation_data.relowner
                      )
                    )
                  ) acl
                  where acl.grantee = 0
                ) public_acl
                order by public_acl.privilege_type
              ) as public_privileges
            from pg_class relation_data
            join pg_namespace namespace_data on namespace_data.oid = relation_data.relnamespace
            where namespace_data.nspname = :schema_name
              and relation_data.relkind in ('r', 'p', 'S', 'v', 'm', 'f')
              and not exists (
                select 1
                from pg_depend dependency
                join pg_extension extension_data on extension_data.oid = dependency.refobjid
                where dependency.classid = 'pg_class'::regclass
                  and dependency.objid = relation_data.oid
                  and dependency.deptype = 'e'
              )
            order by object_type, object_name
            """
        ),
        {"runtime_role": runtime_role, "schema_name": schema_name},
    ).mappings()
    return tuple(
        RelationPrivileges(
            object_type=str(row["object_type"]),
            object_name=f"{schema_name}.{row['object_name']}",
            runtime_privileges=_tuple_from_pg_array(row["runtime_privileges"]),
            public_privileges=_tuple_from_pg_array(row["public_privileges"]),
        )
        for row in rows
    )


def _fetch_default_privileges(
    connection: Connection,
    *,
    runtime_role: str,
    creator_roles: tuple[str, ...],
    schema_name: str,
) -> tuple[DefaultPrivileges, ...]:
    default_privileges: list[DefaultPrivileges] = []
    object_acl_types = (("table", "r"), ("sequence", "S"))
    for creator_role in creator_roles:
        for object_type, object_acl_type in object_acl_types:
            row = connection.execute(
                text(
                    """
                    select
                      array(
                        select runtime_acl.privilege_type
                        from (
                          select distinct acl.privilege_type::text as privilege_type
                          from pg_default_acl default_acl
                          cross join aclexplode(default_acl.defaclacl) acl
                          where default_acl.defaclrole = creator_role.oid
                            and default_acl.defaclobjtype = cast(:object_acl_type as "char")
                            and default_acl.defaclnamespace in (0::oid, namespace_data.oid)
                            and acl.grantee = runtime_role.oid
                        ) runtime_acl
                        order by runtime_acl.privilege_type
                      ) as runtime_privileges,
                      array(
                        select public_acl.privilege_type
                        from (
                          select distinct acl.privilege_type::text as privilege_type
                          from pg_default_acl default_acl
                          cross join aclexplode(default_acl.defaclacl) acl
                          where default_acl.defaclrole = creator_role.oid
                            and default_acl.defaclobjtype = cast(:object_acl_type as "char")
                            and default_acl.defaclnamespace in (0::oid, namespace_data.oid)
                            and acl.grantee = 0
                        ) public_acl
                        order by public_acl.privilege_type
                      ) as public_privileges
                    from pg_roles creator_role
                    join pg_roles runtime_role on runtime_role.rolname = :runtime_role
                    join pg_namespace namespace_data on namespace_data.nspname = :schema_name
                    where creator_role.rolname = :creator_role
                    """
                ),
                {
                    "runtime_role": runtime_role,
                    "creator_role": creator_role,
                    "schema_name": schema_name,
                    "object_acl_type": object_acl_type,
                },
            ).mappings().one()
            default_privileges.append(
                DefaultPrivileges(
                    creator_role=creator_role,
                    object_type=object_type,
                    schema_name=schema_name,
                    runtime_privileges=_tuple_from_pg_array(row["runtime_privileges"]),
                    public_privileges=_tuple_from_pg_array(row["public_privileges"]),
                )
            )
    return tuple(default_privileges)


def _tuple_from_pg_array(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    return tuple(str(item) for item in value)


def _public_has_database_create(connection: Connection) -> bool:
    return bool(
        connection.execute(
            text(
                """
                select exists (
                  select 1
                  from pg_database database_data
                  cross join aclexplode(coalesce(database_data.datacl, acldefault('d', database_data.datdba))) acl
                  where database_data.datname = current_database()
                    and acl.grantee = 0
                    and acl.privilege_type = 'CREATE'
                )
                """
            )
        ).scalar()
    )


def _public_has_schema_create(connection: Connection, schema_name: str) -> bool:
    return bool(
        connection.execute(
            text(
                """
                select exists (
                  select 1
                  from pg_namespace namespace_data
                  cross join aclexplode(coalesce(namespace_data.nspacl, acldefault('n', namespace_data.nspowner))) acl
                  where namespace_data.nspname = :schema_name
                    and acl.grantee = 0
                    and acl.privilege_type = 'CREATE'
                )
                """
            ),
            {"schema_name": schema_name},
        ).scalar()
    )


def _fetch_schema_objects(connection: Connection, schema_name: str) -> tuple[SchemaObject, ...]:
    rows = connection.execute(
        text(
            """
            select object_type, object_name, owner
            from (
              select
                case relation_data.relkind
                  when 'r' then 'table'
                  when 'p' then 'partitioned_table'
                  when 'S' then 'sequence'
                  when 'v' then 'view'
                  when 'm' then 'materialized_view'
                  when 'f' then 'foreign_table'
                  else 'relation'
                end as object_type,
                relation_data.relname as object_name,
                pg_get_userbyid(relation_data.relowner) as owner
              from pg_class relation_data
              join pg_namespace namespace_data on namespace_data.oid = relation_data.relnamespace
              where namespace_data.nspname = :schema_name
                and relation_data.relkind in ('r', 'p', 'S', 'v', 'm', 'f')
                and not exists (
                  select 1
                  from pg_depend dependency
                  join pg_extension extension_data on extension_data.oid = dependency.refobjid
                  where dependency.classid = 'pg_class'::regclass
                    and dependency.objid = relation_data.oid
                    and dependency.deptype = 'e'
                )

              union all

              select
                case type_data.typtype
                  when 'e' then 'enum_type'
                  when 'd' then 'domain_type'
                  when 'r' then 'range_type'
                  when 'm' then 'multirange_type'
                  else 'type'
                end as object_type,
                type_data.typname as object_name,
                pg_get_userbyid(type_data.typowner) as owner
              from pg_type type_data
              join pg_namespace namespace_data on namespace_data.oid = type_data.typnamespace
              where namespace_data.nspname = :schema_name
                and type_data.typtype in ('e', 'd', 'r', 'm')
                and not exists (
                  select 1
                  from pg_depend dependency
                  join pg_extension extension_data on extension_data.oid = dependency.refobjid
                  where dependency.classid = 'pg_type'::regclass
                    and dependency.objid = type_data.oid
                    and dependency.deptype = 'e'
                )

              union all

              select
                'function' as object_type,
                routine_data.proname || '(' || pg_get_function_identity_arguments(routine_data.oid) || ')'
                  as object_name,
                pg_get_userbyid(routine_data.proowner) as owner
              from pg_proc routine_data
              join pg_namespace namespace_data on namespace_data.oid = routine_data.pronamespace
              where namespace_data.nspname = :schema_name
                and not exists (
                  select 1
                  from pg_depend dependency
                  join pg_extension extension_data on extension_data.oid = dependency.refobjid
                  where dependency.classid = 'pg_proc'::regclass
                    and dependency.objid = routine_data.oid
                    and dependency.deptype = 'e'
                )
            ) schema_objects
            order by object_type, object_name
            """
        ),
        {"schema_name": schema_name},
    ).mappings()
    return tuple(
        SchemaObject(
            object_type=str(row["object_type"]),
            object_name=f"{schema_name}.{row['object_name']}",
            owner=str(row["owner"]),
        )
        for row in rows
    )


def _begin_read_only_transaction(connection: Connection):
    transaction = connection.begin()
    connection.execute(text("set transaction read only"))
    return transaction


def _end_read_only_transaction(transaction) -> None:
    transaction.commit()


def _format_issue(issue: GrantsReadinessIssue) -> str:
    target = issue.object_type
    if issue.object_name:
        target = f"{target} {issue.object_name}"
    return f"- {issue.category}: {issue.subject}: {target}. {issue.detail}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only PostgreSQL grants readiness diagnostics.")
    parser.add_argument(
        "--database-url",
        default=settings.DATABASE_URL,
        help="SQLAlchemy database URL. Defaults to DATABASE_URL from app settings.",
    )
    parser.add_argument("--runtime-role", required=True, help="Runtime application database role to validate.")
    parser.add_argument("--migration-role", required=True, help="Migration/Alembic database role to validate.")
    parser.add_argument(
        "--owner-role",
        help="Optional owning role allowed to own application schema objects alongside the migration role.",
    )
    parser.add_argument("--schema", default="public", help="Application schema to validate. Defaults to public.")
    parser.add_argument(
        "--allow-migration-managed-platform-privileges",
        action="store_true",
        help=(
            "Allow managed-platform exceptions for migration-role SUPERUSER, CREATEDB, CREATEROLE, "
            "REPLICATION, and BYPASSRLS attributes. Runtime role checks are never relaxed."
        ),
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    args = parser.parse_args(argv)

    engine = create_engine(args.database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            transaction = _begin_read_only_transaction(connection)
            try:
                issues = run_grants_readiness(
                    connection,
                    runtime_role=args.runtime_role,
                    migration_role=args.migration_role,
                    schema_name=args.schema,
                    owner_role=args.owner_role,
                    allow_migration_managed_platform_privileges=args.allow_migration_managed_platform_privileges,
                )
            except Exception:
                transaction.rollback()
                raise
            else:
                _end_read_only_transaction(transaction)
    finally:
        engine.dispose()

    if args.json:
        print(json.dumps([issue.to_dict() for issue in issues], indent=2, sort_keys=True))
    elif issues:
        print(f"Grants readiness diagnostics found {len(issues)} issue(s):", file=sys.stderr)
        for issue in issues:
            print(_format_issue(issue), file=sys.stderr)
    else:
        print("Grants readiness diagnostics passed: database roles and schema grants match expectations.")

    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
