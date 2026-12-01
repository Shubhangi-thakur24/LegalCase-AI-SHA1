"""HTTP adapter for a remotely hosted legal classification model."""

import os
from math import isfinite
from typing import Any
from urllib.parse import urlsplit

import httpx

from backend.ml.classification.inference.predictor import (
    ModelNotAvailableError,
)
from backend.ml.classification.src.schemas import (
    ClassificationRequest,
    ClassificationResult,
)


class RemoteInferenceError(RuntimeError):
    """Raised when the remote inference provider fails."""


class RemoteInferenceTimeoutError(RemoteInferenceError):
    """Raised when the remote inference provider times out."""


class RemoteClassificationPredictor:
    """Calls a remote inference endpoint without loading model weights."""

    def __init__(
        self,
        endpoint_url: str | None = None,
        timeout_seconds: float = 15.0,
    ) -> None:
        self.endpoint_url = (
            endpoint_url
            if endpoint_url is not None
            else os.getenv("CLASSIFICATION_INFERENCE_URL", "")
        ).strip()

        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not isfinite(timeout_seconds)
            or timeout_seconds <= 0
        ):
            raise ValueError(
                "timeout_seconds must be a positive finite number"
            )

        self.timeout_seconds = float(timeout_seconds)

    def _validate_endpoint(self) -> None:
        """Reject malformed or unsupported endpoint URLs."""

        try:
            parsed = urlsplit(self.endpoint_url)
            valid = (
                parsed.scheme in {"http", "https"}
                and parsed.hostname is not None
                and bool(parsed.hostname.strip())
                and parsed.port != 0
                and parsed.username is None
                and parsed.password is None
            )
        except ValueError:
            valid = False

        if not valid:
            raise RemoteInferenceError(
                "Classification inference endpoint is invalid."
            )

    def predict(
        self,
        request: ClassificationRequest,
    ) -> ClassificationResult:
        """Send a classification request to the remote model."""

        if not self.endpoint_url:
            raise ModelNotAvailableError(
                "CLASSIFICATION_INFERENCE_URL is not configured."
            )

        if not isinstance(request, ClassificationRequest):
            raise TypeError(
                "request must be a ClassificationRequest"
            )

        self._validate_endpoint()

        payload = {
            "text": request.text,
            "filename": request.filename,
            "language": request.language,
        }

        try:
            with httpx.Client(
                timeout=self.timeout_seconds
            ) as client:
                response = client.post(
                    self.endpoint_url,
                    json=payload,
                )
                response.raise_for_status()
                data: Any = response.json()

        except httpx.TimeoutException as exc:
            raise RemoteInferenceTimeoutError(
                "Remote classification request timed out."
            ) from exc

        except httpx.HTTPStatusError as exc:
            raise RemoteInferenceError(
                "Remote classification provider returned HTTP "
                f"{exc.response.status_code}."
            ) from exc

        except httpx.RequestError as exc:
            raise RemoteInferenceError(
                "Could not connect to the remote classification provider."
            ) from exc

        except ValueError as exc:
            raise RemoteInferenceError(
                "Remote classification provider returned invalid JSON."
            ) from exc

        if not isinstance(data, dict):
            raise RemoteInferenceError(
                "Remote classification response must be a JSON object."
            )

        try:
            return ClassificationResult(
                label=data["label"],
                confidence=data["confidence"],
                model_version=data["model_version"],
                needs_review=data.get("needs_review", False),
                explanation=data.get("explanation"),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise RemoteInferenceError(
                "Remote classification response has an invalid schema."
            ) from exc
