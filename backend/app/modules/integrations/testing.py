from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Optional

from app.modules.integrations.connector import (
    ConnectorCapabilities,
    ConnectorHealth,
    ConnectorRecord,
    ExtractionPage,
)


class InMemoryReadOnlyConnector:
    """Synthetic connector used only by tests; it performs no network or source writes."""

    def __init__(self, records_by_domain: Mapping[str, Sequence[ConnectorRecord]]) -> None:
        self._records = {domain: tuple(records) for domain, records in records_by_domain.items()}

    def discover_capabilities(self) -> ConnectorCapabilities:
        return ConnectorCapabilities(
            domains=tuple(sorted(self._records)),
            supports_incremental=True,
            supports_pagination=True,
        )

    def extract_full(
        self,
        domain: str,
        *,
        page_token: Optional[str] = None,
        page_size: int = 100,
    ) -> ExtractionPage:
        return self._page(domain, page_token=page_token, page_size=page_size)

    def extract_incremental(
        self,
        domain: str,
        *,
        cursor: str,
        page_token: Optional[str] = None,
        page_size: int = 100,
    ) -> ExtractionPage:
        page = self._page(domain, page_token=page_token, page_size=page_size)
        return ExtractionPage(page.records, page.next_page_token, checkpoint=f"{cursor}:synthetic-next")

    def record_identity(self, domain: str, record: ConnectorRecord) -> str:
        identity_material = {
            "domain": domain,
            "external_record_id": record.external_record_id,
            "source_event_id": record.source_event_id,
            "source_version": record.source_version,
            "source_sequence": record.source_sequence,
            "source_cursor": record.source_cursor,
            "source_updated_at": record.source_updated_at.isoformat() if record.source_updated_at else None,
        }
        encoded = json.dumps(identity_material, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def test_health(self) -> ConnectorHealth:
        return ConnectorHealth(healthy=True, sanitized_message="synthetic connector ready")

    def _page(self, domain: str, *, page_token: Optional[str], page_size: int) -> ExtractionPage:
        if page_size <= 0:
            raise ValueError("page_size must be positive")
        records = self._records.get(domain, ())
        offset = int(page_token or "0")
        page_records = records[offset : offset + page_size]
        next_offset = offset + len(page_records)
        next_token = str(next_offset) if next_offset < len(records) else None
        return ExtractionPage(tuple(page_records), next_token, checkpoint=f"synthetic:{len(records)}")
