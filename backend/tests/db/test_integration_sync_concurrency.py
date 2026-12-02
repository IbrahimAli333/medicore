import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.db.session import set_session_tenant
from app.models.hospital import Hospital
from app.modules.integrations.models import IntegrationConnection
from app.modules.integrations.schemas import (
    BeginSyncRun,
    CompleteDomain,
    CompleteSyncRun,
    ProcessingStatus,
    StageRecordInput,
    SyncMode,
    SyncState,
)
from app.modules.integrations.service import IntegrationService

BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def integration_sync_context() -> tuple[Engine, UUID, UUID]:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")
    config = Config(os.path.join(BACKEND_ROOT, "alembic.ini"))
    os.environ["ALEMBIC_DATABASE_URL"] = database_url
    command.upgrade(config, "head")
    engine = create_engine(database_url, pool_pre_ping=True)
    hospital_id = uuid4()
    connection_id = uuid4()
    with Session(engine) as session:
        session.add_all(
            [
                Hospital(
                    id=hospital_id,
                    name=f"Integration concurrency {hospital_id}",
                    short_name="Integration concurrency",
                    timezone="UTC",
                    country="AZ",
                    is_active=True,
                ),
                IntegrationConnection(
                    id=connection_id,
                    hospital_id=hospital_id,
                    source_system="promis",
                    source_instance_id=f"synthetic-concurrency-{connection_id}",
                    mode="read_only",
                    state="enabled",
                    environment="sandbox",
                ),
            ]
        )
        session.commit()
    try:
        yield engine, hospital_id, connection_id
    finally:
        engine.dispose()


def _begin_run(engine: Engine, hospital_id: UUID, connection_id: UUID) -> UUID:
    with Session(engine) as session:
        set_session_tenant(session, hospital_id)
        run = IntegrationService(session).begin_sync_run(
            connection_id,
            BeginSyncRun(mode=SyncMode.full, requested_domains=["patients"]),
            actor_id=None,
        )
        run_id = run.id
        session.commit()
    return run_id


def test_concurrent_begin_run_returns_one_controlled_conflict(
    integration_sync_context: tuple[Engine, UUID, UUID],
) -> None:
    engine, hospital_id, connection_id = integration_sync_context
    barrier = Barrier(2)

    def begin() -> tuple[str, object]:
        with Session(engine) as session:
            set_session_tenant(session, hospital_id)
            barrier.wait()
            try:
                run = IntegrationService(session).begin_sync_run(
                    connection_id,
                    BeginSyncRun(mode=SyncMode.full, requested_domains=["patients"]),
                    actor_id=None,
                )
                run_id = run.id
                session.commit()
                return "started", run_id
            except HTTPException as exc:
                session.rollback()
                return "conflict", (exc.status_code, exc.detail)

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = [future.result() for future in [executor.submit(begin), executor.submit(begin)]]

    assert [result[0] for result in results].count("started") == 1
    conflicts = [result[1] for result in results if result[0] == "conflict"]
    assert conflicts == [(409, "Integration source already has a running sync run")]
    with engine.connect() as connection:
        running_count = connection.execute(
            text(
                "select count(*) from integration_sync_runs "
                "where hospital_id = :hospital_id and source_connection_id = :connection_id and state = 'running'"
            ),
            {"hospital_id": hospital_id, "connection_id": connection_id},
        ).scalar_one()
    assert running_count == 1


