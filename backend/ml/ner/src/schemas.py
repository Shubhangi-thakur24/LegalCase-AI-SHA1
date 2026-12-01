from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class EntitySpan:
    text: str
    label: str
    start: int
    end: int
    confidence: float | None = None

    def __post_init__(self) -> None:
        if not self.text or not self.text.strip():
            raise ValueError("Entity text must not be empty")

        if not self.label or not self.label.strip():
            raise ValueError("Entity label must not be empty")

        if self.start < 0:
            raise ValueError("Entity start offset must be non-negative")

        if self.end <= self.start:
            raise ValueError("Entity end offset must be greater than start")

        if self.end - self.start != len(self.text):
            raise ValueError("Entity offsets must match the text length")

        if self.confidence is not None:
            if not isfinite(self.confidence):
                raise ValueError("Entity confidence must be finite")

            if not 0.0 <= self.confidence <= 1.0:
                raise ValueError("Entity confidence must be between 0 and 1")


@dataclass(frozen=True)
class NERRequest:
    text: str
    language: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("Input text must not be empty")

        if len(self.text) > 1_000_000:
            raise ValueError("Input text exceeds the maximum length")

        if self.language is not None and not self.language.strip():
            raise ValueError("Language must not be empty")


@dataclass(frozen=True)
class NERResult:
    entities: tuple[EntitySpan, ...]
    model_version: str
    needs_review: bool = False
