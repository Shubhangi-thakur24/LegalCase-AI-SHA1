
"""Lightweight predictor interface for legal document classification.

The real fine-tuned model will be loaded in a suitable inference
environment after training in Google Colab.
"""

from typing import Protocol, runtime_checkable

from backend.ml.classification.src.schemas import (
    ClassificationRequest,
    ClassificationResult,
)


@runtime_checkable
class ClassificationPredictor(Protocol):
    """Contract that every classification predictor must implement."""

    def predict(
        self,
        request: ClassificationRequest,
    ) -> ClassificationResult:
        """Predict the document category for normalized text."""
        ...


class ModelNotAvailableError(RuntimeError):
    """Raised when the trained model is not available for inference."""
