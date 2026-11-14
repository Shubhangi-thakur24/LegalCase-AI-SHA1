
from typing import LiteralString


from backend.core.config import get_settings
from backend.knowledge_graph.connection import get_neo4j_driver
from backend.knowledge_graph.schemas import (
    LegalChunkInput,
    LegalDocumentInput,
    LegalEntityInput,
    LegalSourceInput,
)


CONSTRAINTS: list[LiteralString] = [
    """
    CREATE CONSTRAINT legal_document_id IF NOT EXISTS
    FOR (d:LegalDocument)
    REQUIRE d.document_id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT legal_chunk_id IF NOT EXISTS
    FOR (c:LegalChunk)
    REQUIRE c.chunk_id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT legal_entity_id IF NOT EXISTS
    FOR (e:LegalEntity)
    REQUIRE e.entity_id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT legal_source_id IF NOT EXISTS
    FOR (s:LegalSource)
    REQUIRE s.source_id IS UNIQUE
    """,
]


class KnowledgeGraphRepository:
    def __init__(self):
        self.driver = get_neo4j_driver()
        self.database = getattr(get_settings(), "neo4j_database", "neo4j")

    async def ensure_constraints(self) -> None:
        async with self.driver.session(
            database=self.database
        ) as session:
            for query in CONSTRAINTS:
                result = await session.run(query)
                await result.consume()

    async def upsert_document(
        self, document: LegalDocumentInput
    ) -> None:
        query = """
        MERGE (d:LegalDocument {document_id: $document_id})
        ON CREATE SET
            d.case_id = $case_id,
            d.filename = $filename,
            d.language = $language
        WITH d
        WHERE d.case_id = $case_id
        SET d.filename = $filename,
            d.language = $language,
            d.source_id = $source_id,
            d.source_document_id = $source_document_id,
            d.provider_class = $provider_class,
            d.upstream_authority = $upstream_authority,
            d.attribution = $attribution,
            d.source_url = $source_url,
            d.legal_status = $legal_status,
            d.retrieved_at = $retrieved_at
        RETURN d.document_id AS document_id
        """

        async with self.driver.session(
            database=self.database
        ) as session:
            result = await session.run(
                query, document.model_dump()
            )
            record = await result.single()

            if record is None:
                raise ValueError(
                    "Document ID already belongs to another case."
                )

    async def upsert_source(
        self,
        source: LegalSourceInput,
        document_id: str,
        case_id: str,
    ) -> None:
        """Record the source a document came from and link the two.

        The write is idempotent. A document that is imported again from
        the same source keeps one link, and a document that arrives
        without a source leaves the graph as it was.
        """

        query = """
        MATCH (d:LegalDocument {document_id: $document_id})
        WHERE d.case_id = $case_id
        MERGE (s:LegalSource {source_id: $source_id})
        SET s.display_name = $display_name,
            s.provider_class = $provider_class,
            s.upstream_authority = $upstream_authority,
            s.attribution = $attribution
        MERGE (d)-[:FROM_SOURCE]->(s)
        RETURN s.source_id AS source_id
        """

        params = {
            "document_id": document_id,
            "case_id": case_id,
            **source.model_dump(),
        }

        async with self.driver.session(
            database=self.database
        ) as session:
            result = await session.run(query, params)
            record = await result.single()

            if record is None:
                raise ValueError(
                    "Document not found for the specified case."
                )

    async def upsert_chunk(
        self, chunk: LegalChunkInput
    ) -> None:
        query = """
        MATCH (d:LegalDocument {document_id: $document_id})
        WHERE d.case_id = $case_id
        MERGE (c:LegalChunk {chunk_id: $chunk_id})
        ON CREATE SET
            c.case_id = $case_id,
            c.document_id = $document_id,
            c.text = $text
        WITH d, c
        WHERE c.case_id = $case_id
          AND c.document_id = $document_id
        SET c.text = $text
        MERGE (d)-[:HAS_CHUNK]->(c)
        RETURN c.chunk_id AS chunk_id
        """

        params = {
            "document_id": chunk.document_id,
            "case_id": chunk.case_id,
            "chunk_id": chunk.chunk_id,
            "text": chunk.text,
        }

        async with self.driver.session(
            database=self.database
        ) as session:
            result = await session.run(query, params)
            record = await result.single()

            if record is None:
                raise ValueError(
                    "Document or chunk identity mismatch."
                )

    async def upsert_entity_and_link(
        self,
        chunk_id: str,
        case_id: str,
        entity: LegalEntityInput,
    ) -> None:
        query = """
        MATCH (c:LegalChunk {chunk_id: $chunk_id})
        WHERE c.case_id = $case_id
        MERGE (e:LegalEntity {entity_id: $entity_id})
        SET e.name = $name,
            e.entity_type = $entity_type,
            e.language = $language
        MERGE (c)-[:MENTIONS]->(e)
        RETURN e.entity_id AS entity_id
        """

        params = {
            "chunk_id": chunk_id,
            "case_id": case_id,
            **entity.model_dump(),
        }

        async with self.driver.session(
            database=self.database
        ) as session:
            result = await session.run(query, params)
            record = await result.single()

            if record is None:
                raise ValueError(
                    "Chunk not found for the specified case."
                )
