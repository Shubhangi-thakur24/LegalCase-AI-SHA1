"""Unified legal research service."""

import time

from .query_analyzer import QueryAnalyzer
from .query_normalizer import QueryNormalizer
from .vector_retriever import VectorRetriever
from .graph_retriever import GraphRetriever
from .fusion import FusionEngine
from .reranker import Reranker
from .evidence_processor import EvidenceProcessor
from .citation_builder import CitationBuilder
from .schemas import ResearchResult, RetrievalMode


class LegalResearchService:
    def __init__(self, qdrant_client=None, embedding_service=None, keyword_search=None):
        self.query_analyzer = QueryAnalyzer()
        self.query_normalizer = QueryNormalizer()
        self.vector_retriever = VectorRetriever(
            qdrant_client,
            embedding_service=embedding_service,
            keyword_search=keyword_search,
        )
        self.graph_retriever = GraphRetriever()
        self.fusion_engine = FusionEngine()
        self.reranker = Reranker()
        self.evidence_processor = EvidenceProcessor()
        self.citation_builder = CitationBuilder()

    async def search(self, query: str, **kwargs) -> ResearchResult:
        start = time.time()
        analysis = self.query_analyzer.analyze(query)
        normalized = self.query_normalizer.normalize(query)

        case_id = kwargs.get("case_id")
        allowed_doc_ids = set(kwargs.get("allowed_document_ids") or [])

        vector_results = []
        if case_id and allowed_doc_ids:
            vector_results = await self.vector_retriever.retrieve(
                normalized, case_id, allowed_doc_ids, top_k=kwargs.get("top_k", 5)
            )

        graph_results = []
        if kwargs.get("include_graph", True) and self.graph_retriever.is_available() and case_id and allowed_doc_ids:
            graph_results = await self.graph_retriever.retrieve(
                normalized, case_id, allowed_doc_ids, top_k=kwargs.get("top_k", 5)
            )

        evidence = self.fusion_engine.fuse(vector_results, graph_results, top_k=kwargs.get("top_k", 5))
        evidence = self.evidence_processor.process(evidence)
        evidence = self.reranker.rerank(evidence, top_k=kwargs.get("top_k", 5))

        mode = RetrievalMode.HYBRID if graph_results else RetrievalMode.VECTOR_ONLY

        return ResearchResult(
            original_query=query,
            detected_language=analysis.get("language", "unknown"),
            evidence=[self._to_evidence(e) for e in evidence],
            citations=[],
            graph_context=graph_results,
            retrieval_mode=mode,
            sources_available={"vector": bool(vector_results), "graph": bool(graph_results)},
            processing_time_ms=int((time.time() - start) * 1000),
        )

    async def answer(self, query: str, **kwargs) -> ResearchResult:
        res = await self.search(query, **kwargs)
        # Simple answer - just summarize evidence
        if res.evidence:
            passages = [e.source_text[:200] for e in res.evidence]
            res.answer = "Based on the evidence: " + " ".join(passages)
            res.citations = self.citation_builder.build_citations(res.answer, [e.model_dump() for e in res.evidence])
        return res

    def _to_evidence(self, item: dict):
        from .schemas import Evidence, EvidenceSource
        return Evidence(
            evidence_id=str(item.get("chunk_id", item.get("id", "0"))),
            source_type=EvidenceSource.VECTOR if not item.get("from_graph") else EvidenceSource.HYBRID,
            source_text=item.get("text", ""),
            document_id=item.get("document_id"),
            chunk_id=item.get("chunk_id"),
            case_id=item.get("case_id"),
            page_number=item.get("page_number"),
            score=item.get("score"),
            rank=item.get("rank"),
        )
