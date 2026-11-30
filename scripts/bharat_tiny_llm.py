"""Bharat-Tiny-LLM chat interface (CPU).

Loads the 4-bit quantized Bharat-Tiny-LLM weights from the local Hugging Face
cache, dequantizes them into a Qwen2 model (see dequantize_bharat.py), and
exposes a small ``chat(messages)`` helper used by the LegalCase AI agents/tests.

The tokenizer is loaded directly from ``tokenizer.json`` (bypassing a
transformers 4.x incompatibility where ``extra_special_tokens`` is stored as a
list in ``tokenizer_config.json``).
"""

from __future__ import annotations

import torch
from safetensors import safe_open
from transformers import (
    AutoConfig,
    AutoModelForCausalLM,
    PreTrainedTokenizerFast,
)

from dequantize_bharat import (
    MODEL_PATH,
    GROUP_SIZE,
    BITS,
    dequantize_weight,
    unpack_uint32_to_int4,
)

_model = None
_tokenizer = None


def _load() -> None:
    global _model, _tokenizer
    if _model is not None:
        return

    # --- tokenizer: load straight from tokenizer.json ---------------------
    _tokenizer = PreTrainedTokenizerFast(
        tokenizer_file=MODEL_PATH + "/tokenizer.json"
    )
    # The config file omits these; set sensible defaults for generation.
    if _tokenizer.eos_token is None:
        _tokenizer.eos_token = "<|endoftext|>"
    if _tokenizer.pad_token is None:
        _tokenizer.pad_token = _tokenizer.eos_token

    # --- model: config + dequantized weights ------------------------------
    config = AutoConfig.from_pretrained(MODEL_PATH, trust_remote_code=True)
    model = AutoModelForCausalLM.from_config(config)
    model.eval()

    tensors = {}
    with safe_open(MODEL_PATH + "/model.safetensors", framework="pt") as f:
        for key in f.keys():
            tensors[key] = f.get_tensor(key)

    state_dict = {}
    for key, tensor in tensors.items():
        if tensor.dtype == torch.uint32 and key.endswith(".weight"):
            base_key = key.rsplit(".weight", 1)[0]
            scales_key = f"{base_key}.scales"
            zeros_key = f"{base_key}.biases"  # "biases" = zeros in this format
            if scales_key in tensors and zeros_key in tensors:
                scales = tensors[scales_key]
                zeros = tensors[zeros_key]
                out_features = tensor.shape[0]
                in_features = tensor.shape[1] * 8
                state_dict[key] = dequantize_weight(
                    tensor, scales, zeros, out_features, in_features
                )
            else:
                state_dict[key] = tensor
        else:
            state_dict[key] = tensor

    model.load_state_dict(state_dict, strict=False)
    model.eval()
    _model = model


def chat(messages: list[dict[str, str]], max_new_tokens: int = 64) -> str:
    """Return the model's completion for a list of chat messages."""

    _load()
    assert _model is not None and _tokenizer is not None

    prompt = "\n".join(
        f"{m.get('role', 'user')}: {m.get('content', '')}" for m in messages
    )
    prompt += "\nassistant:"

    inputs = _tokenizer(prompt, return_tensors="pt")
    with torch.no_grad():
        outputs = _model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            pad_token_id=_tokenizer.pad_token_id,
            eos_token_id=_tokenizer.eos_token_id,
        )
    text = _tokenizer.decode(outputs[0], skip_special_tokens=True)

    marker = "assistant:"
    idx = text.rfind(marker)
    if idx != -1:
        return text[idx + len(marker):].strip()
    return text.strip()


if __name__ == "__main__":
    print(
        chat(
            [
                {"role": "user", "content": "Chai peete hain?"},
            ],
        )
    )
