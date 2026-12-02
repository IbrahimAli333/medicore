from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping, Optional, Protocol, runtime_checkable


@dataclass(frozen=True)
class ConnectorCapabilities:
    domains: tuple[str, ...]
    supports_incremental: bool
    supports_pagination: bool
    supports_health_check: bool = True


@dataclass(frozen=True)
class ConnectorRecord:
    external_record_id: str
    payload: Mapping[str, Any]
    source_version: Optional[str] = None
    source_sequence: Optional[str] = None
    source_cursor: Optional[str] = None
    source_updated_at: Optional[datetime] = None
    source_event_id: Optional[str] = None


@dataclass(frozen=True)
class ExtractionPage:
    records: tuple[ConnectorRecord, ...]
    next_page_token: Optional[str]
    checkpoint: Optional[str]


@dataclass(frozen=True)
class ConnectorHealth:
    healthy: bool
    sanitized_message: Optional[str] = None


@runtime_checkable
class ReadOnlyConnector(Protocol):
    """Extraction-only contract. Deliberately contains no source write operations."""

    def discover_capabilities(self) -> ConnectorCapabilities: ...

    def extract_full(
        self,
        domain: str,
        *,
        page_token: Optional[str] = None,
        page_size: int = 100,
    ) -> ExtractionPage: ...

    def extract_incremental(
        self,
        domain: str,
        *,
        cursor: str,
        page_token: Optional[str] = None,
        page_size: int = 100,
    ) -> ExtractionPage: ...

    def record_identity(self, domain: str, record: ConnectorRecord) -> str: ...

    def test_health(self) -> ConnectorHealth: ...
