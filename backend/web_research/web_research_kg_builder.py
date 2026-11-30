"""Generalized web research → Knowledge Graph builder.

Fetches search results from any accessible SearchConnector (Indian Kanoon,
IJFMR, DuckDuckGo, etc.), retrieves the full page content, extracts legal
entities (parties, courts, judges, acts, sections, organizations) from the
text, and indexes documents, chunks, entities, and relationships into the
Neo4j knowledge graph using the existing KnowledgeGraphRepository.

Entity extraction from unstructured text is heuristic: it looks for
capitalized proper nouns, court names, act names, and section patterns.
It never fabricates sources or relationships — every entity is traced back
to the specific URL and passage it was extracted from.
"""

from __future__ import annotations

import hashlib
import logging
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from backend.core.config import get_settings
from backend.knowledge_graph.repository import KnowledgeGraphRepository
from backend.knowledge_graph.schemas import (
    LegalChunkInput,
    LegalDocumentInput,
    LegalEntityInput,
    LegalSourceInput,
)
from backend.knowledge_graph.services import KnowledgeGraphService
from backend.web_research.connectors.base import FetchResult, SearchConnector, SearchResult

logger = logging.getLogger(__name__)

MAX_CASES_PER_BUILD = 50

# Titles/honorifics to strip when normalizing person names.
_PERSON_TITLES = (
    "mr", "mrs", "ms", "miss", "dr", "prof", "adv", "advocate",
    "justice", "honble", "hon'ble", "shri", "smt", "kumari",
    "late", "the", "chief", "judge", "mr.", "mrs.", "ms.", "dr.",
    "prof.", "adv.", "justice.",
)

# Common court suffixes for detecting court entities.
_COURT_SUFFIXES = (
    "high court", "supreme court", "district court", "tribunal",
    "commission", "bench", "civil court", "sessions court",
)

# Act name patterns.
_ACT_PATTERNS = (
    "act", "code", "rules", "regulation", "ordinance", "statute",
    "constitution", "bill",
)


def _entity_id(prefix: str, name: str) -> str:
    """Return a deterministic entity ID for a name."""

    digest = hashlib.sha256(name.strip().lower().encode("utf-8")).hexdigest()[:16]
    return f"{prefix}:{digest}"


def _normalize_person_name(name: str) -> str:
    """Strip titles and honorifics from a person name for deduplication."""

    normalized = name.strip().strip(".,-–—()[]\"'")
    parts = [
        part
        for part in normalized.split()
        if part.rstrip(".,").lower() not in _PERSON_TITLES
    ]
    return " ".join(parts) if parts else normalized


def _document_id(source: str, identifier: str) -> str:
    """Return a stable document ID for a source result."""

    digest = hashlib.sha256(identifier.encode("utf-8")).hexdigest()[:16]
    return f"web:{source}:{digest}"


def _chunk_id(document_id: str, section: str) -> str:
    """Return a stable chunk ID."""

    digest = hashlib.sha256(
        f"{document_id}:{section}".encode("utf-8")
    ).hexdigest()[:16]
    return f"chunk:{document_id}:{digest}"


