
"""Tests for the remote precedent predictor."""

import httpx
import pytest
from unittest.mock import Mock, patch

from backend.ml.precedents.inference.predictor import (
    ModelNotAvailableError,
    RemoteInferenceError,
    RemoteInferenceTimeoutError,
)
from backend.ml.precedents.inference.remote_predictor import (
    RemotePrecedentPredictor,
)
from backend.ml.precedents.src.schemas import (
    PrecedentRequest,
    PrecedentResponse,
)


ENDPOINT = "https://inference.example.test/precedents"


def valid_payload():
    return {
        "results": [
            {
                "case_id": "case-001",
                "title": "Example judgment",
                "relevance_score": 0.91,
                "citation": "Example citation",
                "source_url": "https://example.test/case-001",
                "supporting_text": "Example supporting passage",
            }
        ],
        "model_name": "precedent-retriever",
        "model_version": "1.0",
    }


def make_response(payload):
    response = Mock()
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    return response


def test_predict_returns_validated_results():
    predictor = RemotePrecedentPredictor(endpoint_url=ENDPOINT)
    request = PrecedentRequest(
        query="Interpretation of Article 21",
        language="en",
        top_k=3,
    )

    with patch(
        "backend.ml.precedents.inference.remote_predictor.httpx.post",
        return_value=make_response(valid_payload()),
    ) as post:
        result = predictor.predict(request)

    assert isinstance(result, PrecedentResponse)
    assert len(result.results) == 1
    assert result.results[0].case_id == "case-001"
    assert result.results[0].relevance_score == 0.91
    assert result.model_name == "precedent-retriever"

    post.assert_called_once_with(
        ENDPOINT,
        json={
            "query": "Interpretation of Article 21",
            "language": "en",
            "top_k": 3,
        },
        timeout=15.0,
    )


def test_missing_endpoint_raises_error(monkeypatch):
    monkeypatch.delenv("PRECEDENT_INFERENCE_URL", raising=False)
    predictor = RemotePrecedentPredictor()
    request = PrecedentRequest(query="Legal query")

    with pytest.raises(ModelNotAvailableError):
        predictor.predict(request)


def test_timeout_raises_timeout_error():
    predictor = RemotePrecedentPredictor(endpoint_url=ENDPOINT)
    request = PrecedentRequest(query="Legal query")

    with patch(
        "backend.ml.precedents.inference.remote_predictor.httpx.post",
        side_effect=httpx.TimeoutException("Timed out"),
    ):
        with pytest.raises(RemoteInferenceTimeoutError):
            predictor.predict(request)


def test_http_failure_raises_remote_error():
    predictor = RemotePrecedentPredictor(endpoint_url=ENDPOINT)
    request = PrecedentRequest(query="Legal query")

    with patch(
        "backend.ml.precedents.inference.remote_predictor.httpx.post",
        side_effect=httpx.ConnectError("Connection failed"),
    ):
        with pytest.raises(RemoteInferenceError):
            predictor.predict(request)


def test_invalid_json_raises_remote_error():
    predictor = RemotePrecedentPredictor(endpoint_url=ENDPOINT)
    request = PrecedentRequest(query="Legal query")

    response = Mock()
    response.raise_for_status.return_value = None
    response.json.side_effect = ValueError("Invalid JSON")

    with patch(
        "backend.ml.precedents.inference.remote_predictor.httpx.post",
        return_value=response,
    ):
        with pytest.raises(RemoteInferenceError):
            predictor.predict(request)


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {"results": "not-a-list", "model_name": "m", "model_version": "1"},
        {
            "results": [
                {
                    "case_id": "case-001",
                    "title": "Invalid score",
                    "relevance_score": 1.5,
                }
            ],
            "model_name": "m",
            "model_version": "1",
        },
        {
            "results": [
                {
                    "case_id": "",
                    "title": "Missing identifier",
                    "relevance_score": 0.5,
                }
            ],
            "model_name": "m",
            "model_version": "1",
        },
        {
            "results": [],
            "model_name": "",
            "model_version": "1",
        },
    ],
)
def test_malformed_response_raises_remote_error(payload):
    predictor = RemotePrecedentPredictor(endpoint_url=ENDPOINT)
    request = PrecedentRequest(query="Legal query")

    with patch(
        "backend.ml.precedents.inference.remote_predictor.httpx.post",
        return_value=make_response(payload),
    ):
        with pytest.raises(RemoteInferenceError):
            predictor.predict(request)


def test_response_cannot_exceed_requested_top_k():
    predictor = RemotePrecedentPredictor(endpoint_url=ENDPOINT)
    request = PrecedentRequest(query="Legal query", top_k=1)
    payload = valid_payload()
    payload["results"] = payload["results"] * 2

    with patch(
        "backend.ml.precedents.inference.remote_predictor.httpx.post",
        return_value=make_response(payload),
    ):
        with pytest.raises(RemoteInferenceError):
            predictor.predict(request)


def test_invalid_timeout_is_rejected():
    with pytest.raises(ValueError):
        RemotePrecedentPredictor(
            endpoint_url=ENDPOINT,
            timeout_seconds=0,
        )


def test_predict_rejects_wrong_request_type():
    predictor = RemotePrecedentPredictor(endpoint_url=ENDPOINT)

    with pytest.raises(ValueError):
        predictor.predict("not a request")
