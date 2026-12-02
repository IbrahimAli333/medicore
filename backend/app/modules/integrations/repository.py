from __future__ import annotations

from typing import Optional
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db.session import TenantScopeError, execute_tenant_bulk_dml, get_session_tenant
from app.modules.integrations.models import (
    IntegrationCheckpoint,
    IntegrationConnection,
    IntegrationCrosswalk,
    IntegrationReconciliation,
    IntegrationStagedRecord,
    IntegrationSyncRun,
)


class IntegrationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.hospital_id = get_session_tenant(db)
        if self.hospital_id is None:
            raise TenantScopeError("Integration operations require an active hospital")

    def add(self, entity):
        self.db.add(entity)
        self.db.flush()
        self.db.refresh(entity)
        return entity

    def get_connection(
        self, connection_id: UUID, *, for_update: bool = False
    ) -> Optional[IntegrationConnection]:
        statement = select(IntegrationConnection).where(
            IntegrationConnection.hospital_id == self.hospital_id,
            IntegrationConnection.id == connection_id,
        )
        if for_update:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return self.db.scalar(statement)

    def list_connections(self, *, state: Optional[str], limit: int) -> list[IntegrationConnection]:
        statement = select(IntegrationConnection).where(IntegrationConnection.hospital_id == self.hospital_id)
        if state:
            statement = statement.where(IntegrationConnection.state == state)
        return list(self.db.scalars(statement.order_by(IntegrationConnection.created_at.desc()).limit(limit)).all())

    def get_run(self, run_id: UUID, *, for_update: bool = False) -> Optional[IntegrationSyncRun]:
        statement = select(IntegrationSyncRun).where(
            IntegrationSyncRun.hospital_id == self.hospital_id,
            IntegrationSyncRun.id == run_id,
        )
        if for_update:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return self.db.scalar(statement)

    def increment_run_counters(self, run_id: UUID, **increments: int) -> bool:
        allowed = {
            "received_count",
            "accepted_count",
            "rejected_count",
            "duplicate_count",
            "reconciled_count",
        }
        if not increments or set(increments) - allowed or any(value < 0 for value in increments.values()):
            raise ValueError("Invalid integration sync counter increment")
        values = {
            name: getattr(IntegrationSyncRun, name) + value
            for name, value in increments.items()
        }
        result = execute_tenant_bulk_dml(
            self.db,
            update(IntegrationSyncRun)
            .where(
                IntegrationSyncRun.hospital_id == self.hospital_id,
                IntegrationSyncRun.id == run_id,
                IntegrationSyncRun.state == "running",
            )
            .values(**values)
            .execution_options(synchronize_session=False),
        )
        return result.rowcount == 1

    def list_runs(
        self, *, source_connection_id: Optional[UUID], state: Optional[str], limit: int
    ) -> list[IntegrationSyncRun]:
        statement = select(IntegrationSyncRun).where(IntegrationSyncRun.hospital_id == self.hospital_id)
        if source_connection_id:
            statement = statement.where(IntegrationSyncRun.source_connection_id == source_connection_id)
        if state:
            statement = statement.where(IntegrationSyncRun.state == state)
        return list(self.db.scalars(statement.order_by(IntegrationSyncRun.started_at.desc()).limit(limit)).all())

    def get_staged_by_identity(
        self, *, source_connection_id: UUID, entity_type: str, record_identity: str
    ) -> Optional[IntegrationStagedRecord]:
        return self.db.scalar(
            select(IntegrationStagedRecord).where(
                IntegrationStagedRecord.hospital_id == self.hospital_id,
                IntegrationStagedRecord.source_connection_id == source_connection_id,
                IntegrationStagedRecord.entity_type == entity_type,
                IntegrationStagedRecord.record_identity == record_identity,
            )
        )

    def get_staged_by_event(
        self, *, source_connection_id: UUID, source_event_id: str
    ) -> Optional[IntegrationStagedRecord]:
        return self.db.scalar(
            select(IntegrationStagedRecord).where(
                IntegrationStagedRecord.hospital_id == self.hospital_id,
                IntegrationStagedRecord.source_connection_id == source_connection_id,
                IntegrationStagedRecord.source_event_id == source_event_id,
            )
        )

    def get_staged_record(
        self, record_id: UUID, *, for_update: bool = False
    ) -> Optional[IntegrationStagedRecord]:
        statement = select(IntegrationStagedRecord).where(
            IntegrationStagedRecord.hospital_id == self.hospital_id,
            IntegrationStagedRecord.id == record_id,
        )
        if for_update:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return self.db.scalar(statement)

    def count_pending(self, *, source_connection_id: UUID, entity_type: str) -> int:
        return int(
            self.db.scalar(
                select(func.count(IntegrationStagedRecord.id)).where(
                    IntegrationStagedRecord.hospital_id == self.hospital_id,
                    IntegrationStagedRecord.source_connection_id == source_connection_id,
                    IntegrationStagedRecord.entity_type == entity_type,
                    IntegrationStagedRecord.processing_status == "pending",
                )
            )
            or 0
        )

    def list_rejections(
        self, *, source_connection_id: Optional[UUID], entity_type: Optional[str], limit: int
    ) -> list[IntegrationStagedRecord]:
        statement = select(IntegrationStagedRecord).where(
            IntegrationStagedRecord.hospital_id == self.hospital_id,
            IntegrationStagedRecord.processing_status == "rejected",
        )
        if source_connection_id:
            statement = statement.where(IntegrationStagedRecord.source_connection_id == source_connection_id)
        if entity_type:
            statement = statement.where(IntegrationStagedRecord.entity_type == entity_type)
        return list(self.db.scalars(statement.order_by(IntegrationStagedRecord.ingested_at.desc()).limit(limit)).all())

    def get_crosswalk(
        self, *, source_connection_id: UUID, entity_type: str, external_id: str
    ) -> Optional[IntegrationCrosswalk]:
        return self.db.scalar(
            select(IntegrationCrosswalk).where(
                IntegrationCrosswalk.hospital_id == self.hospital_id,
                IntegrationCrosswalk.source_connection_id == source_connection_id,
                IntegrationCrosswalk.entity_type == entity_type,
                IntegrationCrosswalk.external_id == external_id,
            )
        )

    def get_crosswalk_by_id(self, crosswalk_id: UUID) -> Optional[IntegrationCrosswalk]:
        return self.db.scalar(
            select(IntegrationCrosswalk).where(
                IntegrationCrosswalk.hospital_id == self.hospital_id,
                IntegrationCrosswalk.id == crosswalk_id,
            )
        )

    def list_crosswalks(
        self, *, source_connection_id: Optional[UUID], entity_type: Optional[str], state: Optional[str], limit: int
    ) -> list[IntegrationCrosswalk]:
        statement = select(IntegrationCrosswalk).where(IntegrationCrosswalk.hospital_id == self.hospital_id)
        if source_connection_id:
            statement = statement.where(IntegrationCrosswalk.source_connection_id == source_connection_id)
        if entity_type:
            statement = statement.where(IntegrationCrosswalk.entity_type == entity_type)
        if state:
            statement = statement.where(IntegrationCrosswalk.state == state)
        return list(self.db.scalars(statement.order_by(IntegrationCrosswalk.created_at.desc()).limit(limit)).all())

    def get_checkpoint(
        self, *, source_connection_id: UUID, entity_type: str, for_update: bool = False
    ) -> Optional[IntegrationCheckpoint]:
        statement = select(IntegrationCheckpoint).where(
            IntegrationCheckpoint.hospital_id == self.hospital_id,
            IntegrationCheckpoint.source_connection_id == source_connection_id,
            IntegrationCheckpoint.entity_type == entity_type,
        )
        if for_update:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return self.db.scalar(statement)

    def list_checkpoints(
        self, *, source_connection_id: Optional[UUID], limit: int
    ) -> list[IntegrationCheckpoint]:
        statement = select(IntegrationCheckpoint).where(IntegrationCheckpoint.hospital_id == self.hospital_id)
        if source_connection_id:
            statement = statement.where(IntegrationCheckpoint.source_connection_id == source_connection_id)
        return list(self.db.scalars(statement.order_by(IntegrationCheckpoint.advanced_at.desc()).limit(limit)).all())

    def get_reconciliation(self, *, run_id: UUID, entity_type: str) -> Optional[IntegrationReconciliation]:
        return self.db.scalar(
            select(IntegrationReconciliation).where(
                IntegrationReconciliation.hospital_id == self.hospital_id,
                IntegrationReconciliation.sync_run_id == run_id,
                IntegrationReconciliation.entity_type == entity_type,
            )
        )

    def list_reconciliations(
        self,
        *,
        source_connection_id: Optional[UUID],
        entity_type: Optional[str],
        resolution_state: Optional[str],
        limit: int,
    ) -> list[IntegrationReconciliation]:
        statement = select(IntegrationReconciliation).where(
            IntegrationReconciliation.hospital_id == self.hospital_id
        )
        if source_connection_id:
            statement = statement.where(IntegrationReconciliation.source_connection_id == source_connection_id)
        if entity_type:
            statement = statement.where(IntegrationReconciliation.entity_type == entity_type)
        if resolution_state:
            statement = statement.where(IntegrationReconciliation.resolution_state == resolution_state)
        return list(
            self.db.scalars(statement.order_by(IntegrationReconciliation.created_at.desc()).limit(limit)).all()
        )

    def get_running_run(self, *, source_connection_id: UUID) -> Optional[IntegrationSyncRun]:
        return self.db.scalar(
            select(IntegrationSyncRun)
            .where(
                IntegrationSyncRun.hospital_id == self.hospital_id,
                IntegrationSyncRun.source_connection_id == source_connection_id,
                IntegrationSyncRun.state == "running",
            )
            .order_by(IntegrationSyncRun.started_at.desc())
            .limit(1)
        )

    def list_staged_records(
        self,
        *,
        source_connection_id: UUID,
        entity_type: Optional[str],
        processing_status: Optional[str],
        limit: int,
        offset: int = 0,
    ) -> list[IntegrationStagedRecord]:
        statement = select(IntegrationStagedRecord).where(
            IntegrationStagedRecord.hospital_id == self.hospital_id,
            IntegrationStagedRecord.source_connection_id == source_connection_id,
        )
        if entity_type:
            statement = statement.where(IntegrationStagedRecord.entity_type == entity_type)
        if processing_status:
            statement = statement.where(IntegrationStagedRecord.processing_status == processing_status)
        return list(
            self.db.scalars(
                statement.order_by(IntegrationStagedRecord.ingested_at.desc(), IntegrationStagedRecord.id)
                .offset(offset)
                .limit(limit)
            ).all()
        )
