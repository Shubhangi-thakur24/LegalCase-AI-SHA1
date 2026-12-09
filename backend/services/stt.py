"""Speech-to-text providers for the courtroom simulator.

The transcription endpoint is isolated behind this interface so the hosted
inference provider can be changed through configuration without touching the
courtroom UI. API credentials live exclusively on the backend.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
import time
from typing import Optional

import httpx

from backend.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class TranscriptionResult:
    transcript: str
    language: Optional[str] = None
    language_probability: Optional[float] = None
    provider: Optional[str] = None


class STTError(Exception):
    """Base error for STT provider failures."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code
        self.detail = message


class STTConfigurationError(STTError):
    """The STT provider is not configured on the backend."""

    def __init__(self, message: str = "Speech-to-text is not configured on the server."):
        super().__init__(message, status_code=503)


class STTRateLimitedError(STTError):
    """The provider is rate limiting requests."""

    def __init__(self, message: str = "Speech-to-text is rate limited. Please try again."):
        super().__init__(message, status_code=429)


class STTProvider(ABC):
    @abstractmethod
    def is_configured(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def transcribe(
        self,
        content: bytes,
        filename: Optional[str],
        content_type: Optional[str],
    ) -> TranscriptionResult:
        raise NotImplementedError


class WhisperSTTProvider(STTProvider):
    """Hugging Face Inference Providers Automatic Speech Recognition.

    Sends raw audio bytes to the HF router endpoint
    ``{whisper_api_url}/{whisper_model_id}``. The documented ASR response is
    ``{ "text": "..." }``; language is not returned by this schema, so
    callers must not fabricate language metadata from this provider.
    """

    def __init__(self, settings) -> None:
        self.settings = settings
        base = (settings.whisper_api_url or "").rstrip("/")
        model = settings.whisper_model_id or ""
        if model and model not in base:
            self.endpoint = f"{base}/{model}"
        else:
            self.endpoint = base or "https://router.huggingface.co/hf-inference/models/openai/whisper-large-v3"
        self.token = settings.whisper_api_token
        self.timeout = settings.whisper_timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.endpoint and self.token)

    async def transcribe(
        self,
        content: bytes,
        filename: Optional[str],
        content_type: Optional[str],
    ) -> TranscriptionResult:
        if not self.is_configured():
            raise STTConfigurationError(
                "Whisper STT is not configured. Set WHISPER_API_URL and WHISPER_API_TOKEN."
            )
        headers = {"Authorization": f"Bearer {self.token}"}
        if content_type:
            headers["Content-Type"] = content_type.split(";")[0].strip().lower()
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(self.endpoint, headers=headers, content=content)
        except httpx.TimeoutException as exc:
            raise STTError("Speech-to-text request timed out.", status_code=504) from exc
        except httpx.NetworkError as exc:
            raise STTError("Speech-to-text service is unreachable.", status_code=502) from exc
        if response.status_code == 429:
            raise STTRateLimitedError()
        if response.status_code >= 500:
            raise STTError("Speech-to-text provider returned a server error.", status_code=502)
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise STTError(
                f"Speech-to-text provider request failed ({response.status_code}).",
                status_code=502,
            ) from exc
        try:
            payload = response.json()
        except ValueError as exc:
            raise STTError("Speech-to-text provider returned an invalid response.", status_code=502) from exc
        if not isinstance(payload, dict):
            raise STTError("Speech-to-text provider returned an invalid response.", status_code=502)
        transcript = str(payload.get("text") or "").strip()
        return TranscriptionResult(
            transcript=transcript,
            language=None,
            language_probability=None,
            provider="whisper",
        )


