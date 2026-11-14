"""Pehchaan — the legal entity and relationship extraction agent.

The module reads the legal entities of a document and the relations
the text of that document states. It reuses the legal NER model, the
normalization, the document pipeline and the knowledge graph service
that this repository already has.
"""

from backend.legal_entity.agent import (
    PEHCHAAN_ID,
    PehchaanAgent,
    PehchaanInputError,
)
from backend.legal_entity.factory import get_pehchaan_service
from backend.legal_entity.schemas import (
    ConfidenceKind,
    EntityCategory,
    EntityExtractionResult,
    ExtractionStatus,
    LegalEntityRecord,
    LegalRelationshipRecord,
    RelationshipType,
)
from backend.legal_entity.service import (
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
