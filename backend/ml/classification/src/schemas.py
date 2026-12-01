
"""Input and output schemas for legal document classification."""

from dataclasses import dataclass
from math import isfinite
from typing import Optional


@dataclass(frozen=True)
class ClassificationRequest:
    """Normalized text supplied to the document classifier."""

    text: str
    filename: Optional[str] = None
    language: Optional[str] = None

    def __post_init__(self) -> None:
        if not isinstance(self.text, str):
            raise TypeError("text must be a string")

        if not self.text.strip():
            raise ValueError("text must not be empty or whitespace")

        if self.filename is not None:
            if not isinstance(self.filename, str):
                raise TypeError("filename must be a string or None")
            if not self.filename.strip():
                raise ValueError("filename must not be empty or whitespace")

        if self.language is not None:
            if not isinstance(self.language, str):
                raise TypeError("language must be a string or None")
            if not self.language.strip():
                raise ValueError("language must not be empty or whitespace")


@dataclass(frozen=True)
class ClassificationResult:
    """Structured result returned by a classification predictor."""

    label: str
    confidence: float
    model_version: str
    needs_review: bool = False
    explanation: Optional[str] = None

    def __post_init__(self) -> None:
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("label must be a non-empty string")

        if isinstance(self.confidence, bool) or not isinstance(
            self.confidence, (int, float)
        ):
            raise TypeError("confidence must be numeric")

        if not isfinite(self.confidence):
            raise ValueError("confidence must be finite")

        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")

        if not isinstance(self.model_version, str):
            raise TypeError("model_version must be a string")

        if not self.model_version.strip():
            raise ValueError("model_version must not be empty")

        if not isinstance(self.needs_review, bool):
            raise TypeError("needs_review must be a boolean")

        if self.explanation is not None and not isinstance(
            self.explanation, str
        ):
            raise TypeError("explanation must be a string or None")
