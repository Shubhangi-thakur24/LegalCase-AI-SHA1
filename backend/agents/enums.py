"""Status and source enumerations shared by the agents."""

from enum import Enum


class AgentStatus(str, Enum):
    """The outcome of an agent or of a workflow."""

    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    SKIPPED = "skipped"


class SourceType(str, Enum):
    """Where a piece of evidence came from."""

    UPLOADED_DOCUMENT = "uploaded_document"
    EXTRACTED_PASSAGE = "extracted_passage"
    LEGAL_PROVISION = "legal_provision"
    RETRIEVED_JUDGMENT = "retrieved_judgment"
    RETRIEVED_CASE_RECORD = "retrieved_case_record"
    KNOWLEDGE_GRAPH_ENTITY = "knowledge_graph_entity"


class VerificationStatus(str, Enum):
    """Whether a piece of evidence was checked against its source."""

    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    NOT_APPLICABLE = "not_applicable"
    REJECTED = "rejected"


class SupportStatus(str, Enum):
    """Whether the source supports the claim it is attached to."""

    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    INSUFFICIENT = "insufficient"
    NOT_EVALUATED = "not_evaluated"


__all__ = [
    "AgentStatus",
    "SourceType",
    "SupportStatus",
    "VerificationStatus",
]