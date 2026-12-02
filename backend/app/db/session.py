from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.orm import DeclarativeBase, Session, selectinload, sessionmaker, with_loader_criteria

from app.core.config import settings

if TYPE_CHECKING:
    from collections.abc import Collection

    from app.models.enums import UserRole
    from app.models.hospital import UserHospitalMembership
    from app.modules.staff.models import StaffProfile

TENANT_SESSION_KEY = "hospital_id"
TENANT_MEMBERSHIP_ROLE_KEY = "hospital_membership_role"
TENANT_MEMBERSHIP_ACTIVE_KEY = "hospital_membership_active"
_TENANT_BULK_DML_OPTION = "_tenant_bulk_dml_guard"
_TENANT_BULK_DML_TOKEN = object()
_CROSS_TENANT_READ_OPTION = "_cross_tenant_read"
_ALL_MEMBERSHIPS_TOKEN = object()
_STAFF_PROFILES_TOKEN = object()
# Each cross-tenant read token may only select from its own tables. The staff
# profile token also covers the selectinload of module assignments, which runs
# as a second query carrying the same execution options.
_CROSS_TENANT_READ_TABLES = {
    _ALL_MEMBERSHIPS_TOKEN: frozenset({"user_hospital_memberships"}),
    _STAFF_PROFILES_TOKEN: frozenset({"staff_profiles", "staff_module_assignments"}),
}


class TenantScopeError(ValueError):
    pass


class Base(DeclarativeBase):
    pass


engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def set_session_tenant(db: Session, hospital_id: UUID) -> None:
    db.info[TENANT_SESSION_KEY] = hospital_id


def get_session_tenant(db: Session) -> UUID | None:
    value = db.info.get(TENANT_SESSION_KEY)
    return value if isinstance(value, UUID) else None


def set_session_membership_context(db: Session, *, role: object, is_active: bool) -> None:
    db.info[TENANT_MEMBERSHIP_ROLE_KEY] = role
    db.info[TENANT_MEMBERSHIP_ACTIVE_KEY] = is_active


def get_session_membership_role(db: Session) -> object | None:
    return db.info.get(TENANT_MEMBERSHIP_ROLE_KEY)


def get_session_membership_active(db: Session) -> bool | None:
    value = db.info.get(TENANT_MEMBERSHIP_ACTIVE_KEY)
    return value if isinstance(value, bool) else None


@contextmanager
def tenant_context(db: Session, hospital_id: UUID):
    previous_hospital_id = db.info.get(TENANT_SESSION_KEY)
    previous_role = db.info.get(TENANT_MEMBERSHIP_ROLE_KEY)
    previous_active = db.info.get(TENANT_MEMBERSHIP_ACTIVE_KEY)
    set_session_tenant(db, hospital_id)
    try:
        yield
    finally:
        if previous_hospital_id is None:
            db.info.pop(TENANT_SESSION_KEY, None)
        else:
            db.info[TENANT_SESSION_KEY] = previous_hospital_id
        if previous_role is None:
            db.info.pop(TENANT_MEMBERSHIP_ROLE_KEY, None)
        else:
            db.info[TENANT_MEMBERSHIP_ROLE_KEY] = previous_role
        if previous_active is None:
            db.info.pop(TENANT_MEMBERSHIP_ACTIVE_KEY, None)
        else:
            db.info[TENANT_MEMBERSHIP_ACTIVE_KEY] = previous_active


@contextmanager
def tenant_session(
    hospital_id: UUID,
    *,
    role: object | None = None,
    is_active: bool | None = None,
) -> Generator[Session, None, None]:
    """Open a SessionLocal-backed session with explicit tenant context for workers and scripts."""
    if (role is None) != (is_active is None):
        raise ValueError("role and is_active must be provided together")

    with SessionLocal() as db:
        with tenant_context(db, hospital_id):
            if role is not None and is_active is not None:
                set_session_membership_context(db, role=role, is_active=is_active)
            yield db


@contextmanager
def system_session() -> Generator[Session, None, None]:
    """Open an unscoped session for system workers that claim tenant rows before re-entering tenant context."""
    with SessionLocal() as db:
        yield db


