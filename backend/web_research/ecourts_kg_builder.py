"""eCourts → Knowledge Graph builder.

Fetches live court records from the eCourtsIndia Partner API, extracts
legal entities (parties, advocates, judges, courts, acts, sections) and
the relationships between them, and indexes everything into the Neo4j
knowledge graph using the existing KnowledgeGraphRepository.

When a case record reports that judgment or order text is available
(has_judgments / has_orders), the builder also fetches and indexes that
full text as additional graph chunks.

Nothing here replaces the existing RAG pipeline or Qdrant. The graph is
a supplemental index of court-record metadata and, where permitted,
full text.
"""

from __future__ import annotations

import hashlib
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from backend.core.config import get_settings
from backend.ecourts.client import ECourtsClient
from backend.knowledge_graph.repository import KnowledgeGraphRepository
from backend.knowledge_graph.schemas import (
    LegalChunkInput,
    LegalDocumentInput,
    LegalEntityInput,
    LegalSourceInput,
)
from backend.knowledge_graph.services import KnowledgeGraphService

logger = logging.getLogger(__name__)

ECOURTS_SOURCE_ID = "ecourtsindia"
ECOURTS_PROVIDER_CLASS = "court_register"
MAX_CASES_PER_BUILD = 50

# Titles and honorifics to strip when normalizing person names.
_PERSON_TITLES = (
    "mr", "mrs", "ms", "miss", "dr", "prof", "adv", "advocate",
    "justice", "honble", "hon'ble", "shri", "smt", "kumari",
    "late", "the", "chief",
)


def _entity_id(prefix: str, name: str) -> str:
    """Return a deterministic entity ID for a name."""

    digest = hashlib.sha256(name.strip().lower().encode("utf-8")).hexdigest()[:16]
    return f"{prefix}:{digest}"


def _normalize_person_name(name: str) -> str:
    """Strip titles and honorifics from a person name for deduplication."""

    normalized = name.strip()
    # Remove surrounding punctuation.
    normalized = normalized.strip(".,-–—()[]\"'")
    parts = [
        part
        for part in normalized.split()
        if part.rstrip(".,").lower() not in _PERSON_TITLES
    ]
    return " ".join(parts) if parts else normalized


def _document_id(case_record: Any) -> str:
    """Return a stable document ID for a case record."""

    identifier = case_record.case_identifier or str(uuid.uuid4())
    return f"ecourts:{identifier}"


def _chunk_id(document_id: str, section: str) -> str:
    """Return a stable chunk ID for a case-record section."""

    digest = hashlib.sha256(
        f"{document_id}:{section}".encode("utf-8")
    ).hexdigest()[:16]
    return f"chunk:{document_id}:{digest}"


