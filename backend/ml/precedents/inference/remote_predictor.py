import math
import os
from urllib.parse import urlparse

import httpx

from backend.ml.precedents.inference.predictor import (
    ModelNotAvailableError,
    PrecedentPredictor,
    RemoteInferenceError,
    RemoteInferenceTimeoutError,
)
from backend.ml.precedents.src.schemas import (
    PrecedentRequest,
    PrecedentResponse,
    PrecedentResult,
)


class RemotePrecedentPredictor(PrecedentPredictor):
    """Retrieve precedents through a configured remote HTTP endpoint."""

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
            else os.getenv("PRECEDENT_INFERENCE_URL")
        )

        if configured_url is not None:
            if not isinstance(configured_url, str) or not configured_url.strip():
                raise ValueError("endpoint_url must not be empty")
            parsed = urlparse(configured_url)
            if parsed.scheme not in {"http", "https"}:
                raise ValueError(f"Invalid URL scheme: {parsed.scheme}")
            if parsed.username or parsed.password:
                raise ValueError("URL cannot contain user credentials")

        self.endpoint_url = configured_url
        self.timeout_seconds = float(timeout_seconds)

    def predict(self, request: PrecedentRequest) -> PrecedentResponse:
        if not isinstance(request, PrecedentRequest):
            raise ValueError("request must be a PrecedentRequest")

        if not self.endpoint_url:
            raise ModelNotAvailableError(
                "PRECEDENT_INFERENCE_URL is not configured"
            )

        payload = {
            "query": request.query,
            "language": request.language,
            "top_k": request.top_k,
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
                "Remote precedent inference timed out"
            ) from exc

        except httpx.HTTPError as exc:
            raise RemoteInferenceError(
                "Remote precedent inference request failed"
            ) from exc

        except ValueError as exc:
            raise RemoteInferenceError(
                "Remote precedent endpoint returned invalid JSON"
            ) from exc

        if not isinstance(data, dict):
            raise RemoteInferenceError(
                "Remote precedent response must be a JSON object"
            )

        raw_results = data.get("results")
        model_name = data.get("model_name")
        model_version = data.get("model_version")

        if not isinstance(raw_results, list):
            raise RemoteInferenceError(
                "Remote precedent response results must be a JSON array"
            )

        if len(raw_results) > request.top_k:
            raise RemoteInferenceError(
                "Remote precedent response exceeds requested top_k"
            )

        try:
            results = []

            for item in raw_results:
                if not isinstance(item, dict):
                    raise ValueError(
                        "Each precedent result must be a JSON object"
                    )

                raw_source_url = item.get("source_url")
                valid_source_url = None
                if raw_source_url and isinstance(raw_source_url, str):
                    parsed_s = urlparse(raw_source_url.strip())
                    if parsed_s.scheme in {"http", "https"}:
                        valid_source_url = raw_source_url.strip()

                results.append(
                    PrecedentResult(
                        case_id=item.get("case_id", ""),
                        title=item.get("title", ""),
                        relevance_score=item.get("relevance_score", 0.0),
                        citation=item.get("citation"),
                        source_url=valid_source_url,
                        supporting_text=item.get("supporting_text"),
                    )
                )

            return PrecedentResponse(
                results=tuple(results),
                model_name=model_name or "",
                model_version=model_version or "",
            )

        except (TypeError, ValueError, OverflowError) as exc:
            raise RemoteInferenceError(
                "Remote precedent response failed validation"
            ) from exc