def _tenant_scoped_classes() -> list[type]:
    return [
        mapper.class_
        for mapper in Base.registry.mappers
        if "hospital_id" in mapper.local_table.c
    ]


def _tenant_dml_table(statement):
    table = getattr(statement, "table", None)
    if table is None or "hospital_id" not in table.c:
        return None
    return table


def execute_tenant_bulk_dml(db: Session, statement):
    """Execute one tenant-scoped UPDATE/DELETE with an enforced hospital predicate."""
    if not (getattr(statement, "is_update", False) or getattr(statement, "is_delete", False)):
        raise TenantScopeError("Tenant bulk DML must be an UPDATE or DELETE statement")

    table = _tenant_dml_table(statement)
    if table is None:
        raise TenantScopeError("Tenant bulk DML must target a tenant-scoped table")

    hospital_id = get_session_tenant(db)
    if hospital_id is None:
        raise TenantScopeError("Tenant bulk DML requires an active hospital")

    scoped_statement = statement.where(table.c.hospital_id == hospital_id).execution_options(
        **{_TENANT_BULK_DML_OPTION: _TENANT_BULK_DML_TOKEN}
    )
    return db.execute(scoped_statement)


def list_user_memberships_across_tenants(
    db: Session,
    *,
    user_id: UUID,
) -> list[UserHospitalMembership]:
    """List one user's memberships for default-membership assignment only."""
    from app.models.hospital import UserHospitalMembership

    statement = (
        select(UserHospitalMembership)
        .where(UserHospitalMembership.user_id == user_id)
        .execution_options(**{_CROSS_TENANT_READ_OPTION: _ALL_MEMBERSHIPS_TOKEN})
    )
    return list(db.scalars(statement).all())


def list_user_membership_roles_across_tenants(
    db: Session,
    *,
    user_id: UUID,
    active_only: bool = False,
) -> list[tuple[UUID, UserRole]]:
    """List one user's (hospital_id, role) memberships for account-management scope checks only."""
    from app.models.hospital import UserHospitalMembership

    statement = select(UserHospitalMembership.hospital_id, UserHospitalMembership.role).where(
        UserHospitalMembership.user_id == user_id
    )
    if active_only:
        statement = statement.where(UserHospitalMembership.is_active.is_(True))
    statement = statement.execution_options(**{_CROSS_TENANT_READ_OPTION: _ALL_MEMBERSHIPS_TOKEN})
    return [(hospital_id, role) for hospital_id, role in db.execute(statement).all()]


def admin_membership_exists_in_any_hospital(db: Session) -> bool:
    """Report whether any hospital has an admin membership, for first-admin setup only."""
    from app.models.enums import UserRole
    from app.models.hospital import UserHospitalMembership

    statement = (
        select(UserHospitalMembership.id)
        .where(UserHospitalMembership.role == UserRole.admin)
        .limit(1)
        .execution_options(**{_CROSS_TENANT_READ_OPTION: _ALL_MEMBERSHIPS_TOKEN})
    )
    return db.scalar(statement) is not None


def list_user_active_staff_profiles_across_tenants(
    db: Session,
    *,
    user_id: UUID,
    hospital_ids: Collection[UUID],
) -> list[StaffProfile]:
    """List one user's active staff profiles in the given hospitals, for GET /me/hospitals only."""
    from app.modules.staff.models import StaffProfile

    statement = (
        select(StaffProfile)
        .options(selectinload(StaffProfile.module_assignments))
        .where(
            StaffProfile.user_id == user_id,
            StaffProfile.hospital_id.in_(list(hospital_ids)),
            StaffProfile.is_active.is_(True),
            StaffProfile.status == "active",
        )
        .execution_options(**{_CROSS_TENANT_READ_OPTION: _STAFF_PROFILES_TOKEN})
    )
    return list(db.scalars(statement).all())


