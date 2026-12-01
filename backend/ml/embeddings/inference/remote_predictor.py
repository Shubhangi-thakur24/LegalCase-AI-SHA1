
"""Remote adapter for legal text embedding inference."""

import math
import os

import httpx

from backend.ml.embeddings.inference.predictor import (
    EmbeddingPredictor,
    ModelNotAvailableError,
    RemoteInferenceError,
    RemoteInferenceTimeoutError,
)
from backend.ml.embeddings.src.schemas import (
    EmbeddingRequest,
    EmbeddingResult,
)


class RemoteEmbeddingPredictor(EmbeddingPredictor):
    """Generate embeddings through a configured remote endpoint."""

    def __init__(
        self,
        endpoint_url: str | None = None,
        timeout_seconds: float = 15.0,
    ) -> None:
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not math.isfinite(timeout_seconds)
            or timeout_seconds <= 0
        ):
            raise ValueError(
                "timeout_seconds must be positive and finite"
            )

        configured_url = (
            endpoint_url
            if endpoint_url is not None
            else os.getenv("EMBEDDING_INFERENCE_URL")
        )

        if configured_url is not None and (
            not isinstance(configured_url, str)
            or not configured_url.strip()
        ):
            raise ValueError("endpoint_url must not be empty")

        self.endpoint_url = configured_url
        self.timeout_seconds = float(timeout_seconds)

    def predict(self, request: EmbeddingRequest) -> EmbeddingResult:
        if not isinstance(request, EmbeddingRequest):
            raise ValueError(
                "request must be an EmbeddingRequest"
            )

        if not self.endpoint_url:
            raise ModelNotAvailableError(
                "EMBEDDING_INFERENCE_URL is not configured"
            )

        payload = {
            "text": request.text,
            "language": request.language,
        }

        try:
            response = httpx.post(
                self.endpoint_url,
                json=payload,
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            data = response.json()

        except httpx.TimeoutException as exc:
            raise RemoteInferenceTimeoutError(
                "Remote embedding inference timed out"
            ) from exc

        except httpx.HTTPError as exc:
            raise RemoteInferenceError(
                "Remote embedding inference request failed"
            ) from exc

        except ValueError as exc:
            raise RemoteInferenceError(
                "Remote embedding endpoint returned invalid JSON"
            ) from exc

        if not isinstance(data, dict):
            raise RemoteInferenceError(
                "Remote embedding response must be a JSON object"
            )

        vector = data.get("vector")
        model_name = data.get("model_name")
        model_version = data.get("model_version")

        if not isinstance(vector, list):
            raise RemoteInferenceError(
                "Remote embedding response vector must be a JSON array"
            )

        try:
            return EmbeddingResult(
                vector=tuple(vector),
                model_name=model_name,
                model_version=model_version,
            )
        except (TypeError, ValueError, OverflowError) as exc:
            raise RemoteInferenceError(
                "Remote embedding response failed validation"
            ) from exc
