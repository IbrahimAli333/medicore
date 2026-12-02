from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from fastapi import HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.integrations.models import (
    IntegrationCheckpoint,
    IntegrationConnection,
    IntegrationCrosswalk,
    IntegrationReconciliation,
    IntegrationStagedRecord,
    IntegrationSyncRun,
)
from app.modules.integrations.repository import IntegrationRepository
from app.modules.integrations.schemas import (
    BeginSyncRun,
    CompleteDomain,
    CompleteSyncRun,
    ConnectionState,
    CrosswalkCreate,
    IntegrationConnectionCreate,
    ProcessingStatus,
    ReconciliationInput,
    RejectionClassification,
    StageRecordInput,
    SyncState,
)
from app.services.audit import record_audit_log

_BEARER_DIAGNOSTIC = re.compile(r"(?i)\bbearer\s+\S+")
_SENSITIVE_ASSIGNMENT = re.compile(
    r"(?i)\b(?:authorization|api[-_ ]?key|client[-_ ]?secret|password|access[-_ ]?token)"
    r"\s*[:=]\s*(?:\"[^\"]*\"|'[^']*'|\S+)"
)
_PRIVATE_KEY_BLOCK = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
    re.DOTALL,
)


def sanitize_diagnostic(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    sanitized = _PRIVATE_KEY_BLOCK.sub("[REDACTED PRIVATE KEY]", value)
    sanitized = _BEARER_DIAGNOSTIC.sub("[REDACTED CREDENTIAL]", sanitized)
    sanitized = _SENSITIVE_ASSIGNMENT.sub("[REDACTED CREDENTIAL]", sanitized)
    sanitized = " ".join(sanitized.split())
    return sanitized[:500] or None


@dataclass(frozen=True)
class StageRecordResult:
    record: IntegrationStagedRecord
    duplicate: bool


class IntegrationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = IntegrationRepository(db)

    def _audit(
        self,
        request: Optional[Request],
        *,
        actor_id: Optional[UUID],
        action: str,
        entity_type: str,
        entity_id: UUID,
        details: Optional[dict[str, object]] = None,
    ) -> None:
        record_audit_log(
            self.db,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            request=request,
            details=details,
        )

    @staticmethod
    def _not_found(entity: str) -> HTTPException:
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Integration {entity} not found")

    def _connection(self, connection_id: UUID, *, for_update: bool = False) -> IntegrationConnection:
        connection = self.repository.get_connection(connection_id, for_update=for_update)
        if connection is None:
            raise self._not_found("source")
        return connection

    def _run(self, run_id: UUID, *, for_update: bool = False) -> IntegrationSyncRun:
        run = self.repository.get_run(run_id, for_update=for_update)
        if run is None:
            raise self._not_found("sync run")
        return run

    def _increment_run_counters(self, run: IntegrationSyncRun, **increments: int) -> None:
        if not self.repository.increment_run_counters(run.id, **increments):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Sync run is not running")
        self.db.refresh(run)

    @staticmethod
    def _constraint_name(exc: IntegrityError) -> Optional[str]:
        return getattr(getattr(exc.orig, "diag", None), "constraint_name", None)

    def create_connection(
        self,
        payload: IntegrationConnectionCreate,
        *,
        actor_id: UUID,
        request: Optional[Request] = None,
    ) -> IntegrationConnection:
        connection = self.repository.add(
            IntegrationConnection(
                source_system=payload.source_system.value,
                source_instance_id=payload.source_instance_id.strip(),
                mode="read_only",
                state=payload.state.value,
                environment=payload.environment.value,
                credential_reference=payload.credential_reference,
                created_by_id=actor_id,
            )
        )
        self._audit(
            request,
            actor_id=actor_id,
            action="create_integration_source",
            entity_type="integration_connection",
            entity_id=connection.id,
            details={
                "source_system": connection.source_system,
                "environment": connection.environment,
                "mode": connection.mode,
                "credential_configured": connection.credential_configured,
            },
        )
        return connection

    def set_connection_state(
        self,
        connection_id: UUID,
        state_value: ConnectionState,
        *,
        actor_id: UUID,
        request: Optional[Request] = None,
    ) -> IntegrationConnection:
        connection = self._connection(connection_id)
        if connection.state == state_value.value:
            return connection
        connection.state = state_value.value
        self.db.flush()
        self._audit(
            request,
            actor_id=actor_id,
            action=f"{state_value.value}_integration_source",
            entity_type="integration_connection",
            entity_id=connection.id,
            details={"source_system": connection.source_system, "mode": connection.mode},
        )
        return connection

    def begin_sync_run(
        self,
        connection_id: UUID,
        payload: BeginSyncRun,
        *,
        actor_id: Optional[UUID],
        request: Optional[Request] = None,
    ) -> IntegrationSyncRun:
        connection = self._connection(connection_id, for_update=True)
        if connection.state != "enabled":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Integration source is disabled")
        try:
            with self.db.begin_nested():
                run = self.repository.add(
                    IntegrationSyncRun(
                        source_connection_id=connection.id,
                        correlation_id=payload.correlation_id or uuid4(),
                        mode=payload.mode.value,
                        source_checkpoint=payload.source_checkpoint,
                        requested_domains=list(payload.requested_domains),
                        completed_domains=[],
                        state="running",
                        initiated_by_id=actor_id,
                    )
                )
        except IntegrityError as exc:
            constraint_name = self._constraint_name(exc)
            if constraint_name == "uq_integration_sync_runs_hospital_source_running":
                detail = "Integration source already has a running sync run"
            elif constraint_name == "uq_integration_sync_runs_hospital_source_correlation":
                detail = "Integration sync correlation already exists"
            else:
                detail = "Integration sync run conflicts with existing source state"
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail) from exc
        self._audit(
            request,
            actor_id=actor_id,
            action="begin_integration_sync",
            entity_type="integration_sync_run",
            entity_id=run.id,
            details={"mode": run.mode, "requested_domains": run.requested_domains},
        )
        return run

    @staticmethod
    def _payload_hash(payload: dict[str, object]) -> str:
        try:
            encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Staged payload must contain JSON-compatible synthetic data",
            ) from exc
        return hashlib.sha256(encoded).hexdigest()

    def stage_record(
        self,
        run_id: UUID,
        payload: StageRecordInput,
        *,
        request: Optional[Request] = None,
    ) -> StageRecordResult:
        run = self._run(run_id, for_update=True)
        if run.state != "running":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Sync run is not running")
        if payload.entity_type not in run.requested_domains:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Domain was not requested")

        payload_hash = self._payload_hash(payload.payload)
        existing = self.repository.get_staged_by_identity(
            source_connection_id=run.source_connection_id,
            entity_type=payload.entity_type,
            record_identity=payload.record_identity,
        )
        event_match = None
        if payload.source_event_id:
            event_match = self.repository.get_staged_by_event(
                source_connection_id=run.source_connection_id,
                source_event_id=payload.source_event_id,
            )

        def exact_replay(candidate: IntegrationStagedRecord) -> bool:
            return (
                candidate.entity_type == payload.entity_type
                and candidate.external_record_id == payload.external_record_id
                and candidate.record_identity == payload.record_identity
                and candidate.source_version == payload.source_version
                and candidate.source_sequence == payload.source_sequence
                and candidate.source_cursor == payload.source_cursor
                and candidate.source_updated_at == payload.source_updated_at
                and candidate.source_event_id == payload.source_event_id
                and candidate.payload_hash == payload_hash
            )

        conflicting = next(
            (candidate for candidate in (existing, event_match) if candidate is not None and not exact_replay(candidate)),
            None,
        )
        if conflicting is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Source record or event identity was reused with conflicting content",
            )
        replay = existing or event_match
        if replay is not None:
            self._increment_run_counters(run, received_count=1, duplicate_count=1)
            self._audit(
                request,
                actor_id=run.initiated_by_id,
                action="deduplicate_integration_record",
                entity_type="integration_staged_record",
                entity_id=replay.id,
                details={"source_connection_id": str(run.source_connection_id), "domain": payload.entity_type},
            )
            return StageRecordResult(record=replay, duplicate=True)

        try:
            with self.db.begin_nested():
                staged = self.repository.add(
                    IntegrationStagedRecord(
                        source_connection_id=run.source_connection_id,
                        sync_run_id=run.id,
                        entity_type=payload.entity_type,
                        external_record_id=payload.external_record_id,
                        record_identity=payload.record_identity,
                        source_version=payload.source_version,
                        source_sequence=payload.source_sequence,
                        source_cursor=payload.source_cursor,
                        source_updated_at=payload.source_updated_at,
                        payload_hash=payload_hash,
                        source_event_id=payload.source_event_id,
                        payload=payload.payload,
                        processing_status="pending",
                    )
                )
        except IntegrityError as exc:
            constraint_name = self._constraint_name(exc)
            existing = self.repository.get_staged_by_identity(
                source_connection_id=run.source_connection_id,
                entity_type=payload.entity_type,
                record_identity=payload.record_identity,
            )
            event_match = None
            if payload.source_event_id:
                event_match = self.repository.get_staged_by_event(
                    source_connection_id=run.source_connection_id,
                    source_event_id=payload.source_event_id,
                )
            candidates = [candidate for candidate in (existing, event_match) if candidate is not None]
            replay = next((candidate for candidate in candidates if exact_replay(candidate)), None)
            identity_constraints = {
                "uq_integration_staged_records_hospital_source_entity_identity",
                "uq_integration_staged_records_hospital_source_event",
            }
            if constraint_name not in identity_constraints or not candidates:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Staged record conflicts with existing integration state",
                ) from exc
            if replay is None or any(not exact_replay(candidate) for candidate in candidates):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Source record or event identity was reused with conflicting content",
                ) from exc
            self._increment_run_counters(run, received_count=1, duplicate_count=1)
            self._audit(
                request,
                actor_id=run.initiated_by_id,
                action="deduplicate_integration_record",
                entity_type="integration_staged_record",
                entity_id=replay.id,
                details={"source_connection_id": str(run.source_connection_id), "domain": payload.entity_type},
            )
            return StageRecordResult(record=replay, duplicate=True)

        self._increment_run_counters(run, received_count=1)
        self._audit(
            request,
            actor_id=run.initiated_by_id,
            action="stage_integration_record",
            entity_type="integration_staged_record",
            entity_id=staged.id,
            details={"source_connection_id": str(run.source_connection_id), "domain": staged.entity_type},
        )
        return StageRecordResult(record=staged, duplicate=False)

    def mark_staged_record(
        self,
        record_id: UUID,
        processing_status: ProcessingStatus,
        *,
        rejection_classification: Optional[RejectionClassification] = None,
        request: Optional[Request] = None,
    ) -> IntegrationStagedRecord:
        if processing_status == ProcessingStatus.pending:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="A terminal status is required")
        if (processing_status == ProcessingStatus.rejected) != (rejection_classification is not None):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Rejected records require exactly one sanitized rejection classification",
            )
        staged = self.repository.get_staged_record(record_id)
        if staged is None:
            raise self._not_found("staged record")
        run = self._run(staged.sync_run_id, for_update=True)
        staged = self.repository.get_staged_record(record_id, for_update=True)
        if staged is None:
            raise self._not_found("staged record")
        if run.state != "running":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Sync run is not running")
        if staged.processing_status == processing_status.value:
            if staged.rejection_classification == (
                rejection_classification.value if rejection_classification else None
            ):
                return staged
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Staged record already has a terminal status")
        if staged.processing_status != "pending":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Staged record already has a terminal status")

        staged.processing_status = processing_status.value
        staged.rejection_classification = rejection_classification.value if rejection_classification else None
        staged.processed_at = datetime.now(timezone.utc)
        if processing_status == ProcessingStatus.accepted:
            counter = "accepted_count"
        else:
            counter = "rejected_count"
        self.db.flush()
        self._increment_run_counters(run, **{counter: 1})
        self._audit(
            request,
            actor_id=run.initiated_by_id,
            action=f"{processing_status.value}_integration_record",
            entity_type="integration_staged_record",
            entity_id=staged.id,
            details={
                "source_connection_id": str(run.source_connection_id),
                "domain": staged.entity_type,
                "rejection_classification": staged.rejection_classification,
            },
        )
        return staged

    def create_crosswalk(
        self,
        connection_id: UUID,
        payload: CrosswalkCreate,
        *,
        actor_id: Optional[UUID],
        request: Optional[Request] = None,
    ) -> IntegrationCrosswalk:
        self._connection(connection_id)
        existing = self.repository.get_crosswalk(
            source_connection_id=connection_id,
            entity_type=payload.entity_type,
            external_id=payload.external_id,
        )
        if existing is not None:
            if existing.target_id != payload.target_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="External identity is already mapped and cannot be silently remapped",
                )
            return existing
        crosswalk = self.repository.add(
            IntegrationCrosswalk(
                source_connection_id=connection_id,
                entity_type=payload.entity_type,
                external_id=payload.external_id,
                target_hospital_id=self.repository.hospital_id,
                target_id=payload.target_id,
                state="active",
            )
        )
        self._audit(
            request,
            actor_id=actor_id,
            action="create_integration_crosswalk",
            entity_type="integration_crosswalk",
            entity_id=crosswalk.id,
            details={"source_connection_id": str(connection_id), "domain": crosswalk.entity_type},
        )
        return crosswalk

    def resolve_crosswalk(
        self, *, connection_id: UUID, entity_type: str, external_id: str
    ) -> Optional[IntegrationCrosswalk]:
        self._connection(connection_id)
        return self.repository.get_crosswalk(
            source_connection_id=connection_id,
            entity_type=entity_type,
            external_id=external_id,
        )

    def record_merge(
        self,
        crosswalk_id: UUID,
        successor_crosswalk_id: UUID,
        *,
        actor_id: Optional[UUID],
        request: Optional[Request] = None,
    ) -> IntegrationCrosswalk:
        crosswalk = self.repository.get_crosswalk_by_id(crosswalk_id)
        successor = self.repository.get_crosswalk_by_id(successor_crosswalk_id)
        if crosswalk is None or successor is None:
            raise self._not_found("crosswalk")
        if crosswalk.id == successor.id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Crosswalk cannot merge into itself")
        if (
            crosswalk.source_connection_id != successor.source_connection_id
            or crosswalk.entity_type != successor.entity_type
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Crosswalk merge must remain within one source and domain",
            )
        if successor.state != "active":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Merge successor must be active")
        if crosswalk.state == "merged":
            if crosswalk.successor_crosswalk_id == successor.id:
                return crosswalk
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Crosswalk already has another successor")
        if crosswalk.state == "retired":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Retired crosswalk cannot be merged")

        crosswalk.state = "merged"
        crosswalk.successor_crosswalk_id = successor.id
        crosswalk.merged_at = datetime.now(timezone.utc)
        self.db.flush()
        self._audit(
            request,
            actor_id=actor_id,
            action="merge_integration_crosswalk",
            entity_type="integration_crosswalk",
            entity_id=crosswalk.id,
            details={
                "source_connection_id": str(crosswalk.source_connection_id),
                "domain": crosswalk.entity_type,
                "successor_crosswalk_id": str(successor.id),
            },
        )
        return crosswalk

    @staticmethod
    def _reconciliation_values(payload: ReconciliationInput) -> tuple[int, Optional[Decimal]]:
        amount_difference = None
        if payload.source_amount_total is not None and payload.imported_amount_total is not None:
            amount_difference = payload.source_amount_total - payload.imported_amount_total
        return payload.source_count - payload.imported_count, amount_difference

    def record_reconciliation(
        self,
        run: IntegrationSyncRun,
        entity_type: str,
        payload: ReconciliationInput,
        *,
        request: Optional[Request] = None,
    ) -> IntegrationReconciliation:
        count_difference, amount_difference = self._reconciliation_values(payload)
        summary = sanitize_diagnostic(payload.resolution_summary)
        existing = self.repository.get_reconciliation(run_id=run.id, entity_type=entity_type)
        expected = (
            payload.source_count,
            payload.imported_count,
            count_difference,
            payload.source_amount_total,
            payload.imported_amount_total,
            amount_difference,
            payload.resolution_state.value,
            summary,
        )
        if existing is not None:
            actual = (
                existing.source_count,
                existing.imported_count,
                existing.count_difference,
                existing.source_amount_total,
                existing.imported_amount_total,
                existing.amount_difference,
                existing.resolution_state,
                existing.resolution_summary,
            )
            if actual != expected:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Reconciliation for this run and domain already exists with different values",
                )
            return existing
        reconciliation = self.repository.add(
            IntegrationReconciliation(
                source_connection_id=run.source_connection_id,
                sync_run_id=run.id,
                entity_type=entity_type,
                source_count=payload.source_count,
                imported_count=payload.imported_count,
                count_difference=count_difference,
                source_amount_total=payload.source_amount_total,
                imported_amount_total=payload.imported_amount_total,
                amount_difference=amount_difference,
                resolution_state=payload.resolution_state.value,
                resolution_summary=summary,
                resolved_at=(
                    datetime.now(timezone.utc) if payload.resolution_state.value in {"resolved", "accepted"} else None
                ),
            )
        )
        self._increment_run_counters(run, reconciled_count=1)
        self._audit(
            request,
            actor_id=run.initiated_by_id,
            action="record_integration_reconciliation",
            entity_type="integration_reconciliation",
            entity_id=reconciliation.id,
            details={
                "source_connection_id": str(run.source_connection_id),
                "domain": entity_type,
                "count_difference": count_difference,
                "has_amount_difference": amount_difference is not None,
                "resolution_state": reconciliation.resolution_state,
            },
        )
        return reconciliation

    def complete_domain(
        self,
        run_id: UUID,
        payload: CompleteDomain,
        *,
        request: Optional[Request] = None,
    ) -> Optional[IntegrationCheckpoint]:
        run = self._run(run_id, for_update=True)
        if run.state != "running":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Sync run is not running")
        if payload.entity_type not in run.requested_domains:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Domain was not requested")
        if payload.success and self.repository.count_pending(
            source_connection_id=run.source_connection_id,
            entity_type=payload.entity_type,
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Checkpoint cannot advance while staged records remain pending",
            )
        if payload.reconciliation is not None:
            self.record_reconciliation(run, payload.entity_type, payload.reconciliation, request=request)
        if not payload.success:
            return None

        checkpoint = self.repository.get_checkpoint(
            source_connection_id=run.source_connection_id,
            entity_type=payload.entity_type,
            for_update=True,
        )
        if payload.entity_type in run.completed_domains:
            if checkpoint and checkpoint.last_successful_run_id == run.id and checkpoint.cursor == payload.checkpoint:
                return checkpoint
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Domain completion conflicts with prior result")
        now = datetime.now(timezone.utc)
        if checkpoint is None:
            checkpoint = self.repository.add(
                IntegrationCheckpoint(
                    source_connection_id=run.source_connection_id,
                    entity_type=payload.entity_type,
                    cursor=payload.checkpoint,
                    source_watermark_at=payload.source_watermark_at,
                    last_successful_run_id=run.id,
                    advanced_at=now,
                )
            )
        else:
            checkpoint.cursor = payload.checkpoint
            checkpoint.source_watermark_at = payload.source_watermark_at
            checkpoint.last_successful_run_id = run.id
            checkpoint.advanced_at = now
        run.completed_domains = [*run.completed_domains, payload.entity_type]
        self.db.flush()
        self._audit(
            request,
            actor_id=run.initiated_by_id,
            action="advance_integration_checkpoint",
            entity_type="integration_checkpoint",
            entity_id=checkpoint.id,
            details={"source_connection_id": str(run.source_connection_id), "domain": payload.entity_type},
        )
        return checkpoint

    def complete_sync_run(
        self,
        run_id: UUID,
        payload: CompleteSyncRun,
        *,
        request: Optional[Request] = None,
    ) -> IntegrationSyncRun:
        run = self._run(run_id, for_update=True)
        if run.state != "running":
            if run.state == payload.state.value:
                return run
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Sync run already completed")
        missing_domains = sorted(set(run.requested_domains) - set(run.completed_domains))
        if payload.state == SyncState.success and missing_domains:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Successful sync requires every requested domain to complete",
            )
        run.state = payload.state.value
        run.error_summary = sanitize_diagnostic(payload.error_summary)
        run.ended_at = datetime.now(timezone.utc)
        self.db.flush()
        self._audit(
            request,
            actor_id=run.initiated_by_id,
            action="complete_integration_sync",
            entity_type="integration_sync_run",
            entity_id=run.id,
            details={
                "state": run.state,
                "completed_domains": run.completed_domains,
                "missing_domain_count": len(missing_domains),
                "received_count": run.received_count,
                "accepted_count": run.accepted_count,
                "rejected_count": run.rejected_count,
                "duplicate_count": run.duplicate_count,
            },
        )
        return run

    def list_connections(self, *, state: Optional[str], limit: int):
        return self.repository.list_connections(state=state, limit=limit)

    def list_runs(self, *, source_connection_id: Optional[UUID], state: Optional[str], limit: int):
        return self.repository.list_runs(source_connection_id=source_connection_id, state=state, limit=limit)

    def list_checkpoints(self, *, source_connection_id: Optional[UUID], limit: int):
        return self.repository.list_checkpoints(source_connection_id=source_connection_id, limit=limit)

    def list_crosswalks(
        self, *, source_connection_id: Optional[UUID], entity_type: Optional[str], state: Optional[str], limit: int
    ):
        return self.repository.list_crosswalks(
            source_connection_id=source_connection_id,
            entity_type=entity_type,
            state=state,
            limit=limit,
        )

    def list_reconciliations(
        self,
        *,
        source_connection_id: Optional[UUID],
        entity_type: Optional[str],
        resolution_state: Optional[str],
        limit: int,
    ):
        return self.repository.list_reconciliations(
            source_connection_id=source_connection_id,
            entity_type=entity_type,
            resolution_state=resolution_state,
            limit=limit,
        )

    def list_rejections(
        self, *, source_connection_id: Optional[UUID], entity_type: Optional[str], limit: int
    ):
        return self.repository.list_rejections(
            source_connection_id=source_connection_id,
            entity_type=entity_type,
            limit=limit,
        )
