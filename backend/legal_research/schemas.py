"""Schemas for legal research module."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class RetrievalMode(str, Enum):
    VECTOR_ONLY = "vector_only"
    GRAPH_ASSISTED = "graph_assisted"
    HYBRID = "hybrid"
    PARTIAL = "partial"


class EvidenceSource(str, Enum):
    VECTOR = "vector"
    GRAPH = "graph"
    HYBRID = "hybrid"


class Evidence(BaseModel):
    evidence_id: str
    source_type: EvidenceSource
    source_text: str
    document_id: str | None = None
    chunk_id: str | None = None
    case_id: str | None = None
    page_number: int | None = None
    filename: str | None = None
    score: float | None = None
    rank: int | None = None
    citation_metadata: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=dict)


class Citation(BaseModel):
    source_ref: str
    document_id: str | None = None
    chunk_id: str | None = None
    page_number: int | None = None
    filename: str | None = None
    passage: str
    verified: bool = False
    support_status: str | None = None
    reason: str | None = None


class ResearchQuery(BaseModel):
    query: str
    case_id: str | None = None
    allowed_document_ids: list[str] | None = None
    language: str = "en"
    top_k: int = 5
    include_graph: bool = True
    generate_answer: bool = False


class ResearchResult(BaseModel):
    original_query: str
    detected_language: str
    evidence: list[Evidence] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    graph_context: list[dict[str, Any]] = Field(default_factory=list)
    answer: str | None = None
    retrieval_mode: RetrievalMode = RetrievalMode.VECTOR_ONLY
    sources_available: dict[str, bool] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str | None = None
    processing_time_ms: int | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
