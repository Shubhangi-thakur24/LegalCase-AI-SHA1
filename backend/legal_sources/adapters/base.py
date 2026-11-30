"""The contract every legal source adapter fulfils.

A source is reached through an adapter. The adapter is the only part of
the explorer that knows how a particular source is shaped, so the rest of
the application never has to learn whether a record came from a portal
that publishes an API or from one that is only linked to.

Three rules are enforced by the interface itself.

* An adapter never decides on its own what a reader may see. It reads
  the permissions from its descriptor and reports them.
* An adapter never claims a document was retrieved when it was not. A
  source that offers only metadata returns a detail record and an empty
  content record, and says so.
* An adapter never invents a location. Every document it describes
  carries a reference the provider gave it, and the reference is the
  only thing the import step is allowed to act on.
"""

from __future__ import annotations

import hashlib
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from backend.legal_sources.schemas import (
    ContentAccess,
    HealthStatus,
    SearchFilters,
    SearchPage,
    SourceDescriptor,
    SourceDocumentContent,
    SourceDocumentDetail,
    SourceHealth,
)

# The prefixes that say what kind of thing a source document is. They
# are part of the identifier the reader sees, so they are stable.
KIND_CASE = "case"
KIND_ORDER = "order"
KIND_SECTION = "section"
KIND_ACT = "act"
KIND_OFFICIAL = "official"
KIND_OPEN = "open"


class SourceDocumentRef:
    """A parsed reference to one document inside a source.

    The reference is the only handle the reader and the import step
    exchange. It never contains a URL that the explorer would have to
    guess, and it never contains a file system path.
    """

    __slots__ = ("kind", "parts")

    def __init__(self, kind: str, parts: tuple[str, ...]) -> None:
        self.kind = kind
        self.parts = parts

    @classmethod
    def case(cls, cnr: str) -> "SourceDocumentRef":
        return cls(KIND_CASE, (cnr,))

    @classmethod
    def order(cls, cnr: str, filename: str) -> "SourceDocumentRef":
        return cls(KIND_ORDER, (cnr, filename))

    @classmethod
    def section(cls, act_key: str, number: str) -> "SourceDocumentRef":
        return cls(KIND_SECTION, (act_key, number))

    @classmethod
    def act(cls, act_key: str) -> "SourceDocumentRef":
        return cls(KIND_ACT, (act_key,))

    @classmethod
    def official(cls, path: str) -> "SourceDocumentRef":
        return cls(KIND_OFFICIAL, (path,))

    @classmethod
    def open(cls, doc_id: str) -> "SourceDocumentRef":
        return cls(KIND_OPEN, (doc_id,))

    @classmethod
    def parse(cls, value: str) -> "SourceDocumentRef":
        """Return the reference a document identifier stands for."""

        if not isinstance(value, str) or not value.strip():
            raise ValueError("A document identifier is required.")

        parts = value.strip().split(":")

        kind = parts[0]

        if kind == KIND_CASE and len(parts) == 2:
            return cls(KIND_CASE, (parts[1],))

        if kind == KIND_ORDER and len(parts) == 3:
            return cls(KIND_ORDER, (parts[1], parts[2]))

        if kind == KIND_SECTION and len(parts) == 3:
            return cls(KIND_SECTION, (parts[1], parts[2]))

        if kind == KIND_ACT and len(parts) == 2:
            return cls(KIND_ACT, (parts[1],))

        if kind == KIND_OFFICIAL and len(parts) == 2:
            return cls(KIND_OFFICIAL, (parts[1],))

        if kind == KIND_OPEN and len(parts) >= 2:
            return cls(KIND_OPEN, tuple(parts[1:]))

        raise ValueError(f"Unrecognised document identifier: {value!r}")

    def to_identifier(self) -> str:
        """Return the identifier form of this reference."""

        return ":".join((self.kind,) + self.parts)

    def __str__(self) -> str:
        return self.to_identifier()

    def __repr__(self) -> str:
        return f"SourceDocumentRef({self.to_identifier()!r})"


@dataclass
class FetchedDocument:
    """A document body that a source has handed over for import.

    The body is never fetched before the reader asks for it. The import
    step is the only caller, and it calls once per document.
    """

    filename: str
    content: bytes
    content_type: str
    checksum: str = ""
    page_count: Optional[int] = None
    extraction_method: Optional[str] = None
    text: Optional[str] = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.checksum:
            self.checksum = hashlib.sha256(self.content).hexdigest()

    @property
    def size_bytes(self) -> int:
        return len(self.content)


class LegalSourceAdapter(ABC):
    """The interface a legal source adapter implements."""

    #: The registered description of the source this adapter serves.
    descriptor: SourceDescriptor

    def __init__(self, descriptor: SourceDescriptor) -> None:
        self.descriptor = descriptor

    @property
    def source_id(self) -> str:
        return self.descriptor.source_id

    @property
    def permits_import(self) -> bool:
        """True when the source allows the material to be stored locally."""

        return (
            self.descriptor.permits_local_reproduction
            and self.descriptor.permits_indexing
        )

    # ------------------------------------------------------------- search

    @abstractmethod
    async def search(
        self,
        query: str,
        *,
        filters: Optional[SearchFilters] = None,
        page: int = 1,
        page_size: int = 10,
    ) -> SearchPage:
        """Return one page of results for the query."""

    # ------------------------------------------------------------ reading

    @abstractmethod
    async def get_document(
        self,
        source_document_id: str,
    ) -> SourceDocumentDetail:
        """Return the metadata of one document."""

    @abstractmethod
    async def get_content(
        self,
        source_document_id: str,
    ) -> SourceDocumentContent:
        """Return the readable body of one document.

        When the source publishes metadata only, the returned record has
        no text and says that the content is restricted.
        """

    # ------------------------------------------------------------ import

    @abstractmethod
    async def fetch_for_import(
        self,
        source_document_id: str,
    ) -> FetchedDocument:
        """Return the document body for the import step.

        Implementations must raise ``PermissionError`` when the source
        does not allow local reproduction, rather than returning an
        empty body.
        """

    # ------------------------------------------------------------ health

    @abstractmethod
    async def health_check(self) -> SourceHealth:
        """Return the current condition of the source."""

    # ------------------------------------------------------------ helpers

    def _not_configured_health(self, detail: str) -> SourceHealth:
        return SourceHealth(
            source_id=self.source_id,
            status=HealthStatus.NOT_CONFIGURED,
            enabled=True,
            configured=False,
            error=detail,
            detail=detail,
        )

    def _restricted_content(
        self,
        source_document_id: str,
        reason: str,
    ) -> SourceDocumentContent:
        return SourceDocumentContent(
            source_id=self.source_id,
            source_document_id=source_document_id,
            content_access=ContentAccess.RESTRICTED,
            text=None,
            paragraphs=[],
            pdf_available=False,
            restriction_reason=reason,
            retrieved_at=datetime.now(timezone.utc),
        )

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)


_SAFE_FILENAME = re.compile(r"[^A-Za-z0-9._-]+")


def safe_filename(value: str, *, fallback: str = "document") -> str:
    """Return a file name that is safe to write to disk."""

    cleaned = _SAFE_FILENAME.sub("-", (value or "").strip()).strip("-._")

    return cleaned[:120] or fallback


__all__ = [
    "KIND_ACT",
    "KIND_CASE",
    "KIND_OFFICIAL",
    "KIND_ORDER",
    "KIND_SECTION",
    "FetchedDocument",
    "LegalSourceAdapter",
    "SourceDocumentRef",
    "safe_filename",
]
