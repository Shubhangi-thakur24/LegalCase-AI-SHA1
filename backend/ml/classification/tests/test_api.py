"""API integration tests for legal document classification."""

import os
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request

os.environ["ENVIRONMENT"] = "testing"

from backend.api.classification import (
    ClassificationAPIRequest,
    predict_document_category,
)
from backend.core.dependencies import get_current_user
from backend.ml.classification.inference.local_heuristic_predictor import (
    LocalHeuristicClassificationPredictor,
)
from backend.ml.classification.inference.predictor import (
    ModelNotAvailableError,
)
from backend.ml.classification.inference.remote_predictor import (
    RemoteInferenceError,
    RemoteInferenceTimeoutError,
)
from backend.ml.classification.src.schemas import ClassificationResult
from backend.ml.classification.src.service import ClassificationService


def dummy_request() -> Request:
    """Create a minimal Starlette request satisfying SlowAPI."""
    return Request({
        "type": "http",
        "path": "/api/v1/classification/predict",
        "client": ("127.0.0.1", 12345),
        "headers": [],
    })


class FakeUser:
    """Minimal authenticated test user."""

    id = "11111111-1111-1111-1111-111111111111"
    is_active = True


class UnavailableService:
    """Simulates unavailable inference."""

    def classify(self, request):
        raise ModelNotAvailableError("Inference is not configured.")


class SuccessfulService:
    """Simulates a successful prediction."""

    def classify(self, request):
        return ClassificationResult(
            label="criminal",
            confidence=0.91,
            model_version="test-v1",
            needs_review=False,
            explanation="Mock classification result.",
        )


class RemoteFailureService:
    """Simulates a remote provider failure."""

    def classify(self, request):
        raise RemoteInferenceError(
            "Remote classification provider returned HTTP 500."
        )


class RemoteTimeoutService:
    """Simulates a remote provider timeout."""

    def classify(self, request):
        raise RemoteInferenceTimeoutError(
            "Remote classification request timed out."
        )


def post_with_service(service, payload: dict):
    """Invoke classification route directly with given service and payload."""
    req = ClassificationAPIRequest(**payload)
    return predict_document_category(
        request=dummy_request(),
        payload=req,
        user=FakeUser(),
        service=service,
    )


def test_classification_requires_authentication():
    mock_db = MagicMock()
    coro = get_current_user(credentials=None, db=mock_db)
    with pytest.raises(HTTPException) as exc_info:
        try:
            coro.send(None)
        finally:
            coro.close()

    assert exc_info.value.status_code == 401


def test_classification_returns_503_without_inference():
    with pytest.raises(HTTPException) as exc_info:
        post_with_service(
            UnavailableService(),
            {
                "text": "A legal judgment for testing.",
                "language": "en",
            },
        )

    assert exc_info.value.status_code == 503
    assert "unavailable" in exc_info.value.detail.lower()


def test_classification_rejects_empty_text():
    with pytest.raises(ValidationError):
        ClassificationAPIRequest(text="   ")


def test_classification_returns_successful_prediction():
    response = post_with_service(
        SuccessfulService(),
        {
            "text": "A legal judgment for testing.",
            "language": "en",
        },
    )

    assert response.label == "criminal"
    assert response.confidence == 0.91
    assert response.model_version == "test-v1"
    assert response.needs_review is False
    assert response.explanation == "Mock classification result."


def test_classification_returns_502_for_remote_failure():
    with pytest.raises(HTTPException) as exc_info:
        post_with_service(
            RemoteFailureService(),
            {"text": "A legal judgment for testing."},
        )

    assert exc_info.value.status_code == 502
    assert "remote classification provider failed" in exc_info.value.detail.lower()


def test_classification_returns_504_for_remote_timeout():
    with pytest.raises(HTTPException) as exc_info:
        post_with_service(
            RemoteTimeoutService(),
            {"text": "A legal judgment for testing."},
        )

    assert exc_info.value.status_code == 504
    assert "timed out" in exc_info.value.detail.lower()


def test_api_predict_with_local_heuristic_hindi():
    service = ClassificationService(LocalHeuristicClassificationPredictor())
    response = post_with_service(
        service,
        {
            "text": "न्यायालय सत्र न्यायाधीश मेरठ। जमानत प्रार्थना पत्र अंतर्गत धारा 439 द.प्र.सं.।",
            "language": "hi",
        },
    )

    assert response.label == "BAIL_APPLICATION"
    assert response.confidence >= 0.90
    assert response.model_version == "LegalCase-heuristic-bilingual-v1"
    assert response.needs_review is False


def test_api_predict_with_local_heuristic_english_writ():
    service = ClassificationService(LocalHeuristicClassificationPredictor())
    response = post_with_service(
        service,
        {
            "text": "IN THE HIGH COURT OF DELHI\nWRIT PETITION UNDER ARTICLE 226 FOR WRIT OF MANDAMUS",
            "language": "en",
        },
    )

    assert response.label == "WRIT_PETITION"
    assert response.confidence >= 0.80
    assert response.needs_review is False


def test_api_predict_with_local_heuristic_bilingual():
    service = ClassificationService(LocalHeuristicClassificationPredictor())
    response = post_with_service(
        service,
        {
            "text": "POLICE STATION SECTOR 20 NOIDA\nFIRST INFORMATION REPORT / प्राथमिकी\nCase Crime No: 412/2024\nSections: 420 IPC",
            "language": "mixed",
        },
    )

    assert response.label == "FIRST_INFORMATION_REPORT"
    assert response.confidence >= 0.80
