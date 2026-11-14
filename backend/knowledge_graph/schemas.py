
from typing import Literal

from pydantic import BaseModel, Field


EntityType = Literal[
    "PERSON",
    "ORGANIZATION",
    "COURT",
    "LAW",
    "CASE",
    "LOCATION",
    "DATE",
    "OTHER",
]


class LegalDocumentInput(BaseModel):
    document_id: str = Field(min_length=1, max_length=128)
    case_id: str = Field(min_length=1, max_length=128)
    filename: str = Field(min_length=1, max_length=255)
    language: str = Field(default="en", max_length=20)

    # Provenance. A document that came from a registered legal source
    # records where it came from, so the graph can answer "which source
    # is this from" without a second lookup.
    source_id: str | None = Field(default=None, max_length=64)
    source_document_id: str | None = Field(default=None, max_length=500)
    provider_class: str | None = Field(default=None, max_length=40)
    upstream_authority: str | None = Field(default=None, max_length=200)
    attribution: str | None = Field(default=None, max_length=400)
    source_url: str | None = Field(default=None, max_length=500)
    legal_status: str | None = Field(default=None, max_length=40)
    retrieved_at: str | None = Field(default=None, max_length=64)


class LegalEntityInput(BaseModel):
    entity_id: str = Field(min_length=1, max_length=256)
    name: str = Field(min_length=1, max_length=500)
    entity_type: EntityType
    language: str = Field(default="en", max_length=20)


class LegalSourceInput(BaseModel):
    """A registered legal source, as the graph knows it."""

    source_id: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=200)
    provider_class: str = Field(min_length=1, max_length=40)
    upstream_authority: str | None = Field(default=None, max_length=200)
    attribution: str | None = Field(default=None, max_length=400)


class LegalChunkInput(BaseModel):
    chunk_id: str = Field(min_length=1, max_length=256)
    document_id: str = Field(min_length=1, max_length=128)
    case_id: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=100000)
    entities: list[LegalEntityInput] = Field(default_factory=list)
