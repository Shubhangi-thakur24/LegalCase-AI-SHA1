
import httpx
import pytest

from backend.ml.ner.inference.predictor import (
    ModelNotAvailableError,
    RemoteNERError,
    RemoteNERTimeoutError,
)
from backend.ml.ner.inference.remote_predictor import RemoteNERPredictor
from backend.ml.ner.src.schemas import NERRequest


def test_missing_inference_url_raises_error():
    predictor = RemoteNERPredictor(inference_url="")

    with pytest.raises(ModelNotAvailableError):
        predictor.predict(NERRequest(text="Supreme Court"))


def test_valid_remote_prediction(monkeypatch):
    def mock_post(*args, **kwargs):
        return httpx.Response(
            200,
            json={
                "entities": [
                    {
                        "text": "Supreme Court",
                        "label": "COURT",
                        "start": 0,
                        "end": 13,
                        "confidence": 0.98,
                    }
                ],
                "model_version": "legal-ner-1.0.0",
                "needs_review": False,
            },
            request=httpx.Request("POST", "https://example.test/ner"),
        )

    monkeypatch.setattr(httpx, "post", mock_post)
    predictor = RemoteNERPredictor(
        inference_url="https://example.test/ner"
    )

    result = predictor.predict(NERRequest(text="Supreme Court"))

    assert result.model_version == "legal-ner-1.0.0"
    assert len(result.entities) == 1
    assert result.entities[0].label == "COURT"
    assert result.entities[0].text == "Supreme Court"
    assert result.entities[0].confidence == 0.98


def test_invalid_entity_offsets_are_rejected(monkeypatch):
    def mock_post(*args, **kwargs):
        return httpx.Response(
            200,
            json={
                "entities": [
                    {
                        "text": "Supreme Court",
                        "label": "COURT",
                        "start": 1,
                        "end": 14,
                        "confidence": 0.98,
                    }
                ],
                "model_version": "legal-ner-1.0.0",
            },
            request=httpx.Request("POST", "https://example.test/ner"),
        )

    monkeypatch.setattr(httpx, "post", mock_post)
    predictor = RemoteNERPredictor(
        inference_url="https://example.test/ner"
    )

    with pytest.raises(RemoteNERError, match="invalid response"):
        predictor.predict(NERRequest(text="Supreme Court"))


def test_http_error_is_wrapped(monkeypatch):
    def mock_post(*args, **kwargs):
        return httpx.Response(
            503,
            request=httpx.Request("POST", "https://example.test/ner"),
        )

    monkeypatch.setattr(httpx, "post", mock_post)
    predictor = RemoteNERPredictor(
        inference_url="https://example.test/ner"
    )

    with pytest.raises(RemoteNERError, match="HTTP 503"):
        predictor.predict(NERRequest(text="Supreme Court"))


def test_connection_error_is_wrapped(monkeypatch):
    def mock_post(*args, **kwargs):
        raise httpx.ConnectError("Connection failed")

    monkeypatch.setattr(httpx, "post", mock_post)
    predictor = RemoteNERPredictor(
        inference_url="https://example.test/ner"
    )

    with pytest.raises(RemoteNERError, match="Could not connect"):
        predictor.predict(NERRequest(text="Supreme Court"))


def test_timeout_raises_dedicated_exception(monkeypatch):
    def mock_post(*args, **kwargs):
        raise httpx.ReadTimeout("Request timed out")

    monkeypatch.setattr(httpx, "post", mock_post)
    predictor = RemoteNERPredictor(
        inference_url="https://example.test/ner"
    )

    with pytest.raises(RemoteNERTimeoutError):
        predictor.predict(NERRequest(text="Supreme Court"))


def test_malformed_json_response_is_rejected(monkeypatch):
    def mock_post(*args, **kwargs):
        return httpx.Response(
            200,
            content=b"not valid json",
            request=httpx.Request("POST", "https://example.test/ner"),
        )

    monkeypatch.setattr(httpx, "post", mock_post)
    predictor = RemoteNERPredictor(
        inference_url="https://example.test/ner"
    )

    with pytest.raises(RemoteNERError, match="invalid response"):
        predictor.predict(NERRequest(text="Supreme Court"))