def test_concurrent_staging_is_idempotent_conflict_safe_and_counter_safe(
    integration_sync_context: tuple[Engine, UUID, UUID],
) -> None:
    engine, hospital_id, connection_id = integration_sync_context
    run_id = _begin_run(engine, hospital_id, connection_id)

    def stage(payload: StageRecordInput, barrier: Barrier) -> tuple[str, object]:
        with Session(engine) as session:
            set_session_tenant(session, hospital_id)
            barrier.wait()
            try:
                result = IntegrationService(session).stage_record(run_id, payload)
                record_id = result.record.id
                duplicate = result.duplicate
                session.commit()
                return "staged", (record_id, duplicate)
            except HTTPException as exc:
                session.rollback()
                return "conflict", (exc.status_code, exc.detail)

    identical = StageRecordInput(
        entity_type="patients",
        external_record_id="synthetic-concurrent-1",
        record_identity="synthetic-concurrent-1:v1",
        source_event_id="synthetic-concurrent-event-1",
        payload={"synthetic": True, "version": 1},
    )
    identical_barrier = Barrier(2)
    with ThreadPoolExecutor(max_workers=2) as executor:
        identical_results = [
            future.result()
            for future in [
                executor.submit(stage, identical, identical_barrier),
                executor.submit(stage, identical, identical_barrier),
            ]
        ]

    assert {result[0] for result in identical_results} == {"staged"}
    assert sorted(result[1][1] for result in identical_results) == [False, True]
    assert len({result[1][0] for result in identical_results}) == 1

    conflicting_payloads = (
        StageRecordInput(
            entity_type="patients",
            external_record_id="synthetic-concurrent-2",
            record_identity="synthetic-concurrent-2:v1",
            source_event_id="synthetic-concurrent-event-2",
            payload={"synthetic": True, "value": "first"},
        ),
        StageRecordInput(
            entity_type="patients",
            external_record_id="synthetic-concurrent-2",
            record_identity="synthetic-concurrent-2:v1",
            source_event_id="synthetic-concurrent-event-2",
            payload={"synthetic": True, "value": "second"},
        ),
    )
    conflict_barrier = Barrier(2)
    with ThreadPoolExecutor(max_workers=2) as executor:
        conflict_results = [
            future.result()
            for future in [
                executor.submit(stage, conflicting_payloads[0], conflict_barrier),
                executor.submit(stage, conflicting_payloads[1], conflict_barrier),
            ]
        ]

    assert [result[0] for result in conflict_results].count("staged") == 1
    assert [result[0] for result in conflict_results].count("conflict") == 1
    conflict = next(result[1] for result in conflict_results if result[0] == "conflict")
    assert conflict == (409, "Source record or event identity was reused with conflicting content")

    record_ids: list[UUID] = []
    with Session(engine) as session:
        set_session_tenant(session, hospital_id)
        service = IntegrationService(session)
        for suffix in ("a", "b"):
            result = service.stage_record(
                run_id,
                StageRecordInput(
                    entity_type="patients",
                    external_record_id=f"synthetic-mark-{suffix}",
                    record_identity=f"synthetic-mark-{suffix}:v1",
                    source_event_id=f"synthetic-mark-event-{suffix}",
                    payload={"synthetic": True, "suffix": suffix},
                ),
            )
            record_ids.append(result.record.id)
        session.commit()

    mark_barrier = Barrier(2)

    def mark(record_id: UUID) -> None:
        with Session(engine) as session:
            set_session_tenant(session, hospital_id)
            mark_barrier.wait()
            IntegrationService(session).mark_staged_record(record_id, ProcessingStatus.accepted)
            session.commit()

    with ThreadPoolExecutor(max_workers=2) as executor:
        [future.result() for future in [executor.submit(mark, record_id) for record_id in record_ids]]

    with engine.connect() as connection:
        counters = connection.execute(
            text(
                "select received_count, accepted_count, duplicate_count from integration_sync_runs where id = :run_id"
            ),
            {"run_id": run_id},
        ).one()
        staged_count = connection.execute(
            text("select count(*) from integration_staged_records where sync_run_id = :run_id"),
            {"run_id": run_id},
        ).scalar_one()
    assert tuple(counters) == (5, 2, 1)
    assert staged_count == 4


