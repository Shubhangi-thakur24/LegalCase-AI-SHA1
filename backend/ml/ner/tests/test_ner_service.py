
import pytest
from typing import cast

from backend.ml.ner.inference.predictor import (
    ModelNotAvailableError,
    RemoteNERError,
)
from backend.ml.ner.src.schemas import NERRequest, NERResult
from backend.ml.ner.src.service import NERService


class FakePredictor:
    def predict(self, request: NERRequest) -> NERResult:
        return NERResult(
            entities=(),
            model_version="test-1.0.0",
            needs_review=False,
        )


def test_service_returns_predictor_result():
    service = NERService(FakePredictor())

    result = service.extract_entities(
        NERRequest(text="Supreme Court of India")
    )

    assert isinstance(result, NERResult)
    assert result.model_version == "test-1.0.0"
    assert result.entities == ()


def test_service_preserves_model_unavailable_error():
    class UnavailablePredictor:
        def predict(self, request):
            raise ModelNotAvailableError("Model unavailable")

    service = NERService(UnavailablePredictor())

    with pytest.raises(ModelNotAvailableError):
        service.extract_entities(NERRequest(text="Supreme Court"))


def test_service_preserves_remote_error():
    class FailedPredictor:
        def predict(self, request):
            raise RemoteNERError("Remote request failed")

    service = NERService(FailedPredictor())

    with pytest.raises(RemoteNERError):
        service.extract_entities(NERRequest(text="Supreme Court"))


def test_service_wraps_unexpected_errors():
    class BrokenPredictor:
        def predict(self, request):
            raise ValueError("Unexpected failure")

    service = NERService(BrokenPredictor())

    with pytest.raises(RuntimeError, match="Legal NER inference failed"):
        service.extract_entities(NERRequest(text="Supreme Court"))


def test_service_rejects_invalid_result():
    class InvalidPredictor:
        def predict(self, request: NERRequest) -> NERResult:
            return cast(NERResult, {"entities": []})

    service = NERService(InvalidPredictor())

    with pytest.raises(RuntimeError, match="invalid result type"):
        service.extract_entities(NERRequest(text="Supreme Court"))
