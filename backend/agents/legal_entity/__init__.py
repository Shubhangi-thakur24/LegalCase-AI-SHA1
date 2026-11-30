"""Pehchaan — the legal entity and relationship extraction agent.

The module reads the legal entities of a document and the relations
the text of that document states. It reuses the legal NER model, the
normalization, the document pipeline and the knowledge graph service
that this repository already has.
"""

from backend.agents.legal_entity.agent import (
    LEGAL_ENTITY_AGENT_ID,
    LegalEntityAgent,
)

PEHCHAAN_ID = LEGAL_ENTITY_AGENT_ID
PehchaanAgent = LegalEntityAgent


class PehchaanInputError(ValueError):
    """Raised when Pehchaan input cannot be processed."""
from backend.agents.legal_entity.factory import get_pehchaan_service
from backend.agents.legal_entity.schemas import (
    ConfidenceKind,
    EntityCategory,
    EntityExtractionResult,
    ExtractionStatus,
    LegalEntityRecord,
    LegalRelationshipRecord,
    RelationshipType,
)
from backend.agents.legal_entity.service import (
    ChunkReference,
    GraphWriteContext,
    PehchaanService,
)

__all__ = [
    "ChunkReference",
    "ConfidenceKind",
    "EntityCategory",
    "EntityExtractionResult",
    "ExtractionStatus",
    "GraphWriteContext",
    "LegalEntityRecord",
    "LegalRelationshipRecord",
    "PEHCHAAN_ID",
    "PehchaanAgent",
    "PehchaanInputError",
    "PehchaanService",
    "RelationshipType",
    "get_pehchaan_service",
]
