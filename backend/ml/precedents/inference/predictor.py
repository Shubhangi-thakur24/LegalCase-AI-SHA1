
"""Abstract interface and exceptions for precedent inference."""

from abc import ABC, abstractmethod

from backend.ml.precedents.src.schemas import (
    PrecedentRequest,
    PrecedentResponse,
)


class ModelNotAvailableError(RuntimeError):
    """Raised when the remote model endpoint is not configured."""


class RemoteInferenceError(RuntimeError):
    """Raised when remote precedent inference fails."""


class RemoteInferenceTimeoutError(RemoteInferenceError):
    """Raised when remote precedent inference times out."""


class PrecedentPredictor(ABC):
    """Interface for retrieving relevant legal precedents."""

    @abstractmethod
    def predict(self, request: PrecedentRequest) -> PrecedentResponse:
        """Retrieve ranked precedents for a validated legal query."""
        raise NotImplementedError
