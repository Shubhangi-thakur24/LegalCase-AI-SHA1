import logging
from typing import Any, LiteralString

from backend.core.config import get_settings
from backend.knowledge_graph.connection import get_neo4j_driver
from backend.knowledge_graph.schemas import (
    LegalChunkInput,
    LegalDocumentInput,
    LegalEntityInput,
    LegalSourceInput,
)

logger = logging.getLogger(__name__)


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
    """
    CREATE INDEX legal_document_case_id IF NOT EXISTS
    FOR (d:LegalDocument) ON (d.case_id)
    """,
    """
    CREATE INDEX legal_chunk_case_id IF NOT EXISTS
    FOR (c:LegalChunk) ON (c.case_id)
    """,
    """
    CREATE INDEX legal_entity_case_id IF NOT EXISTS
    FOR (e:LegalEntity) ON (e.case_id)
    """,
    """
    CREATE INDEX legal_entity_type IF NOT EXISTS
    FOR (e:LegalEntity) ON (e.entity_type)
    """,
    """
    CREATE INDEX legal_entity_name IF NOT EXISTS
    FOR (e:LegalEntity) ON (e.name)
    """,
    """
    CREATE INDEX landmark_precedent_court IF NOT EXISTS
    FOR (p:LandmarkPrecedent) ON (p.court)
    """,
    """
    CREATE INDEX section_act_id IF NOT EXISTS
    FOR (sec:Section) ON (sec.act_id)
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

    async def delete_case_material(self, case_ids: list[str], document_ids: list[str]) -> None:
        if not case_ids and not document_ids:
            return
        async with self._require_driver().session(database=self.database) as session:
            result = await session.run(
                "MATCH (n) WHERE n.case_id IN $case_ids OR n.document_id IN $document_ids "
                "OR n.source_document_id IN $document_ids DETACH DELETE n",
                case_ids=case_ids,
                document_ids=document_ids,
            )
            await result.consume()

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
        MERGE (e:LegalEntity {entity_id: $entity_id})
        ON CREATE SET e.name = $name,
                      e.normalized_name = $normalized_name,
                      e.entity_type = $entity_type,
                      e.language = $language,
                      e.case_id = $case_id,
                      e.created_at = datetime()
        SET e.updated_at = datetime()
        MERGE (c)-[r:MENTIONS]->(e)
        SET r.source_text = $source_text,
            r.page_number = $page_number,
            r.block_id = $block_id,
            r.confidence = $confidence,
            r.case_id = $case_id,
            r.document_id = c.document_id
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

    async def upsert_case(
        self,
        case_id: str,
        title: str,
        security_level: str = "PRIVATE",
        language: str = "en",
    ) -> None:
        """Create or update a Case node with metadata."""
        query = """
        MERGE (c:Case {case_id: $case_id})
        SET c.title = $title,
            c.security_level = $security_level,
            c.language = $language,
            c.updated_at = datetime()
        RETURN c.case_id AS case_id
        """
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            await session.run(query, {
                "case_id": case_id,
                "title": title,
                "security_level": security_level,
                "language": language,
            })

    ALLOWED_RELATIONSHIPS = {
        "HEARD_BY", "FILED_BY", "AGAINST", "REPRESENTED_BY",
        "ADVOCATES_FOR", "GOVERNED_BY", "INVOKES", "INVOKES_SECTION",
        "HEARD_AT", "CITES", "CITES_PRECEDENT", "PART_OF_ACT", "OVERRULES",
        "AFFIRMS", "PRECEDENT_OVERLAP", "MENTIONS",
    }

    async def upsert_relationship(
        self,
        case_id: str,
        source_entity_id: str,
        target_entity_id: str,
        relationship_type: str,
        properties: dict[str, Any] | None = None,
        source_document_id: str | None = None,
        source_chunk_id: str | None = None,
    ) -> bool:
        """Write structured legal relationship with full source traceability."""
        if relationship_type not in self.ALLOWED_RELATIONSHIPS:
            logger.warning("Disallowed relationship type: %s", relationship_type)
            return False

        props = dict(properties or {})
        if source_document_id:
            props["source_document_id"] = source_document_id
        if source_chunk_id:
            props["source_chunk_id"] = source_chunk_id
        props["case_id"] = case_id

        query = f"""
        MATCH (a:LegalEntity {{entity_id: $source_id}}), (b:LegalEntity {{entity_id: $target_id}})
        MERGE (a)-[r:{relationship_type}]->(b)
        SET r += $properties, r.case_id = $case_id, r.updated_at = datetime()
        RETURN count(r) AS rel_count
        """
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            result = await session.run(query, {
                "source_id": source_entity_id,
                "target_id": target_entity_id,
                "properties": props,
                "case_id": case_id,
            })
            record = await result.single()
            return bool(record and record["rel_count"] > 0)

    async def get_relationship_traceability(
        self,
        case_id: str,
        entity_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve legal relationships with verifiable links to their source documents and passages."""
        query = """
        MATCH (d:LegalDocument {case_id: $case_id})-[:HAS_CHUNK]->(c:LegalChunk)-[r:MENTIONS]->(e:LegalEntity)
        WHERE ($entity_id IS NULL OR e.entity_id = $entity_id)
        RETURN e.entity_id AS entity_id,
               e.name AS entity_name,
               e.entity_type AS entity_type,
               d.document_id AS document_id,
               d.filename AS filename,
               c.chunk_id AS chunk_id,
               r.source_text AS source_text,
               r.page_number AS page_number,
               r.confidence AS confidence,
               'MENTIONS' AS relationship_type
        ORDER BY d.document_id, c.page_number
        LIMIT 200
        """
        driver = self._require_driver()
        async with driver.session(database=self.database) as session:
            result = await session.run(query, {
                "case_id": case_id,
                "entity_id": entity_id,
            })
            return [dict(rec) async for rec in result]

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
        """Return nodes and edges representing the complete case knowledge graph."""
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
                # 1. Fetch document chunks and mentioned entities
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

                # 2. Fetch structured relationships among case entities
                rel_statement = """
                MATCH (a:LegalEntity)-[r]->(b:LegalEntity)
                WHERE r.case_id = $case_id
                RETURN a.entity_id AS src_id, a.name AS src_name, a.entity_type AS src_type,
                       type(r) AS rel_type,
                       b.entity_id AS tgt_id, b.name AS tgt_name, b.entity_type AS tgt_type
                LIMIT $limit
                """
                rel_result = await session.run(rel_statement, {"case_id": case_id, "limit": limit})
                async for rec in rel_result:
                    src_id = rec["src_id"]
                    tgt_id = rec["tgt_id"]
                    if src_id not in nodes:
                        nodes[src_id] = {"id": src_id, "label": rec["src_name"] or src_id, "type": rec["src_type"]}
                    if tgt_id not in nodes:
                        nodes[tgt_id] = {"id": tgt_id, "label": rec["tgt_name"] or tgt_id, "type": rec["tgt_type"]}
                    links.append({"source": src_id, "target": tgt_id, "type": rec["rel_type"]})

                # 3. Fetch Case node and Precedent/Statute bridges
                case_bridge_stmt = """
                MATCH (c:Case {case_id: $case_id})
                OPTIONAL MATCH (c)-[:CITES_PRECEDENT]->(p:LandmarkPrecedent)
                OPTIONAL MATCH (c)-[:INVOKES_SECTION]->(sec:Section)-[:PART_OF_ACT]->(s:Statute)
                RETURN c.title AS case_title,
                       collect(DISTINCT p) AS precedents,
                       collect(DISTINCT sec) AS sections,
                       collect(DISTINCT s) AS statutes
                """
                bridge_result = await session.run(case_bridge_stmt, {"case_id": case_id})
                bridge_rec = await bridge_result.single()
                if bridge_rec and bridge_rec["case_title"] is not None:
                    case_node_id = f"case:{case_id}"
                    nodes[case_node_id] = {"id": case_node_id, "label": bridge_rec["case_title"] or f"Case {case_id}", "type": "Case"}
                    for p in bridge_rec["precedents"]:
                        pid = f"precedent:{p['citation']}"
                        nodes[pid] = {"id": pid, "label": p["citation"], "type": "Precedent"}
                        links.append({"source": case_node_id, "target": pid, "type": "CITES_PRECEDENT"})
                    for sec in bridge_rec["sections"]:
                        sid = f"section:{sec['section_id']}"
                        nodes[sid] = {"id": sid, "label": sec.get("section_number", sid), "type": "Section"}
                        links.append({"source": case_node_id, "target": sid, "type": "INVOKES_SECTION"})
                    for s in bridge_rec["statutes"]:
                        aid = f"statute:{s['act_id']}"
                        nodes[aid] = {"id": aid, "label": s.get("title_en", aid), "type": "Statute"}
        except Exception as exc:
            logger.exception("Failed to query case subgraph for case %s: %s", case_id, exc)
            raise RuntimeError(f"Failed to query case subgraph: {exc}") from exc

        return {"nodes": list(nodes.values()), "links": links}

