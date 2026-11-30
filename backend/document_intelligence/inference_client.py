"""Inference client using existing LLM provider."""

from backend.rag.llm.llm_provider import OpenAICompatibleLLM


class InferenceClient:
    """Client for inference using configured remote model endpoint."""

    def __init__(self, **kwargs):
        self.llm = OpenAICompatibleLLM(**kwargs)

    async def generate(self, prompt: str, **kwargs):
        return await self.llm.generate(prompt)

    async def generate_with_messages(self, messages: list, **kwargs):
        return await self.llm.generate_with_messages(messages, **kwargs)
