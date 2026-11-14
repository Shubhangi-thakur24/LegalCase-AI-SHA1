
"""API integration tests for document-based legal precedent retrieval."""

from types import SimpleNamespace
from uuid import UUID

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import backend.api.documents as document_api
from backend.api.precedents import get_precedent_service
from backend.core.dependencies import get_current_user
from backend.database.session import get_db
from backend.main import app
from backend.ml.precedents.inference.predictor import (
    ModelNotAvailableError,
    RemoteInferenceError,
    RemoteInferenceTimeoutError,
)
from backend.ml.precedents.src.schemas import (
    PrecedentRequest,
    PrecedentResponse,
    PrecedentResult,
)


CASE_ID = UUID("11111111-1111-4111-8111-111111111111")
DOCUMENT_ID = UUID("22222222-2222-4222-8222-222222222222")


class FakeUser:
    """Minimal authenticated user."""

    id = UUID("33333333-3333-4333-8333-333333333333")


class FakeDatabase:
    """Minimal asynchronous database substitute."""

    def __init__(self, document=None):
        self.document = document
        self.statement = None

    async def scalar(self, statement):
        self.statement = statement
        return self.document


def make_document(
    *,
    status="PROCESSED",
    normalized_text="The court considered principles of natural justice.",
    language="en",
):
    """Build a document object with the attributes used by the endpoint."""

    return SimpleNamespace(
        id=DOCUMENT_ID,
        case_id=CASE_ID,
        filename="sample_judgment.pdf",
        status=status,
        normalized_text=normalized_text,
        language=language,
    )


class SuccessfulService:
    """Simulate successful remote precedent retrieval."""

    def __init__(self):
        self.received_request: PrecedentRequest | None = None

    def retrieve(self, request: PrecedentRequest):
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
    def retrieve(self, request):
        raise ModelNotAvailableError(
            "Precedent inference is not configured."
        )


class RemoteFailureService:
    def retrieve(self, request):
        raise RemoteInferenceError(
            "Remote precedent provider failed."
        )


class RemoteTimeoutService:
    def retrieve(self, request):
        raise RemoteInferenceTimeoutError(
            "Remote precedent request timed out."
        )


class UnexpectedFailureService:
    def retrieve(self, request):
        raise RuntimeError("Unexpected internal failure.")


@pytest.fixture
def setup_endpoint(monkeypatch):
    """Configure isolated dependencies for endpoint tests."""

    database = FakeDatabase(make_document())

    async def fake_authorize(**kwargs):
        return None

    async def fake_get_db():
        return database

    monkeypatch.setattr(
        document_api,
        "get_authorized_case",
        fake_authorize,
    )

    # Avoid rate limits interfering with isolated API tests.
    monkeypatch.setattr(
        document_api.limiter,
        "enabled",
        False,
    )

    app.dependency_overrides[get_current_user] = (
        lambda: FakeUser()
    )
    app.dependency_overrides[get_db] = fake_get_db

    yield database

    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(
        get_precedent_service, None
    )


def post_with_service(service, database, payload=None):
    """Send a request with mocked database and inference service."""

    async def fake_get_db():
        return database

    app.dependency_overrides[get_current_user] = (
        lambda: FakeUser()
    )
    app.dependency_overrides[get_db] = fake_get_db
    app.dependency_overrides[
        document_api.get_precedent_service
    ] = lambda: service

    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/cases/{CASE_ID}/documents/"
            f"{DOCUMENT_ID}/precedents",
            json=payload if payload is not None else {},
        )

    return response


def test_document_precedents_returns_successful_results(
    setup_endpoint,
):
    database = setup_endpoint
    service = SuccessfulService()

    response = post_with_service(
        service,
        database,
        {
            "query": "Natural justice in administrative law",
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
        "Natural justice in administrative law"
    )
    assert service.received_request.language == "en"
    assert service.received_request.top_k == 3


def test_document_precedents_defaults_to_document_text(
    setup_endpoint,
):
    database = setup_endpoint
    service = SuccessfulService()

    response = post_with_service(
        service,
        database,
        {},
    )

    assert response.status_code == 200
    assert service.received_request is not None
    assert service.received_request.query == (
        database.document.normalized_text
    )
    assert service.received_request.language == "en"
    assert service.received_request.top_k == 5


def test_document_precedents_allows_review_required_document(
    setup_endpoint,
):
    database = setup_endpoint
    database.document.status = "REVIEW_REQUIRED"
    service = SuccessfulService()

    response = post_with_service(service, database, {})

    assert response.status_code == 200


def test_document_precedents_returns_404_for_missing_document(
    setup_endpoint,
):
    database = setup_endpoint
    database.document = None

    response = post_with_service(
        SuccessfulService(),
        database,
        {},
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "document_status",
    ["UPLOADED", "PROCESSING", "FAILED"],
)
def test_document_precedents_rejects_unprocessed_documents(
    setup_endpoint,
    document_status,
):
    database = setup_endpoint
    database.document.status = document_status

    response = post_with_service(
        SuccessfulService(),
        database,
        {},
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "document_text",
    [None, "", "   "],
)
def test_document_precedents_rejects_empty_document_text(
    setup_endpoint,
    document_text,
):
    database = setup_endpoint
    database.document.normalized_text = document_text

    response = post_with_service(
        SuccessfulService(),
        database,
        {},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {"query": "   "},
        {"top_k": 0},
        {"top_k": 21},
        {"unexpected_field": "not allowed"},
    ],
)
def test_document_precedents_rejects_invalid_payloads(
    setup_endpoint,
    payload,
):
    database = setup_endpoint

    response = post_with_service(
        SuccessfulService(),
        database,
        payload,
    )

    assert response.status_code == 422


def test_document_precedents_returns_503_when_model_unavailable(
    setup_endpoint,
):
    response = post_with_service(
        UnavailableService(),
        setup_endpoint,
        {},
    )

    assert response.status_code == 503


def test_document_precedents_returns_502_for_remote_failure(
    setup_endpoint,
):
    response = post_with_service(
        RemoteFailureService(),
        setup_endpoint,
        {},
    )

    assert response.status_code == 502


def test_document_precedents_returns_504_for_remote_timeout(
    setup_endpoint,
):
    response = post_with_service(
        RemoteTimeoutService(),
        setup_endpoint,
        {},
    )

    assert response.status_code == 504


def test_document_precedents_returns_500_for_unexpected_failure(
    setup_endpoint,
):
    response = post_with_service(
        UnexpectedFailureService(),
        setup_endpoint,
        {},
    )

    assert response.status_code == 500


def test_document_precedents_rejects_unauthorized_case_access(
    setup_endpoint,
    monkeypatch,
):
    async def deny_access(**kwargs):
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions.",
        )

    monkeypatch.setattr(
        document_api,
        "get_authorized_case",
        deny_access,
    )

    response = post_with_service(
        SuccessfulService(),
        setup_endpoint,
        {},
    )

    assert response.status_code == 403


def test_document_precedents_requires_authentication():
    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/cases/{CASE_ID}/documents/"
            f"{DOCUMENT_ID}/precedents",
            json={},
        )

    assert response.status_code == 401