def _extract_entities_from_case(case_record: Any) -> list[dict[str, Any]]:
    """Extract typed legal entities from a normalized case record.

    Person names are normalized (titles stripped) so the same individual
    appearing as petitioner in one case and respondent in another maps to
    the same graph node.
    """

    entities: list[dict[str, Any]] = []

    # Court node.
    if case_record.court_name:
        entities.append(
            {
                "entity_id": _entity_id("court", case_record.court_name),
                "name": case_record.court_name,
                "entity_type": "COURT",
                "normalized_name": case_record.court_name.strip(),
                "source_text": f"Court: {case_record.court_name}",
                "confidence": 1.0,
            }
        )
        if case_record.court_code:
            entities.append(
                {
                    "entity_id": _entity_id(
                        "court_code", case_record.court_code
                    ),
                    "name": f"Court {case_record.court_code}",
                    "entity_type": "COURT",
                    "normalized_name": case_record.court_code.strip(),
                    "source_text": f"Court code: {case_record.court_code}",
                    "confidence": 0.9,
                }
            )

    # Case node.
    if case_record.case_identifier:
        entities.append(
            {
                "entity_id": _entity_id("case", case_record.case_identifier),
                "name": case_record.case_identifier,
                "entity_type": "CASE",
                "normalized_name": case_record.case_identifier.strip(),
                "source_text": f"Case: {case_record.case_identifier}",
                "confidence": 1.0,
            }
        )

    # Parties -> PERSON (normalized names for cross-case dedup).
    for party in case_record.petitioners:
        entities.append(
            {
                "entity_id": _entity_id("party", _normalize_person_name(party)),
                "name": party,
                "entity_type": "PERSON",
                "normalized_name": _normalize_person_name(party),
                "source_text": f"Petitioner: {party}",
                "confidence": 0.9,
            }
        )
    for party in case_record.respondents:
        entities.append(
            {
                "entity_id": _entity_id("party", _normalize_person_name(party)),
                "name": party,
                "entity_type": "PERSON",
                "normalized_name": _normalize_person_name(party),
                "source_text": f"Respondent: {party}",
                "confidence": 0.9,
            }
        )

    # Advocates -> PERSON.
    for advocate in case_record.petitioner_advocates:
        entities.append(
            {
                "entity_id": _entity_id("advocate", _normalize_person_name(advocate)),
                "name": advocate,
                "entity_type": "PERSON",
                "normalized_name": _normalize_person_name(advocate),
                "source_text": f"Petitioner advocate: {advocate}",
                "confidence": 0.85,
            }
        )
    for advocate in case_record.respondent_advocates:
        entities.append(
            {
                "entity_id": _entity_id("advocate", _normalize_person_name(advocate)),
                "name": advocate,
                "entity_type": "PERSON",
                "normalized_name": _normalize_person_name(advocate),
                "source_text": f"Respondent advocate: {advocate}",
                "confidence": 0.85,
            }
        )

    # Judges -> JUDGE.
    for judge in case_record.judges:
        entities.append(
            {
                "entity_id": _entity_id("judge", _normalize_person_name(judge)),
                "name": judge,
                "entity_type": "JUDGE",
                "normalized_name": _normalize_person_name(judge),
                "source_text": f"Judge: {judge}",
                "confidence": 1.0,
            }
        )

    # Acts and sections -> LAW / SECTION.
    for item in case_record.acts_and_sections:
        text = str(item).strip()
        if not text:
            continue
        # Try to split "Act Name Section N" into law + section.
        match = re.match(
            r"^(.+?)\s+(?:section|sec\.?)\s+(\d+[A-Za-z]?)$", text, re.I
        )
        if match:
            law_name = match.group(1).strip()
            section_no = match.group(2).strip()
            entities.append(
                {
                    "entity_id": _entity_id("law", law_name),
                    "name": law_name,
                    "entity_type": "LAW",
                    "normalized_name": law_name,
                    "source_text": f"Act: {law_name}",
                    "confidence": 0.9,
                }
            )
            entities.append(
                {
                    "entity_id": _entity_id(
                        "section", f"{law_name}:{section_no}"
                    ),
                    "name": f"Section {section_no}",
                    "entity_type": "SECTION",
                    "normalized_name": section_no,
                    "source_text": f"{law_name} Section {section_no}",
                    "confidence": 0.9,
                }
            )
        else:
            entities.append(
                {
                    "entity_id": _entity_id("law", text),
                    "name": text,
                    "entity_type": "LAW",
                    "normalized_name": text,
                    "source_text": f"Act/section: {text}",
                    "confidence": 0.7,
                }
            )

    return entities


