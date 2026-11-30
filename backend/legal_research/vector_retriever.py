"""Vector retriever using existing infrastructure."""

import asyncio
from backend.rag.retrieval.retriever import Retriever
from backend.rag.retrieval.hybrid_search import HybridSearch
from backend.rag.retrieval.semantic_search import SemanticSearch
from backend.rag.retrieval.keyword_search import KeywordSearch
from backend.vectorstore.qdrant_store import QdrantStore


class VectorRetriever:
    """Hybrid (dense + lexical) retriever over the existing vector store.

    ``embedding_service`` and ``keyword_search`` can be injected so a caller
    that already holds a loaded embedding model and a populated lexical
    index reuses them instead of loading a second copy of the model.
    """

    def __init__(self, qdrant_client=None, embedding_service=None, keyword_search=None):
        self.qdrant_client = qdrant_client
        self.embedding_service = embedding_service
        self.keyword_search = keyword_search
        self._retriever = None
        self._lock = asyncio.Lock()

    def _build_retriever(self, qdrant_client):
        if self.embedding_service is None:
            from backend.rag.embeddings.embedding_service import EmbeddingService
            self.embedding_service = EmbeddingService()
        qdrant_store = QdrantStore(
            client=qdrant_client,
            vector_size=self.embedding_service.dimension,
        )
        semantic_search = SemanticSearch(
            embedding_service=self.embedding_service,
            qdrant_store=qdrant_store,
        )
        keyword_search = self.keyword_search or KeywordSearch()
        hybrid_search = HybridSearch(
            semantic_search=semantic_search,
            keyword_search=keyword_search,
            semantic_weight=0.7,
            keyword_weight=0.3,
        )
        return Retriever(hybrid_search=hybrid_search)

    async def retrieve(self, query: str, case_id: str, allowed_document_ids: set[str], top_k: int = 5, **kwargs):
        if self._retriever is None:
            async with self._lock:
                if self._retriever is None:
                    self._retriever = self._build_retriever(self.qdrant_client)
        results = await self._retriever.retrieve(
            query=query,
            case_id=case_id,
            allowed_document_ids=allowed_document_ids,
            top_k=top_k,
        )
        return results