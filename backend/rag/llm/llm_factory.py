"""Factory for the configured KanoonDrishti AI LLM."""

from backend.rag.llm.llm_provider import OpenAICompatibleLLM


class LLMFactory:
    @staticmethod
    def create() -> OpenAICompatibleLLM:
        """Create the configured OpenAI-compatible provider."""
        return OpenAICompatibleLLM()
