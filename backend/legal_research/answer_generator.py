"""Answer generator using existing LLM."""

from backend.services.case_chat import CaseChatService


class AnswerGenerator:
    def __init__(self):
        pass

    async def generate(self, query: str, evidence: list[dict], **kwargs):
        # For now, just return evidence summary - can integrate with CaseChatService if needed
        return None, []
