"""Regression tests for KodeKey->Gemini failover, bilingual precedent/AI pipeline, in-app library, and onboarding gating."""

from __future__ import annotations

import json
import types
import uuid

import pytest

from backend.document_intelligence.precedent_analyzer import (
    analyze_precedents_and_summary,
    extract_deterministic_codes,
)
from backend.rag.llm.failover_provider import FailoverLLM
from backend.rag.llm.llm_provider import OpenAICompatibleLLM
from backend.schemas.auth import UserResponse
from backend.services.case_analyzer import LLMCaseAnalyzer
from backend.services.case_law_service import search_case_law
from backend.services.case_chat import CaseChatService
from backend.schemas.case_law import CaseLawSearchRequest


def _drive(coro):
    """Drive an in-memory coroutine to completion without creating OS event-loop socketpairs."""
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


def test_kodekey_limit_shifts_immediately_to_gemini_without_sleep(monkeypatch):
    """Rate-limit / quota HTTP errors break retries immediately and fail over to Gemini."""
    sleep_calls = []

    async def fake_sleep(s):
        sleep_calls.append(s)

    monkeypatch.setattr("asyncio.sleep", fake_sleep)

    primary = OpenAICompatibleLLM(
        base_url="https://api.kodekey.test/v1",
        api_key="kk-test",
        model="claude-haiku-5-5",
    )
    primary.max_retries = 3

    async def failing_create(**kwargs):
        err = RuntimeError("Quota exceeded for KodeKey key")
        err.status_code = 429
        raise err

    primary.client.chat.completions.create = failing_create

    class StubGemini:
        model = "gemini-3.5-flash-lite"

        async def generate_with_messages(self, messages, **kwargs):
            return "Live Gemini response"

        async def stream_with_messages(self, messages, **kwargs):
            yield "Live Gemini stream"

    failover = FailoverLLM(primary=primary, fallback=StubGemini(), cooldown_seconds=0.0)
    out = _drive(failover.generate_with_messages([{"role": "user", "content": "Test"}]))
    assert out == "Live Gemini response"
    assert sleep_calls == [], f"Expected zero retry sleep on quota error, got {sleep_calls}"


def test_no_synthetic_fallback_in_case_chat_and_case_analyzer():
    """Neither CaseChatService nor LLMCaseAnalyzer may return canned/synthetic answers on LLM failure."""

    class FailingLLM:
        async def generate_with_messages(self, messages, **kwargs):
            raise RuntimeError("Upstream provider exhausted")

    async def fake_retrieve(**kwargs):
        return [
            {
                "chunk_id": "c1",
                "document_id": "d1",
                "case_id": "case-1",
                "source_ref": "S1",
                "filename": "Petition.pdf",
                "text": "Section 420 IPC allegation",
                "page_number": 1,
                "score": 0.9,
            }
        ]

    chat_service = CaseChatService.__new__(CaseChatService)
    chat_service.llm = FailingLLM()
    chat_service.retriever = types.SimpleNamespace(retrieve=fake_retrieve)

    with pytest.raises(RuntimeError):
        _drive(
            chat_service.answer(
                case_id="case-1",
                query="What is the exposure under Section 420 IPC?",
                allowed_document_ids={"d1"},
                language="en",
                history=[],
            )
        )

    analyzer = LLMCaseAnalyzer(llm=FailingLLM())
    with pytest.raises(RuntimeError):
        _drive(
            analyzer.analyze(
                case_title="State v. Sharma",
                documents_text={"ChargeSheet.pdf": "Charge sheet under Section 420 IPC"},
            )
        )


def test_bilingual_precedent_and_analysis_extraction():
    """Hindi + English text extracts crosswalks and filters non-gov precedent URLs."""
    text = "अभियुक्त के विरुद्ध IPC Section 420 एवं धारा 468 के अंतर्गत प्रथम सूचना रिपोर्ट दर्ज की गई। See (2014) 8 SCC 273."
    det = extract_deterministic_codes(text)
    assert any("IPC" in item["provision"] for item in det["statutory_provisions"])
    assert any("(2014) 8 SCC 273" in c["citation"] for c in det["verbatim_citations"])

    class StubLLM:
        model = "claude-haiku-5-5"
        provider_name = "kk_kodekey"

        def generate_with_messages(self, messages, **kwargs):
            return json.dumps({
                "precedents": [
                    {
                        "case_id": "arnesh_kumar",
                        "title": "Arnesh Kumar v. State of Bihar",
                        "citation": "(2014) 8 SCC 273",
                        "relevance_score": 0.94,
                        "old_law_mapping": "CrPC 41 -> BNSS 35",
                        "official_reference_url": "https://sci.gov.in/supremecourt/2014/arnesh.pdf",
                        "supporting_text": "Guidelines against mechanical arrest.",
                    },
                    {
                        "case_id": "commercial_blog",
                        "title": "Commercial Blog Citation",
                        "citation": "BLOG 2025",
                        "relevance_score": 0.5,
                        "official_reference_url": "https://randomlegalblog.com/post",
                        "supporting_text": "Commercial link must be stripped.",
                    },
                ],
                "ai_analysis": {
                    "summary": "मामला IPC Section 420 (BNS Section 318) एवं Arnesh Kumar दिशानिर्देशों से संबंधित है।",
                    "legal_issues": ["Arrest necessity under Section 35 BNSS"],
                    "risk_flags": ["Notice compliance check required"],
                    "recommended_actions": ["Verify statutory notice"],
                },
            })

    res = analyze_precedents_and_summary(text=text, language="hi", top_k=5, llm=StubLLM())
    assert len(res["precedents"]) == 2
    assert res["precedents"][0]["source_url"] == "https://sci.gov.in/supremecourt/2014/arnesh.pdf"
    assert res["precedents"][1]["source_url"] is None
    assert "BNS Section 318" in res["ai_analysis"]["summary"]


@pytest.mark.asyncio
async def test_case_law_search_never_falls_back_to_embedded_precedents():
    """An empty verified catalog must not be padded with hard-coded case summaries."""
    db = types.SimpleNamespace()
    count_result = types.SimpleNamespace(scalar_one=lambda: 0)
    rows_result = types.SimpleNamespace(
        scalars=lambda: types.SimpleNamespace(all=lambda: [])
    )
    results = iter([count_result, rows_result])

    async def execute(_statement):
        return next(results)

    db.execute = execute
    response = await search_case_law(CaseLawSearchRequest(query="bail"), db=db)
    assert response.total_results == 0
    assert response.results == []


def test_user_response_defaults_is_new_user_false():
    """Existing users must default to is_new_user=False so onboarding is shown only to newly registered users."""
    existing = UserResponse(
        id=str(uuid.uuid4()),
        email="advocate@example.com",
        full_name="Senior Advocate",
        role="USER",
    )
    assert existing.is_new_user is False
