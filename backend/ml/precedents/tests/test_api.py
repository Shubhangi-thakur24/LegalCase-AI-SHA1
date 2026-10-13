
"""API integration tests for legal precedent retrieval."""

from fastapi.testclient import TestClient

from backend.main import app
from backend.api.precedents import get_precedent_service
from backend.core.dependencies import get_current_user
from backend.ml.precedents.inference.predictor import (
    ModelNotAvailableError,
    RemoteInferenceError,
    RemoteInferenceTimeoutError,
)
from backend.ml.precedents.src.schemas import (
    PrecedentResponse,
    PrecedentResult,
)


class FakeUser:
    """Minimal authenticated test user."""


class SuccessfulService:
    """Simulates successful precedent retrieval."""

    def __init__(self):
        self.received_request = None

    def retrieve(self, request):
        self.received_request = request

        return PrecedentResponse(
            results=(
                PrecedentResult(
                    case_id="case-001",
                    title="Sample Legal Judgment",
                    relevance_score=0.92,
                    citation="2024 SCC 10",
                    source_url="https://example.com/cases/001",
                    supporting_text="A relevant passage from the judgment.",
                ),
            ),
            model_name="test-retriever",
            model_version="test-v1",
        )


class UnavailableService:
    """Simulates an unavailable inference endpoint."""

    def retrieve(self, request):
        raise ModelNotAvailableError(
            "Precedent inference is not configured."
        )


class RemoteFailureService:
    """Simulates a remote inference failure."""

    def retrieve(self, request):
        raise RemoteInferenceError(
            "Remote precedent provider failed."
        )


class RemoteTimeoutService:
    """Simulates a remote inference timeout."""

    def retrieve(self, request):
        raise RemoteInferenceTimeoutError(
            "Remote precedent request timed out."
        )


class UnexpectedFailureService:
    """Simulates an unexpected service failure."""

    def retrieve(self, request):
        raise RuntimeError("Unexpected internal failure.")


def post_with_service(service, payload):
    """Send an authenticated request using a mocked service."""

    app.dependency_overrides[get_current_user] = (
        lambda: FakeUser()
    )
    app.dependency_overrides[get_precedent_service] = (
        lambda: service
    )

    try:
        with TestClient(app) as client:
            return client.post(
                "/api/v1/precedents/search",
                json=payload,
            )
    finally:
        app.dependency_overrides.pop(
            get_current_user, None
        )
        app.dependency_overrides.pop(
            get_precedent_service, None
        )


def test_precedent_search_requires_authentication():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/precedents/search",
            json={"query": "Interpretation of a contract"},
        )

    assert response.status_code == 401


def test_precedent_search_returns_successful_results():
    service = SuccessfulService()

    response = post_with_service(
        service,
        {
            "query": "Interpretation of a contractual clause",
            "language": "en",
            "top_k": 3,
        },
    )

    assert response.status_code == 200

    data = response.json()
    assert len(data["results"]) == 1

    result = data["results"][0]
    assert result["case_id"] == "case-001"
    assert result["title"] == "Sample Legal Judgment"
    assert result["relevance_score"] == 0.92
    assert result["citation"] == "2024 SCC 10"
    assert result["source_url"] == (
        "https://example.com/cases/001"
    )
    assert result["supporting_text"] == (
        "A relevant passage from the judgment."
    )
    assert data["model_name"] == "test-retriever"
    assert data["model_version"] == "test-v1"

    assert service.received_request is not None
    assert service.received_request.query == (
        "Interpretation of a contractual clause"
    )
    assert service.received_request.language == "en"
    assert service.received_request.top_k == 3


def test_precedent_search_rejects_empty_query():
    response = post_with_service(
        SuccessfulService(),
        {"query": "   "},
    )

    assert response.status_code == 422


def test_precedent_search_rejects_extra_fields():
    response = post_with_service(
        SuccessfulService(),
        {
            "query": "Test legal query",
            "unexpected_field": "not allowed",
        },
    )

    assert response.status_code == 422


def test_precedent_search_rejects_invalid_top_k():
    response = post_with_service(
        SuccessfulService(),
        {
            "query": "Test legal query",
            "top_k": 0,
        },
    )

    assert response.status_code == 422


def test_precedent_search_returns_503_when_unavailable():
    response = post_with_service(
        UnavailableService(),
        {"query": "Test legal query"},
    )

    assert response.status_code == 503
    assert "unavailable" in (
        response.json()["detail"].lower()
    )


def test_precedent_search_returns_502_for_remote_failure():
    response = post_with_service(
        RemoteFailureService(),
        {"query": "Test legal query"},
    )

    assert response.status_code == 502
    assert "remote precedent provider failed" in (
        response.json()["detail"].lower()
    )


def test_precedent_search_returns_504_for_timeout():
    response = post_with_service(
        RemoteTimeoutService(),
        {"query": "Test legal query"},
    )

    assert response.status_code == 504
    assert "timed out" in (
        response.json()["detail"].lower()
    )


def test_precedent_search_returns_500_for_unexpected_failure():
    response = post_with_service(
        UnexpectedFailureService(),
        {"query": "Test legal query"},
    )

    assert response.status_code == 500
    assert "retrieval failed" in (
        response.json()["detail"].lower()
    )
