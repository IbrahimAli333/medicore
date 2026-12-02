"""promis integration foundation phase 2a

Revision ID: 202608100004
Revises: 202608100003
Create Date: 2026-08-27
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "202608100004"
down_revision: Optional[str] = "202608100003"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None


def _tenant_source_fk(table_name: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["hospital_id", "source_connection_id"],
        ["integration_connections.hospital_id", "integration_connections.id"],
        name=f"fk_tenant_{table_name}_source_connection_id",
    )


def _tenant_run_fk(table_name: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["hospital_id", "sync_run_id"],
        ["integration_sync_runs.hospital_id", "integration_sync_runs.id"],
        name=f"fk_tenant_{table_name}_sync_run_id",
    )


def upgrade() -> None:
    op.create_table(
        "integration_connections",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("hospital_id", UUID(as_uuid=True), nullable=False),
        sa.Column("source_system", sa.String(length=30), nullable=False, server_default="promis"),
        sa.Column("source_instance_id", sa.String(length=255), nullable=False),
        sa.Column("mode", sa.String(length=20), nullable=False, server_default="read_only"),
        sa.Column("state", sa.String(length=20), nullable=False, server_default="disabled"),
        sa.Column("environment", sa.String(length=20), nullable=False, server_default="sandbox"),
        sa.Column("credential_reference", sa.String(length=512), nullable=True),
        sa.Column("created_by_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["hospital_id", "created_by_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_integration_connections_created_by_id",
        ),
        sa.CheckConstraint("source_system in ('promis')", name="ck_integration_connections_source_system"),
        sa.CheckConstraint("mode = 'read_only'", name="ck_integration_connections_read_only"),
        sa.CheckConstraint("state in ('enabled', 'disabled')", name="ck_integration_connections_state"),
        sa.CheckConstraint(
            "environment in ('sandbox', 'production')",
            name="ck_integration_connections_environment",
        ),
        sa.CheckConstraint(
            "credential_reference is null or "
            "credential_reference ~ '^ref:[A-Za-z0-9][A-Za-z0-9._/-]*$'",
            name="ck_integration_connections_credential_reference",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hospital_id", "id", name="uq_integration_connections_hospital_identity"),
        sa.UniqueConstraint(
            "hospital_id",
            "source_system",
            "source_instance_id",
            "environment",
            name="uq_integration_connections_hospital_source_instance_environment",
        ),
    )
    for column in ("hospital_id", "source_system", "state", "environment", "created_by_id"):
        op.create_index(f"ix_integration_connections_{column}", "integration_connections", [column])
    op.create_index(
        "ix_integration_connections_hospital_state_source",
        "integration_connections",
        ["hospital_id", "state", "source_system"],
    )
    op.create_index(
        "ix_integration_connections_hospital_created_by_id",
        "integration_connections",
        ["hospital_id", "created_by_id"],
    )

    op.create_table(
        "integration_sync_runs",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("hospital_id", UUID(as_uuid=True), nullable=False),
        sa.Column("source_connection_id", UUID(as_uuid=True), nullable=False),
        sa.Column("correlation_id", UUID(as_uuid=True), nullable=False),
        sa.Column("mode", sa.String(length=20), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_checkpoint", sa.Text(), nullable=True),
        sa.Column("requested_domains", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("completed_domains", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("received_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accepted_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rejected_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reconciled_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("state", sa.String(length=20), nullable=False, server_default="running"),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("initiated_by_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["source_connection_id"], ["integration_connections.id"], ondelete="RESTRICT"
        ),
        _tenant_source_fk("integration_sync_runs"),
        sa.ForeignKeyConstraint(["initiated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["hospital_id", "initiated_by_id"],
            ["user_hospital_memberships.hospital_id", "user_hospital_memberships.user_id"],
            name="fk_tenant_integration_sync_runs_initiated_by_id",
        ),
        sa.CheckConstraint("mode in ('full', 'incremental')", name="ck_integration_sync_runs_mode"),
        sa.CheckConstraint(
            "state in ('running', 'success', 'partial', 'failure')",
            name="ck_integration_sync_runs_state",
        ),
        sa.CheckConstraint(
            "received_count >= 0 and accepted_count >= 0 and rejected_count >= 0 "
            "and duplicate_count >= 0 and reconciled_count >= 0",
            name="ck_integration_sync_runs_counts_nonnegative",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hospital_id", "id", name="uq_integration_sync_runs_hospital_identity"),
        sa.UniqueConstraint(
            "hospital_id",
            "id",
            "source_connection_id",
            name="uq_integration_sync_runs_hospital_identity_source",
        ),
        sa.UniqueConstraint(
            "hospital_id",
            "source_connection_id",
            "correlation_id",
            name="uq_integration_sync_runs_hospital_source_correlation",
        ),
    )
    for column in ("hospital_id", "source_connection_id", "state", "initiated_by_id"):
        op.create_index(f"ix_integration_sync_runs_{column}", "integration_sync_runs", [column])
    op.create_index(
        "ix_integration_sync_runs_hospital_source_connection_id",
        "integration_sync_runs",
        ["hospital_id", "source_connection_id"],
    )
    op.create_index(
        "ix_integration_sync_runs_hospital_initiated_by_id",
        "integration_sync_runs",
        ["hospital_id", "initiated_by_id"],
    )
    op.create_index(
        "ix_integration_sync_runs_hospital_source_started",
        "integration_sync_runs",
        ["hospital_id", "source_connection_id", "started_at"],
    )
    op.create_index(
        "ix_integration_sync_runs_hospital_state_started",
        "integration_sync_runs",
        ["hospital_id", "state", "started_at"],
    )

    op.create_table(
        "integration_staged_records",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("hospital_id", UUID(as_uuid=True), nullable=False),
        sa.Column("source_connection_id", UUID(as_uuid=True), nullable=False),
        sa.Column("sync_run_id", UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("external_record_id", sa.Text(), nullable=False),
        sa.Column("record_identity", sa.String(length=255), nullable=False),
        sa.Column("source_version", sa.String(length=255), nullable=True),
        sa.Column("source_sequence", sa.String(length=255), nullable=True),
        sa.Column("source_cursor", sa.Text(), nullable=True),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ingested_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("source_event_id", sa.String(length=255), nullable=True),
        sa.Column("payload", JSONB(), nullable=False),
        sa.Column("processing_status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("rejection_classification", sa.String(length=50), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["source_connection_id"], ["integration_connections.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["sync_run_id"], ["integration_sync_runs.id"], ondelete="RESTRICT"),
        _tenant_source_fk("integration_staged_records"),
        _tenant_run_fk("integration_staged_records"),
        sa.ForeignKeyConstraint(
            ["hospital_id", "sync_run_id", "source_connection_id"],
            [
                "integration_sync_runs.hospital_id",
                "integration_sync_runs.id",
                "integration_sync_runs.source_connection_id",
            ],
            name="fk_tenant_integration_staged_records_run_source",
        ),
        sa.CheckConstraint(
            "processing_status in ('pending', 'accepted', 'rejected')",
            name="ck_integration_staged_records_processing_status",
        ),
        sa.CheckConstraint(
            "payload_hash ~ '^[0-9a-f]{64}$'",
            name="ck_integration_staged_records_payload_hash",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hospital_id", "id", name="uq_integration_staged_records_hospital_identity"),
        sa.UniqueConstraint(
            "hospital_id",
            "source_connection_id",
            "entity_type",
            "record_identity",
            name="uq_integration_staged_records_hospital_source_entity_identity",
        ),
        sa.UniqueConstraint(
            "hospital_id",
            "source_connection_id",
            "source_event_id",
            name="uq_integration_staged_records_hospital_source_event",
        ),
    )
    for column in (
        "hospital_id",
        "source_connection_id",
        "sync_run_id",
        "entity_type",
        "processing_status",
        "rejection_classification",
    ):
        op.create_index(f"ix_integration_staged_records_{column}", "integration_staged_records", [column])
    op.create_index(
        "ix_integration_staged_records_hospital_source_connection_id",
        "integration_staged_records",
        ["hospital_id", "source_connection_id"],
    )
    op.create_index(
        "ix_integration_staged_records_hospital_sync_run_id",
        "integration_staged_records",
        ["hospital_id", "sync_run_id"],
    )
    op.create_index(
        "ix_integration_staged_records_hospital_run_source",
        "integration_staged_records",
        ["hospital_id", "sync_run_id", "source_connection_id"],
    )
    op.create_index(
        "ix_integration_staged_records_hospital_source_status_ingested",
        "integration_staged_records",
        ["hospital_id", "source_connection_id", "processing_status", "ingested_at"],
    )
    op.create_index(
        "ix_integration_staged_records_hospital_run_entity_status",
        "integration_staged_records",
        ["hospital_id", "sync_run_id", "entity_type", "processing_status"],
    )

    op.create_table(
        "integration_crosswalks",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("hospital_id", UUID(as_uuid=True), nullable=False),
        sa.Column("source_connection_id", UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("external_id", sa.Text(), nullable=False),
        sa.Column("target_hospital_id", UUID(as_uuid=True), nullable=False),
        sa.Column("target_id", UUID(as_uuid=True), nullable=False),
        sa.Column("state", sa.String(length=20), nullable=False, server_default="active"),
        sa.Column("successor_crosswalk_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("merged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["source_connection_id"], ["integration_connections.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["successor_crosswalk_id"], ["integration_crosswalks.id"], ondelete="RESTRICT"
        ),
        _tenant_source_fk("integration_crosswalks"),
        sa.ForeignKeyConstraint(
            ["hospital_id", "successor_crosswalk_id"],
            ["integration_crosswalks.hospital_id", "integration_crosswalks.id"],
            name="fk_tenant_integration_crosswalks_successor_crosswalk_id",
        ),
        sa.ForeignKeyConstraint(
            ["hospital_id", "successor_crosswalk_id", "source_connection_id", "entity_type"],
            [
                "integration_crosswalks.hospital_id",
                "integration_crosswalks.id",
                "integration_crosswalks.source_connection_id",
                "integration_crosswalks.entity_type",
            ],
            name="fk_tenant_integration_crosswalks_successor_source_entity",
        ),
        sa.CheckConstraint(
            "target_hospital_id = hospital_id",
            name="ck_integration_crosswalks_target_hospital",
        ),
        sa.CheckConstraint("state in ('active', 'merged', 'retired')", name="ck_integration_crosswalks_state"),
        sa.CheckConstraint(
            "(state = 'merged' and successor_crosswalk_id is not null and merged_at is not null) "
            "or (state <> 'merged' and successor_crosswalk_id is null)",
            name="ck_integration_crosswalks_merge_metadata",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hospital_id", "id", name="uq_integration_crosswalks_hospital_identity"),
        sa.UniqueConstraint(
            "hospital_id",
            "id",
            "source_connection_id",
            "entity_type",
            name="uq_integration_crosswalks_hospital_identity_source_entity",
        ),
        sa.UniqueConstraint(
            "hospital_id",
            "source_connection_id",
            "entity_type",
            "external_id",
            name="uq_integration_crosswalks_hospital_source_entity_external",
        ),
    )
    for column in (
        "hospital_id",
        "source_connection_id",
        "entity_type",
        "target_hospital_id",
        "target_id",
        "state",
        "successor_crosswalk_id",
    ):
        op.create_index(f"ix_integration_crosswalks_{column}", "integration_crosswalks", [column])
    op.create_index(
        "ix_integration_crosswalks_hospital_source_connection_id",
        "integration_crosswalks",
        ["hospital_id", "source_connection_id"],
    )
    op.create_index(
        "ix_integration_crosswalks_hospital_successor_crosswalk_id",
        "integration_crosswalks",
        ["hospital_id", "successor_crosswalk_id"],
    )
    op.create_index(
        "ix_integration_crosswalks_hospital_successor_source_entity",
        "integration_crosswalks",
        ["hospital_id", "successor_crosswalk_id", "source_connection_id", "entity_type"],
    )
    op.create_index(
        "ix_integration_crosswalks_hospital_source_target",
        "integration_crosswalks",
        ["hospital_id", "source_connection_id", "entity_type", "target_id"],
    )
    op.create_index(
        "ix_integration_crosswalks_hospital_state_created",
        "integration_crosswalks",
        ["hospital_id", "state", "created_at"],
    )

    op.create_table(
        "integration_checkpoints",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("hospital_id", UUID(as_uuid=True), nullable=False),
        sa.Column("source_connection_id", UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("cursor", sa.Text(), nullable=False),
        sa.Column("source_watermark_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_successful_run_id", UUID(as_uuid=True), nullable=False),
        sa.Column("advanced_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["source_connection_id"], ["integration_connections.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["last_successful_run_id"], ["integration_sync_runs.id"], ondelete="RESTRICT"
        ),
        _tenant_source_fk("integration_checkpoints"),
        sa.ForeignKeyConstraint(
            ["hospital_id", "last_successful_run_id"],
            ["integration_sync_runs.hospital_id", "integration_sync_runs.id"],
            name="fk_tenant_integration_checkpoints_last_successful_run_id",
        ),
        sa.ForeignKeyConstraint(
            ["hospital_id", "last_successful_run_id", "source_connection_id"],
            [
                "integration_sync_runs.hospital_id",
                "integration_sync_runs.id",
                "integration_sync_runs.source_connection_id",
            ],
            name="fk_tenant_integration_checkpoints_run_source",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hospital_id", "id", name="uq_integration_checkpoints_hospital_identity"),
        sa.UniqueConstraint(
            "hospital_id",
            "source_connection_id",
            "entity_type",
            name="uq_integration_checkpoints_hospital_source_entity",
        ),
    )
    for column in ("hospital_id", "source_connection_id", "entity_type", "last_successful_run_id"):
        op.create_index(f"ix_integration_checkpoints_{column}", "integration_checkpoints", [column])
    op.create_index(
        "ix_integration_checkpoints_hospital_source_connection_id",
        "integration_checkpoints",
        ["hospital_id", "source_connection_id"],
    )
    op.create_index(
        "ix_integration_checkpoints_hospital_last_successful_run_id",
        "integration_checkpoints",
        ["hospital_id", "last_successful_run_id"],
    )
    op.create_index(
        "ix_integration_checkpoints_hospital_run_source",
        "integration_checkpoints",
        ["hospital_id", "last_successful_run_id", "source_connection_id"],
    )
    op.create_index(
        "ix_integration_checkpoints_hospital_source_advanced",
        "integration_checkpoints",
        ["hospital_id", "source_connection_id", "advanced_at"],
    )

    op.create_table(
        "integration_reconciliations",
        sa.Column("id", UUID(as_uuid=True), nullable=False),
        sa.Column("hospital_id", UUID(as_uuid=True), nullable=False),
        sa.Column("source_connection_id", UUID(as_uuid=True), nullable=False),
        sa.Column("sync_run_id", UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("source_count", sa.Integer(), nullable=False),
        sa.Column("imported_count", sa.Integer(), nullable=False),
        sa.Column("count_difference", sa.Integer(), nullable=False),
        sa.Column("source_amount_total", sa.Numeric(18, 4), nullable=True),
        sa.Column("imported_amount_total", sa.Numeric(18, 4), nullable=True),
        sa.Column("amount_difference", sa.Numeric(18, 4), nullable=True),
        sa.Column("resolution_state", sa.String(length=20), nullable=False, server_default="open"),
        sa.Column("resolution_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["source_connection_id"], ["integration_connections.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["sync_run_id"], ["integration_sync_runs.id"], ondelete="RESTRICT"),
        _tenant_source_fk("integration_reconciliations"),
        _tenant_run_fk("integration_reconciliations"),
        sa.ForeignKeyConstraint(
            ["hospital_id", "sync_run_id", "source_connection_id"],
            [
                "integration_sync_runs.hospital_id",
                "integration_sync_runs.id",
                "integration_sync_runs.source_connection_id",
            ],
            name="fk_tenant_integration_reconciliations_run_source",
        ),
        sa.CheckConstraint(
            "source_count >= 0 and imported_count >= 0",
            name="ck_integration_reconciliations_counts",
        ),
        sa.CheckConstraint(
            "resolution_state in ('open', 'resolved', 'accepted')",
            name="ck_integration_reconciliations_resolution_state",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hospital_id", "id", name="uq_integration_reconciliations_hospital_identity"),
        sa.UniqueConstraint(
            "hospital_id",
            "sync_run_id",
            "entity_type",
            name="uq_integration_reconciliations_hospital_run_entity",
        ),
    )
    for column in (
        "hospital_id",
        "source_connection_id",
        "sync_run_id",
        "entity_type",
        "resolution_state",
    ):
        op.create_index(f"ix_integration_reconciliations_{column}", "integration_reconciliations", [column])
    op.create_index(
        "ix_integration_reconciliations_hospital_source_connection_id",
        "integration_reconciliations",
        ["hospital_id", "source_connection_id"],
    )
    op.create_index(
        "ix_integration_reconciliations_hospital_sync_run_id",
        "integration_reconciliations",
        ["hospital_id", "sync_run_id"],
    )
    op.create_index(
        "ix_integration_reconciliations_hospital_run_source",
        "integration_reconciliations",
        ["hospital_id", "sync_run_id", "source_connection_id"],
    )
    op.create_index(
        "ix_integration_reconciliations_hospital_state_created",
        "integration_reconciliations",
        ["hospital_id", "resolution_state", "created_at"],
    )
    op.create_index(
        "ix_integration_reconciliations_hospital_source_entity_created",
        "integration_reconciliations",
        ["hospital_id", "source_connection_id", "entity_type", "created_at"],
    )

    op.execute(
        sa.text(
            """
            create function enforce_integration_staged_record_immutability()
            returns trigger as $$
            begin
                if tg_op = 'DELETE' then
                    raise exception 'integration staged records are append-only' using errcode = '23514';
                end if;

                if new.hospital_id is distinct from old.hospital_id
                   or new.source_connection_id is distinct from old.source_connection_id
                   or new.sync_run_id is distinct from old.sync_run_id
                   or new.entity_type is distinct from old.entity_type
                   or new.external_record_id is distinct from old.external_record_id
                   or new.record_identity is distinct from old.record_identity
                   or new.source_version is distinct from old.source_version
                   or new.source_sequence is distinct from old.source_sequence
                   or new.source_cursor is distinct from old.source_cursor
                   or new.source_updated_at is distinct from old.source_updated_at
                   or new.ingested_at is distinct from old.ingested_at
                   or new.payload_hash is distinct from old.payload_hash
                   or new.source_event_id is distinct from old.source_event_id
                   or new.payload is distinct from old.payload then
                    raise exception 'integration staged source data is immutable' using errcode = '23514';
                end if;
                return new;
            end;
            $$ language plpgsql;

            create trigger trg_integration_staged_records_immutable
            before update or delete on integration_staged_records
            for each row execute function enforce_integration_staged_record_immutability();
            """
        )
    )


def downgrade() -> None:
    op.execute("drop trigger if exists trg_integration_staged_records_immutable on integration_staged_records")
    op.execute("drop function if exists enforce_integration_staged_record_immutability()")
    op.drop_table("integration_reconciliations")
    op.drop_table("integration_checkpoints")
    op.drop_table("integration_crosswalks")
    op.drop_table("integration_staged_records")
    op.drop_table("integration_sync_runs")
    op.drop_table("integration_connections")
