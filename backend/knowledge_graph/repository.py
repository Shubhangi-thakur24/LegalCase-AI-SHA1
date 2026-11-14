from typing import Any, LiteralString

from backend.core.config import get_settings
from backend.knowledge_graph.connection import get_neo4j_driver
from backend.knowledge_graph.schemas import (
    LegalChunkInput,
    LegalDocumentInput,
    LegalEntityInput,
    LegalSourceInput,
)


CONSTRAINTS: tuple[LiteralString, ...] = (
    """
    CREATE CONSTRAINT legal_document_id IF NOT EXISTS
    FOR (d:LegalDocument) REQUIRE d.document_id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT legal_chunk_id IF NOT EXISTS
    FOR (c:LegalChunk) REQUIRE c.chunk_id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT legal_entity_id IF NOT EXISTS
    FOR (e:LegalEntity) REQUIRE e.entity_id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT legal_source_id IF NOT EXISTS
    FOR (s:LegalSource) REQUIRE s.source_id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT case_id IF NOT EXISTS
    FOR (c:Case) REQUIRE c.case_id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT precedent_citation IF NOT EXISTS
    FOR (p:LandmarkPrecedent) REQUIRE p.citation IS UNIQUE
    """,
    """
    CREATE CONSTRAINT statute_act_id IF NOT EXISTS
    FOR (s:Statute) REQUIRE s.act_id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT section_id IF NOT EXISTS
    FOR (sec:Section) REQUIRE sec.section_id IS UNIQUE
    """,
)