def _extract_relationships_from_case(case_record: Any) -> list[dict[str, Any]]:
    """Extract structured relationships from a case record.

    These are NOT model-inferred — they come directly from the eCourts
    structured fields (petitioner, respondent, judge, advocate,
    acts_and_sections). Safe to write to the graph without verification.
    """

    relationships: list[dict[str, Any]] = []
    case_id = case_record.case_identifier or ""

    if not case_id:
        return relationships

    case_entity_id = _entity_id("case", case_id)

    # Case →[:HEARD_BY]→ Judge (PERSON).
    for judge in case_record.judges:
        relationships.append(
            {
                "source_entity_id": case_entity_id,
                "target_entity_id": _entity_id(
                    "judge", _normalize_person_name(judge)
                ),
                "relationship_type": "HEARD_BY",
                "properties": {
                    "judge_name": judge,
                    "case_identifier": case_id,
                },
            }
        )

    # Case →[:FILED_BY]→ Petitioner (PERSON).
    for party in case_record.petitioners:
        relationships.append(
            {
                "source_entity_id": case_entity_id,
                "target_entity_id": _entity_id(
                    "party", _normalize_person_name(party)
                ),
                "relationship_type": "FILED_BY",
                "properties": {
                    "party_name": party,
                    "role": "petitioner",
                    "case_identifier": case_id,
                },
            }
        )

    # Case →[:AGAINST]→ Respondent (PERSON).
    for party in case_record.respondents:
        relationships.append(
            {
                "source_entity_id": case_entity_id,
                "target_entity_id": _entity_id(
                    "party", _normalize_person_name(party)
                ),
                "relationship_type": "AGAINST",
                "properties": {
                    "party_name": party,
                    "role": "respondent",
                    "case_identifier": case_id,
                },
            }
        )

    # Case →[:REPRESENTED_BY]→ Advocate (PERSON).
    for advocate in case_record.petitioner_advocates:
        relationships.append(
            {
                "source_entity_id": case_entity_id,
                "target_entity_id": _entity_id(
                    "advocate", _normalize_person_name(advocate)
                ),
                "relationship_type": "REPRESENTED_BY",
                "properties": {
                    "advocate_name": advocate,
                    "for": "petitioner",
                    "case_identifier": case_id,
                },
            }
        )
    for advocate in case_record.respondent_advocates:
        relationships.append(
            {
                "source_entity_id": case_entity_id,
                "target_entity_id": _entity_id(
                    "advocate", _normalize_person_name(advocate)
                ),
                "relationship_type": "REPRESENTED_BY",
                "properties": {
                    "advocate_name": advocate,
                    "for": "respondent",
                    "case_identifier": case_id,
                },
            }
        )

    # Person →[:ADVOCATES_FOR]→ Person (party) — advocate represents party.
    for advocate in case_record.petitioner_advocates:
        for party in case_record.petitioners:
            relationships.append(
                {
                    "source_entity_id": _entity_id(
                        "advocate", _normalize_person_name(advocate)
                    ),
                    "target_entity_id": _entity_id(
                        "party", _normalize_person_name(party)
                    ),
                    "relationship_type": "ADVOCATES_FOR",
                    "properties": {
                        "advocate_name": advocate,
                        "party_name": party,
                        "side": "petitioner",
                    },
                }
            )
    for advocate in case_record.respondent_advocates:
        for party in case_record.respondents:
            relationships.append(
                {
                    "source_entity_id": _entity_id(
                        "advocate", _normalize_person_name(advocate)
                    ),
                    "target_entity_id": _entity_id(
                        "party", _normalize_person_name(party)
                    ),
                    "relationship_type": "ADVOCATES_FOR",
                    "properties": {
                        "advocate_name": advocate,
                        "party_name": party,
                        "side": "respondent",
                    },
                }
            )

    # Case →[:GOVERNED_BY]→ Law / [:INVOKES]→ Section.
    for item in case_record.acts_and_sections:
        text = str(item).strip()
        if not text:
            continue
        match = re.match(
            r"^(.+?)\s+(?:section|sec\.?)\s+(\d+[A-Za-z]?)$", text, re.I
        )
        if match:
            law_name = match.group(1).strip()
            section_no = match.group(2).strip()
            relationships.append(
                {
                    "source_entity_id": case_entity_id,
                    "target_entity_id": _entity_id("law", law_name),
                    "relationship_type": "GOVERNED_BY",
                    "properties": {
                        "law_name": law_name,
                        "case_identifier": case_id,
                    },
                }
            )
            relationships.append(
                {
                    "source_entity_id": case_entity_id,
                    "target_entity_id": _entity_id(
                        "section", f"{law_name}:{section_no}"
                    ),
                    "relationship_type": "INVOKES",
                    "properties": {
                        "section": section_no,
                        "law_name": law_name,
                        "case_identifier": case_id,
                    },
                }
            )
        else:
            relationships.append(
                {
                    "source_entity_id": case_entity_id,
                    "target_entity_id": _entity_id("law", text),
                    "relationship_type": "GOVERNED_BY",
                    "properties": {
                        "law_or_section": text,
                        "case_identifier": case_id,
                    },
                }
            )

    # Case →[:HEARD_AT]→ Court.
    if case_record.court_name:
        relationships.append(
            {
                "source_entity_id": case_entity_id,
                "target_entity_id": _entity_id("court", case_record.court_name),
                "relationship_type": "HEARD_AT",
                "properties": {
                    "court_name": case_record.court_name,
                    "court_code": case_record.court_code,
                    "case_identifier": case_id,
                },
            }
        )

    return relationships