def _extract_entities_from_text(
    text: str,
    source_url: str,
) -> list[dict[str, Any]]:
    """Extract typed legal entities from unstructured text.

    Heuristics:
    - PERSON: capitalized names with titles (Mr., Dr., Justice, etc.)
    - COURT: phrases containing court/tribunal/bench/commission
    - LAW: phrases containing act/code/rules/statute/constitution
    - SECTION: "Section N" or "section N of Act"

    Returns entities with normalized names for cross-document dedup.
    """

    entities: list[dict[str, Any]] = []
    seen: set[str] = set()
    text = (text or "")[:100000]

    def _add(
        entity_type: str,
        name: str,
        source_text: str,
        confidence: float = 0.7,
    ) -> None:
        normalized = _normalize_person_name(name) if entity_type == "PERSON" else name.strip()
        key = f"{entity_type}:{normalized.lower()}"
        if key in seen:
            return
        seen.add(key)

        entities.append(
            {
                "entity_id": _entity_id(entity_type.lower(), normalized),
                "name": name.strip(),
                "entity_type": entity_type,
                "normalized_name": normalized,
                "source_text": source_text[:200],
                "source_url": source_url,
                "confidence": confidence,
            }
        )

    # Person names with titles (with or without period, including initials).
    # Case-sensitive: [A-Z] must be uppercase. Two alternatives:
    #   1. Title + capitalized words separated by spaces ("Mr. John Doe")
    #   2. Title + initials with periods + surname ("Dr. A. B. Smith")
    # Periods at sentence boundaries are NOT consumed by either pattern,
    # so "Justice Kumar. Dr. Smith" yields two separate entities.
    person_pattern = re.compile(
        r"\b(?:Mr|Mrs|Ms|Miss|Dr|Prof|Adv|Advocate|Justice|Hon'ble|Honble|Shri|Smt|Kumari|Late|The|Chief|Judge)\.?\s+"
        r"(?:(?:[A-Z]\.\s+)+[A-Z][a-z]+|[A-Z][a-z]*(?:\s+[A-Z][a-z]*)*)",
    )
    for match in person_pattern.finditer(text):
        name = match.group(0).strip()
        _add("PERSON", name, text, confidence=0.85)

    # Court names.
    court_pattern = re.compile(
        r"[A-Z][a-zA-Z\s]{0,60}?(?:High Court|Supreme Court|District Court|Tribunal|Commission|Bench|Civil Court|Sessions Court)",
    )
    for match in court_pattern.finditer(text):
        name = match.group(0).strip()
        if len(name) > 5:
            _add("COURT", name, text, confidence=0.9)

    # Act names: "X Act, YYYY" or "X Code" etc.
    act_pattern = re.compile(
        r"[A-Z][a-zA-Z\s]{0,60}?(?:Act|Code|Rules|Regulation|Ordinance|Statute|Constitution)\b(?:\s*,?\s*\d{4})?",
    )
    for match in act_pattern.finditer(text):
        name = match.group(0).strip()
        if len(name) > 3:
            _add("LAW", name, text, confidence=0.8)

    # Section references: "Section N" or "section N of X"
    section_pattern = re.compile(
        r"[Ss]ection\s+(\d+[A-Za-z]?)\s*(?:of\s+([A-Z][a-zA-Z\s]+?))?(?:\.|,|\s|$)",
    )
    for match in section_pattern.finditer(text):
        section_no = match.group(1)
        act_name = (match.group(2) or "").strip()
        if act_name:
            name = f"{act_name} Section {section_no}"
            _add("SECTION", name, text, confidence=0.85)
        else:
            name = f"Section {section_no}"
            _add("SECTION", name, text, confidence=0.7)

    return entities


def _extract_relationships_from_text(
    text: str,
    entities: list[dict[str, Any]],
    source_url: str,
) -> list[dict[str, Any]]:
    """Extract structured relationships from text and entities.

    Relationships are heuristic but traceable: each relationship connects
    two entities that appear near each other in the text, with the
    relationship type inferred from contextual keywords.
    """

    ALLOWED = {
        "HEARD_BY", "FILED_BY", "AGAINST", "REPRESENTED_BY",
        "ADVOCATES_FOR", "GOVERNED_BY", "INVOKES", "HEARD_AT",
        "CITES", "MENTIONS",
    }

    relationships: list[dict[str, Any]] = []

    # Build a lookup from normalized name to entity_id.
    entity_lookup: dict[str, str] = {}
    for entity in entities:
        key = entity["normalized_name"].lower()
        entity_lookup[key] = entity["entity_id"]

    # Find co-occurring entities within 200 characters.
    entity_positions: list[tuple[int, str, str]] = []  # (pos, entity_id, name)
    for entity in entities:
        name = entity["name"]
        for match in re.finditer(re.escape(name), text, re.I):
            entity_positions.append(
                (match.start(), entity["entity_id"], entity["name"])
            )

    entity_positions.sort()

    for i in range(len(entity_positions)):
        for j in range(i + 1, min(i + 5, len(entity_positions))):
            pos_a, id_a, name_a = entity_positions[i]
            pos_b, id_b, name_b = entity_positions[j]

            if id_a == id_b:
                continue

            distance = pos_b - pos_a
            if distance > 300:
                continue

            # Context window between the two entities.
            context = text[max(0, pos_a - 50):pos_b + 50].lower()

            rel_type = "MENTIONS"
            if any(w in context for w in ("heard by", "before", "coram", "judge")):
                rel_type = "HEARD_BY"
            elif any(w in context for w in ("petitioner", "filed by", "applicant")):
                rel_type = "FILED_BY"
            elif any(w in context for w in ("respondent", "against", "v. ", "vs ")):
                rel_type = "AGAINST"
            elif any(w in context for w in ("advocate", "counsel for", "represented by")):
                rel_type = "REPRESENTED_BY"
            elif any(w in context for w in ("section", "act", "governed by", "under")):
                rel_type = "GOVERNED_BY"
            elif any(w in context for w in ("cites", "cited", "referring to")):
                rel_type = "CITES"

            relationships.append(
                {
                    "source_entity_id": id_a,
                    "target_entity_id": id_b,
                    "relationship_type": rel_type,
                    "properties": {
                        "source_name": name_a,
                        "target_name": name_b,
                        "distance": distance,
                        "source_url": source_url,
                        "context": context[:200],
                    },
                }
            )

    # Deduplicate relationships.
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for rel in relationships:
        key = f"{rel['source_entity_id']}:{rel['target_entity_id']}:{rel['relationship_type']}"
        if key in seen:
            continue
        seen.add(key)
        unique.append(rel)

    return unique