def test_concurrent_domain_completion_cannot_overwrite_checkpoint(
    integration_sync_context: tuple[Engine, UUID, UUID],
) -> None:
    engine, hospital_id, connection_id = integration_sync_context
    run_id = _begin_run(engine, hospital_id, connection_id)
    barrier = Barrier(2)

    def complete(cursor: str) -> tuple[str, object]:
        with Session(engine) as session:
            set_session_tenant(session, hospital_id)
            barrier.wait()
            try:
                checkpoint = IntegrationService(session).complete_domain(
                    run_id,
                    CompleteDomain(entity_type="patients", success=True, checkpoint=cursor),
                )
                assert checkpoint is not None
                session.commit()
                return "completed", cursor
            except HTTPException as exc:
                session.rollback()
                return "conflict", (exc.status_code, exc.detail)

    cursors = ("opaque:cursor:z", "opaque:cursor:a")
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = [future.result() for future in [executor.submit(complete, cursor) for cursor in cursors]]

    assert [result[0] for result in results].count("completed") == 1
    assert [result[0] for result in results].count("conflict") == 1
    assert next(result[1] for result in results if result[0] == "conflict") == (
        409,
        "Domain completion conflicts with prior result",
    )
    winning_cursor = next(result[1] for result in results if result[0] == "completed")
    with engine.connect() as connection:
        stored = connection.execute(
            text(
                "select cursor, last_successful_run_id from integration_checkpoints "
                "where hospital_id = :hospital_id and source_connection_id = :connection_id "
                "and entity_type = 'patients'"
            ),
            {"hospital_id": hospital_id, "connection_id": connection_id},
        ).one()
    assert tuple(stored) == (winning_cursor, run_id)


def test_prior_pending_records_block_checkpoint_and_terminal_runs_cannot_mutate(
    integration_sync_context: tuple[Engine, UUID, UUID],
) -> None:
    engine, hospital_id, connection_id = integration_sync_context
    first_run_id = _begin_run(engine, hospital_id, connection_id)
    with Session(engine) as session:
        set_session_tenant(session, hospital_id)
        service = IntegrationService(session)
        pending = service.stage_record(
            first_run_id,
            StageRecordInput(
                entity_type="patients",
                external_record_id="synthetic-pending",
                record_identity="synthetic-pending:v1",
                payload={"synthetic": True},
            ),
        ).record
        pending_id = pending.id
        service.complete_sync_run(first_run_id, CompleteSyncRun(state=SyncState.failure))
        session.commit()

    with Session(engine) as session:
        set_session_tenant(session, hospital_id)
        service = IntegrationService(session)
        with pytest.raises(HTTPException, match="Sync run is not running") as terminal_conflict:
            service.mark_staged_record(pending_id, ProcessingStatus.accepted)
        assert terminal_conflict.value.status_code == 409
        session.rollback()

    second_run_id = _begin_run(engine, hospital_id, connection_id)
    with Session(engine) as session:
        set_session_tenant(session, hospital_id)
        with pytest.raises(HTTPException, match="staged records remain pending") as checkpoint_conflict:
            IntegrationService(session).complete_domain(
                second_run_id,
                CompleteDomain(entity_type="patients", success=True, checkpoint="opaque:cursor:blocked"),
            )
        assert checkpoint_conflict.value.status_code == 409
        session.rollback()

    with engine.connect() as connection:
        terminal_state = connection.execute(
            text(
                "select r.accepted_count, s.processing_status, s.rejection_classification "
                "from integration_sync_runs r join integration_staged_records s on s.sync_run_id = r.id "
                "where r.id = :run_id and s.id = :record_id"
            ),
            {"run_id": first_run_id, "record_id": pending_id},
        ).one()
        checkpoint_count = connection.execute(
            text(
                "select count(*) from integration_checkpoints "
                "where hospital_id = :hospital_id and source_connection_id = :connection_id"
            ),
            {"hospital_id": hospital_id, "connection_id": connection_id},
        ).scalar_one()
    assert tuple(terminal_state) == (0, "pending", None)
    assert checkpoint_count == 0
