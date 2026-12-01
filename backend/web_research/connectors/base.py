"""Common interface for live web research connectors.

Every connector implements search, fetch, metadata, and health. Connectors
never fabricate results: an unreachable or blocked source is reported as
access_failed, never invented.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class SearchResult:
    """A single search hit returned by a connector."""

    title: str
    url: str
    snippet: Optional[str] = None
    source: str = ""
    retrieval_timestamp: Optional[str] = None
    publication_date: Optional[str] = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class FetchResult:
    """The result of fetching an accessible page."""

    url: str
    title: Optional[str] = None
    content: Optional[str] = None
    content_type: Optional[str] = None
    status_code: Optional[int] = None
    retrieval_timestamp: Optional[str] = None
    publication_date: Optional[str] = None
    access_failed: bool = False
    failure_reason: Optional[str] = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ConnectorHealth:
    """Health report for a connector."""

    name: str
    available: bool
    last_checked: Optional[str] = None
    failure_reason: Optional[str] = None


class SearchConnector(ABC):
    """A live source of legal information.

    Subclasses must implement search and fetch. A connector reports its own
    health and never hides an access failure behind invented data.
    """

    name: str = ""
    base_url: str = ""
    enabled: bool = True

    @abstractmethod
    async def search(self, query: str, *, top_k: int = 10) -> tuple[list[SearchResult], list[str]]:
        """Return search hits for a query and any provider warnings."""

    @abstractmethod
    async def fetch(self, url: str) -> FetchResult:
        """Return the accessible content of a URL, or an honest failure."""

    @abstractmethod
    async def metadata(self, url: str) -> dict[str, Any]:
        """Return document metadata for a URL when the provider exposes it."""

    @abstractmethod
    async def health(self) -> ConnectorHealth:
        """Return whether this connector can currently reach its provider."""

    def now_iso(self) -> str:
        """Return the current UTC timestamp in ISO format."""

        from datetime import datetime, timezone

        return datetime.now(timezone.utc).isoformat()
