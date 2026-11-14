"""Graph retriever using existing knowledge graph."""

try:
    from backend.knowledge_graph.repository import KnowledgeGraphRepository
except Exception:
    KnowledgeGraphRepository = None


class GraphRetriever:
    def __init__(self):
        self.repository = KnowledgeGraphRepository() if KnowledgeGraphRepository else None

    async def retrieve(self, query: str, case_id: str, allowed_document_ids: set[str], top_k: int = 5, **kwargs):
        if self.repository is None:
            return []
        return []

    def is_available(self):
        return self.repository is not None
