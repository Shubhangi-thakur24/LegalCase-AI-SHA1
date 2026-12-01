
"""Validated schemas for legal precedent retrieval."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class PrecedentRequest:
    """Input query for retrieving relevant legal precedents."""

    query: str
    language: str | None = None
    top_k: int = 5

    def __post_init__(self) -> None:
        if not isinstance(self.query, str) or not self.query.strip():
            raise ValueError("query must not be empty")

        if self.language is not None:
            if (
                not isinstance(self.language, str)
                or not self.language.strip()
            ):
                raise ValueError("language must not be empty")

        if (
            isinstance(self.top_k, bool)
            or not isinstance(self.top_k, int)
            or self.top_k < 1
        ):
            raise ValueError("top_k must be a positive integer")


@dataclass(frozen=True)
class PrecedentResult:
    """A precedent returned by the retrieval system."""

    case_id: str
    title: str
    relevance_score: float
    citation: str | None = None
    source_url: str | None = None
    supporting_text: str | None = None

    def __post_init__(self) -> None:
        for field_name in ("case_id", "title"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must not be empty")

        score = self.relevance_score
        if (
            isinstance(score, bool)
            or not isinstance(score, (int, float))
            or not math.isfinite(score)
            or not 0.0 <= score <= 1.0
        ):
            raise ValueError(
                "relevance_score must be finite and between 0 and 1"
            )

        for field_name in ("citation", "source_url", "supporting_text"):
            value = getattr(self, field_name)
            if value is not None and (
                not isinstance(value, str) or not value.strip()
            ):
                raise ValueError(
                    f"{field_name} must be a non-empty string when provided"
                )


@dataclass(frozen=True)
class PrecedentResponse:
    """Ranked precedent results and retrieval model metadata."""

    results: tuple[PrecedentResult, ...]
    model_name: str
    model_version: str

    def __post_init__(self) -> None:
        if not isinstance(self.results, tuple):
            raise ValueError("results must be a tuple")

        if not all(
            isinstance(result, PrecedentResult)
            for result in self.results
        ):
            raise ValueError(
                "results must contain only PrecedentResult instances"
            )

        for field_name in ("model_name", "model_version"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must not be empty")
