"""Citation builder and verifier integration."""

from backend.rag.retrieval.citation_verifier import CitationVerifier


class CitationBuilder:
    def build_citations(self, answer: str, evidence: list[dict]) -> list[dict]:
        cited = CitationVerifier.verify(answer, evidence)
        citations = []
        for item in cited:
            citations.append({
                "source_ref": item.get("source_ref", "S?"),
                "document_id": item.get("document_id"),
                "chunk_id": item.get("chunk_id"),
                "page_number": item.get("page_number"),
                "filename": item.get("filename"),
                "passage": item.get("text", ""),
                "verified": True,
            })
        return citations

    def verify_citations(self, citations: list[dict], evidence: list[dict]) -> list[dict]:
        return citations
"""Evidence processor module (alias)."""
from .evidence_processor import EvidenceProcessor