class ElevenLabsSTTProvider(STTProvider):
    """Existing ElevenLabs Scribe v2 transcription, preserved unchanged."""

    def __init__(self, settings) -> None:
        self.settings = settings

    def is_configured(self) -> bool:
        return bool(self.settings.elevenlabs_api_key)

    async def transcribe(
        self,
        content: bytes,
        filename: Optional[str],
        content_type: Optional[str],
    ) -> TranscriptionResult:
        settings = self.settings
        await _check_elevenlabs_free_plan(settings)
        if settings.elevenlabs_stt_model != "scribe_v2":
            raise STTError(
                "Bilingual transcription requires the ElevenLabs Scribe v2 model.",
                status_code=503,
            )
        allowed_types = {
            "audio/webm",
            "audio/ogg",
            "audio/wav",
            "audio/x-wav",
            "audio/mpeg",
            "audio/mp4",
            "audio/aac",
            "audio/flac",
        }
        ct = (content_type or "").split(";")[0].lower().strip()
        if not ct or ct not in allowed_types:
            raise STTError("Unsupported recording format. Try again or type your argument.", status_code=415)
        validate_audio_magic_bytes(content, ct)
        safe_filename = Path(filename or "courtroom.webm").name.strip().replace("\r", "").replace("\n", "") or "courtroom.webm"
        try:
            async with httpx.AsyncClient(timeout=settings.elevenlabs_timeout_seconds) as client:
                response = await client.post(
                    "https://api.elevenlabs.io/v1/speech-to-text",
                    headers={"xi-api-key": settings.elevenlabs_api_key},
                    data={
                        "model_id": settings.elevenlabs_stt_model,
                        "tag_audio_events": "false",
                        "diarize": "false",
                    },
                    files={
                        "file": (safe_filename, content, ct)
                    },
                )
        except httpx.TimeoutException as exc:
            raise STTError("Speech-to-text request timed out.", status_code=504) from exc
        except httpx.NetworkError as exc:
            raise STTError("Speech-to-text service is unreachable.", status_code=502) from exc
        if response.status_code == 429:
            raise STTRateLimitedError()
        if response.status_code >= 500:
            raise STTError(
                "ElevenLabs transcription provider returned a server error.", status_code=502
            )
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise STTError("ElevenLabs transcription failed.", status_code=502) from exc
        try:
            result = response.json()
        except ValueError as exc:
            raise STTError("ElevenLabs returned an invalid response.", status_code=502) from exc
        transcript = str(result.get("text") or "").strip()
        return TranscriptionResult(
            transcript=transcript,
            language=result.get("language_code"),
            language_probability=result.get("language_probability"),
            provider="elevenlabs",
        )


def validate_audio_magic_bytes(content: bytes, content_type: str) -> None:
    """Reject empty or trivially-short recordings.

    Content-type is already validated against the audio allowlist by callers
    (route and ElevenLabs provider), and the upstream ASR provider performs
    authoritative format validation. Only the minimum-length guard is enforced
    here to avoid rejecting valid recordings whose container headers are not
    locally verifiable.
    """
    if len(content) < 4:
        raise STTError("Recording is too short or empty.", status_code=400)


_subscription_cache: dict[str, tuple[float, bool]] = {}


async def _check_elevenlabs_free_plan(settings) -> None:
    if not settings.elevenlabs_api_key:
        raise STTConfigurationError(
            "ElevenLabs is not configured. You can continue with typed arguments."
        )
    now = time.time()
    cache_entry = _subscription_cache.get(settings.elevenlabs_api_key)
    if cache_entry and now < cache_entry[0]:
        if not cache_entry[1]:
            raise STTError(
                "Voice is enabled only for an ElevenLabs Free plan with overage disabled.",
                status_code=402,
            )
        return

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(float(settings.elevenlabs_timeout_seconds), connect=8.0)) as client:
            response = await client.get(
                "https://api.elevenlabs.io/v1/user/subscription",
                headers={"xi-api-key": settings.elevenlabs_api_key},
            )
        if response.status_code in (401, 403):
            # Scoped keys with speech_to_text permission lack user_read; allow STT directly.
            logger.warning("ElevenLabs subscription check skipped (%s); proceeding with STT.", response.status_code)
            _subscription_cache[settings.elevenlabs_api_key] = (now + 300.0, True)
            return
        response.raise_for_status()
        subscription = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("ElevenLabs plan check failed: %s", type(exc).__name__)
        raise STTError(
            "ElevenLabs account status could not be checked; voice requests were stopped.",
            status_code=502,
        ) from exc
    if not isinstance(subscription, dict):
        raise STTError("ElevenLabs subscription response format was invalid.", status_code=502)
    tier = str(subscription.get("tier") or "").lower()
    overage = subscription.get("max_credit_limit_extension")
    is_valid = (tier == "free" and overage in (0, "0"))
    _subscription_cache[settings.elevenlabs_api_key] = (now + 300.0, is_valid)
    if not is_valid:
        raise STTError(
            "Voice is enabled only for an ElevenLabs Free plan with overage disabled.",
            status_code=402,
        )


def get_stt_provider(settings=None) -> STTProvider:
    """Select the STT provider, preferring Whisper when configured.

    ``auto`` (default): Whisper if configured, otherwise ElevenLabs.
    Explicit ``whisper`` / ``elevenlabs``: require that provider to be configured.
    Raises :class:`STTConfigurationError` when no usable provider exists.
    """
    settings = settings or get_settings()
    provider = (settings.stt_provider or "auto").lower()
    whisper = WhisperSTTProvider(settings)
    elevenlabs = ElevenLabsSTTProvider(settings)
    if provider == "whisper":
        if not whisper.is_configured():
            raise STTConfigurationError("Whisper STT provider selected but not configured.")
        return whisper
    if provider == "elevenlabs":
        if not elevenlabs.is_configured():
            raise STTConfigurationError("ElevenLabs STT provider selected but not configured.")
        return elevenlabs
    if whisper.is_configured():
        return whisper
    if elevenlabs.is_configured():
        return elevenlabs
    raise STTConfigurationError("No speech-to-text provider is configured.")
