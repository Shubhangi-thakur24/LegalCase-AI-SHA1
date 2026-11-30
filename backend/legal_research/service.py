"""Unified legal research service."""

import asyncio
import re
import time

from .query_analyzer import QueryAnalyzer
from .query_normalizer import QueryNormalizer
from .vector_retriever import VectorRetriever
from .graph_retriever import GraphRetriever
from .fusion import FusionEngine
from .reranker import Reranker
from .evidence_processor import EvidenceProcessor
from .citation_builder import CitationBuilder
from .answer_generator import AnswerGenerator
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
        self.answer_generator = AnswerGenerator()

    async def search(self, query: str, **kwargs) -> ResearchResult:
        start = time.time()
        analysis = self.query_analyzer.analyze(query)
        normalized = self.query_normalizer.normalize(query)

        clean_terms = re.sub(r"[^\w\s]", "", normalized).strip()
        if not clean_terms:
            return ResearchResult(
                original_query=query,
                detected_language=analysis.get("language", "unknown"),
                evidence=[],
                citations=[],
                graph_context=[],
                retrieval_mode=RetrievalMode.VECTOR_ONLY,
                sources_available={"vector": False, "graph": False},
                warnings=["The query contained no searchable terms."],
                processing_time_ms=int((time.time() - start) * 1000),
            )

        case_id = kwargs.get("case_id")
        allowed_doc_ids = set(kwargs.get("allowed_document_ids") or [])

        vector_results = []
        graph_results = []
        warnings = []

        has_loop = False
        try:
            asyncio.get_running_loop()
            has_loop = True
        except RuntimeError:
            has_loop = False

        if has_loop and case_id and allowed_doc_ids:
            async def _get_vector():
                try:
                    return await self.vector_retriever.retrieve(
                        normalized, case_id, allowed_doc_ids, top_k=kwargs.get("top_k", 5)
                    )
                except Exception:
                    return []

            async def _get_graph():
                if kwargs.get("include_graph", True) and self.graph_retriever.is_available():
                    try:
                        return await self.graph_retriever.retrieve(
                            normalized, case_id, allowed_doc_ids, top_k=kwargs.get("top_k", 5)
                        )
                    except Exception:
                        return []
                return []

            vector_results, graph_results = await asyncio.gather(_get_vector(), _get_graph())
        else:
            if case_id and allowed_doc_ids:
                vector_results = await self.vector_retriever.retrieve(
                    normalized, case_id, allowed_doc_ids, top_k=kwargs.get("top_k", 5)
                )

            if kwargs.get("include_graph", True) and case_id and allowed_doc_ids:
                if self.graph_retriever.is_available():
                    try:
                        graph_results = await self.graph_retriever.retrieve(
                            normalized, case_id, allowed_doc_ids, top_k=kwargs.get("top_k", 5)
                        )
                    except Exception:  # noqa: BLE001 - optional graph degradation
                        pass

        evidence = self.fusion_engine.fuse(vector_results, graph_results, top_k=max(kwargs.get("top_k", 5) * 2, 10))
        evidence = self.evidence_processor.process(evidence)
        evidence = self.reranker.rerank(evidence, top_k=kwargs.get("top_k", 5), query=normalized)

        mode = (
            RetrievalMode.HYBRID
            if vector_results and graph_results
            else RetrievalMode.GRAPH_ASSISTED
            if graph_results
            else RetrievalMode.VECTOR_ONLY
        )

        return ResearchResult(
            original_query=query,
            detected_language=analysis.get("language", "unknown"),
            evidence=[self._to_evidence(e) for e in evidence],
            citations=[],
            graph_context=graph_results,
            retrieval_mode=mode,
            sources_available={"vector": bool(vector_results), "graph": bool(graph_results)},
            warnings=warnings,
            processing_time_ms=int((time.time() - start) * 1000),
        )

    async def answer(self, query: str, **kwargs) -> ResearchResult:
        res = await self.search(query, **kwargs)
        evidence_dicts = [e.model_dump() for e in res.evidence]
        for i, ed in enumerate(evidence_dicts, 1):
            ed["source_ref"] = f"S{i}"
            if "text" not in ed:
                ed["text"] = ed.get("source_text", "")

        answer_text, citations = await self.answer_generator.generate(
            query=query,
            evidence=evidence_dicts,
            language=res.detected_language,
            **kwargs,
        )
        res.answer = answer_text
        from .schemas import Citation
        res.citations = [
            Citation(**c) if isinstance(c, dict) else c
            for c in citations
        ]
        res.disclaimer = getattr(self.answer_generator, "disclaimer", None)
        if not res.evidence:
            res.warnings.append("Insufficient evidence retrieved to answer query conclusively.")
        return res

    def _to_evidence(self, item: dict):
        from .schemas import Evidence, EvidenceSource
        if item.get("from_vector") and item.get("from_graph"):
            source_type = EvidenceSource.HYBRID
        elif item.get("from_graph"):
            source_type = EvidenceSource.GRAPH
        else:
            source_type = EvidenceSource.VECTOR
        item_metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        provenance = item.get("provenance") if isinstance(item.get("provenance"), dict) else {}
        return Evidence(
            evidence_id=str(item.get("chunk_id", item.get("id", "0"))),
            source_type=source_type,
            source_text=item.get("text", ""),
            document_id=item.get("document_id"),
            chunk_id=item.get("chunk_id"),
            case_id=item.get("case_id"),
            page_number=item.get("page_number"),
            score=item.get("score"),
            rank=item.get("rank"),
            provenance={
                **provenance,
                "retrieval_source": (
                    "hybrid" if source_type == EvidenceSource.HYBRID
                    else "knowledge_graph" if source_type == EvidenceSource.GRAPH
                    else "hybrid_semantic_keyword"
                ),
                "linked_entities": item_metadata.get("linked_entities", []),
                "extraction_method": item_metadata.get("pageExtractionMethod"),
                "extraction_quality": item_metadata.get("pageQualityStatus"),
                "ocr_word_confidence": item_metadata.get("pageOcrConfidence"),
                "page_language": item_metadata.get("pageLanguage"),
            },
        )
