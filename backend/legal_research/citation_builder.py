"""Citation builder and verifier integration."""

from __future__ import annotations

from typing import Any
from backend.rag.retrieval.citation_verifier import CitationVerifier


class CitationBuilder:
    """Extract and verify citations strictly grounded in retrieved evidence."""

    def build_citations(self, answer: str, evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
        cited = CitationVerifier.verify(answer, evidence)
        citations = []
        for item in cited:
            passage = (
                item.get("text")
                or item.get("passage_text")
                or item.get("source_text")
                or ""
            )
            has_source = bool(item.get("document_id") or item.get("chunk_id"))
            evidence_supported = bool(passage.strip() and has_source and item.get("verified") is True)
            authority_verified = bool(item.get("authority_verified") is True)
            citations.append({
                "source_ref": item.get("source_ref", "S?"),
                "document_id": item.get("document_id"),
                "chunk_id": item.get("chunk_id"),
                "page_number": item.get("page_number"),
                "filename": item.get("filename"),
                "title": item.get("title"),
                "court": item.get("court"),
                "citation": item.get("citation"),
                "judgment_date": item.get("judgment_date"),
                "score": item.get("score"),
                "passage": passage,
                "verified": authority_verified,
                "authority_verified": authority_verified,
                "authority_verification_status": "VERIFIED" if authority_verified else "UNVERIFIED",
                "evidence_supported": evidence_supported,
                "support_status": item.get("support_status", "supported" if evidence_supported else "unsupported"),
                "reason": item.get("reason"),
            })
        return citations

    def verify_citations(
        self,
        citations: list[dict[str, Any]],
        evidence: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Keep citation references traceable to evidence without asserting authority verification."""
        evidence_chunk_ids = {
            str(e.get("chunk_id", ""))
            for e in evidence
            if isinstance(e, dict) and e.get("chunk_id")
        }
        evidence_doc_ids = {
            str(e.get("document_id", ""))
            for e in evidence
            if isinstance(e, dict) and e.get("document_id")
        }

        verified = []
        for cit in citations:
            cid = str(cit.get("chunk_id") or "")
            did = str(cit.get("document_id") or "")
            passage = (cit.get("passage") or "").strip()
            # Must match known evidence chunk or document and have non-empty text
            if (
                (cid in evidence_chunk_ids or did in evidence_doc_ids)
                and passage
            ):
                c = dict(cit)
                c["verified"] = bool(cit.get("authority_verified", cit.get("verified")))
                c["authority_verification_status"] = "VERIFIED" if c["verified"] else "UNVERIFIED"
                verified.append(c)
        return verified
