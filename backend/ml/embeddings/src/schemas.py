
"""Validated request and response schemas for legal text embeddings."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class EmbeddingRequest:
    """Text to encode using a remote embedding model."""

    text: str
    language: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("text must not be empty")

        if self.language is not None:
            if (
                not isinstance(self.language, str)
                or not self.language.strip()
            ):
                raise ValueError(
                    "language must be a non-empty string when provided"
                )


@dataclass(frozen=True)
class EmbeddingResult:
    """Embedding vector and provenance returned by an inference provider."""

    vector: tuple[float, ...]
    model_name: str
    model_version: str

    def __post_init__(self) -> None:
        if not isinstance(self.vector, tuple):
            raise ValueError("vector must be a tuple of numbers")

        if not self.vector:
            raise ValueError("vector must not be empty")

        for index, value in enumerate(self.vector):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(value)
            ):
                raise ValueError(
                    f"vector[{index}] must be a finite number"
                )

        for field_name, value in (
            ("model_name", self.model_name),
            ("model_version", self.model_version),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must not be empty")
