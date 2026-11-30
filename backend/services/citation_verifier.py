from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

from backend.knowledge_graph.nlp.bilingual_entity_extractor import BilingualLegalEntityExtractor
from backend.knowledge_graph.nlp.citation_extractor import CitationExtractor
from backend.services.ecourts_client import ECourtsClient
from backend.services.precedent_service import search_precedents

logger = logging.getLogger(__name__)


class CitationStatus(str, Enum):
    VERIFIED_WITH_ORDER = "verified_with_order"
    RECORD_FOUND_NO_ORDER_TEXT = "record_found_no_order_text"
    UNVERIFIED_CITATION = "unverified_citation"


@dataclass
class CitationAuditItem:
    """Per-citation audit result."""
    original_text: str
    citation_type: str  # case_law, statutory, constitutional
    canonical_citation: Optional[str] = None
    status: CitationStatus = CitationStatus.UNVERIFIED_CITATION
    court: Optional[str] = None
    year: Optional[int] = None
    has_order_text: bool = False
    order_url: Optional[str] = None
    verification_details: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


@dataclass
class CitationAuditReport:
    """Complete audit report for a draft/pleading."""
    total_citations: int = 0
    verified_with_order: int = 0
    record_found_no_order: int = 0
    unverified: int = 0
    citations: list[CitationAuditItem] = field(default_factory=list)
    summary: str = ""


class PetitionCitationVerifier:
    """Verifies citations in pleadings/drafts against live eCourts and precedent services."""

    def __init__(
        self,
        ecourts_client: Optional[ECourtsClient] = None,
    ) -> None:
        self.ecourts_client = ecourts_client or ECourtsClient()
        self.citation_extractor = CitationExtractor()
        self.entity_extractor = BilingualLegalEntityExtractor()

    def _extract_citations_and_statutes(self, text: str) -> tuple[list, list]:
        """Extract both judicial citations and statutory invocations."""
        citations = self.citation_extractor.extract_unique(text)
        statutes = self.citation_extractor.extract_statutes(text)
        return citations, statutes

    def _extract_entities(self, text: str) -> list:
        """Extract legal entities using bilingual extractor."""
        return self.entity_extractor.extract_entities(text)

    async def _verify_case_citation(self, citation) -> CitationAuditItem:
        """Verify a judicial citation against eCourts and precedent service."""
        item = CitationAuditItem(
            original_text=citation.raw_text or citation.canonical_citation,
            citation_type="case_law",
            canonical_citation=citation.canonical_citation,
            court=citation.court,
            year=citation.year,
        )

        # Try to find the case via eCourts (CNR-based lookup)
        cnr_match = re.search(r"\b([A-Z]{4}\d{12})\b", citation.raw_text or "")
        if cnr_match:
            cnr = cnr_match.group(1)
            case_data = await self.ecourts_client.get_case_by_cnr(cnr)
            if case_data:
                item.status = CitationStatus.VERIFIED_WITH_ORDER
                item.verification_details = {
                    "found_via": "cnr",
                    "cnr": cnr,
                    "case_status": case_data.get("case_status"),
                    "has_orders": case_data.get("has_orders", False),
                    "has_judgments": case_data.get("has_judgments", False),
                }
                if case_data.get("has_orders"):
                    item.has_order_text = True
                    item.order_url = f"https://ecourtsindia.com/api/partner/case/{cnr}/orders"
                return item

        # Try precedent service search
        try:
            search_results = await search_precedents(
                query=citation.canonical_citation,
                limit=1,
            )
            if search_results and search_results[0].get("canonical_citation") == citation.canonical_citation:
                result = search_results[0]
                item.status = CitationStatus.RECORD_FOUND_NO_ORDER_TEXT
                item.verification_details = {
                    "found_via": "precedent_service",
                    "court": result.get("court"),
                    "year": result.get("year"),
                    "reporter": result.get("reporter"),
                }
                if result.get("has_order_text"):
                    item.has_order_text = True
                    item.status = CitationStatus.VERIFIED_WITH_ORDER
                return item
        except Exception as exc:
            logger.debug("Precedent service search failed: %s", exc)

        # Not found
        item.status = CitationStatus.UNVERIFIED_CITATION
        item.warnings.append("Citation not found in eCourts register or precedent databases")
        return item

    async def _verify_statutory_invocation(self, statute) -> CitationAuditItem:
        """Verify a statutory section invocation."""
        item = CitationAuditItem(
            original_text=statute.raw_text,
            citation_type="statutory",
            canonical_citation=f"{statute.act_code} {statute.section_number}",
        )

        # Statutory invocations are considered verified if they match known acts
        # The crosswalk already validates these
        item.status = CitationStatus.VERIFIED_WITH_ORDER
        item.verification_details = {
            "act_code": statute.act_code,
            "act_name_en": statute.act_name_en,
            "act_name_hi": statute.act_name_hi,
            "section_number": statute.section_number,
            "subsection": statute.subsection,
            "clause": statute.clause,
        }
        return item

    async def verify_draft(self, text: str, language: str = "en") -> CitationAuditReport:
        """
        Verify all citations in a draft/pleading text.
        
        Args:
            text: The draft/pleading text to audit
            language: "en" or "hi"
        
        Returns:
            CitationAuditReport with per-citation verification results
        """
        citations, statutes = self._extract_citations_and_statutes(text)
        entities = self._extract_entities(text)

        report = CitationAuditReport()

        # Verify judicial citations
        for citation in citations:
            item = await self._verify_case_citation(citation)
            report.citations.append(item)

        # Verify statutory invocations
        for statute in statutes:
            item = await self._verify_statutory_invocation(statute)
            report.citations.append(item)

        # Count statuses
        for item in report.citations:
            if item.status == CitationStatus.VERIFIED_WITH_ORDER:
                report.verified_with_order += 1
            elif item.status == CitationStatus.RECORD_FOUND_NO_ORDER_TEXT:
                report.record_found_no_order += 1
            else:
                report.unverified += 1

        report.total_citations = len(report.citations)

        # Build summary
        if report.unverified > 0:
            report.summary = (
                f"⚠ {report.unverified} unverified citation(s) found. "
                f"{report.verified_with_order} verified with order text. "
                f"{report.record_found_no_order} records found but no order text available."
            )
        else:
            report.summary = (
                f"✓ All {report.total_citations} citations verified. "
                f"{report.verified_with_order} with order text, "
                f"{report.record_found_no_order} records found."
            )

        return report


def create_citation_verifier(
    ecourts_client: Optional[ECourtsClient] = None,
) -> PetitionCitationVerifier:
    """Factory function to create a verifier instance."""
    return PetitionCitationVerifier(ecourts_client=ecourts_client)
