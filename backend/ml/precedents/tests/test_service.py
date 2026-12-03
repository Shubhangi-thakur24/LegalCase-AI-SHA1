
"""Tests for the legal precedent application service."""

from typing import cast

import pytest

from backend.ml.precedents.inference.predictor import (
    ModelNotAvailableError,
    PrecedentPredictor,
    RemoteInferenceError,
    RemoteInferenceTimeoutError,
)
from backend.ml.precedents.src.schemas import (
    PrecedentRequest,
    PrecedentResponse,
    PrecedentResult,
)
from backend.ml.precedents.src.service import PrecedentService


def make_response() -> PrecedentResponse:
    """Create a representative retrieval response."""
    return PrecedentResponse(
        results=(
            PrecedentResult(
                case_id="case-001",
                title="Sample Legal Judgment",
                relevance_score=0.92,
                citation="2024 SCC 10",
                supporting_text="A relevant passage from the judgment.",
            ),
        ),
        model_name="test-retriever",
        model_version="test-v1",
    )


class FakePredictor(PrecedentPredictor):
    """Predictor that returns a predefined response."""

    def __init__(self, result):
        self.result = result
        self.received_request = None

    def predict(self, request):
        self.received_request = request
        return self.result


class FailingPredictor(PrecedentPredictor):
    """Predictor that raises a predefined exception."""

    def __init__(self, error):
        self.error = error

    def predict(self, request):
        raise self.error


def test_retrieve_returns_predictor_response():
    request = PrecedentRequest(
        query="Interpretation of a contractual clause",
        language="en",
        top_k=3,
    )
    expected = make_response()
    predictor = FakePredictor(expected)

    service = PrecedentService(predictor)
    actual = service.retrieve(request)

    assert actual is expected
    assert predictor.received_request is request


@pytest.mark.parametrize(
    "error",
    [
        ModelNotAvailableError("Endpoint not configured"),
        RemoteInferenceError("Remote provider failed"),
        RemoteInferenceTimeoutError("Remote provider timed out"),
    ],
)
def test_retrieve_propagates_known_inference_errors(error):
    service = PrecedentService(FailingPredictor(error))
    request = PrecedentRequest(query="Test query")

    with pytest.raises(type(error)) as exc_info:
        service.retrieve(request)

    assert exc_info.value is error


def test_retrieve_wraps_unexpected_predictor_exception():
    service = PrecedentService(
        FailingPredictor(ValueError("Unexpected provider error"))
    )

    with pytest.raises(
        RuntimeError,
        match="Legal precedent retrieval failed",
    ) as exc_info:
        service.retrieve(PrecedentRequest(query="Test query"))

    assert isinstance(exc_info.value.__cause__, ValueError)


def test_retrieve_rejects_invalid_predictor_result():
    service = PrecedentService(FakePredictor({"results": []}))

    with pytest.raises(
        TypeError,
        match="Predictor must return a PrecedentResponse",
    ):
        service.retrieve(PrecedentRequest(query="Test query"))


def test_service_rejects_non_predictor():
    with pytest.raises(
        TypeError,
        match="predictor must implement PrecedentPredictor",
    ):
        PrecedentService(cast(PrecedentPredictor, object()))


def test_retrieve_rejects_invalid_request():
    service = PrecedentService(FakePredictor(make_response()))

    with pytest.raises(
        TypeError,
        match="request must be a PrecedentRequest",
    ):
        service.retrieve(cast(PrecedentRequest, "not a request"))