class KnowledgeGraphRepository:
    """Persistence layer for graph data; no API authorization belongs here."""

    def __init__(self) -> None:
        self.driver = get_neo4j_driver()
        self.database = getattr(get_settings(), "neo4j_database", "neo4j")

    def _require_driver(self):
        if self.driver is None:
            raise RuntimeError(
                "Neo4j is not configured. Configure NEO4J_URI, "
                "NEO4J_USERNAME, and NEO4J_PASSWORD (or the approved auth token)."
            )
        return self.driver

    async def ensure_constraints(self) -> None:
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            for query in CONSTRAINTS:
                result = await session.run(query)
                await result.consume()

    async def upsert_document(self, document: LegalDocumentInput) -> None:
        query = """
        MERGE (d:LegalDocument {document_id: $document_id})
        ON CREATE SET d.case_id = $case_id
        WITH d
        WHERE d.case_id = $case_id
        SET d.filename = $filename,
            d.language = $language,
            d.document_type = $document_type,
            d.content_hash = $content_hash,
            d.source_id = $source_id,
            d.source_document_id = $source_document_id,
            d.provider_class = $provider_class,
            d.upstream_authority = $upstream_authority,
            d.attribution = $attribution,
            d.source_url = $source_url,
            d.legal_status = $legal_status,
            d.retrieved_at = $retrieved_at,
            d.updated_at = datetime()
        RETURN d.document_id AS document_id
        """
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            result = await session.run(query, document.model_dump())
            record = await result.single()
            if record is None:
                raise ValueError("Document ID already belongs to another case.")

    async def upsert_source(
        self,
        source: LegalSourceInput,
        document_id: str,
        case_id: str,
    ) -> None:
        query = """
        MATCH (d:LegalDocument {document_id: $document_id, case_id: $case_id})
        MERGE (s:LegalSource {source_id: $source_id, case_id: $case_id})
        SET s.display_name = $display_name,
            s.provider_class = $provider_class,
            s.upstream_authority = $upstream_authority,
            s.attribution = $attribution,
            s.updated_at = datetime()
        MERGE (d)-[:FROM_SOURCE]->(s)
        RETURN s.source_id AS source_id
        """
        params = {
            "document_id": document_id,
            "case_id": case_id,
            **source.model_dump(),
        }
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            result = await session.run(query, params)
            if await result.single() is None:
                raise ValueError("Document not found for the specified case.")

    async def upsert_chunk(self, chunk: LegalChunkInput) -> None:
        query = """
        MATCH (d:LegalDocument {document_id: $document_id, case_id: $case_id})
        MERGE (c:LegalChunk {chunk_id: $chunk_id})
        ON CREATE SET c.case_id = $case_id, c.document_id = $document_id
        WITH d, c
        WHERE c.case_id = $case_id AND c.document_id = $document_id
        SET c.text = $text,
            c.page_number = $page_number,
            c.language = $language,
            c.bbox = $bbox,
            c.updated_at = datetime()
        MERGE (d)-[:HAS_CHUNK]->(c)
        RETURN c.chunk_id AS chunk_id
        """
        params = {
            "document_id": chunk.document_id,
            "case_id": chunk.case_id,
            "chunk_id": chunk.chunk_id,
            "text": chunk.text,
            "page_number": getattr(chunk, "page_number", None),
            "language": chunk.language,
            "bbox": chunk.bbox,
        }
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            result = await session.run(query, params)
            if await result.single() is None:
                raise ValueError("Document or chunk identity mismatch.")

    async def upsert_entity_and_link(
        self,
        chunk_id: str,
        case_id: str,
        entity: LegalEntityInput,
    ) -> None:
        query = """
        MATCH (c:LegalChunk {chunk_id: $chunk_id, case_id: $case_id})
        MERGE (e:LegalEntity {entity_id: $entity_id, case_id: $case_id})
        SET e.name = $name,
            e.normalized_name = $normalized_name,
            e.entity_type = $entity_type,
            e.language = $language,
            e.updated_at = datetime()
        MERGE (c)-[r:MENTIONS]->(e)
        SET r.source_text = $source_text,
            r.page_number = $page_number,
            r.block_id = $block_id,
            r.confidence = $confidence
        RETURN e.entity_id AS entity_id
        """
        params = {
            "chunk_id": chunk_id,
            "case_id": case_id,
            **entity.model_dump(),
        }
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            result = await session.run(query, params)
            if await result.single() is None:
                raise ValueError("Chunk not found for the specified case.")

    async def search_case_chunks(
        self,
        query: str,
        case_id: str,
        allowed_document_ids: set[str],
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Keyword search over graph-indexed chunks in authorized document scope."""
        terms = list(dict.fromkeys(
            term.casefold() for term in query.split()
            if len(term.strip()) >= 2
        ))[:12]
        if not terms or not allowed_document_ids:
            return []

        statement = """
        MATCH (d:LegalDocument)-[:HAS_CHUNK]->(c:LegalChunk)
        WHERE d.case_id = $case_id
          AND d.document_id IN $document_ids
          AND c.case_id = $case_id
          AND c.document_id = d.document_id
        OPTIONAL MATCH (c)-[:MENTIONS]->(e:LegalEntity)
        WITH d, c, collect(DISTINCT e) AS entities
        WITH d, c, entities,
             reduce(score = 0, term IN $terms |
                 score + CASE WHEN toLower(c.text) CONTAINS term THEN 1 ELSE 0 END
             ) AS text_matches,
             reduce(score = 0, term IN $terms |
                 score + CASE WHEN any(entity IN entities
                     WHERE entity IS NOT NULL
                       AND toLower(entity.name) CONTAINS term)
                 THEN 1 ELSE 0 END
             ) AS entity_matches
        WITH d, c, entities, text_matches + entity_matches AS match_count
        WHERE match_count > 0
        RETURN c.chunk_id AS chunk_id,
               d.document_id AS document_id,
               c.case_id AS case_id,
               c.text AS text,
               c.page_number AS page_number,
               c.language AS language,
               d.filename AS filename,
               [entity IN entities WHERE entity IS NOT NULL | entity.name]
                   AS linked_entities,
               match_count
        ORDER BY match_count DESC, c.chunk_id ASC
        LIMIT $top_k
        """
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            result = await session.run(
                statement,
                {
                    "case_id": case_id,
                    "document_ids": sorted(allowed_document_ids),
                    "terms": terms,
                    "top_k": max(1, min(int(top_k), 20)),
                },
            )
            return [dict(record) async for record in result]
    async def get_case_subgraph(
        self,
        case_id: str,
        limit: int = 100,
        allowed_document_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Return nodes and edges representing the case entity subgraph."""
        statement = """
        MATCH (d:LegalDocument {case_id: $case_id})-[:HAS_CHUNK]->(c:LegalChunk {case_id: $case_id})-[:MENTIONS]->(e:LegalEntity)
        WHERE c.document_id = d.document_id
          AND ($allowed_doc_ids IS NULL OR d.document_id IN $allowed_doc_ids)
        RETURN d.document_id AS doc_id, d.filename AS doc_name,
               c.chunk_id AS chunk_id,
               e.entity_id AS entity_id, e.name AS entity_name, e.entity_type AS entity_type
        LIMIT $limit
        """
        driver = self._require_driver()
        nodes: dict[str, dict[str, Any]] = {}
        links: list[dict[str, Any]] = []
        try:
            async with driver.session(database=self.database) as session:
                result = await session.run(
                    statement,
                    {
                        "case_id": case_id,
                        "limit": limit,
                        "allowed_doc_ids": allowed_document_ids,
                    },
                )
                async for rec in result:
                    doc_id = rec["doc_id"]
                    entity_id = rec["entity_id"]

                    nodes[doc_id] = {"id": doc_id, "label": rec["doc_name"] or doc_id, "type": "document"}
                    nodes[entity_id] = {"id": entity_id, "label": rec["entity_name"], "type": rec["entity_type"]}
                    links.append({"source": doc_id, "target": entity_id, "type": "MENTIONS"})
        except Exception as exc:
            logger.exception("Failed to query case subgraph for case %s: %s", case_id, exc)
            raise RuntimeError(f"Failed to query case subgraph: {exc}") from exc

        return {"nodes": list(nodes.values()), "links": links}

