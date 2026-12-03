import httpx
import pytest

from backend.ml.classification.inference.predictor import (
    ModelNotAvailableError,
)
from backend.ml.classification.inference.remote_predictor import (
    RemoteClassificationPredictor,
    RemoteInferenceError,
)
from backend.ml.classification.src.schemas import ClassificationRequest


_ORIGINAL_CLIENT = httpx.Client


def make_predictor(handler):
    transport = httpx.MockTransport(handler)

    def client_factory(**kwargs):
        kwargs["transport"] = transport
        return _ORIGINAL_CLIENT(**kwargs)

    return client_factory


def test_missing_endpoint_reports_model_unavailable(monkeypatch):
    monkeypatch.delenv("CLASSIFICATION_INFERENCE_URL", raising=False)

    predictor = RemoteClassificationPredictor()

    with pytest.raises(ModelNotAvailableError):
        predictor.predict(
            ClassificationRequest(text="Legal judgment text")
        )


def test_remote_success(monkeypatch):
    def handler(request):
        assert request.method == "POST"
        assert request.url.path == "/predict"

        return httpx.Response(
            200,
            json={
                "label": "criminal",
                "confidence": 0.91,
                "model_version": "test-v1",
                "needs_review": False,
                "explanation": "Mock response for testing",
            },
        )

    monkeypatch.setattr(
        "backend.ml.classification.inference.remote_predictor.httpx.Client",
        make_predictor(handler),
    )

    predictor = RemoteClassificationPredictor(
        endpoint_url="https://mock.example/predict"
    )
    result = predictor.predict(
        ClassificationRequest(
            text="Test legal document",
            language="en",
        )
    )

    assert result.label == "criminal"
    assert result.confidence == 0.91
    assert result.model_version == "test-v1"
    assert result.needs_review is False


def test_remote_http_error(monkeypatch):
    def handler(request):
        return httpx.Response(
            500,
            json={"detail": "Internal error"},
        )

    monkeypatch.setattr(
        "backend.ml.classification.inference.remote_predictor.httpx.Client",
        make_predictor(handler),
    )

    predictor = RemoteClassificationPredictor(
        endpoint_url="https://mock.example/predict"
    )

    with pytest.raises(RemoteInferenceError, match="HTTP 500"):
        predictor.predict(
            ClassificationRequest(text="Test legal document")
        )


def test_invalid_remote_response(monkeypatch):
    def handler(request):
        return httpx.Response(
            200,
            json={"label": "criminal"},
        )

    monkeypatch.setattr(
        "backend.ml.classification.inference.remote_predictor.httpx.Client",
        make_predictor(handler),
    )

    predictor = RemoteClassificationPredictor(
        endpoint_url="https://mock.example/predict"
    )

    with pytest.raises(RemoteInferenceError, match="invalid schema"):
        predictor.predict(
            ClassificationRequest(text="Test legal document")
        )
