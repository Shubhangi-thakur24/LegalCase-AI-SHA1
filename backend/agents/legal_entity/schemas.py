"""The structured output of Pehchaan, the legal entity agent.

Pehchaan reports what the text says, not what it means. Every record
keeps the mention it came from, the place in the document it was
found, and the method that produced it. A record without a mention is
not a finding, and a score that no model produced is never written
down as if it were one.
"""

from __future__ import annotations

from enum import Enum
from math import isfinite
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class EntityCategory(str, Enum):
    """The kind of thing a mention refers to.

    The categories are the ones the legal text of this platform uses.
    ``UNKNOWN`` is kept for a mention the model could not place, so
    that it is reported rather than dropped.
    """

    PERSON = "PERSON"
    COURT = "COURT"
    ORGANIZATION = "ORGANIZATION"
    LOCATION = "LOCATION"
    DATE = "DATE"
    CASE_NUMBER = "CASE_NUMBER"
    STATUTE = "STATUTE"
    LEGAL_SECTION = "LEGAL_SECTION"
    LEGAL_CITATION = "LEGAL_CITATION"
    JUDGE = "JUDGE"
    ADVOCATE = "ADVOCATE"
    LEGAL_ROLE = "LEGAL_ROLE"
    OFFENCE = "OFFENCE"
    DOCUMENT_REFERENCE = "DOCUMENT_REFERENCE"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class RelationshipType(str, Enum):
    """The way two entities stand to each other in the text."""

    FILED_BY = "FILED_BY"
    FILED_AGAINST = "FILED_AGAINST"
    REPRESENTED_BY = "REPRESENTED_BY"
    PRESIDED_OVER = "PRESIDED_OVER"
    MENTIONED_IN = "MENTIONED_IN"
    CITES = "CITES"
    REFERS_TO = "REFERS_TO"
    LOCATED_IN = "LOCATED_IN"
    HAS_CASE_NUMBER = "HAS_CASE_NUMBER"
    HAS_LEGAL_ROLE = "HAS_LEGAL_ROLE"
    PARTY_TO_CASE = "PARTY_TO_CASE"


class ConfidenceKind(str, Enum):
    """What a number actually means.

    A token probability from the model, a calibrated score and a
    heuristic are not the same thing, and they are not written down
    as if they were.
    """

    MODEL_TOKEN_PROBABILITY = "model_token_probability"
    CUE_GROUNDED = "cue_grounded"
    NONE = "none"


class ExtractionStatus(str, Enum):
    """How much of the work was done."""

    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


# The text representation an offset refers to.
OFFSET_NORMALIZED_PAGE = "normalized_page_text"


class LegalEntityRecord(BaseModel):
    """One mention of one entity, with where it was found.

    ``entity_id`` names the thing that was mentioned, so that the
    same person named twice in a document keeps one identity.
    ``mention_id`` names this particular mention of it, so that two
    mentions of the same person are two records.
    """

    model_config = ConfigDict(extra="forbid")

    mention_id: str = Field(min_length=1, max_length=256)
    entity_id: str = Field(min_length=1, max_length=256)
    category: EntityCategory
    # The name as it was written, with its whitespace collapsed.
    name: str = Field(min_length=1, max_length=500)
    # The mention exactly as it appears in the text.
    mention: str = Field(min_length=1, max_length=1000)
    # The legal role a person was mentioned in, when the text or the
    # model named one. A role is never guessed from a name.
    role: Optional[str] = Field(default=None, max_length=40)
    document_id: str = Field(min_length=1, max_length=128)
    page_number: Optional[int] = None
    chunk_id: Optional[str] = Field(default=None, max_length=256)
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    offset_reference: str = OFFSET_NORMALIZED_PAGE
    # The identifier of the model that produced the mention.
    extraction_method: str = Field(min_length=1, max_length=200)
    confidence: Optional[float] = None
    confidence_kind: ConfidenceKind = ConfidenceKind.NONE
    warnings: list[str] = Field(default_factory=list)

    @field_validator("mention", "name")
    @classmethod
    def validate_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A mention must not be empty.")
        return value

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, value: float | None) -> float | None:
        if value is None:
            return None
        if not isfinite(value) or not 0.0 <= value <= 1.0:
            raise ValueError("A confidence must be between 0 and 1.")
        return value

    @model_validator(mode="after")
    def validate_offsets(self) -> "LegalEntityRecord":
        if self.end <= self.start:
            raise ValueError("An offset must end after it starts.")
        if self.end - self.start != len(self.mention):
            raise ValueError(
                "The offsets must match the length of the mention."
            )
        return self


