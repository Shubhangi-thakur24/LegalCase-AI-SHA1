
from types import SimpleNamespace

from backend.api import ner as ner_api
from backend.ml.ner.src.service import NERService


def test_get_ner_service_uses_configured_url_and_timeout(monkeypatch):
    captured = {}

    config = SimpleNamespace(
        inference=SimpleNamespace(
            environment_variable="NER_INFERENCE_URL",
            timeout_seconds=27.0,
        )
    )

    class FakeRemoteNERPredictor:
        def __init__(self, inference_url, timeout_seconds):
            captured["inference_url"] = inference_url
            captured["timeout_seconds"] = timeout_seconds

        def predict(self, request):
            raise NotImplementedError

    monkeypatch.setattr(ner_api, "get_ner_config", lambda: config)
    monkeypatch.setattr(
        ner_api,
        "RemoteNERPredictor",
        FakeRemoteNERPredictor,
    )
    monkeypatch.setenv(
        "NER_INFERENCE_URL",
        "https://ner.example.test",
    )

    service = ner_api.get_ner_service()

    assert isinstance(service, NERService)
    assert captured["inference_url"] == "https://ner.example.test"
    assert captured["timeout_seconds"] == 27.0


def test_get_ner_service_handles_missing_inference_url(monkeypatch):
    config = SimpleNamespace(
        inference=SimpleNamespace(
            environment_variable="NER_INFERENCE_URL",
            timeout_seconds=15.0,
        )
    )

    captured = {}

    class FakeRemoteNERPredictor:
        def __init__(self, inference_url, timeout_seconds):
            captured["inference_url"] = inference_url
            captured["timeout_seconds"] = timeout_seconds

        def predict(self, request):
            raise NotImplementedError

    monkeypatch.setattr(ner_api, "get_ner_config", lambda: config)
    monkeypatch.setattr(
        ner_api,
        "RemoteNERPredictor",
        FakeRemoteNERPredictor,
    )
    monkeypatch.delenv("NER_INFERENCE_URL", raising=False)

    service = ner_api.get_ner_service()

    assert isinstance(service, NERService)
    assert captured["inference_url"] == ""
    assert captured["timeout_seconds"] == 15.0