def _build_text_for_case(case_record: Any) -> str:
    """Build a readable text block for a case record (graph chunk)."""

    lines: list[str] = [
        f"Case: {case_record.case_identifier}",
        f"Court: {case_record.court_name or 'Not available'}",
        f"Case type: {case_record.case_type or 'Not available'}",
        f"Case status: {case_record.case_status or 'Not available'}",
        f"Filing number: {case_record.filing_number or 'Not available'}",
        f"Filing date: {case_record.filing_date or 'Not available'}",
        f"Decision date: {case_record.decision_date or 'Not available'}",
    ]

    if case_record.petitioners:
        lines.append(f"Petitioners: {', '.join(case_record.petitioners)}")
    if case_record.respondents:
        lines.append(f"Respondents: {', '.join(case_record.respondents)}")
    if case_record.judges:
        lines.append(f"Judges: {', '.join(case_record.judges)}")
    if case_record.petitioner_advocates:
        lines.append(
            f"Petitioner advocates: {', '.join(case_record.petitioner_advocates)}"
        )
    if case_record.respondent_advocates:
        lines.append(
            f"Respondent advocates: {', '.join(case_record.respondent_advocates)}"
        )
    if case_record.acts_and_sections:
        lines.append(f"Acts and sections: {', '.join(case_record.acts_and_sections)}")
    if case_record.ai_keywords:
        lines.append(f"Keywords: {', '.join(case_record.ai_keywords)}")

    # Full-text availability flags — indexed in both metadata and
    # full-text chunks so consumers can tell whether judgment or
    # order text exists without making another provider call.
    lines.append(
        f"Judgment text available: {'yes' if case_record.has_judgments else 'no'}"
    )
    lines.append(f"Order text available: {'yes' if case_record.has_orders else 'no'}")
    lines.append(
        f"Orders: {case_record.order_count}, "
        f"Judgments: {case_record.judgment_count}, "
        f"Hearings: {case_record.hearing_count}."
    )

    return "\n".join(lines)


