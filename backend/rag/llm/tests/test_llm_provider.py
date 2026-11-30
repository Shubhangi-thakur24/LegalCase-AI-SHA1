from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from backend.rag.llm.llm_provider import OpenAICompatibleLLM


@pytest.mark.asyncio
async def test_health_check_uses_chat_completion_without_listing_models():
    llm = object.__new__(OpenAICompatibleLLM)
    llm.model = "test-model"
    llm.client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=AsyncMock(return_value=SimpleNamespace(choices=[object()]))
            )
        ),
        models=SimpleNamespace(list=AsyncMock()),
    )

    assert await llm.health_check()
    llm.client.chat.completions.create.assert_awaited_once_with(
        model="test-model",
        messages=[{"role": "user", "content": "Reply OK."}],
        max_tokens=1,
        temperature=0,
    )
    llm.client.models.list.assert_not_awaited()
