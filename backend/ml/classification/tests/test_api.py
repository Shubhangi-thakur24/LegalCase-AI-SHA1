
"""API integration tests for legal document classification."""

from fastapi.testclient import TestClient

from backend.main import app
from backend.api.classification import get_classification_service
from backend.core.dependencies import get_current_user
from backend.ml.classification.inference.predictor import (
    ModelNotAvailableError,
)
from backend.ml.classification.inference.remote_predictor import (
    RemoteInferenceError,
    RemoteInferenceTimeoutError,
)
from backend.ml.classification.src.schemas import ClassificationResult


class FakeUser:
    """Minimal authenticated test user."""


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

def post_with_service(service, payload):
    """Send an authenticated request using a mocked service."""

    app.dependency_overrides[get_current_user] = lambda: FakeUser()
    app.dependency_overrides[get_classification_service] = (
        lambda: service
    )

    try:
        with TestClient(app) as client:
            return client.post(
                "/api/v1/classification/predict",
                json=payload,
            )
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(
            get_classification_service, None
        )


def test_classification_requires_authentication():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/classification/predict",
            json={"text": "A legal judgment for testing."},
        )

    assert response.status_code in (401, 403)


def test_classification_returns_503_without_inference():
    response = post_with_service(
        UnavailableService(),
        {
            "text": "A legal judgment for testing.",
            "language": "en",
        },
    )

    assert response.status_code == 503
    assert "unavailable" in response.json()["detail"].lower()


def test_classification_rejects_empty_text():
    app.dependency_overrides[get_current_user] = lambda: FakeUser()

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/classification/predict",
                json={"text": "   "},
            )

        assert response.status_code == 422
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_classification_returns_successful_prediction():
    response = post_with_service(
        SuccessfulService(),
        {
            "text": "A legal judgment for testing.",
            "language": "en",
        },
    )

    assert response.status_code == 200

    data = response.json()
    assert data["label"] == "criminal"
    assert data["confidence"] == 0.91
    assert data["model_version"] == "test-v1"
    assert data["needs_review"] is False
    assert data["explanation"] == "Mock classification result."


def test_classification_returns_502_for_remote_failure():
    response = post_with_service(
        RemoteFailureService(),
        {"text": "A legal judgment for testing."},
    )

    assert response.status_code == 502
    assert "remote classification provider failed" in (
        response.json()["detail"].lower()
    )



def test_classification_returns_504_for_remote_timeout():
    response = post_with_service(
        RemoteTimeoutService(),
        {"text": "A legal judgment for testing."},
    )

    assert response.status_code == 504
    assert "timed out" in response.json()["detail"].lower()
