from backend.services.case_chat import CaseChatService


class StubLLM:
    def __init__(self, response="Analysis based on [S1].\n\n### Suggested Next Inquiries\n- What is next?"):
        self.response = response
        self.calls = []

    async def generate_with_messages(self, messages, **kwargs):
        self.calls.append({"messages": messages, "kwargs": kwargs})
        return self.response


class StubRetriever:
    def __init__(self, items):
        self.items = items
        self.calls = []

    async def retrieve(self, **kwargs):
        self.calls.append(kwargs)
        return self.items


def _step_coro(coro):
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Did not complete synchronously")


def test_case_chat_uses_adaptive_statutory_prompts_and_hyperparameters():
    mock_retriever = StubRetriever([{"case_id": "c1", "document_id": "d1", "text": "FIR under section 103 BNS."}])
    mock_llm = StubLLM()
    service = CaseChatService(retriever=mock_retriever, llm=mock_llm)

    answer, sources = _step_coro(service.answer(
        query="What are the ingredients of Section 103 BNS?",
        case_id="c1",
        allowed_document_ids={"d1"},
        language="en",
    ))

    assert len(mock_llm.calls) == 1
    call = mock_llm.calls[0]
    messages = call["messages"]
    kwargs = call["kwargs"]

    system_prompt = messages[0]["content"]
    assert "STATUTORY ANALYSIS DIRECTIVE" in system_prompt
    assert "Statutory Crosswalk" in system_prompt
    assert kwargs.get("temperature") == 0.0
    assert kwargs.get("max_tokens") == 1500


def test_case_chat_uses_adaptive_strategy_prompts_and_hyperparameters():
    mock_retriever = StubRetriever([{"case_id": "c1", "document_id": "d1", "text": "Accused seeks regular bail."}])
    mock_llm = StubLLM()
    service = CaseChatService(retriever=mock_retriever, llm=mock_llm)

    answer, sources = _step_coro(service.answer(
        query="Draft grounds for regular bail under Section 483 BNSS",
        case_id="c1",
        allowed_document_ids={"d1"},
        language="en",
    ))

    assert len(mock_llm.calls) == 1
    call = mock_llm.calls[0]
    messages = call["messages"]
    kwargs = call["kwargs"]

    system_prompt = messages[0]["content"]
    assert "STRATEGY & DEFENSE DIRECTIVE" in system_prompt
    assert kwargs.get("temperature") == 0.2
    assert kwargs.get("max_tokens") == 1800
