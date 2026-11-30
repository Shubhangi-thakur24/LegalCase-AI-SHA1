
from pathlib import Path
from llama_cpp import Llama

MODEL_PATH = Path(
    r"D:\AI-Models\Bharat-Tiny-LLM-GGUF\bharat-tiny-llm-q4_k_m.gguf"
)

def main():
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(f"Model not found: {MODEL_PATH}")

    print("Loading Bharat-Tiny-LLM...")
    print("Model:", MODEL_PATH)

    llm = Llama(
        model_path=str(MODEL_PATH),
        n_ctx=512,
        n_threads=4,
        n_batch=64,
        use_mmap=True,
        verbose=True,
    )

    print("\nModel loaded successfully.")
    print("Running inference...\n")

    response = llm.create_chat_completion(
        messages=[
            {
                "role": "user",
                "content": "Explain artificial intelligence in simple Hindi."
            }
        ],
        max_tokens=64,
        temperature=0.3,
        top_p=0.85,
    )

    answer = response["choices"][0]["message"]["content"]

    print("MODEL RESPONSE:")
    print(answer)

    print("\nINFERENCE SUCCESSFUL")

    del llm


if __name__ == "__main__":
    main()
