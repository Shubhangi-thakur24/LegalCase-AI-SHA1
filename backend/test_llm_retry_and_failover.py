from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.rag.llm.failover_provider import FailoverLLM
from backend.rag.llm.llm_provider import OpenAICompatibleLLM


class ProviderError(Exception):
    def __init__(self, status_code: int, retry_after: str | None = None):
        super().__init__("private provider detail")
        self.status_code = status_code
        self.response = SimpleNamespace(headers={"retry-after": retry_after} if retry_after else {})


def _llm(max_retries=2):
    llm = OpenAICompatibleLLM.__new__(OpenAICompatibleLLM)
    llm.model = "gemini-test"
    llm.max_retries = max_retries
    llm.client = MagicMock()
    llm.client.chat.completions.create = AsyncMock()
    return llm


def _response(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


@pytest.mark.asyncio
async def test_retries_transient_503_then_returns_response(monkeypatch):
    llm = _llm()
    llm.client.chat.completions.create.side_effect = [ProviderError(503), _response("grounded")]
    sleep = AsyncMock()
    monkeypatch.setattr("backend.rag.llm.llm_provider.asyncio.sleep", sleep)

    assert await llm.generate_with_messages([{"role": "user", "content": "question"}]) == "grounded"
    assert llm.client.chat.completions.create.await_count == 2
    sleep.assert_awaited_once()


def test_provider_timeouts_are_classified_as_transient():
    from openai import APITimeoutError

    assert OpenAICompatibleLLM._is_transient(TimeoutError())
    assert OpenAICompatibleLLM._is_transient(APITimeoutError(request=MagicMock()))


@pytest.mark.asyncio
async def test_retry_after_is_respected_and_auth_error_is_not_retried(monkeypatch):
    llm = _llm()
    llm.client.chat.completions.create.side_effect = [ProviderError(429, "3"), _response("ok")]
    sleep = AsyncMock()
    monkeypatch.setattr("backend.rag.llm.llm_provider.asyncio.sleep", sleep)
    assert await llm.generate_with_messages([{"role": "user", "content": "q"}]) == "ok"
    sleep.assert_awaited_once_with(3.0)

    llm.client.chat.completions.create.reset_mock()
    llm.client.chat.completions.create.side_effect = ProviderError(401)
    with pytest.raises(RuntimeError, match="bounded retries") as err:
        await llm.generate_with_messages([{"role": "user", "content": "q"}])
    assert llm.client.chat.completions.create.await_count == 1
    assert "private provider detail" not in str(err.value)


@pytest.mark.asyncio
async def test_persistent_503_fails_over_after_retry_budget(monkeypatch):
    gemini = _llm(max_retries=2)
    gemini.client.chat.completions.create.side_effect = ProviderError(503)
    sleep = AsyncMock()
    monkeypatch.setattr("backend.rag.llm.llm_provider.asyncio.sleep", sleep)

    class KodeKey:
        model = "claude-haiku-5-5"

        async def generate_with_messages(self, *args, **kwargs):
            return "fallback answer"

    result = await FailoverLLM(primary=gemini, fallback=KodeKey(), cooldown_seconds=0).generate_with_messages([])
    assert result == "fallback answer"
    assert gemini.client.chat.completions.create.await_count == 3
    assert sleep.await_count == 2


@pytest.mark.asyncio
async def test_failover_uses_fallback_before_stream_output_and_never_restarts_partial():
    class Primary:
        model = "gemini"

        async def generate_with_messages(self, *args, **kwargs):
            raise RuntimeError("Gemini unavailable")

        async def stream_with_messages(self, *args, **kwargs):
            raise RuntimeError("Gemini unavailable")
            yield "unreachable"

    class Fallback:
        model = "claude-haiku-5-5"

        async def generate_with_messages(self, *args, **kwargs):
            return "fallback answer"

        async def stream_with_messages(self, *args, **kwargs):
            yield "fallback answer"

    chain = FailoverLLM(primary=Primary(), fallback=Fallback(), cooldown_seconds=0)
    assert await chain.generate_with_messages([]) == "fallback answer"
    assert [chunk async for chunk in chain.stream_with_messages([])] == ["fallback answer"]

    class PartialPrimary(Primary):
        async def stream_with_messages(self, *args, **kwargs):
            yield "partial"
            raise RuntimeError("connection lost")

    chain = FailoverLLM(primary=PartialPrimary(), fallback=Fallback(), cooldown_seconds=0)
    iterator = chain.stream_with_messages([])
    assert await iterator.__anext__() == "partial"
    with pytest.raises(RuntimeError, match="partial output"):
        await iterator.__anext__()