@event.listens_for(Session, "do_orm_execute")
def _add_tenant_criteria(execute_state) -> None:
    cross_tenant_token = execute_state.execution_options.get(_CROSS_TENANT_READ_OPTION)
    if cross_tenant_token is not None:
        mapper = execute_state.bind_mapper
        if (
            not execute_state.is_select
            or mapper is None
            or mapper.local_table.name not in _CROSS_TENANT_READ_TABLES.get(cross_tenant_token, frozenset())
        ):
            raise TenantScopeError("Cross-tenant access is limited to the reviewed lookup helpers")
        return

    tenant_dml_table = _tenant_dml_table(execute_state.statement)
    if tenant_dml_table is not None and (
        execute_state.is_insert or execute_state.is_update or execute_state.is_delete
    ):
        if execute_state.execution_options.get(_TENANT_BULK_DML_OPTION) is _TENANT_BULK_DML_TOKEN:
            if not (execute_state.is_update or execute_state.is_delete):
                raise TenantScopeError("Tenant bulk DML must be an UPDATE or DELETE statement")
            return
        raise TenantScopeError(
            "Tenant-scoped Session.execute DML is blocked; use ORM add/flush for INSERT "
            "or execute_tenant_bulk_dml for UPDATE/DELETE"
        )

    hospital_id = get_session_tenant(execute_state.session)
    if hospital_id is None or not execute_state.is_select:
        return

    execute_state.statement = execute_state.statement.options(
        *[
            with_loader_criteria(
                model,
                lambda scoped_model: scoped_model.hospital_id == hospital_id,
                include_aliases=True,
            )
            for model in _tenant_scoped_classes()
        ]
    )


@event.listens_for(Session, "before_flush")
def _stamp_and_validate_tenant(session, _flush_context, _instances) -> None:
    hospital_id = get_session_tenant(session)
    if hospital_id is None:
        return

    for obj in session.new:
        mapper = inspect(obj, raiseerr=False)
        if mapper is None or "hospital_id" not in mapper.mapper.local_table.c:
            continue
        if getattr(obj, "hospital_id", None) is None:
            setattr(obj, "hospital_id", hospital_id)

    write_objects = session.new.union(session.dirty)
    for obj in write_objects.union(session.deleted):
        mapper = inspect(obj, raiseerr=False)
        if mapper is None or "hospital_id" not in mapper.mapper.local_table.c:
            continue
        obj_hospital_id = getattr(obj, "hospital_id", None)
        if obj_hospital_id is not None and obj_hospital_id != hospital_id:
            raise TenantScopeError("Tenant-scoped row cannot be written outside the active hospital")
        if obj in write_objects:
            _validate_tenant_relationships(session, obj, hospital_id)


def _validate_tenant_relationships(session: Session, obj: object, hospital_id: UUID) -> None:
    state = inspect(obj, raiseerr=False)
    if state is None:
        return

    for relationship in state.mapper.relationships:
        if relationship.direction.name != "MANYTOONE":
            continue
        target_table = relationship.mapper.local_table
        if "hospital_id" not in target_table.c or len(relationship.mapper.primary_key) != 1:
            continue

        for local_column, remote_column in relationship.local_remote_pairs:
            if remote_column not in relationship.mapper.primary_key:
                continue
            related_id = getattr(obj, local_column.key, None)
            if related_id is None:
                continue

            related_hospital_id = _related_hospital_id(
                session,
                relationship.mapper.class_,
                remote_column.key,
                related_id,
                target_table,
                remote_column,
            )
            if related_hospital_id is not None and related_hospital_id != hospital_id:
                raise TenantScopeError("Tenant-scoped row cannot reference another hospital's row")


def _related_hospital_id(
    session: Session,
    target_class: type,
    target_key: str,
    target_id: object,
    target_table,
    remote_column,
) -> UUID | None:
    for candidate in list(session.new) + list(session.dirty) + list(session.identity_map.values()):
        if isinstance(candidate, target_class) and getattr(candidate, target_key, None) == target_id:
            return getattr(candidate, "hospital_id", None)

    return session.connection().execute(
        select(target_table.c.hospital_id).where(remote_column == target_id)
    ).scalar_one_or_none()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
