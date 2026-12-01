
"""Application service for legal precedent retrieval."""

from backend.ml.precedents.inference.predictor import (
    ModelNotAvailableError,
    PrecedentPredictor,
    RemoteInferenceError,
)
from backend.ml.precedents.src.schemas import (
    PrecedentRequest,
    PrecedentResponse,
)


class PrecedentService:
    """Coordinates precedent retrieval and predictor execution."""

    def __init__(self, predictor: PrecedentPredictor) -> None:
        if not isinstance(predictor, PrecedentPredictor):
            raise TypeError(
                "predictor must implement PrecedentPredictor"
            )

        self._predictor = predictor

    def retrieve(
        self,
        request: PrecedentRequest,
    ) -> PrecedentResponse:
        """Retrieve relevant legal precedents for a validated query."""

        if not isinstance(request, PrecedentRequest):
            raise TypeError(
                "request must be a PrecedentRequest"
            )

        try:
            result = self._predictor.predict(request)

        except (ModelNotAvailableError, RemoteInferenceError):
            raise

        except Exception as exc:
            raise RuntimeError(
                "Legal precedent retrieval failed"
            ) from exc

        if not isinstance(result, PrecedentResponse):
            raise TypeError(
                "Predictor must return a PrecedentResponse"
            )

        return result
