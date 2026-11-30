"""Manually dequantize Bharat-Tiny-LLM 4-bit quantized weights and load into Qwen2."""

from __future__ import annotations

import re
from pathlib import Path

import torch
from safetensors import safe_open
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_PATH = r"C:\Users\HP\.cache\huggingface\hub\models--eulogik--Bharat-Tiny-LLM\snapshots\85154feb016a9681a944fc5a68026c11a5b9ba95"

GROUP_SIZE = 64  # from config: quantization.group_size
BITS = 4  # from config: quantization.bits


def unpack_uint32_to_int4(x: torch.Tensor) -> torch.Tensor:
    """Unpack a uint32 tensor where each uint32 packs 8 int4 values.

    Input shape: [..., N] where each element is uint32 containing 8 int4 values
    Output shape: [..., N * 8] where each element is int4 (0-15)
    """
    *dims, n = x.shape
    x = x.view(torch.uint8).view(*dims, n, 4)  # split into 4 bytes per uint32
    # Each byte contains 2 int4 values (high nibble, low nibble)
    high = (x >> 4) & 0x0F
    low = x & 0x0F
    # Interleave: [byte0_low, byte0_high, byte1_low, byte1_high, ...]
    x = torch.stack([low, high], dim=-1).view(*dims, n * 8)
    return x


def dequantize_weight(
    q_weight: torch.Tensor,
    scales: torch.Tensor,
    zeros: torch.Tensor,
    out_features: int,
    in_features: int,
) -> torch.Tensor:
    """Dequantize a 4-bit quantized weight matrix.

    q_weight: [out_features, in_features // 8] uint32
    scales: [out_features, in_features // group_size] bfloat16
    zeros: [out_features, in_features // group_size] bfloat16
    Returns: [out_features, in_features] float32
    """
    # Unpack uint32 to int4
    q = unpack_uint32_to_int4(q_weight)  # [out_features, in_features]
    q = q.to(torch.float32)

    # Reshape scales and zeros to match groups
    # scales: [out_features, num_groups] where num_groups = in_features // group_size
    # zeros: [out_features, num_groups]
    num_groups = in_features // GROUP_SIZE

    # Expand scales and zeros to match the full in_features dimension
    # Each group of GROUP_SIZE input features shares the same scale and zero
    scales_expanded = scales.repeat_interleave(GROUP_SIZE, dim=1)  # [out_features, in_features]
    zeros_expanded = zeros.repeat_interleave(GROUP_SIZE, dim=1)  # [out_features, in_features]

    # Dequantize: real = (q - zero) * scale
    real = (q - zeros_expanded.to(torch.float32)) * scales_expanded.to(torch.float32)
    return real


def load_and_dequantize(model_path: str):
    """Load the quantized model, dequantize weights, and return model + tokenizer."""

    # Load tokenizer first
    tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)

    # Load all tensors from safetensors
    tensors = {}
    with safe_open(model_path + "/model.safetensors", framework="pt") as f:
        for key in f.keys():
            tensors[key] = f.get_tensor(key)

    # Build dequantized state dict
    state_dict = {}

    for key, tensor in tensors.items():
        if tensor.dtype == torch.uint32 and key.endswith(".weight"):
            # This is a quantized weight - need to dequantize
            # Find corresponding scales and zeros
            base_key = key.rsplit(".weight", 1)[0]
            scales_key = f"{base_key}.scales"
            zeros_key = f"{base_key}.biases"  # In this format, "biases" = zeros

            if scales_key in tensors and zeros_key in tensors:
                scales = tensors[scales_key]
                zeros = tensors[zeros_key]

                # Determine out_features and in_features from the q_weight shape
                # q_weight: [out_features, in_features // 8]
                out_features = tensor.shape[0]
                in_features = tensor.shape[1] * 8  # Each uint32 stores 8 int4 values

                print(f"Dequantizing {key}: [{out_features}, {in_features}]")
                dequantized = dequantize_weight(tensor, scales, zeros, out_features, in_features)
                state_dict[key] = dequantized
            else:
                print(f"WARNING: No scales/zeros for {key}, skipping")
                state_dict[key] = tensor
        else:
            # Non-quantized tensor (norm weights, embeddings, biases, etc.)
            state_dict[key] = tensor

    # Create model from config only (no weight loading), then load dequantized weights
    from transformers import AutoConfig

    print("Creating Qwen2 config...")
    config = AutoConfig.from_pretrained(model_path, trust_remote_code=True)
    model = AutoModelForCausalLM.from_config(config)
    model.eval()

    # Load the dequantized state dict
    print("Loading dequantized weights into model...")
    model.load_state_dict(state_dict, strict=False)
    model.eval()

    return model, tokenizer


if __name__ == "__main__":
    print("=" * 60)
    print("Loading Bharat-Tiny-LLM with manual dequantization")
    print("=" * 60)

    model, tokenizer = load_and_dequantize(MODEL_PATH)
    print("\nModel loaded successfully!")

    # Test generation
    print("\nTesting generation...")
    test_prompts = [
        "The capital of India is",
        "Hello, how are you?",
        "What is 2 + 2?",
    ]

    for prompt in test_prompts:
        inputs = tokenizer(prompt, return_tensors="pt")
        with torch.no_grad():
            outputs = model.generate(
                **inputs,
                max_new_tokens=15,
                do_sample=False,
                pad_token_id=tokenizer.eos_token_id,
            )
        text = tokenizer.decode(outputs[0], skip_special_tokens=True)
        print(f"Prompt: {prompt!r}")
        print(f"Generated: {text!r}")
        print()
