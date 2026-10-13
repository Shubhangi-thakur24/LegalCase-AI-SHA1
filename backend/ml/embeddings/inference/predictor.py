
"""Interfaces and exceptions for embedding inference."""

from abc import ABC, abstractmethod

from backend.ml.embeddings.src.schemas import (
    EmbeddingRequest,
    EmbeddingResult,
)


class ModelNotAvailableError(RuntimeError):
    """Raised when the embedding model or endpoint is unavailable."""


class RemoteInferenceError(RuntimeError):
    """Raised when the remote embedding provider fails."""


class RemoteInferenceTimeoutError(RemoteInferenceError):
    """Raised when remote embedding inference times out."""


class EmbeddingPredictor(ABC):
    """Contract implemented by embedding inference providers."""

    @abstractmethod
    def predict(self, request: EmbeddingRequest) -> EmbeddingResult:
        """Return an embedding for the supplied legal text."""
        raise NotImplementedError


class RemoteEmbeddingPredictor(EmbeddingPredictor):
    """Contract implemented by remote embedding inference providers."""
