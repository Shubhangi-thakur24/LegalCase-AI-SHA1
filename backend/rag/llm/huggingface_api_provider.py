"""Hugging Face Inference Providers chat-completion client.

The model runs remotely. This module does not download or load model weights
into the application process.
"""

from __future__ import annotations

import asyncio
import logging
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from typing import Any

import httpx

from backend.core.config import get_settings

logger = logging.getLogger(__name__)

_TRANSIENT_STATUS_CODES = {408, 409, 425, 429, 500, 502, 503, 504}


class HuggingFaceAPILLM:
    """Call Hugging Face's OpenAI-compatible chat-completions endpoint."""

    def __init__(
        self,
        *,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> None:
        settings = get_settings()

        self.model_id = (
            model or settings.huggingface_model or ""
        ).strip()
        self.api_key = (
            api_key
            or settings.huggingface_api_key
            or ""
        ).strip()

        configured_base_url = (
            base_url
            or settings.huggingface_base_url
            or "https://router.huggingface.co/v1"
        ).strip().rstrip("/")

        if configured_base_url.endswith("/chat/completions"):
            self.chat_completions_url = configured_base_url
            self.api_base_url = configured_base_url.rsplit(
                "/chat/completions", 1
            )[0]
        elif configured_base_url.endswith("/v1"):
            self.api_base_url = configured_base_url
            self.chat_completions_url = (
                f"{configured_base_url}/chat/completions"
            )
        else:
            self.api_base_url = configured_base_url
            self.chat_completions_url = (
                f"{configured_base_url}/v1/chat/completions"
            )

        self.max_new_tokens = max(
            1, int(settings.huggingface_max_new_tokens or 512)
        )
        self.temperature = float(settings.huggingface_temperature or 0.1)
        self.max_retries = max(
            0, int(settings.huggingface_max_retries or 2)
        )
        self.timeout = max(
            1.0, float(settings.llm_timeout_seconds or 120.0)
        )

        if not self.model_id:
            raise ValueError(
                "HUGGINGFACE_MODEL is not configured. Set it to a model "
                "available through Hugging Face Inference Providers."
            )

        # Delay the missing-token error until a request is made so application
        # startup and non-LLM routes can still be used.
        self._client: httpx.AsyncClient | None = None

    def _ensure_client(self) -> httpx.AsyncClient:
        """Create the reusable HTTP client only when it is first needed."""
        if self._client is None:
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"

            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout),
                headers=headers,
            )
        return self._client

    @staticmethod
    def _validate_messages(
        messages: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Validate and normalize messages without flattening chat roles."""
        if not isinstance(messages, list) or not messages:
            raise ValueError("At least one chat message is required.")

        normalized: list[dict[str, Any]] = []
        allowed_roles = {"system", "user", "assistant", "tool"}

        for index, message in enumerate(messages):
            if not isinstance(message, dict):
                raise ValueError(
                    f"Message at index {index} must be a dictionary."
                )

            role = message.get("role")
            if role not in allowed_roles:
                raise ValueError(
                    f"Unsupported chat role at index {index}: {role!r}."
                )

            if "content" not in message:
                raise ValueError(
                    f"Message at index {index} is missing content."
                )

            normalized_message = {
                "role": role,
                "content": message["content"],
            }

            # Preserve optional tool-call fields used by compatible callers.
            for optional_key in ("name", "tool_call_id", "tool_calls"):
                if optional_key in message:
                    normalized_message[optional_key] = message[optional_key]

            normalized.append(normalized_message)

        return normalized

    @staticmethod
    def _retry_delay(response: httpx.Response, attempt: int) -> float:
        """Respect Retry-After when supplied; otherwise use bounded backoff."""
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return min(30.0, max(0.0, float(retry_after)))
            except ValueError:
                try:
                    retry_at = parsedate_to_datetime(retry_after)
                    if retry_at.tzinfo is None:
                        retry_at = retry_at.replace(tzinfo=timezone.utc)
                    seconds = (
                        retry_at - datetime.now(timezone.utc)
                    ).total_seconds()
                    return min(30.0, max(0.0, seconds))
                except (TypeError, ValueError, OverflowError):
                    pass

        return min(8.0, 0.75 * (2 ** attempt))

    @staticmethod
    def _error_message(response: httpx.Response) -> str:
        """Extract a safe, concise provider error without exposing secrets."""
        try:
            data = response.json()
            if isinstance(data, dict):
                detail = data.get("error") or data.get("message")
                if isinstance(detail, dict):
                    detail = detail.get("message") or str(detail)
                if detail:
                    return str(detail)[:500]
        except (ValueError, TypeError):
            pass

        return response.text[:500] if response.text else "No error details returned."

    async def _call(
        self,
        messages: list[dict[str, Any]],
        max_tokens: int,
        temperature: float,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        if not self.api_key:
            raise RuntimeError(
                "HUGGINGFACE_API_KEY is missing. Configure a Hugging Face "
                "token with permission to call Inference Providers."
            )

        normalized_messages = self._validate_messages(messages)
        token_limit = max(1, int(max_tokens))
        request_temperature = max(0.0, min(2.0, float(temperature)))

        payload: dict[str, Any] = {
            "model": self.model_id,
            "messages": normalized_messages,
            "max_tokens": token_limit,
            "temperature": request_temperature,
            "stream": False,
        }

        # Structured output is model/provider-dependent. Forward the caller's
        # request instead of silently ignoring it; surface provider rejection.
        if response_format is not None:
            payload["response_format"] = response_format

        client = self._ensure_client()
        last_error: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response = await client.post(
                    self.chat_completions_url,
                    json=payload,
                )

                if response.status_code in _TRANSIENT_STATUS_CODES:
                    detail = self._error_message(response)
                    if attempt < self.max_retries:
                        await asyncio.sleep(
                            self._retry_delay(response, attempt)
                        )
                        continue
                    raise RuntimeError(
                        "Hugging Face Inference Providers returned "
                        f"HTTP {response.status_code}: {detail}"
                    )

                if response.status_code == 401:
                    raise RuntimeError(
                        "Hugging Face authentication failed (HTTP 401). "
                        "Check HUGGINGFACE_API_KEY and its Inference Providers permission."
                    )

                if response.status_code == 403:
                    raise RuntimeError(
                        "Hugging Face denied access (HTTP 403). Check the "
                        "token permissions and whether the selected model "
                        "requires additional access approval."
                    )

                if response.status_code == 404:
                    raise RuntimeError(
                        "The requested Hugging Face model or chat endpoint "
                        "was not found (HTTP 404). Check HUGGINGFACE_MODEL "
                        "and confirm that the model is available through "
                        "Inference Providers."
                    )

                if response.status_code == 400:
                    detail = self._error_message(response)
                    raise RuntimeError(
                        "Hugging Face rejected the request (HTTP 400). "
                        "Check the model's supported parameters and "
                        f"response_format settings. Provider detail: {detail}"
                    )

                if response.is_error:
                    detail = self._error_message(response)
                    raise RuntimeError(
                        f"Hugging Face request failed (HTTP "
                        f"{response.status_code}): {detail}"
                    )

                try:
                    data = response.json()
                except ValueError as exc:
                    raise RuntimeError(
                        "Hugging Face returned a response that was not valid JSON."
                    ) from exc

                try:
                    content = data["choices"][0]["message"]["content"]
                except (KeyError, IndexError, TypeError) as exc:
                    raise RuntimeError(
                        "Hugging Face returned an unexpected chat-completion "
                        "response; expected choices[0].message.content."
                    ) from exc

                if isinstance(content, list):
                    # Some compatible models return content as typed blocks.
                    text_parts = [
                        item.get("text", "")
                        for item in content
                        if isinstance(item, dict)
                        and item.get("type") in {"text", "output_text"}
                    ]
                    content = "".join(text_parts)

                if not isinstance(content, str) or not content.strip():
                    raise RuntimeError(
                        "Hugging Face returned an empty assistant response."
                    )

                return content.strip()

            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last_error = exc
                if attempt >= self.max_retries:
                    break
                await asyncio.sleep(min(8.0, 0.75 * (2 ** attempt)))

        raise RuntimeError(
            "Hugging Face request could not be completed after "
            f"{self.max_retries + 1} attempt(s): "
            f"{type(last_error).__name__ if last_error else 'unknown network error'}."
        ) from last_error

    async def generate_with_messages(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        """Generate a response from role-preserving chat messages."""
        return await self._call(
            messages,
            max_tokens if max_tokens is not None else self.max_new_tokens,
            temperature if temperature is not None else self.temperature,
            response_format,
        )

    async def generate(self, prompt: str) -> str:
        """Generate a response from a single user prompt."""
        return await self.generate_with_messages(
            [{"role": "user", "content": prompt}],
        )

    async def health_check(self) -> bool:
        """Check router access and whether the configured model is listed.

        This is a provider/model availability check, not a live generation
        test. Use an inference smoke test to verify an actual completion.
        """
        if not self.api_key or not self.model_id:
            return False

        client = self._ensure_client()
        try:
            response = await client.get(f"{self.api_base_url}/models")
            if response.status_code != 200:
                return False

            data = response.json()
            models = data.get("data", []) if isinstance(data, dict) else []
            configured_model = self.model_id.split(":", 1)[0]

            return any(
                isinstance(item, dict)
                and str(item.get("id", "")).split(":", 1)[0]
                == configured_model
                for item in models
            )
        except (httpx.HTTPError, ValueError, TypeError):
            logger.warning(
                "Hugging Face model availability check failed.",
                exc_info=True,
            )
            return False

    async def close(self) -> None:
        """Close the underlying HTTP connection pool."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None