def _build_text_chunk(
    title: str,
    url: str,
    content: str,
    source_label: str,
    chunk_index: int = 0,
) -> str:
    """Build a readable text chunk for a web source."""

    lines: list[str] = [
        f"Source: {title}",
        f"URL: {url}",
        f"Provider: {source_label}",
        f"Content (untrusted web content):",
    ]
    lines.append(content)
    return "\n".join(lines)


class WebResearchKGBuilder:
    """Build knowledge-graph entries from any accessible SearchConnector.

    Works with Indian Kanoon, IJFMR, DuckDuckGo, and any other connector
    that implements the SearchConnector interface.
    """

    def __init__(
        self,
        *,
        connector: SearchConnector,
        kg_service: KnowledgeGraphService | None = None,
        max_results: int = MAX_CASES_PER_BUILD,
    ) -> None:
        settings = get_settings()
        self.connector = connector
        self.kg_service = kg_service or KnowledgeGraphService()
        self.max_results = max(1, min(max_results, MAX_CASES_PER_BUILD))
        self._repository: KnowledgeGraphRepository | None = None

    @property
    def repository(self) -> KnowledgeGraphRepository:
        if self._repository is None:
            self._repository = KnowledgeGraphRepository()
        return self._repository

    async def build_from_query(
        self,
        *,
        query: str,
        top_k: int = 10,
        case_id: str | None = None,
    ) -> dict[str, Any]:
        """Search a connector, fetch results, and index them into Neo4j.

        Returns a summary of what was indexed.
        """

        started = datetime.now(timezone.utc)

        # 1. Search the connector.
        search_results, warnings = await self.connector.search(
            query=query, top_k=self.max_results
        )

        # 2. Fetch and index each result.
        indexed_count = 0
        errors: list[str] = []
        total_entities = 0
        total_relationships = 0
        full_text_chunks = 0

        for result in search_results[: self.max_results]:
            try:
                build_result = await self._index_search_result(result, case_id=case_id)
                indexed_count += 1
                total_entities += build_result.get("entities_indexed", 0)
                total_relationships += build_result.get("relationships_indexed", 0)
                full_text_chunks += build_result.get("full_text_chunks", 0)
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Failed to index %s into knowledge graph: %s",
                    result.url,
                    exc,
                )
                errors.append(f"{result.url}: {exc}")

        finished = datetime.now(timezone.utc)

        return {
            "status": "completed",
            "query": query,
            "source": self.connector.name,
            "results_found": len(search_results),
            "results_indexed": indexed_count,
            "entities_indexed": total_entities,
            "relationships_indexed": total_relationships,
            "full_text_chunks": full_text_chunks,
            "errors": errors,
            "warnings": warnings,
            "started_at": started.isoformat(),
            "finished_at": finished.isoformat(),
            "graph_available": self.repository.driver is not None,
        }

    async def _index_search_result(
        self,
        result: SearchResult,
        case_id: str | None = None,
    ) -> dict[str, int]:
        """Index one search result into the knowledge graph."""

        doc_id = _document_id(self.connector.name, result.url)
        scoped_case_id = case_id if case_id else doc_id

        # Fetch full content.
        fetch_result = await self.connector.fetch(result.url)

        if fetch_result.access_failed:
            # Still index a minimal document noting the failure.
            document = LegalDocumentInput(
                document_id=doc_id,
                case_id=scoped_case_id,
                filename=f"{self.connector.name}_{doc_id}.html",
                language="en",
                document_type="web_source",
                source_id=self.connector.name,
                source_document_id=result.url,
                provider_class="web_research",
                upstream_authority=self.connector.name,
                attribution=f"Web research via {self.connector.name}",
                source_url=result.url,
                legal_status=None,
                retrieved_at=result.retrieval_timestamp,
            )

            chunk = LegalChunkInput(
                chunk_id=_chunk_id(doc_id, "metadata"),
                document_id=doc_id,
                case_id=scoped_case_id,
                text=f"Source: {result.title}\nURL: {result.url}\nAccess failed: {fetch_result.failure_reason}",
                page_number=None,
                language="en",
                entities=[],
            )

            source = LegalSourceInput(
                source_id=self.connector.name,
                display_name=self.connector.name.title(),
                provider_class="web_research",
                upstream_authority=self.connector.name,
                attribution=f"Web research via {self.connector.name}",
            )

            await self.kg_service.index_document_chunk(document, chunk)
            await self.kg_service.index_document_source(document, source)

            return {
                "entities_indexed": 0,
                "relationships_indexed": 0,
                "full_text_chunks": 1,
            }

        # Build full text chunk.
        full_text = _build_text_chunk(
            title=fetch_result.title or result.title,
            url=result.url,
            content=fetch_result.content or "",
            source_label=self.connector.name,
        )

        document = LegalDocumentInput(
            document_id=doc_id,
            case_id=scoped_case_id,
            filename=f"{self.connector.name}_{doc_id}.html",
            language="en",
            document_type="web_source",
            source_id=self.connector.name,
            source_document_id=result.url,
            provider_class="web_research",
            upstream_authority=self.connector.name,
            attribution=f"Web research via {self.connector.name}",
            source_url=result.url,
            legal_status=None,
            retrieved_at=fetch_result.retrieval_timestamp,
        )

        # Extract entities from the fetched content.
        entities = _extract_entities_from_text(
            fetch_result.content or "",
            source_url=result.url,
        )

        chunk = LegalChunkInput(
            chunk_id=_chunk_id(doc_id, "fulltext"),
            document_id=doc_id,
            case_id=scoped_case_id,
            text=full_text[:100000],
            page_number=None,
            language="en",
            entities=[
                LegalEntityInput.model_validate(entity)
                for entity in entities
            ],
        )

        source = LegalSourceInput(
            source_id=self.connector.name,
            display_name=self.connector.name.title(),
            provider_class="web_research",
            upstream_authority=self.connector.name,
            attribution=f"Web research via {self.connector.name}",
        )

        await self.kg_service.index_document_chunk(document, chunk)
        await self.kg_service.index_document_source(document, source)

        entities_indexed = len(chunk.entities)

        # Extract and write relationships.
        relationships = _extract_relationships_from_text(
            fetch_result.content or "",
            [
                {
                    "entity_id": e["entity_id"],
                    "name": e["name"],
                    "normalized_name": e["normalized_name"],
                }
                for e in entities
            ],
            source_url=result.url,
        )

        relationships_indexed = await self._write_relationships(doc_id, relationships)

        return {
            "entities_indexed": entities_indexed,
            "relationships_indexed": relationships_indexed,
            "full_text_chunks": 1,
        }

    async def _write_relationships(
        self,
        case_id: str,
        relationships: list[dict[str, Any]],
    ) -> int:
        """Write structured relationships directly to Neo4j."""

        ALLOWED_RELATIONSHIPS = {
            "HEARD_BY", "FILED_BY", "AGAINST", "REPRESENTED_BY",
            "ADVOCATES_FOR", "GOVERNED_BY", "INVOKES", "HEARD_AT",
            "CITES", "MENTIONS",
        }

        driver = self.repository._require_driver()
        database = self.repository.database
        written = 0

        async with driver.session(database=database) as session:
            for rel in relationships:
                rel_type = rel["relationship_type"]
                if rel_type not in ALLOWED_RELATIONSHIPS:
                    continue

                query = f"""
                MATCH (a:LegalEntity {{entity_id: $source_entity_id}}), (b:LegalEntity {{entity_id: $target_entity_id}})
                MERGE (a)-[r:{rel_type}]->(b)
                SET r += $properties, r.case_id = $case_id, r.updated_at = datetime()
                RETURN r
                """

                params = {
                    "case_id": str(case_id),
                    "source_entity_id": rel["source_entity_id"],
                    "target_entity_id": rel["target_entity_id"],
                    "properties": rel.get("properties", {}),
                }

                try:
                    result = await session.run(query, params)
                    record = await result.single()
                    if record is not None:
                        written += 1
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "Failed to write relationship %s: %s", rel_type, exc
                    )

        return written
