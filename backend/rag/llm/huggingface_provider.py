"""Hugging Face transformers LLM provider for LegalCase AI.

Runs a Hugging Face causal language model locally. Auto-detects GPU (CUDA)
when available, falls back to CPU otherwise. Optimized for low-latency CPU
inference with good accuracy through thread tuning and dtype selection.
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any, cast

import torch
from backend.core.config import get_settings

logger = logging.getLogger(__name__)


class HuggingFaceLLM:
    """Run a Hugging Face causal language model locally.

    Device selection:
      - ``cuda`` if CUDA is available (GPU)
      - ``cpu`` otherwise (CPU fallback)

    CPU optimizations:
      - Sets OMP/MKL thread counts for low latency
      - Uses float32 on CPU for stability and accuracy
      - Enables torch.compile when available (Python 3.8+, PyTorch 2.0+)
    """

    def __init__(
        self,
        *,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> None:
        settings = get_settings()
        self.model_id: str = model or settings.huggingface_model or settings.llm_model
        self.api_key: str = api_key or settings.huggingface_api_key or settings.llm_api_key or ""
        self.max_new_tokens: int = settings.huggingface_max_new_tokens or 256
        self.temperature: float = settings.huggingface_temperature or 0.1
        self.max_retries: int = settings.huggingface_max_retries or 2
        self.device: str = self._resolve_device(settings.huggingface_device or "auto")
        self.torch_dtype: str = settings.huggingface_torch_dtype or "auto"

        if not self.model_id:
            raise ValueError("HUGGINGFACE_MODEL is missing from the environment.")

        self._model: Any = None
        self._tokenizer: Any = None
        self._loaded: bool = False

    # ------------------------------------------------------------------ device

    @staticmethod
    def _resolve_device(requested: str) -> str:
        """Resolve the compute device: CUDA if available, else CPU."""

        if requested == "auto" or requested == "":
            if torch.cuda.is_available():
                return "cuda"
            return "cpu"
        return requested

    @staticmethod
    def _resolve_dtype(requested: str, device: str) -> Any:
        """Resolve torch dtype: float16 on CUDA, float32 on CPU."""

        if requested == "auto":
            if device == "cuda":
                return torch.float16
            return torch.float32
        dtype_map = {
            "auto": None,
            "float16": torch.float16,
            "bfloat16": torch.bfloat16,
            "float32": torch.float32,
        }
        return dtype_map.get(requested, torch.float32)

    @staticmethod
    def _configure_cpu_threads() -> None:
        """Tune CPU thread counts for low-latency inference."""

        try:
            num_cpu = os.cpu_count() or 4
            # Leave one core free for the OS / event loop
            worker_threads = max(1, num_cpu - 1)
            os.environ["OMP_NUM_THREADS"] = str(worker_threads)
            os.environ["MKL_NUM_THREADS"] = str(worker_threads)
            os.environ["TOKENIZERS_PARALLELISM"] = "false"
            torch.set_num_threads(worker_threads)
            torch.set_num_interop_threads(worker_threads)
            logger.info("CPU threads set to %d (of %d total)", worker_threads, num_cpu)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not set CPU thread counts: %s", exc)

    # ------------------------------------------------------------------ load

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return

        try:
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError(
                "Hugging Face provider requires transformers and torch. "
                "Install them with: pip install transformers torch"
            ) from exc

        if self.device == "cpu":
            self._configure_cpu_threads()

        logger.info(
            "Loading Hugging Face model %s on %s (dtype=%s)",
            self.model_id,
            self.device,
            self.torch_dtype,
        )

        try:
            self._tokenizer = AutoTokenizer.from_pretrained(
                self.model_id,
                token=self.api_key or None,
                trust_remote_code=False,
            )
        except Exception as exc:
            msg = str(exc)
            if "gated" in msg.lower() or "access" in msg.lower() or "401" in msg:
                raise RuntimeError(
                    f"Hugging Face model '{self.model_id}' is gated or requires authentication. "
                    "Set HUGGINGFACE_API_KEY with a valid token from "
                    "https://huggingface.co/settings/tokens and ensure it has access to the model."
                ) from exc
            raise

        if self._tokenizer.pad_token is None:
            self._tokenizer.pad_token = self._tokenizer.eos_token

        dtype = self._resolve_dtype(self.torch_dtype, self.device)

        try:
            self._model = AutoModelForCausalLM.from_pretrained(
                self.model_id,
                token=self.api_key or None,
                trust_remote_code=False,
                torch_dtype=dtype,
                device_map=self.device if self.device != "cpu" else None,
                low_cpu_mem_usage=True,
            )
        except Exception as exc:
            msg = str(exc)
            if "gated" in msg.lower() or "access" in msg.lower() or "401" in msg:
                raise RuntimeError(
                    f"Hugging Face model '{self.model_id}' is gated or requires authentication. "
                    "Set HUGGINGFACE_API_KEY with a valid token from "
                    "https://huggingface.co/settings/tokens and ensure it has access to the model."
                ) from exc
            raise

        if self.device == "cpu":
            self._model.to("cpu")

        self._model.eval()

        # Optional: torch.compile for faster CPU inference (PyTorch 2.0+ on Linux)
        import sys
        if self.device == "cpu" and hasattr(torch, "compile") and sys.platform != "win32":
            try:
                self._model = torch.compile(self._model, mode="reduce-overhead")
                logger.info("torch.compile enabled for CPU inference")
            except Exception as exc:  # noqa: BLE001
                logger.warning("torch.compile not available: %s", exc)

        self._loaded = True
        logger.info("Hugging Face model %s loaded on %s", self.model_id, self.device)

    # --------------------------------------------------------------- chat

    def _messages_to_prompt(
        self,
        messages: list[dict[str, Any]],
    ) -> str:
        """Convert chat messages to a single prompt string."""

        if hasattr(self._tokenizer, "apply_chat_template") and self._tokenizer.chat_template:
            try:
                return self._tokenizer.apply_chat_template(
                    cast(Any, messages),
                    tokenize=False,
                    add_generation_prompt=True,
                )
            except Exception:  # pragma: no cover - best effort fallback
                logger.debug("apply_chat_template failed, falling back to manual format")

        parts: list[str] = []
        for message in messages:
            role = message.get("role", "user")
            content = str(message.get("content", ""))
            # Neutralize spoofed role prefixes inside content
            safe_content = re.sub(r"(?i)\n(system|assistant|user)\s*:\s*", r"\n\1 - ", content)
            if role == "system":
                parts.append(f"System: {safe_content}")
            elif role == "assistant":
                parts.append(f"Assistant: {safe_content}")
            else:
                parts.append(f"User: {safe_content}")
        parts.append("Assistant:")
        return "\n\n".join(parts)

    # ------------------------------------------------------------ generate

    async def _call(
        self,
        messages: list[dict[str, Any]],
        max_tokens: int,
        temperature: float,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                self._ensure_loaded()

                prompt = self._messages_to_prompt(messages)

                import torch

                inputs = self._tokenizer(
                    prompt,
                    return_tensors="pt",
                    truncation=True,
                    max_length=2048,
                )
                if self.device != "cpu":
                    inputs = {k: v.to(self.device) for k, v in inputs.items()}

                with torch.no_grad():
                    output_ids = self._model.generate(
                        **inputs,
                        max_new_tokens=max_tokens,
                        temperature=max(temperature, 0.01),
                        do_sample=temperature > 0,
                        pad_token_id=self._tokenizer.pad_token_id,
                        eos_token_id=self._tokenizer.eos_token_id,
                    )

                input_len = inputs["input_ids"].shape[1]
                new_ids = output_ids[0][input_len:]
                text = self._tokenizer.decode(new_ids, skip_special_tokens=True)

                if not isinstance(text, str) or not text.strip():
                    raise RuntimeError("The LLM returned an empty response.")
                return text.strip()
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt < self.max_retries:
                    await asyncio.sleep(0.5 * (attempt + 1))
        raise RuntimeError(f"LLM request failed: {last_exc}")

    async def generate_with_messages(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        return await self._call(
            messages,
            max_tokens if max_tokens is not None else self.max_new_tokens,
            temperature if temperature is not None else self.temperature,
            response_format,
        )

    async def generate(self, prompt: str) -> str:
        return await self.generate_with_messages(
            [{"role": "user", "content": prompt}],
        )

    async def health_check(self) -> bool:
        try:
            self._ensure_loaded()
            return True
        except Exception:  # noqa: BLE001
            return False

    async def close(self) -> None:
        if self._model is not None and self.device == "cuda":
            try:
                import torch

                torch.cuda.empty_cache()
            except Exception:  # noqa: BLE001
                pass
