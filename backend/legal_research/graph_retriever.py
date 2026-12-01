"""Graph retriever using knowledge graph with resilient multi-tier fallback."""

import logging
from typing import Any
from uuid import UUID

from backend.knowledge_graph.interconnection import _LOCAL_CASE_GRAPHS
from backend.knowledge_graph.nlp.bilingual_entity_extractor import BilingualLegalEntityExtractor
from backend.database.session import SessionLocal
from backend.database.models.document import Document
from sqlalchemy import select

logger = logging.getLogger(__name__)

try:
    from backend.knowledge_graph.repository import KnowledgeGraphRepository
except Exception:
    KnowledgeGraphRepository = None


class GraphRetriever:
    """Retrieve case document chunks and connected legal entities from Knowledge Graph."""

    def __init__(self):
        try:
            self.repository = KnowledgeGraphRepository() if KnowledgeGraphRepository else None
        except Exception:
            self.repository = None
        self.extractor = BilingualLegalEntityExtractor()

    async def retrieve(
        self,
        query: str,
        case_id: str,
        allowed_document_ids: set[str],
        top_k: int = 5,
        **kwargs,
    ) -> list[dict[str, Any]]:
        """Retrieve chunks ranked by text and legal entity graph connectivity."""
        if not allowed_document_ids or not case_id or self.repository is None:
            return []

        # Tier 1: Try remote Neo4j cluster if connected
        if self.repository is not None:
            try:
                rows = await self.repository.search_case_chunks(
                    query=query,
                    case_id=case_id,
                    allowed_document_ids=allowed_document_ids,
                    top_k=top_k,
                )
                if rows:
                    return [
                        {
                            **row,
                            "from_graph": True,
                            "graph_match_count": row.get("match_count", 1),
                            "metadata": {
                                "retrieval_source": "knowledge_graph",
                                "linked_entities": row.get("linked_entities", []),
                            },
                        }
                        for row in rows
                        if str(row.get("document_id")) in allowed_document_ids
                        and str(row.get("case_id")) == str(case_id)
                        and isinstance(row.get("text"), str)
                        and row["text"].strip()
                    ]
            except Exception as exc:
                logger.debug("Neo4j chunk retrieval fallback: %s", exc)

        # Tier 2: Resilient in-memory and database case knowledge graph traversal
        return await self._fallback_retrieve(query, case_id, allowed_document_ids, top_k)

    async def _fallback_retrieve(
        self,
        query: str,
        case_id: str,
        allowed_document_ids: set[str],
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Search case document chunks grounded in bilingual legal entity graph."""
        terms = [
            term.casefold()
            for term in query.split()
            if len(term.strip()) >= 2
        ][:12]
        if not terms:
            terms = [query.strip().casefold()]

        # Check local graph entities for case
        local_graph = _LOCAL_CASE_GRAPHS.get(case_id) or {}
        graph_entities = [
            n.get("label", "")
            for n in local_graph.get("nodes", [])
            if n.get("type") in {"Section", "Statute", "Precedent", "Court", "PoliceStation"}
        ]

        scored_chunks: list[dict[str, Any]] = []

        try:
            async with SessionLocal() as db:
                doc_uuids = []
                for d in allowed_document_ids:
                    try:
                        doc_uuids.append(UUID(d) if isinstance(d, str) else d)
                    except (ValueError, TypeError):
                        pass

                stmt = select(Document).where(
                    Document.case_id == (UUID(case_id) if isinstance(case_id, str) and len(case_id) == 36 else case_id),
                )
                if doc_uuids:
                    stmt = stmt.where(Document.id.in_(doc_uuids))

                result = await db.scalars(stmt)
                documents = result.all()

                for doc in documents:
                    doc_id_str = str(doc.id)
                    text = doc.normalized_text or doc.raw_text or ""
                    if not text.strip():
                        continue

                    # Extract legal entities for this document
                    doc_entities = self.extractor.extract_entities(text[:12000])
                    ent_names = [e.name for e in doc_entities] + graph_entities

                    # Split text into coherent paragraphs
                    paragraphs = [p.strip() for p in text.split("\n\n") if len(p.strip()) >= 40]
                    if not paragraphs:
                        paragraphs = [text[:1500]]

                    for idx, para in enumerate(paragraphs):
                        p_lower = para.casefold()
                        text_matches = sum(1 for term in terms if term in p_lower)
                        entity_matches = sum(
                            1 for ent in ent_names
                            if any(term in ent.casefold() for term in terms)
                        )
                        score = (text_matches * 1.0) + (entity_matches * 1.5)
                        if score > 0 or len(paragraphs) <= 3:
                            matched_entities = [
                                ent for ent in ent_names
                                if any(term in ent.casefold() for term in terms) or ent.casefold() in p_lower
                            ][:5]
                            scored_chunks.append({
                                "chunk_id": f"{doc_id_str}_p{idx}",
                                "document_id": doc_id_str,
                                "case_id": str(case_id),
                                "text": para,
                                "page_number": getattr(doc, "page_number", 1) or 1,
                                "language": getattr(doc, "language", "en") or "en",
                                "filename": doc.filename or "Case Pleading",
                                "from_graph": True,
                                "graph_match_count": int(score),
                                "metadata": {
                                    "retrieval_source": "knowledge_graph",
                                    "linked_entities": matched_entities,
                                    "filename": doc.filename,
                                },
                            })
        except Exception as exc:
            logger.warning("Error in graph retriever fallback: %s", exc)

        scored_chunks.sort(key=lambda x: x.get("graph_match_count", 0), reverse=True)
        return scored_chunks[:top_k]

    def is_available(self) -> bool:
        """Graph retriever is available when graph repository is initialized."""
        return self.repository is not None
