"""The service that reads legal entities out of an extracted document.

Pehchaan takes the pages that Dox read and returns the entities and
the relations that the text of those pages states. It reuses the
legal NER model that is already in this repository, the normalization
that the rest of the platform uses, and the knowledge graph service
that already knows how to write legal entities.

The extraction is deterministic. The same pages always produce the
same records, and a model that is not available is reported as a
failure rather than as an empty result.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional, Sequence

from backend.agents.legal_entity.labels import (
    category_for_label,
    graph_type_for_category,
    role_for_label,
)
from backend.agents.legal_entity.relationships import extract_relationships
from backend.agents.legal_entity.schemas import (
    ConfidenceKind,
    EntityExtractionResult,
    EntityCategory,
    ExtractionStatus,
    LegalEntityRecord,
    LegalRelationshipRecord,
    OFFSET_NORMALIZED_PAGE,
)
from backend.ml.ner.inference.predictor import (
    ModelNotAvailableError,
    RemoteNERError,
)
from backend.ml.ner.src.schemas import NERRequest, NERResult
from backend.ml.ner.src.service import NERService

logger = logging.getLogger(__name__)

# The longest page the model is asked about in one go. A longer page
# is cut into windows of the model, and the mentions that straddle a
# cut are reported as needing a review.
MAX_PAGE_CHARACTERS = 100_000


@dataclass(frozen=True)
class ChunkReference:
    """A chunk of a stored document, as the graph needs to know it."""

    chunk_id: str
    page_number: Optional[int]
    text: str


@dataclass(frozen=True)
class GraphWriteContext:
    """Where the entities of a document are written.

    The context carries the identity of the document, the case it
    belongs to, and the chunks that the mentions are found in. A
    document that is not part of a case cannot be written to the
    graph, because the graph keeps the ownership of every document.
    """

    document_id: str
    case_id: str
    filename: str
    language: str = "en"
    chunks: Sequence[ChunkReference] = field(default_factory=tuple)


def _digest(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def _normalized_name(text: str) -> str:
    return " ".join(text.split())


class PehchaanService:
    """Read the legal entities and the relations of a document."""

    def __init__(
        self,
        ner_service: Optional[NERService] = None,
        *,
        graph: Any = None,
    ) -> None:
        self.ner_service = ner_service
        self.graph = graph

    # -- extraction ---------------------------------------------------------

    def extract_entities(self, request: NERRequest) -> NERResult:
        """Extract entities from a block of text.

        This is the shape the document pipeline already calls. It
        keeps the callers that pass a plain NER service working.
        """

        return self.ner_service.extract_entities(request)

    def extract_pages(
        self,
        pages: Iterable[Any],
        *,
        document_id: str,
        language: Optional[str] = None,
    ) -> EntityExtractionResult:
        """Extract the entities of a document page by page.

        Each page is read on its own, so that every mention knows the
        page it was found on and its offsets point into the text of
        that page.
        """

        entities: list[LegalEntityRecord] = []
        relationships: list[LegalRelationshipRecord] = []
        warnings: list[str] = []
        errors: list[str] = []
        page_texts: dict[Optional[int], str] = {}
        model_versions: set[str] = set()
        pages_read = 0
        pages_failed = 0

        for page in pages:
            text = page.text or ""

            if not text.strip():
                warnings.append(
                    f"Page {page.page_number} holds no text to read."
                )
                continue

            page_language = self._page_language(page, language)

            try:
                result = self.extract_entities(
                    NERRequest(text=text[:MAX_PAGE_CHARACTERS], language=page_language)
                )
            except ValueError:
                warnings.append(
                    f"Page {page.page_number} was too long to read."
                )
                pages_failed += 1
                continue
            except (ModelNotAvailableError, RemoteNERError) as exc:
                errors.append(
                    f"Page {page.page_number}: the legal entity model is "
                    f"not available ({type(exc).__name__})."
                )
                pages_failed += 1
                continue
            except Exception:  # noqa: BLE001 - the failure is reported
                logger.exception(
                    "The legal entities of a page could not be read.",
                    extra={
                        "document_id": document_id,
                        "page_number": page.page_number,
                    },
                )
                errors.append(
                    f"Page {page.page_number}: the legal entities could "
                    f"not be read."
                )
                pages_failed += 1
                continue

            pages_read += 1
            model_versions.add(result.model_version)

            page_entities = self._records(result, page, document_id)
            entities.extend(page_entities)
            page_texts[page.page_number] = text

            if result.needs_review:
                warnings.append(
                    f"Page {page.page_number} is longer than one window of "
                    f"the model, so some mentions may be missing."
                )

        found, relation_warnings = extract_relationships(entities, page_texts)
        relationships.extend(found)
        warnings.extend(relation_warnings)

        if pages_read == 0:
            status = ExtractionStatus.FAILED

            if not errors:
                errors.append("The document has no text to read entities from.")

        elif pages_failed:
            status = ExtractionStatus.PARTIAL

        else:
            status = ExtractionStatus.SUCCESS

        return EntityExtractionResult(
            document_id=document_id,
            status=status,
            language=language,
            entities=entities,
            relationships=relationships,
            warnings=warnings,
            errors=errors,
            processing_metadata={
                "model_version": (
                    sorted(model_versions)[0] if model_versions else None
                ),
                "pages_read": pages_read,
                "pages_failed": pages_failed,
                "entity_count": len(entities),
                "relationship_count": len(relationships),
                "offset_reference": OFFSET_NORMALIZED_PAGE,
            },
        )

    # -- persistence --------------------------------------------------------

    async def persist_to_graph(
        self,
        extraction: EntityExtractionResult,
        context: GraphWriteContext,
    ) -> list[str]:
        """Write the entities of a document to the knowledge graph.

        The write goes through the graph service that already exists,
        so the nodes, the constraints and the deduplication are the
        ones the rest of the platform uses. A graph that cannot be
        reached is reported as a warning. The extraction that has
        already been made is not lost because of it.
        """

        warnings: list[str] = []

        if self.graph is None:
            # The graph is an optional store. Its absence is a state of
            # the configuration, not a failure of the extraction.
            logger.debug(
                "The knowledge graph is not configured; the legal "
                "entities were not written to it."
            )
            return warnings

        if not extraction.entities:
            return warnings

        from backend.knowledge_graph.schemas import (
            LegalChunkInput,
            LegalDocumentInput,
            LegalEntityInput,
        )

        document = LegalDocumentInput(
            document_id=context.document_id,
            case_id=context.case_id,
            filename=context.filename,
            language=context.language,
        )

        by_chunk = self._group_by_chunk(extraction.entities, context.chunks)

        for chunk in context.chunks:
            entities = by_chunk.get(chunk.chunk_id)

            if not entities:
                continue

            try:
                await self.graph.index_document_chunk(
                    document,
                    LegalChunkInput(
                        chunk_id=chunk.chunk_id,
                        document_id=context.document_id,
                        case_id=context.case_id,
                        text=chunk.text[:MAX_PAGE_CHARACTERS] or " ",
                        entities=[
                            LegalEntityInput(
                                entity_id=entity.entity_id,
                                name=entity.name,
                                entity_type=graph_type_for_category(
                                    entity.category
                                ),
                                language=context.language,
                            )
                            for entity in entities
                        ],
                    ),
                )
            except Exception:  # noqa: BLE001 - the failure is reported
                logger.exception(
                    "The legal entities could not be written to the graph.",
                    extra={
                        "document_id": context.document_id,
                        "chunk_id": chunk.chunk_id,
                    },
                )
                warnings.append(
                    "The legal entities could not be written to the graph."
                )

        return warnings

    # -- helpers ------------------------------------------------------------

    @staticmethod
    def _page_language(page: Any, default: Optional[str]) -> Optional[str]:
        value = getattr(page, "language", None)

        if value is None:
            return default

        language = getattr(value, "value", value)

        if not isinstance(language, str) or language in {"unknown", ""}:
            return default

        return language

    @staticmethod
    def _records(
        result: NERResult,
        page: Any,
        document_id: str,
    ) -> list[LegalEntityRecord]:
        """Turn the spans of the model into records with provenance."""

        records: list[LegalEntityRecord] = []

        for span in result.entities:
            category = category_for_label(span.label)
            name = _normalized_name(span.text)

            if not name:
                continue

            entity_id = f"ent-{_digest(category.value, name.casefold())[:16]}"

            records.append(
                LegalEntityRecord(
                    mention_id="men-"
                    + _digest(
                        entity_id,
                        str(page.page_number),
                        str(span.start),
                        str(span.end),
                    )[:16],
                    entity_id=entity_id,
                    category=category,
                    name=name,
                    mention=span.text,
                    role=role_for_label(span.label),
                    document_id=document_id,
                    page_number=page.page_number,
                    start=span.start,
                    end=span.end,
                    offset_reference=OFFSET_NORMALIZED_PAGE,
                    extraction_method=f"ner:{result.model_version}",
                    confidence=span.confidence,
                    confidence_kind=(
                        ConfidenceKind.MODEL_TOKEN_PROBABILITY
                        if span.confidence is not None
                        else ConfidenceKind.NONE
                    ),
                )
            )

        return records

    @staticmethod
    def _group_by_chunk(
        entities: list[LegalEntityRecord],
        chunks: Sequence[ChunkReference],
    ) -> dict[str, list[LegalEntityRecord]]:
        """Place every mention in the chunk that holds it.

        A mention is looked for in the text of the chunks of its own
        page first. When it is not there, the chunks of the document
        are searched. A mention that is in no chunk is left out, so
        that the graph does not record a mention in a place it was
        not read.
        """

        grouped: dict[str, list[LegalEntityRecord]] = {}

        for entity in entities:
            target = next(
                (
                    chunk
                    for chunk in chunks
                    if chunk.page_number == entity.page_number
                    and entity.mention in chunk.text
                ),
                None,
            )

            if target is None:
                target = next(
                    (
                        chunk
                        for chunk in chunks
                        if entity.mention in chunk.text
                    ),
                    None,
                )

            if target is None:
                continue

            grouped.setdefault(target.chunk_id, []).append(entity)

        return grouped


__all__ = [
    "ChunkReference",
    "GraphWriteContext",
    "MAX_PAGE_CHARACTERS",
    "PehchaanService",
]
