from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class CitationVerificationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_citation: str
    normalized_citation: Optional[str] = None
    syntax_status: str = "unassessed"
    source_existence_status: str = "not_assessed"
    metadata_status: str = "not_assessed"
    claim_support_status: str = "not_assessed"
    provenance_status: str = "not_assessed"
    matched_source_id: Optional[str] = None
    authoritative_lookup_status: str = "UNVERIFIED"
    verification_status: str = "UNVERIFIED"
    source_references: list[str] = Field(default_factory=list)
    mismatches: list[str] = Field(default_factory=list)
    explanation: str = ""
    limitations: list[str] = Field(default_factory=list)
