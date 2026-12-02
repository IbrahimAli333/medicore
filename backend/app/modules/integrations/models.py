from __future__ import annotations

import hashlib
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.tenant import TenantScopedMixin


class IntegrationConnection(TenantScopedMixin, Base):
    __tablename__ = "integration_connections"
    __table_args__ = (
        UniqueConstraint("hospital_id", "id", name="uq_integration_connections_hospital_identity"),
        UniqueConstraint(
            "hospital_id",
            "source_system",
            "source_instance_id",
            "environment",
            name="uq_integration_connections_hospital_source_instance_environment",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "created_by_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_integration_connections_created_by_id",
        ),
        CheckConstraint("source_system in ('promis')", name="ck_integration_connections_source_system"),
        CheckConstraint("mode = 'read_only'", name="ck_integration_connections_read_only"),
        CheckConstraint("state in ('enabled', 'disabled')", name="ck_integration_connections_state"),
        CheckConstraint(
            "environment in ('sandbox', 'production')",
            name="ck_integration_connections_environment",
        ),
        CheckConstraint(
            "credential_reference is null or credential_reference ~ '^ref:[A-Za-z0-9][A-Za-z0-9._/-]*$'",
            name="ck_integration_connections_credential_reference",
        ),
        Index(
            "ix_integration_connections_hospital_state_source",
            "hospital_id",
            "state",
            "source_system",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_system: Mapped[str] = mapped_column(String(30), nullable=False, default="promis", index=True)
    source_instance_id: Mapped[str] = mapped_column(String(255), nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False, default="read_only")
    state: Mapped[str] = mapped_column(String(20), nullable=False, default="disabled", index=True)
    environment: Mapped[str] = mapped_column(String(20), nullable=False, default="sandbox", index=True)
    credential_reference: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    @property
    def credential_configured(self) -> bool:
        return bool(self.credential_reference)


class IntegrationSyncRun(TenantScopedMixin, Base):
    __tablename__ = "integration_sync_runs"
    __table_args__ = (
        UniqueConstraint("hospital_id", "id", name="uq_integration_sync_runs_hospital_identity"),
        UniqueConstraint(
            "hospital_id",
            "id",
            "source_connection_id",
            name="uq_integration_sync_runs_hospital_identity_source",
        ),
        UniqueConstraint(
            "hospital_id",
            "source_connection_id",
            "correlation_id",
            name="uq_integration_sync_runs_hospital_source_correlation",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "source_connection_id"],
            ["integration_connections.hospital_id", "integration_connections.id"],
            name="fk_tenant_integration_sync_runs_source_connection_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "initiated_by_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_integration_sync_runs_initiated_by_id",
        ),
        CheckConstraint("mode in ('full', 'incremental')", name="ck_integration_sync_runs_mode"),
        CheckConstraint(
            "state in ('running', 'success', 'partial', 'failure')",
            name="ck_integration_sync_runs_state",
        ),
        CheckConstraint(
            "received_count >= 0 and accepted_count >= 0 and rejected_count >= 0 "
            "and duplicate_count >= 0 and reconciled_count >= 0",
            name="ck_integration_sync_runs_counts_nonnegative",
        ),
        Index(
            "ix_integration_sync_runs_hospital_source_started",
            "hospital_id",
            "source_connection_id",
            "started_at",
        ),
        Index("ix_integration_sync_runs_hospital_state_started", "hospital_id", "state", "started_at"),
        Index(
            "uq_integration_sync_runs_hospital_source_running",
            "hospital_id",
            "source_connection_id",
            unique=True,
            postgresql_where=text("state = 'running'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("integration_connections.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    correlation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, default=uuid.uuid4)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    source_checkpoint: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requested_domains: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    completed_domains: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    received_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accepted_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reconciled_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    state: Mapped[str] = mapped_column(String(20), nullable=False, default="running", index=True)
    error_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    initiated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    source_connection = relationship("IntegrationConnection", foreign_keys=[source_connection_id])


class IntegrationStagedRecord(TenantScopedMixin, Base):
    __tablename__ = "integration_staged_records"
    __table_args__ = (
        UniqueConstraint("hospital_id", "id", name="uq_integration_staged_records_hospital_identity"),
        UniqueConstraint(
            "hospital_id",
            "source_connection_id",
            "entity_type",
            "record_identity",
            name="uq_integration_staged_records_hospital_source_entity_identity",
        ),
        UniqueConstraint(
            "hospital_id",
            "source_connection_id",
            "source_event_id",
            name="uq_integration_staged_records_hospital_source_event",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "source_connection_id"],
            ["integration_connections.hospital_id", "integration_connections.id"],
            name="fk_tenant_integration_staged_records_source_connection_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "sync_run_id"],
            ["integration_sync_runs.hospital_id", "integration_sync_runs.id"],
            name="fk_tenant_integration_staged_records_sync_run_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "sync_run_id", "source_connection_id"],
            [
                "integration_sync_runs.hospital_id",
                "integration_sync_runs.id",
                "integration_sync_runs.source_connection_id",
            ],
            name="fk_tenant_integration_staged_records_run_source",
        ),
        CheckConstraint(
            "processing_status in ('pending', 'accepted', 'rejected')",
            name="ck_integration_staged_records_processing_status",
        ),
        CheckConstraint("payload_hash ~ '^[0-9a-f]{64}$'", name="ck_integration_staged_records_payload_hash"),
        Index(
            "ix_integration_staged_records_hospital_source_status_ingested",
            "hospital_id",
            "source_connection_id",
            "processing_status",
            "ingested_at",
        ),
        Index(
            "ix_integration_staged_records_hospital_run_entity_status",
            "hospital_id",
            "sync_run_id",
            "entity_type",
            "processing_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("integration_connections.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    sync_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("integration_sync_runs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    external_record_id: Mapped[str] = mapped_column(Text, nullable=False)
    record_identity: Mapped[str] = mapped_column(String(255), nullable=False)
    source_version: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_sequence: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_cursor: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    source_event_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    processing_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    rejection_classification: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    source_connection = relationship("IntegrationConnection", foreign_keys=[source_connection_id])
    sync_run = relationship("IntegrationSyncRun", foreign_keys=[sync_run_id])


class IntegrationCrosswalk(TenantScopedMixin, Base):
    __tablename__ = "integration_crosswalks"
    __table_args__ = (
        UniqueConstraint("hospital_id", "id", name="uq_integration_crosswalks_hospital_identity"),
        UniqueConstraint(
            "hospital_id",
            "id",
            "source_connection_id",
            "entity_type",
            name="uq_integration_crosswalks_hospital_identity_source_entity",
        ),
        UniqueConstraint(
            "hospital_id",
            "source_connection_id",
            "entity_type",
            "external_id",
            name="uq_integration_crosswalks_hospital_source_entity_external",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "source_connection_id"],
            ["integration_connections.hospital_id", "integration_connections.id"],
            name="fk_tenant_integration_crosswalks_source_connection_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "successor_crosswalk_id"],
            ["integration_crosswalks.hospital_id", "integration_crosswalks.id"],
            name="fk_tenant_integration_crosswalks_successor_crosswalk_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "successor_crosswalk_id", "source_connection_id", "entity_type"],
            [
                "integration_crosswalks.hospital_id",
                "integration_crosswalks.id",
                "integration_crosswalks.source_connection_id",
                "integration_crosswalks.entity_type",
            ],
            name="fk_tenant_integration_crosswalks_successor_source_entity",
        ),
        CheckConstraint("target_hospital_id = hospital_id", name="ck_integration_crosswalks_target_hospital"),
        CheckConstraint("state in ('active', 'merged', 'retired')", name="ck_integration_crosswalks_state"),
        CheckConstraint(
            "(state = 'merged' and successor_crosswalk_id is not null and merged_at is not null) "
            "or (state <> 'merged' and successor_crosswalk_id is null)",
            name="ck_integration_crosswalks_merge_metadata",
        ),
        Index(
            "ix_integration_crosswalks_hospital_source_target",
            "hospital_id",
            "source_connection_id",
            "entity_type",
            "target_id",
        ),
        Index("ix_integration_crosswalks_hospital_state_created", "hospital_id", "state", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("integration_connections.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    external_id: Mapped[str] = mapped_column(Text, nullable=False)
    target_hospital_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(20), nullable=False, default="active", index=True)
    successor_crosswalk_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("integration_crosswalks.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    merged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    retired_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    source_connection = relationship("IntegrationConnection", foreign_keys=[source_connection_id])
    successor = relationship("IntegrationCrosswalk", remote_side=[id], foreign_keys=[successor_crosswalk_id])

    @property
    def external_id_fingerprint(self) -> str:
        material = f"{self.hospital_id}:{self.source_connection_id}:{self.external_id}"
        return hashlib.sha256(material.encode("utf-8")).hexdigest()[:16]

    @property
    def target_id_fingerprint(self) -> str:
        material = f"{self.hospital_id}:{self.source_connection_id}:{self.target_id}"
        return hashlib.sha256(material.encode("utf-8")).hexdigest()[:16]


class IntegrationCheckpoint(TenantScopedMixin, Base):
    __tablename__ = "integration_checkpoints"
    __table_args__ = (
        UniqueConstraint("hospital_id", "id", name="uq_integration_checkpoints_hospital_identity"),
        UniqueConstraint(
            "hospital_id",
            "source_connection_id",
            "entity_type",
            name="uq_integration_checkpoints_hospital_source_entity",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "source_connection_id"],
            ["integration_connections.hospital_id", "integration_connections.id"],
            name="fk_tenant_integration_checkpoints_source_connection_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "last_successful_run_id"],
            ["integration_sync_runs.hospital_id", "integration_sync_runs.id"],
            name="fk_tenant_integration_checkpoints_last_successful_run_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "last_successful_run_id", "source_connection_id"],
            [
                "integration_sync_runs.hospital_id",
                "integration_sync_runs.id",
                "integration_sync_runs.source_connection_id",
            ],
            name="fk_tenant_integration_checkpoints_run_source",
        ),
        Index(
            "ix_integration_checkpoints_hospital_source_advanced",
            "hospital_id",
            "source_connection_id",
            "advanced_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("integration_connections.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    cursor: Mapped[str] = mapped_column(Text, nullable=False)
    source_watermark_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_successful_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("integration_sync_runs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    advanced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    source_connection = relationship("IntegrationConnection", foreign_keys=[source_connection_id])
    last_successful_run = relationship("IntegrationSyncRun", foreign_keys=[last_successful_run_id])

    @property
    def has_cursor(self) -> bool:
        return bool(self.cursor)


class IntegrationReconciliation(TenantScopedMixin, Base):
    __tablename__ = "integration_reconciliations"
    __table_args__ = (
        UniqueConstraint("hospital_id", "id", name="uq_integration_reconciliations_hospital_identity"),
        UniqueConstraint(
            "hospital_id",
            "sync_run_id",
            "entity_type",
            name="uq_integration_reconciliations_hospital_run_entity",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "source_connection_id"],
            ["integration_connections.hospital_id", "integration_connections.id"],
            name="fk_tenant_integration_reconciliations_source_connection_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "sync_run_id"],
            ["integration_sync_runs.hospital_id", "integration_sync_runs.id"],
            name="fk_tenant_integration_reconciliations_sync_run_id",
        ),
        ForeignKeyConstraint(
            ["hospital_id", "sync_run_id", "source_connection_id"],
            [
                "integration_sync_runs.hospital_id",
                "integration_sync_runs.id",
                "integration_sync_runs.source_connection_id",
            ],
            name="fk_tenant_integration_reconciliations_run_source",
        ),
        CheckConstraint("source_count >= 0 and imported_count >= 0", name="ck_integration_reconciliations_counts"),
        CheckConstraint(
            "resolution_state in ('open', 'resolved', 'accepted')",
            name="ck_integration_reconciliations_resolution_state",
        ),
        Index(
            "ix_integration_reconciliations_hospital_state_created",
            "hospital_id",
            "resolution_state",
            "created_at",
        ),
        Index(
            "ix_integration_reconciliations_hospital_source_entity_created",
            "hospital_id",
            "source_connection_id",
            "entity_type",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("integration_connections.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    sync_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("integration_sync_runs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    source_count: Mapped[int] = mapped_column(Integer, nullable=False)
    imported_count: Mapped[int] = mapped_column(Integer, nullable=False)
    count_difference: Mapped[int] = mapped_column(Integer, nullable=False)
    source_amount_total: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    imported_amount_total: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    amount_difference: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    resolution_state: Mapped[str] = mapped_column(String(20), nullable=False, default="open", index=True)
    resolution_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    source_connection = relationship("IntegrationConnection", foreign_keys=[source_connection_id])
    sync_run = relationship("IntegrationSyncRun", foreign_keys=[sync_run_id])
