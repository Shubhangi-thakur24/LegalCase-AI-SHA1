from backend.knowledge_graph.repository import KnowledgeGraphRepository
from backend.knowledge_graph.schemas import (
    LegalChunkInput,
    LegalDocumentInput,
    LegalSourceInput,
)


class KnowledgeGraphService:
    """Coordinates graph writes for validated document-processing outputs."""

    def __init__(self, repository: KnowledgeGraphRepository | None = None):
        self.repository = repository or KnowledgeGraphRepository()

    async def initialize_schema(self) -> None:
        """Create required uniqueness constraints; call from an explicit setup task."""
        await self.repository.ensure_constraints()

    async def index_document_chunk(
        self,
        document: LegalDocumentInput,
        chunk: LegalChunkInput,
    ) -> dict:
        """Idempotently index a chunk and its extracted entities."""
        if document.document_id != chunk.document_id:
            raise ValueError("Document ID mismatch.")
        if document.case_id != chunk.case_id:
            raise ValueError("Case ID mismatch.")

        await self.repository.upsert_document(document)
        await self.repository.upsert_chunk(chunk)

        linked = 0
        for entity in chunk.entities:
            await self.repository.upsert_entity_and_link(
                chunk_id=chunk.chunk_id,
                case_id=chunk.case_id,
                entity=entity,
            )
            linked += 1

        return {
            "document_id": document.document_id,
            "chunk_id": chunk.chunk_id,
            "entities_linked": linked,
            "status": "indexed",
        }

    async def index_document_source(
        self,
        document: LegalDocumentInput,
        source: LegalSourceInput,
    ) -> dict:
        """Record a registered source link for a previously indexed document."""
        if not document.source_id or document.source_id != source.source_id:
            # A source can be linked explicitly, but conflicting source metadata
            # should never be silently accepted.
            raise ValueError("Document source_id does not match the supplied source.")

        await self.repository.upsert_source(
            source,
            document_id=document.document_id,
            case_id=document.case_id,
        )
        return {
            "document_id": document.document_id,
            "source_id": source.source_id,
            "status": "linked",
        }
