
"""Application service for legal document classification."""

from backend.ml.classification.inference.predictor import (
    ClassificationPredictor,
    ModelNotAvailableError,
)
from backend.ml.classification.inference.remote_predictor import (
    RemoteInferenceError,
)
from backend.ml.classification.src.schemas import (
    ClassificationRequest,
    ClassificationResult,
)


class ClassificationService:
    """Coordinates classification requests and predictor execution."""

    def __init__(self, predictor: ClassificationPredictor) -> None:
        if not isinstance(predictor, ClassificationPredictor):
            raise TypeError(
                "predictor must implement ClassificationPredictor"
            )

        self._predictor = predictor

    def classify(
        self,
        request: ClassificationRequest,
    ) -> ClassificationResult:
        """Classify normalized legal document text."""

        if not isinstance(request, ClassificationRequest):
            raise TypeError(
                "request must be a ClassificationRequest"
            )

        try:
            result = self._predictor.predict(request)

        except (ModelNotAvailableError, RemoteInferenceError):
            raise

        except Exception as exc:
            raise RuntimeError(
                "Document classification failed"
            ) from exc

        if not isinstance(result, ClassificationResult):
            raise TypeError(
                "Predictor must return a ClassificationResult"
            )

        return result
