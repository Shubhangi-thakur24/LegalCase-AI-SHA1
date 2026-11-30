"""Tests for the legal document classification service."""

from typing import Any, cast

import pytest

from backend.ml.classification.inference.predictor import (
    ClassificationPredictor,
    ModelNotAvailableError,
)
from backend.ml.classification.inference.remote_predictor import (
    RemoteInferenceError,
    RemoteInferenceTimeoutError,
)
from backend.ml.classification.src.schemas import (
    ClassificationRequest,
    ClassificationResult,
)
from backend.ml.classification.src.service import ClassificationService


class MockClassificationPredictor:
    """Mock predictor for testing service behavior."""

    def __init__(
        self,
        result: ClassificationResult | None = None,
        error: Exception | None = None,
    ):
        self.result = result
        self.error = error
        self.received_request = None

    def predict(
        self,
        request: ClassificationRequest,
    ) -> ClassificationResult:
        self.received_request = request

        if self.error is not None:
            raise self.error

        if self.result is None:
            raise AssertionError("Mock predictor result was not configured.")

        return self.result


@pytest.fixture
def classification_request():
    """Return a valid classification request."""
    return ClassificationRequest(
        text="The petitioner challenges the judgment.",
        filename="petition.pdf",
        language="en",
    )


@pytest.fixture
def classification_result():
    """Return a valid classification result."""
    return ClassificationResult(
        label="petition",
        confidence=0.95,
        model_version="legal-classifier-v1",
        needs_review=False,
        explanation="The document contains a petition challenging a judgment.",
    )


def test_service_accepts_valid_predictor():
    """The service should accept a predictor implementing the protocol."""
    predictor = MockClassificationPredictor(
        result=ClassificationResult(
            label="petition",
            confidence=0.95,
            model_version="legal-classifier-v1",
        )
    )

    service = ClassificationService(predictor)

    assert service._predictor is predictor
    assert isinstance(predictor, ClassificationPredictor)


def test_service_rejects_invalid_predictor():
    """The service should reject objects that do not implement the protocol."""
    with pytest.raises(
        TypeError,
        match="predictor must implement ClassificationPredictor",
    ):
        ClassificationService(cast(ClassificationPredictor, object()))


def test_classify_returns_predictor_result(
    classification_request,
    classification_result,
):
    """The service should return the predictor's classification result."""
    predictor = MockClassificationPredictor(
        result=classification_result
    )
    service = ClassificationService(predictor)

    result = service.classify(classification_request)

    assert result is classification_result
    assert predictor.received_request is classification_request


def test_classify_rejects_invalid_request(
    classification_result,
):
    """The service should reject requests of the wrong type."""
    predictor = MockClassificationPredictor(
        result=classification_result
    )
    service = ClassificationService(predictor)

    with pytest.raises(
        TypeError,
        match="request must be a ClassificationRequest",
    ):
        service.classify("not a classification request")  # type: ignore[arg-type]


def test_classify_propagates_model_not_available_error(
    classification_request,
):
    """Unavailable model configuration should remain identifiable."""
    error = ModelNotAvailableError(
        "Classification inference is unavailable."
    )
    predictor = MockClassificationPredictor(error=error)
    service = ClassificationService(predictor)

    with pytest.raises(ModelNotAvailableError) as exc_info:
        service.classify(classification_request)

    assert exc_info.value is error


def test_classify_propagates_remote_inference_error(
    classification_request,
):
    """Remote provider errors should reach the API layer unchanged."""
    error = RemoteInferenceError(
        "Remote classification provider failed."
    )
    predictor = MockClassificationPredictor(error=error)
    service = ClassificationService(predictor)

    with pytest.raises(RemoteInferenceError) as exc_info:
        service.classify(classification_request)

    assert exc_info.value is error


def test_classify_propagates_remote_timeout_error(
    classification_request,
):
    """Remote timeout errors should retain their specific exception type."""
    error = RemoteInferenceTimeoutError(
        "Remote classification request timed out."
    )
    predictor = MockClassificationPredictor(error=error)
    service = ClassificationService(predictor)

    with pytest.raises(RemoteInferenceTimeoutError) as exc_info:
        service.classify(classification_request)

    assert exc_info.value is error


def test_classify_wraps_unexpected_predictor_exception(
    classification_request,
):
    """Unexpected predictor errors should become RuntimeError."""
    error = OSError("Unexpected internal failure")
    predictor = MockClassificationPredictor(error=error)
    service = ClassificationService(predictor)

    with pytest.raises(
        RuntimeError,
        match="Document classification failed",
    ) as exc_info:
        service.classify(classification_request)

    assert exc_info.value.__cause__ is error


def test_classify_rejects_invalid_predictor_result(
    classification_request,
):
    """The service should reject results that violate its contract."""
    predictor = MockClassificationPredictor(
        result=cast(Any, "petition")
    )
    service = ClassificationService(predictor)

    with pytest.raises(
        TypeError,
        match="Predictor must return a ClassificationResult",
    ):
        service.classify(classification_request)

