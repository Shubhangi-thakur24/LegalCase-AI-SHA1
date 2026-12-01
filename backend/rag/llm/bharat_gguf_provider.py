
from __future__ import annotations

import asyncio
import threading
from pathlib import Path
from typing import Any

from backend.core.config import get_settings


_MODEL: Any | None = None
_MODEL_LOCK = threading.Lock()
_INFERENCE_LOCK = threading.Lock()


class BharatGGUFProvider:
    """Lazy-loaded local Bharat-Tiny-LLM GGUF provider."""

    def __init__(self) -> None:
        settings = get_settings()

        if not settings.bharat_gguf_model_path:
            raise ValueError(
                "BHARAT_GGUF_MODEL_PATH is missing from the environment."
            )

        self.model_path = Path(settings.bharat_gguf_model_path)
        self.model = "Bharat-Tiny-LLM-GGUF"
        self.n_ctx = settings.bharat_gguf_n_ctx
        self.n_threads = settings.bharat_gguf_n_threads
        self.n_batch = settings.bharat_gguf_n_batch

    def _get_model(self) -> Any:
        global _MODEL

        if not self.model_path.is_file():
            raise FileNotFoundError(
                f"GGUF model file not found: {self.model_path}"
            )

        if _MODEL is None:
            with _MODEL_LOCK:
                if _MODEL is None:
                    from llama_cpp import Llama

                    _MODEL = Llama(
                        model_path=str(self.model_path),
                        n_ctx=self.n_ctx,
                        n_threads=self.n_threads,
                        n_batch=self.n_batch,
                        use_mmap=True,
                        verbose=False,
                    )

        return _MODEL

    def _generate_sync(
        self,
        messages: list[dict[str, Any]],
        max_tokens: int,
        temperature: float,
        response_format: dict[str, Any] | None,
    ) -> str:
        model = self._get_model()

        request_kwargs: dict[str, Any] = {
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": 0.85,
        }

        # Enable constrained JSON generation when requested by Saar.
        if response_format is not None:
            request_kwargs["response_format"] = response_format

        with _INFERENCE_LOCK:
            response = model.create_chat_completion(**request_kwargs)

            choice = response["choices"][0]

        content = choice["message"]["content"]
        finish_reason = choice.get("finish_reason")

        usage = response.get("usage", {})

        if not isinstance(content, str) or not content.strip():
            raise RuntimeError(
                "Bharat-Tiny-LLM returned an empty response."
            )

        return content.strip()

    async def generate_with_messages(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 512,
        temperature: float = 0.1,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        return await asyncio.to_thread(
            self._generate_sync,
            messages,
            max_tokens,
            temperature,
            response_format,
        )

    async def generate(self, prompt: str) -> str:
        return await self.generate_with_messages(
            [{"role": "user", "content": prompt}]
        )

    async def health_check(self) -> bool:
        return self.model_path.is_file()



