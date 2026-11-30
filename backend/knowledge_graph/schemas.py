import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


EntityType = Literal[
    "PERSON",
    "ORGANIZATION",
    "COURT",
    "LAW",
    "CASE",
    "LOCATION",
    "DATE",
    "SECTION",
    "ARTICLE",
    "CITATION",
    "OFFENCE",
    "POLICE_STATION",
    "JUDGE",
    "PARTY",
    "OTHER",
]


class StrictInputModel(BaseModel):
    """Base for validated API/service inputs."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LegalDocumentInput(StrictInputModel):
    document_id: str = Field(min_length=1, max_length=128)
    case_id: str = Field(min_length=1, max_length=128)
    filename: str = Field(min_length=1, max_length=255)
    language: str = Field(default="en", min_length=1, max_length=20)
    document_type: str | None = Field(default=None, max_length=80)
    content_hash: str | None = Field(default=None, max_length=128)

    # Provenance for registered/authorized legal sources.
    source_id: str | None = Field(default=None, max_length=64)
    source_document_id: str | None = Field(default=None, max_length=500)
    provider_class: str | None = Field(default=None, max_length=40)
    upstream_authority: str | None = Field(default=None, max_length=200)
    attribution: str | None = Field(default=None, max_length=400)
    source_url: str | None = Field(default=None, max_length=500)
    legal_status: str | None = Field(default=None, max_length=40)
    retrieved_at: str | None = Field(default=None, max_length=64)

    @field_validator("source_url")
    @classmethod
    def validate_source_url(cls, value: str | None) -> str | None:
        if value is not None:
            stripped = value.strip()
            if not (stripped.startswith("http://") or stripped.startswith("https://")):
                raise ValueError("source_url must be an http or https URL.")
            return stripped
        return value


class LegalEntityInput(StrictInputModel):
    entity_id: str = Field(min_length=1, max_length=256)
    name: str = Field(min_length=1, max_length=500)
    entity_type: EntityType
    language: str = Field(default="en", min_length=1, max_length=20)
    normalized_name: str | None = Field(default=None, max_length=500)
    source_text: str | None = Field(default=None, max_length=2000)
    page_number: int | None = Field(default=None, ge=1)
    block_id: str | None = Field(default=None, max_length=256)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Entity name must not be blank.")
        return value


class LegalSourceInput(StrictInputModel):
    """A registered legal source, as the graph knows it."""
    source_id: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=200)
    provider_class: str = Field(min_length=1, max_length=40)
    upstream_authority: str | None = Field(default=None, max_length=200)
    attribution: str | None = Field(default=None, max_length=400)


class LegalChunkInput(StrictInputModel):
    chunk_id: str = Field(min_length=1, max_length=256)
    document_id: str = Field(min_length=1, max_length=128)
    case_id: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=100000)
    page_number: int | None = Field(default=None, ge=1)
    language: str = Field(default="en", min_length=1, max_length=20)
    bbox: list[float] | None = None
    entities: list[LegalEntityInput] = Field(default_factory=list)

    @field_validator("bbox")
    @classmethod
    def validate_bbox(cls, value: list[float] | None) -> list[float] | None:
        if value is not None:
            if len(value) != 4:
                raise ValueError("bbox must contain [x0, y0, x1, y1].")
            if any(
                isinstance(coord, bool)
                or not isinstance(coord, (int, float))
                or not math.isfinite(coord)
                for coord in value
            ):
                raise ValueError("bbox coordinates must be finite numbers.")
            x0, y0, x1, y1 = value
            if x1 <= x0 or y1 <= y0:
                raise ValueError("bbox must have positive width and height.")
        return value
