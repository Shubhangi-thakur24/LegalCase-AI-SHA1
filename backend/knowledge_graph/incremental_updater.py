"""Event-Driven Incremental Knowledge Graph Updater.

Automatically triggers on new case evidence, document ingestion, or metadata updates
to incrementally expand the case subgraph and recalculate global graph bridges.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from backend.knowledge_graph.interconnection import CaseSubgraphBridge
from backend.knowledge_graph.nlp.bilingual_entity_extractor import BilingualLegalEntityExtractor, ExtractedEntity
from backend.knowledge_graph.nlp.citation_extractor import (
    LegalCitation,
    StatutoryInvocation,
    extract_judicial_citations,
    extract_statutory_invocations,
)

logger = logging.getLogger(__name__)


@dataclass
class IncrementalUpdateResult:
    """Summary of changes applied to the knowledge graph."""

    case_id: str
    document_id: str
    new_entities: list[str] = field(default_factory=list)
    new_precedents: list[str] = field(default_factory=list)
    new_sections: list[str] = field(default_factory=list)
    new_peers: list[str] = field(default_factory=list)


class IncrementalGraphUpdater:
    """Updates case subgraphs and global bridges incrementally upon document arrival."""

    def __init__(self) -> None:
        self.bridge = CaseSubgraphBridge()
        self.extractor = BilingualLegalEntityExtractor()

    async def update_from_document(
        self,
        document_id: str,
        case_id: str,
        case_title: str,
        text: str,
        security_level: str = "PRIVATE",
        language: str = "en",
    ) -> IncrementalUpdateResult:
        """Parse new document text and incrementally expand the case knowledge graph."""
        if not text or not text.strip():
            return IncrementalUpdateResult(case_id=case_id, document_id=document_id)

        # 1. Extract verified citations & statutory invocations
        citations = extract_judicial_citations(text)
        sections = extract_statutory_invocations(text)
        entities = self.extractor.extract_entities(text, default_language=language)

        # 2. Incrementally link into the case subgraph & global bridges
        graph_data = await self.bridge.link_case(
            case_id=case_id,
            case_title=case_title,
            citations=citations,
            sections=sections,
            security_level=security_level,
            language=language,
        )

        return IncrementalUpdateResult(
            case_id=case_id,
            document_id=document_id,
            new_entities=[e.name for e in entities],
            new_precedents=[c.canonical_citation for c in citations],
            new_sections=[f"{s.act_code} {s.section_number}" for s in sections],
            new_peers=graph_data.peer_case_ids,
        )


# Global singleton instance
_updater_instance: Optional[IncrementalGraphUpdater] = None


def get_incremental_updater() -> IncrementalGraphUpdater:
    """Return the global incremental graph updater."""
    global _updater_instance
    if _updater_instance is None:
        _updater_instance = IncrementalGraphUpdater()
    return _updater_instance
