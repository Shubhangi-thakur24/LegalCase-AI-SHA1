"""Opt-in integration check against real Qdrant and Neo4j services.

Run with LEGALCASE_RAG_KG_E2E=1 after configuring the local model cache,
Qdrant, and NEO4J_* settings. The test only writes a disposable synthetic case.
"""

from __future__ import annotations

import os
import asyncio
from uuid import UUID, uuid4

import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("LEGALCASE_RAG_KG_E2E") != "1",
    reason="Set LEGALCASE_RAG_KG_E2E=1 to run against real Qdrant and Neo4j services.",
)


class EvidenceEcho:
    def __init__(self) -> None:
        self.messages = []

    async def generate_with_messages(self, messages, **_kwargs):
        self.messages = messages
        user_message = next(message["content"] for message in messages if message["role"] == "user")
        assert "violet umbrella" in user_message
        return "The evidence record mentions a violet umbrella. [S1]"


@pytest.mark.asyncio
async def test_real_embedding_qdrant_hybrid_generation_and_neo4j_traversal():
    from backend.core.config import get_settings
    from backend.knowledge_graph.schemas import (
        LegalChunkInput,
        LegalDocumentInput,
        LegalEntityInput,
    )
    from backend.knowledge_graph.services import KnowledgeGraphService
    from backend.rag.embeddings.embedding_service import EmbeddingService
    from backend.rag.retrieval.hybrid_search import HybridSearch
    from backend.rag.retrieval.keyword_search import KeywordSearch
    from backend.rag.retrieval.retriever import Retriever
    from backend.rag.retrieval.semantic_search import SemanticSearch
    from backend.services.case_chat import CaseChatService
    from backend.vectorstore.qdrant_client import close_qdrant_client, create_qdrant_client
    from backend.vectorstore.qdrant_store import QdrantStore
    from backend.knowledge_graph.connection import get_neo4j_driver

    settings = get_settings()
    assert settings.neo4j_enabled, "Set NEO4J_ENABLED=true for this integration check."
    case_id, document_id, chunk_id = (str(uuid4()) for _ in range(3))
    text = "Synthetic test evidence: the witness described a violet umbrella near the courthouse entrance."
    embeddings = await asyncio.to_thread(EmbeddingService)
    qdrant_client = create_qdrant_client()
    store = QdrantStore(qdrant_client, embeddings.dimension)
    graph = KnowledgeGraphService()
    keyword = KeywordSearch()

    try:
        await store.initialize()
        await graph.initialize_schema()
        vector = await asyncio.to_thread(embeddings.embed_text, text)
        await store.add_chunk(
            chunk_id=UUID(chunk_id),
            document_id=UUID(document_id),
            case_id=UUID(case_id),
            chunk_index=0,
            text=text,
            vector=vector,
            model_name=embeddings.model_name,
        )
        keyword.index_chunks([{
            "chunk_id": chunk_id,
            "document_id": document_id,
            "case_id": case_id,
            "chunk_index": 0,
            "text": text,
        }])

        document = LegalDocumentInput(
            document_id=document_id,
            case_id=case_id,
            filename="synthetic-e2e-evidence.txt",
            language="en",
        )
        await graph.index_document_chunk(
            document,
            LegalChunkInput(
                chunk_id=chunk_id,
                document_id=document_id,
                case_id=case_id,
                text=text,
                entities=[LegalEntityInput(
                    entity_id=f"entity-{chunk_id}",
                    name="Synthetic Witness",
                    entity_type="PERSON",
                )],
            ),
        )

        retriever = Retriever(
            hybrid_search=HybridSearch(
                semantic_search=SemanticSearch(
                    embedding_service=embeddings,
                    qdrant_store=store,
                ),
                keyword_search=keyword,
            )
        )
        llm = EvidenceEcho()
        result = await CaseChatService(retriever=retriever, llm=llm).answer(
            query="What item did the witness describe?",
            case_id=case_id,
            allowed_document_ids={document_id},
        )
        assert result.citations
        assert "violet umbrella" in result.answer

        driver = get_neo4j_driver()
        assert driver is not None
        async with driver.session(database=settings.neo4j_database) as session:
            traversal = await session.run(
                "MATCH (d:LegalDocument {document_id: $document_id})-[:HAS_CHUNK]->(:LegalChunk)-[:MENTIONS]->(e:LegalEntity) "
                "RETURN e.name AS name",
                document_id=document_id,
            )
            record = await traversal.single()
            assert record and record["name"] == "Synthetic Witness"
    finally:
        try:
            await store.delete_by_case_id(case_id)
        finally:
            repo = graph.repository
            try:
                await repo.delete_case_material([case_id], [document_id])
            finally:
                await close_qdrant_client(qdrant_client)
