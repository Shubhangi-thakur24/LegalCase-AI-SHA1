
import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.api.ner import get_ner_service
from backend.core.dependencies import get_current_user
from backend.ml.ner.inference.predictor import ModelNotAvailableError
from backend.ml.ner.src.schemas import EntitySpan, NERResult


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: object()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(get_ner_service, None)


class FakeNERService:
    def extract_entities(self, request):
        return NERResult(
            entities=(
                EntitySpan(
                    text="Supreme Court",
                    label="COURT",
                    start=0,
                    end=13,
                    confidence=0.98,
                ),
            ),
            model_version="test-1.0.0",
            needs_review=False,
        )


def test_extract_entities_success(client):
    app.dependency_overrides[get_ner_service] = FakeNERService

    response = client.post(
        "/api/v1/ner/extract",
        json={
            "text": "Supreme Court",
            "language": "en",
        },
    )

    assert response.status_code == 200

    data = response.json()
    assert data["model_version"] == "test-1.0.0"
    assert data["needs_review"] is False
    assert data["entities"][0]["text"] == "Supreme Court"
    assert data["entities"][0]["label"] == "COURT"
    assert data["entities"][0]["confidence"] == 0.98


def test_empty_text_is_rejected(client):
    response = client.post(
        "/api/v1/ner/extract",
        json={"text": "   "},
    )

    assert response.status_code == 422


def test_extra_request_fields_are_rejected(client):
    response = client.post(
        "/api/v1/ner/extract",
        json={
            "text": "Supreme Court",
            "unexpected_field": "value",
        },
    )

    assert response.status_code == 422


def test_unavailable_model_returns_503(client):
    class UnavailableService:
        def extract_entities(self, request):
            raise ModelNotAvailableError("Model unavailable")

    app.dependency_overrides[get_ner_service] = UnavailableService

    response = client.post(
        "/api/v1/ner/extract",
        json={"text": "Supreme Court"},
    )

    assert response.status_code == 503
    assert "unavailable" in response.json()["detail"].lower()