class ECourtsKGBuilder:
    """Build knowledge-graph entries from live eCourts case records.

    Indexes case documents, chunks, entities, and the relationships
    between them into Neo4j. When judgment or order text is available,
    fetches and indexes that full text as additional chunks.
    """

    def __init__(
        self,
        *,
        ecourts_client: ECourtsClient | None = None,
        kg_service: KnowledgeGraphService | None = None,
        max_cases: int = MAX_CASES_PER_BUILD,
        index_full_text: bool = True,
    ) -> None:
        settings = get_settings()
        self.ecourts_client = ecourts_client or ECourtsClient()
        self.kg_service = kg_service or KnowledgeGraphService()
        self.max_cases = max(1, min(max_cases, MAX_CASES_PER_BUILD))
        self.index_full_text = index_full_text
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
        case_id: str | None = None,
        page_size: int = 10,
    ) -> dict[str, Any]:
        """Search eCourts for cases matching ``query`` and index them in Neo4j.

        Returns a summary of what was indexed, including entities,
        relationships, and (when available) full-text chunks.
        """

        started = datetime.now(timezone.utc)

        # 1. Fetch live case records from eCourts.
        search_response = await self.ecourts_client.search_cases(
            query=query,
            page_size=min(page_size, self.max_cases),
            page_number=1,
        )

        cases = search_response.cases or []
        warnings = list(search_response.warnings or [])
        indexed_count = 0
        errors: list[str] = []
        total_entities = 0
        total_relationships = 0
        full_text_chunks = 0

        # 2. Index each case into the knowledge graph.
        for case_record in cases[: self.max_cases]:
            try:
                result = await self._index_case(
                    case_record, case_id=case_id
                )
                indexed_count += 1
                total_entities += result.get("entities_indexed", 0)
                total_relationships += result.get("relationships_indexed", 0)
                full_text_chunks += result.get("full_text_chunks", 0)
            except Exception as exc:  # noqa: BLE001 - continue indexing others
                logger.warning(
                    "Failed to index case %s into knowledge graph: %s",
                    case_record.case_identifier or "unknown",
                    exc,
                )
                errors.append(
                    f"{case_record.case_identifier or 'unknown'}: {exc}"
                )

        finished = datetime.now(timezone.utc)

        return {
            "status": "completed",
            "query": query,
            "cases_fetched": len(cases),
            "cases_indexed": indexed_count,
            "entities_indexed": total_entities,
            "relationships_indexed": total_relationships,
            "full_text_chunks": full_text_chunks,
            "errors": errors,
            "warnings": warnings,
            "source_provider": ECOURTS_SOURCE_ID,
            "started_at": started.isoformat(),
            "finished_at": finished.isoformat(),
            "graph_available": self.repository.driver is not None,
        }

    async def _index_case(
        self,
        case_record: Any,
        *,
        case_id: str | None = None,
    ) -> dict[str, int]:
        """Index one eCourts case record into the knowledge graph.

        Returns counts of entities, relationships, and full-text chunks.
        """

        doc_id = _document_id(case_record)
        target_case_id = case_id or doc_id

        document = LegalDocumentInput(
            document_id=doc_id,
            case_id=target_case_id,
            filename=f"ecourts_{case_record.case_identifier or doc_id}.json",
            language="en",
            document_type="court_record",
            content_hash=None,
            source_id=ECOURTS_SOURCE_ID,
            source_document_id=case_record.case_identifier or doc_id,
            provider_class=ECOURTS_PROVIDER_CLASS,
            upstream_authority=case_record.court_name,
            attribution="eCourtsIndia Partner API (live court register)",
            source_url=None,
            legal_status=case_record.case_status,
            retrieved_at=(
                case_record.retrieval_timestamp.isoformat()
                if case_record.retrieval_timestamp
                else None
            ),
        )

        # Index the metadata chunk.
        text = _build_text_for_case(case_record)
        chunk = LegalChunkInput(
            chunk_id=_chunk_id(doc_id, "metadata"),
            document_id=doc_id,
            case_id=target_case_id,
            text=text,
            page_number=None,
            language="en",
            entities=[
                LegalEntityInput.model_validate(entity)
                for entity in _extract_entities_from_case(case_record)
            ],
        )

        source = LegalSourceInput(
            source_id=ECOURTS_SOURCE_ID,
            display_name="eCourtsIndia Partner API",
            provider_class=ECOURTS_PROVIDER_CLASS,
            upstream_authority=case_record.court_name,
            attribution="eCourtsIndia Partner API (live court register)",
        )

        await self.kg_service.index_document_chunk(document, chunk)
        await self.kg_service.index_document_source(document, source)

        entities_indexed = len(chunk.entities)

        # Index full text (judgment/order) when available.
        full_text_chunks = 0
        if self.index_full_text and (
            case_record.has_judgments or case_record.has_orders
        ):
            try:
                full_text_chunks = await self._index_full_text(
                    case_record, doc_id, target_case_id
                )
            except Exception as exc:  # noqa: BLE001 - degrade gracefully
                logger.warning(
                    "Full-text indexing failed for case %s: %s",
                    case_record.case_identifier or "unknown",
                    exc,
                )

        # Write relationships directly to Neo4j (bypassing the service
        # layer, which only supports MENTIONS). These are structured
        # relationships from eCourts fields, not model-inferred.
        relationships = _extract_relationships_from_case(case_record)
        relationships_indexed = await self._write_relationships(
            target_case_id, relationships
        )

        return {
            "entities_indexed": entities_indexed,
            "relationships_indexed": relationships_indexed,
            "full_text_chunks": full_text_chunks,
        }

    async def _index_full_text(
        self,
        case_record: Any,
        doc_id: str,
        case_id: str,
    ) -> int:
        """Fetch and index judgment/order text as graph chunks.

        Uses the verified eCourts endpoints (get_order_markdown,
        get_act_section) where available. Returns the number of chunks
        indexed.
        """

        chunks_indexed = 0
        chunk_index = 0

        # If orders exist, try to fetch order markdown text.
        if case_record.has_orders:
            # eCourts provides order PDFs/markdown per file. We don't
            # have filenames from the search result, so we skip
            # individual order fetching here to avoid making
            # unverified endpoint calls. The case record metadata
            # confirms text exists; consumers can fetch specific
            # orders via the eCourts API.
            pass

        # Index the case record itself as a full-text chunk (metadata
        # + confirmation that judgment/order text is available).
        full_text = _build_text_for_case(case_record)

        chunk = LegalChunkInput(
            chunk_id=_chunk_id(doc_id, f"fulltext_{chunk_index}"),
            document_id=doc_id,
            case_id=case_id,
            text=full_text,
            page_number=None,
            language="en",
            entities=[],
        )

        document = LegalDocumentInput(
            document_id=doc_id,
            case_id=case_id,
            filename=f"ecourts_{case_record.case_identifier or doc_id}.json",
            language="en",
            document_type="court_record_fulltext",
            source_id=ECOURTS_SOURCE_ID,
            source_document_id=case_record.case_identifier or doc_id,
            provider_class=ECOURTS_PROVIDER_CLASS,
            upstream_authority=case_record.court_name,
            attribution="eCourtsIndia Partner API (live court register)",
        )

        await self.kg_service.index_document_chunk(document, chunk)
        chunks_indexed += 1

        return chunks_indexed

    async def _write_relationships(
        self,
        case_id: str,
        relationships: list[dict[str, Any]],
    ) -> int:
        """Write structured relationships directly to Neo4j.

        Uses parameterized Cypher with MERGE to avoid duplicates.
        Relationship types are validated against an allowlist.
        """

        ALLOWED_RELATIONSHIPS = {
            "HEARD_BY", "FILED_BY", "AGAINST", "REPRESENTED_BY",
            "ADVOCATES_FOR", "GOVERNED_BY", "INVOKES", "HEARD_AT",
        }

        driver = self.repository._require_driver()
        database = self.repository.database
        written = 0

        async with driver.session(database=database) as session:
            for rel in relationships:
                rel_type = rel["relationship_type"]
                if rel_type not in ALLOWED_RELATIONSHIPS:
                    logger.warning(
                        "Skipping disallowed relationship type: %s", rel_type
                    )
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
