
import os
from urllib.parse import urlparse

import httpx

from backend.ml.ner.inference.predictor import (
    ModelNotAvailableError,
    RemoteNERError,
    RemoteNERTimeoutError,
)

from backend.ml.ner.src.schemas import EntitySpan, NERRequest, NERResult


class RemoteNERPredictor:
    """Calls a remotely hosted legal NER inference service."""

    def __init__(
        self,
        inference_url: str | None = None,
        timeout_seconds: float = 15.0,
    ) -> None:
        raw_url = (
            inference_url or os.getenv("NER_INFERENCE_URL", "")
        ).strip().rstrip("/")
        if raw_url:
            parsed = urlparse(raw_url)
            if parsed.scheme not in {"http", "https"}:
                raise ValueError(f"Invalid URL scheme: {parsed.scheme}")
            if parsed.username or parsed.password:
                raise ValueError("URL cannot contain user credentials")

        self.inference_url = raw_url

        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be greater than zero")

        self.timeout_seconds = timeout_seconds

    def predict(self, request: NERRequest) -> NERResult:
        if not self.inference_url:
            raise ModelNotAvailableError(
                "NER inference service is not configured"
            )

        try:
            response = httpx.post(
                self.inference_url,
                json={
                    "text": request.text,
                    "language": request.language,
                },
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()

        except httpx.TimeoutException as exc:
            raise RemoteNERTimeoutError(
                "NER inference request timed out"
            ) from exc

        except httpx.HTTPStatusError as exc:
            raise RemoteNERError(
                f"NER inference service returned HTTP "
                f"{exc.response.status_code}"
            ) from exc

        except httpx.RequestError as exc:
            raise RemoteNERError(
                "Could not connect to the NER inference service"
            ) from exc

        try:
            payload = response.json()

            if not isinstance(payload, dict):
                raise ValueError("Response must be a JSON object")

            entities_data = payload["entities"]
            model_version = payload["model_version"]
            needs_review = payload.get("needs_review", False)

            if not isinstance(entities_data, list):
                raise ValueError("'entities' must be a list")

            if not isinstance(model_version, str) or not model_version.strip():
                raise ValueError("'model_version' must be a non-empty string")

            if not isinstance(needs_review, bool):
                raise ValueError("'needs_review' must be a boolean")

            entities = []

            for item in entities_data:
                if not isinstance(item, dict):
                    raise ValueError("Each entity must be a JSON object")

                entities.append(
                    EntitySpan(
                        text=item["text"],
                        label=item["label"],
                        start=item["start"],
                        end=item["end"],
                        confidence=item.get("confidence"),
                    )
                )

            previous_start = -1

            for entity in entities:
                if entity.end > len(request.text):
                    raise ValueError("Entity span exceeds input text length")

                if request.text[entity.start:entity.end] != entity.text:
                    raise ValueError(
                        "Entity offsets do not match the input text"
                    )

                if entity.start < previous_start:
                    raise ValueError("Entities must be ordered by start offset")

                previous_start = entity.start

            return NERResult(
                entities=tuple(entities),
                model_version=model_version,
                needs_review=needs_review,
            )

        except (KeyError, TypeError, ValueError) as exc:
            raise RemoteNERError(
                "NER inference service returned an invalid response"
            ) from exc
