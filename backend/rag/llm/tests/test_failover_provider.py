from backend.rag.llm.failover_provider import FailoverLLM


class StubLLM:
    def __init__(self, model="stub", response="stub response", fail_with=None):
        self.model = model
        self.response = response
        self.fail_with = fail_with
        self.call_count = 0

    async def generate_with_messages(self, messages, **kwargs):
        self.call_count += 1
        if self.fail_with:
            raise self.fail_with
        return self.response


def _step_coroutine(coro):
    """Step a non-I/O coroutine to completion, avoiding Windows sandbox proactor traps."""
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Coroutine did not complete synchronously in test")


def test_failover_llm_uses_primary_when_healthy():
    primary = StubLLM(model="haiku", response="Response from Haiku")
    fallback = StubLLM(model="gemini", response="Response from Gemini")
    llm = FailoverLLM(primary=primary, fallback=fallback)

    result = _step_coroutine(llm.generate_with_messages([{"role": "user", "content": "Hi"}]))
    assert result == "Response from Haiku"
    assert primary.call_count == 1
    assert fallback.call_count == 0


def test_failover_llm_falls_back_on_token_limit_error():
    primary = StubLLM(
        model="haiku",
        fail_with=RuntimeError("LLM request failed: rate limit exceeded (HTTP 429) or token limit hit")
    )
    fallback = StubLLM(model="gemini", response="Response from Gemini")
    llm = FailoverLLM(primary=primary, fallback=fallback, cooldown_seconds=60)

    result = _step_coroutine(llm.generate_with_messages([{"role": "user", "content": "Explain BNS 103"}]))
    result2 = _step_coroutine(llm.generate_with_messages([{"role": "user", "content": "Next question"}]))

    assert result == "Response from Gemini"
    assert result2 == "Response from Gemini"
    assert primary.call_count == 1
    assert fallback.call_count == 2