class LegalRelationshipRecord(BaseModel):
    """A relation between two entities, with the text that supports it."""

    model_config = ConfigDict(extra="forbid")

    relationship_id: str = Field(min_length=1, max_length=256)
    relationship_type: RelationshipType
    # The subject is always an entity that was extracted.
    subject_entity_id: str = Field(min_length=1, max_length=256)
    # The object is an entity that was extracted, or a controlled
    # value such as a legal role. Exactly one of the two is set.
    object_entity_id: Optional[str] = Field(default=None, max_length=256)
    object_value: Optional[str] = Field(default=None, max_length=200)
    document_id: str = Field(min_length=1, max_length=128)
    page_number: Optional[int] = None
    chunk_id: Optional[str] = Field(default=None, max_length=256)
    # The passage that supports the relation.
    evidence_text: str = Field(min_length=1, max_length=2000)
    extraction_method: str = Field(min_length=1, max_length=200)
    confidence: Optional[float] = None
    confidence_kind: ConfidenceKind = ConfidenceKind.NONE
    # What is not certain about the relation, when something is.
    uncertainty: Optional[str] = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_object(self) -> "LegalRelationshipRecord":
        if (self.object_entity_id is None) == (self.object_value is None):
            raise ValueError(
                "A relation must have an object entity or an object value."
            )
        return self


class EntityExtractionResult(BaseModel):
    """Everything Pehchaan produced for one document."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1, max_length=128)
    status: ExtractionStatus = ExtractionStatus.SUCCESS
    language: Optional[str] = Field(default=None, max_length=20)
    entities: list[LegalEntityRecord] = Field(default_factory=list)
    relationships: list[LegalRelationshipRecord] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    processing_metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_records(self) -> "EntityExtractionResult":
        mentions = [entity.mention_id for entity in self.entities]

        if len(set(mentions)) != len(mentions):
            raise ValueError("Two mentions share one identifier.")

        known = {entity.entity_id for entity in self.entities}

        for relation in self.relationships:
            if relation.subject_entity_id not in known:
                raise ValueError(
                    "A relation names a subject that was not extracted."
                )

            if (
                relation.object_entity_id is not None
                and relation.object_entity_id not in known
            ):
                raise ValueError(
                    "A relation names an object that was not extracted."
                )

        identifiers = [item.relationship_id for item in self.relationships]

        if len(set(identifiers)) != len(identifiers):
            raise ValueError("Two relationships share one identifier.")

        return self


__all__ = [
    "ConfidenceKind",
    "EntityCategory",
    "EntityExtractionResult",
    "ExtractionStatus",
    "LegalEntityRecord",
    "LegalRelationshipRecord",
    "OFFSET_NORMALIZED_PAGE",
    "RelationshipType",
]


class LegalEntitySpan(BaseModel):
    entity_id: str
    text: str
    normalized_name: str
    label: str  
    role_or_subtype: Optional[str] = None
    language: str = "en"
    document_id: str
    page_no: int = 1
    char_start: Optional[int] = None
    char_end: Optional[int] = None
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)


class GraphRelationEdge(BaseModel):
    source_entity_id: str
    relation_type: str  
    target_entity_id: str
    document_id: str
    page_no: int = 1
    evidence_excerpt: str = ""
    confidence: float = Field(default=0.80, ge=0.0, le=1.0)


class LegalNERGraphOutput(BaseModel):
    case_id: Optional[str] = None
    document_id: str
    entities: List[LegalEntitySpan] = Field(default_factory=list)
    relationships: List[GraphRelationEdge] = Field(default_factory=list)
    graph_persisted: bool = False
    cypher_summary: Dict[str, Any] = Field(default_factory=dict)