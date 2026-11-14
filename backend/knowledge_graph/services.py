
from backend.knowledge_graph.repository import KnowledgeGraphRepository
from backend.knowledge_graph.schemas import (
    LegalChunkInput,
    LegalDocumentInput,
    LegalSourceInput,
)


class KnowledgeGraphService:
    def __init__(self):
        self.repository = KnowledgeGraphRepository()

    async def initialize_schema(self) -> None:
        """Create required uniqueness constraints."""
        await self.repository.ensure_constraints()

    async def index_document_chunk(
        self,
        document: LegalDocumentInput,
        chunk: LegalChunkInput,
    ) -> dict:
        """Store one document chunk and its extracted entities."""
        if document.document_id != chunk.document_id:
            raise ValueError("Document ID mismatch.")

        if document.case_id != chunk.case_id:
            raise ValueError("Case ID mismatch.")

        await self.repository.upsert_document(document)
        await self.repository.upsert_chunk(chunk)

        for entity in chunk.entities:
            await self.repository.upsert_entity_and_link(
                chunk_id=chunk.chunk_id,
                case_id=chunk.case_id,
                entity=entity,
            )

        return {
            "document_id": document.document_id,
            "chunk_id": chunk.chunk_id,
            "entities_linked": len(chunk.entities),
        }

    async def index_document_source(
        self,
        document: LegalDocumentInput,
        source: LegalSourceInput,
    ) -> dict:
        """Record the registered source a document came from.

        The write is idempotent, so importing the same document twice
        leaves one link between the document and its source.
        """

        await self.repository.upsert_source(
            source,
            document_id=document.document_id,
            case_id=document.case_id,
        )

        return {
            "document_id": document.document_id,
            "source_id": source.source_id,
        }
