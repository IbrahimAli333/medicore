from uuid import uuid4

import pytest
from sqlalchemy import (
    Column,
    Integer,
    MetaData,
    String,
    Table,
    Uuid,
    create_engine,
    delete,
    insert,
    inspect,
    select,
    update,
)
from sqlalchemy.orm import Session, registry

import app.db.base  # noqa: F401 - register all model relationships for membership query compilation.
from app.db import session as session_module
from app.db.session import (
    TenantScopeError,
    execute_tenant_bulk_dml,
    list_user_active_staff_profiles_across_tenants,
    list_user_memberships_across_tenants,
    set_session_tenant,
)
from app.models.patient import Patient


class _FakeSession:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0
        self.closes = 0

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1

    def close(self) -> None:
        self.closes += 1


def test_get_db_commits_successful_request(monkeypatch: pytest.MonkeyPatch) -> None:
    db = _FakeSession()
    monkeypatch.setattr(session_module, "Session" + "Local", lambda: db)

    dependency = session_module.get_db()

    assert next(dependency) is db
    with pytest.raises(StopIteration):
        next(dependency)

    assert db.commits == 1
    assert db.rollbacks == 0
    assert db.closes == 1


def test_get_db_rolls_back_failed_request(monkeypatch: pytest.MonkeyPatch) -> None:
    db = _FakeSession()
    monkeypatch.setattr(session_module, "Session" + "Local", lambda: db)

    dependency = session_module.get_db()

    assert next(dependency) is db
    with pytest.raises(RuntimeError, match="boom"):
        dependency.throw(RuntimeError("boom"))

    assert db.commits == 0
    assert db.rollbacks == 1
    assert db.closes == 1


@pytest.fixture()
def dml_tables():
    metadata = MetaData()
    tenant_records = Table(
        "test_tenant_records",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("hospital_id", Uuid(as_uuid=True), nullable=False),
        Column("value", String(50), nullable=False),
    )
    global_records = Table(
        "test_global_records",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("value", String(50), nullable=False),
    )
    mapper_registry = registry()

    class TenantRecord:
        pass

    mapper_registry.map_imperatively(TenantRecord, tenant_records)
    engine = create_engine("sqlite://")
    metadata.create_all(engine)
    try:
        yield engine, tenant_records, global_records, TenantRecord
    finally:
        mapper_registry.dispose()
        engine.dispose()


@pytest.mark.parametrize("statement_factory", [insert, update, delete])
def test_direct_tenant_core_dml_is_rejected(dml_tables, statement_factory) -> None:
    engine, tenant_records, _global_records, _tenant_record = dml_tables

    with Session(engine) as db:
        set_session_tenant(db, uuid4())

        with pytest.raises(TenantScopeError, match="execute_tenant_bulk_dml"):
            db.execute(statement_factory(tenant_records))


@pytest.mark.parametrize("statement_factory", [insert, update, delete])
def test_direct_tenant_orm_dml_is_rejected(dml_tables, statement_factory) -> None:
    engine, _tenant_records, _global_records, tenant_record = dml_tables

    with Session(engine) as db:
        set_session_tenant(db, uuid4())

        with pytest.raises(TenantScopeError, match="execute_tenant_bulk_dml"):
            db.execute(statement_factory(tenant_record))


def test_generic_all_tenants_option_does_not_bypass_tenant_dml_guard(dml_tables) -> None:
    engine, tenant_records, _global_records, _tenant_record = dml_tables

    with Session(engine) as db:
        set_session_tenant(db, uuid4())

        with pytest.raises(TenantScopeError, match="execute_tenant_bulk_dml"):
            db.execute(update(tenant_records).execution_options(include_all_tenants=True))


def test_global_core_dml_remains_available(dml_tables) -> None:
    engine, _tenant_records, global_records, _tenant_record = dml_tables
    with engine.begin() as connection:
        connection.execute(insert(global_records).values(id=1, value="before"))

    with Session(engine) as db:
        set_session_tenant(db, uuid4())
        db.execute(update(global_records).values(value="after"))
        db.commit()

    with engine.connect() as connection:
        assert connection.scalar(select(global_records.c.value)) == "after"


def test_tenant_bulk_update_adds_active_hospital_predicate(dml_tables) -> None:
    engine, tenant_records, _global_records, _tenant_record = dml_tables
    active_hospital_id = uuid4()
    other_hospital_id = uuid4()
    with engine.begin() as connection:
        connection.execute(
            insert(tenant_records),
            [
                {"id": 1, "hospital_id": active_hospital_id, "value": "before"},
                {"id": 2, "hospital_id": other_hospital_id, "value": "before"},
            ],
        )

    with Session(engine) as db:
        set_session_tenant(db, active_hospital_id)
        result = execute_tenant_bulk_dml(db, update(tenant_records).values(value="after"))
        db.commit()

    assert result.rowcount == 1
    with engine.connect() as connection:
        values = connection.execute(select(tenant_records.c.id, tenant_records.c.value).order_by(tenant_records.c.id))
        assert values.all() == [(1, "after"), (2, "before")]


