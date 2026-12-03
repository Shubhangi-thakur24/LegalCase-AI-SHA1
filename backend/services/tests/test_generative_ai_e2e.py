from backend.services.case_chat import CaseChatService


class StubLLM:
    def __init__(self, answer_text: str):
        self.answer_text = answer_text
        self.calls = []

    async def generate_with_messages(self, messages, **kwargs):
        self.calls.append({"messages": messages, "kwargs": kwargs})
        return self.answer_text


class FailingLLM:
    async def generate_with_messages(self, messages, **kwargs):
        raise RuntimeError("LLM service unavailable")


class StubRetriever:
    def __init__(self, records):
        self.records = records

    async def retrieve(self, **kwargs):
        return self.records


def _step_coro(coro):
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Coroutine did not finish synchronously in test")


def test_e2e_statutory_bns_query():
    retriever = StubRetriever([
        {
            "case_id": "case-99",
            "document_id": "doc-99",
            "text": "The accused was charged under Section 103 BNS 2023 for alleged homicide.",
        }
    ])
    llm = StubLLM(
        "Based on Section 103 BNS [S1], the statutory ingredients require proving intention or knowledge.\n\n"
        "### Suggested Next Inquiries\n"
        "- What specific overt act is attributed to the accused in the FIR?\n"
        "- Has the post-mortem report verified the cause of death?"
    )
    service = CaseChatService(retriever=retriever, llm=llm)

    answer, sources = _step_coro(service.answer(
        query="What are the ingredients of Section 103 BNS?",
        case_id="case-99",
        allowed_document_ids={"doc-99"},
        language="en",
    ))

    # Verification: Prompt and LLM invocation parameters
    assert len(llm.calls) == 1
    call = llm.calls[0]
    system_msg = call["messages"][0]["content"]
    assert "STATUTORY ANALYSIS DIRECTIVE" in system_msg
    assert "Statutory Crosswalk" in system_msg
    assert call["kwargs"]["temperature"] == 0.0
    assert call["kwargs"]["max_tokens"] == 1500

    # Verification: Answer and citation verification
    assert "[S1]" in answer
    assert len(sources) == 1
    assert sources[0]["document_id"] == "doc-99"
    assert "### Suggested Next Inquiries" in answer


def test_e2e_evidentiary_witness_query():
    retriever = StubRetriever([
        {
            "case_id": "case-101",
            "document_id": "doc-101",
            "text": "Witness PW-1 stated during cross-examination that visibility was poor on 12th Jan.",
        }
    ])
    llm = StubLLM(
        "PW-1 admitted under cross-examination that visibility was obstructed [S1].\n\n"
        "### Suggested Next Inquiries\n"
        "- Did other independent witnesses corroborate PW-1's statement?\n"
        "- Was a test identification parade conducted?"
    )
    service = CaseChatService(retriever=retriever, llm=llm)

    answer, sources = _step_coro(service.answer(
        query="What did the witness depose in cross-examination?",
        case_id="case-101",
        allowed_document_ids={"doc-101"},
        language="en",
    ))

    assert len(llm.calls) == 1
    call = llm.calls[0]
    system_msg = call["messages"][0]["content"]
    assert "EVIDENTIARY ANALYSIS DIRECTIVE" in system_msg
    assert call["kwargs"]["temperature"] == 0.0
    assert call["kwargs"]["max_tokens"] == 1500
    assert "[S1]" in answer
    assert len(sources) == 1


def test_e2e_strategy_bail_hindi_query():
    retriever = StubRetriever([
        {
            "case_id": "case-hi-5",
            "document_id": "doc-hi-5",
            "text": "आरोपी के खिलाफ कोई आपराधिक इतिहास नहीं है और आरोप पत्र दाखिल हो चुका है।",
        }
    ])
    llm = StubLLM(
        "आरोपी को जमानत [S1] दिए जाने के प्रमुख आधार हैं कि चार्जशीट दाखिल हो चुकी है।\n\n"
        "### Suggested Next Inquiries\n"
        "- क्या सह-अभियुक्त को पहले ही जमानत मिल चुकी है?\n"
        "- क्या 41A नोटिस का पालन किया गया था?"
    )
    service = CaseChatService(retriever=retriever, llm=llm)

    answer, sources = _step_coro(service.answer(
        query="इस मामले में जमानत के आधार क्या हैं?",
        case_id="case-hi-5",
        allowed_document_ids={"doc-hi-5"},
        language="hi",
    ))

    assert len(llm.calls) == 1
    call = llm.calls[0]
    system_msg = call["messages"][0]["content"]
    assert "STRATEGY & DEFENSE DIRECTIVE" in system_msg
    assert "HINDI/HINGLISH LEGAL VOCABULARY GUIDANCE" in system_msg
    assert call["kwargs"]["temperature"] == 0.2
    assert call["kwargs"]["max_tokens"] == 1800
    assert "[S1]" in answer


def test_e2e_offline_fallback_structured_response():
    retriever = StubRetriever([
        {
            "case_id": "case-fallback",
            "document_id": "doc-fb",
            "filename": "Bail_Application.pdf",
            "text": "Petitioner was arrested without 41A notice and has deep community roots.",
        }
    ])
    service = CaseChatService(retriever=retriever, llm=FailingLLM())

    answer, sources = _step_coro(service.answer(
        query="What are the grounds for regular bail in this application?",
        case_id="case-fallback",
        allowed_document_ids={"doc-fb"},
        language="en",
    ))

    # Offline synthesis must produce intent-specific header and follow-ups
    assert "Strategic Legal Assessment" in answer or "Grounds for Relief" in answer
    assert "### Suggested Next Inquiries" in answer
    assert "[S1]" in answer
    assert len(sources) == 1
