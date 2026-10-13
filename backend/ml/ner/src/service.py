
from backend.ml.ner.inference.predictor import (
    ModelNotAvailableError,
    NERPredictor,
    RemoteNERError,
)
from backend.ml.ner.src.schemas import NERRequest, NERResult


class NERService:
    """Application service for legal named entity recognition."""

    def __init__(self, predictor: NERPredictor) -> None:
        if not callable(getattr(predictor, "predict", None)):
            raise TypeError("predictor must implement predict()")

        self.predictor = predictor

    def extract_entities(self, request: NERRequest) -> NERResult:
        try:
            result = self.predictor.predict(request)

        except (ModelNotAvailableError, RemoteNERError):
            raise

        except Exception as exc:
            raise RuntimeError("Legal NER inference failed") from exc

        if not isinstance(result, NERResult):
            raise RuntimeError(
                "NER predictor returned an invalid result type"
            )

        return result