def test_tenant_bulk_delete_adds_active_hospital_predicate(dml_tables) -> None:
    engine, tenant_records, _global_records, _tenant_record = dml_tables
    active_hospital_id = uuid4()
    other_hospital_id = uuid4()
    with engine.begin() as connection:
        connection.execute(
            insert(tenant_records),
            [
                {"id": 1, "hospital_id": active_hospital_id, "value": "active"},
                {"id": 2, "hospital_id": other_hospital_id, "value": "other"},
            ],
        )

    with Session(engine) as db:
        set_session_tenant(db, active_hospital_id)
        result = execute_tenant_bulk_dml(db, delete(tenant_records))
        db.commit()

    assert result.rowcount == 1
    with engine.connect() as connection:
        assert connection.execute(select(tenant_records.c.id)).scalars().all() == [2]


def test_tenant_bulk_dml_requires_active_hospital(dml_tables) -> None:
    engine, tenant_records, _global_records, _tenant_record = dml_tables

    with Session(engine) as db:
        with pytest.raises(TenantScopeError, match="active hospital"):
            execute_tenant_bulk_dml(db, delete(tenant_records))


@pytest.mark.parametrize("statement_factory", [insert, select])
def test_tenant_bulk_dml_rejects_non_update_delete_statements(dml_tables, statement_factory) -> None:
    engine, tenant_records, _global_records, _tenant_record = dml_tables

    with Session(engine) as db:
        set_session_tenant(db, uuid4())
        with pytest.raises(TenantScopeError, match="UPDATE or DELETE"):
            execute_tenant_bulk_dml(db, statement_factory(tenant_records))


def test_tenant_bulk_dml_rejects_global_table(dml_tables) -> None:
    engine, _tenant_records, global_records, _tenant_record = dml_tables

    with Session(engine) as db:
        set_session_tenant(db, uuid4())
        with pytest.raises(TenantScopeError, match="tenant-scoped table"):
            execute_tenant_bulk_dml(db, update(global_records))


def test_deleting_other_hospital_orm_row_is_rejected(dml_tables) -> None:
    engine, tenant_records, _global_records, tenant_record = dml_tables
    active_hospital_id = uuid4()
    other_hospital_id = uuid4()
    with engine.begin() as connection:
        connection.execute(
            insert(tenant_records).values(id=1, hospital_id=other_hospital_id, value="other")
        )

    with Session(engine) as db:
        other_row = db.get(tenant_record, 1)
        assert other_row is not None
        set_session_tenant(db, active_hospital_id)
        db.delete(other_row)

        with pytest.raises(TenantScopeError, match="outside the active hospital"):
            db.flush()


class _ScalarRows:
    def __init__(self, rows: list[object]) -> None:
        self._rows = rows

    def all(self) -> list[object]:
        return self._rows


class _RecordingScalarSession:
    def __init__(self, rows: list[object]) -> None:
        self.rows = rows
        self.statement = None

    def scalars(self, statement):
        self.statement = statement
        return _ScalarRows(self.rows)


class _ExecuteState:
    def __init__(self, db: Session, statement, *, bind_mapper=None) -> None:
        self.session = db
        self.statement = statement
        self.execution_options = statement._execution_options
        self.bind_mapper = bind_mapper
        self.is_select = getattr(statement, "is_select", False)
        self.is_insert = getattr(statement, "is_insert", False)
        self.is_update = getattr(statement, "is_update", False)
        self.is_delete = getattr(statement, "is_delete", False)


def test_cross_tenant_membership_lookup_is_single_purpose() -> None:
    expected_rows = [object()]
    db = _RecordingScalarSession(expected_rows)
    user_id = uuid4()

    rows = list_user_memberships_across_tenants(db, user_id=user_id)

    assert rows == expected_rows
    assert db.statement is not None
    assert "user_hospital_memberships" in str(db.statement)
    assert "user_hospital_memberships.user_id" in str(db.statement)
    assert db.statement._execution_options.get("include_all_tenants") is None


@pytest.mark.parametrize(
    "helper",
    [
        lambda db: list_user_memberships_across_tenants(db, user_id=uuid4()),
        lambda db: list_user_active_staff_profiles_across_tenants(db, user_id=uuid4(), hospital_ids=[uuid4()]),
    ],
)
def test_cross_tenant_read_token_rejects_other_mapped_tables(helper) -> None:
    helper_db = _RecordingScalarSession([])
    helper(helper_db)
    helper_options = dict(helper_db.statement._execution_options)
    patient_statement = select(Patient).execution_options(**helper_options)

    with Session() as db:
        state = _ExecuteState(db, patient_statement, bind_mapper=inspect(Patient))
        with pytest.raises(TenantScopeError, match="limited to the reviewed lookup helpers"):
            session_module._add_tenant_criteria(state)


def test_forged_cross_tenant_read_token_is_rejected() -> None:
    statement = select(Patient).execution_options(_cross_tenant_read="forged")

    with Session() as db:
        set_session_tenant(db, uuid4())
        state = _ExecuteState(db, statement, bind_mapper=inspect(Patient))
        with pytest.raises(TenantScopeError, match="limited to the reviewed lookup helpers"):
            session_module._add_tenant_criteria(state)


def test_generic_all_tenants_option_does_not_bypass_tenant_select_filter() -> None:
    hospital_id = uuid4()
    statement = select(Patient).execution_options(include_all_tenants=True)

    with Session() as db:
        set_session_tenant(db, hospital_id)
        state = _ExecuteState(db, statement, bind_mapper=inspect(Patient))
        session_module._add_tenant_criteria(state)

    compiled = str(state.statement.compile(compile_kwargs={"literal_binds": True}))
    assert "patients.hospital_id" in compiled
    assert hospital_id.hex in compiled
