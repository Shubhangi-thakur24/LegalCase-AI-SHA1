from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest

from backend.services.agentic_case_rag import AgenticCaseRAGOrchestrator
from backend.services.ecourts_client import ECourtsClient


class FakeRetriever:
    def __init__(self, chunks=None):
        self._chunks = chunks or []

    async def retrieve(self, *, query, case_id, allowed_document_ids, top_k, fallback_documents):
        return [c for c in self._chunks if str(c.get("document_id")) in allowed_document_ids][:top_k]


class FakeLLM:
    def __init__(self, tokens=None):
        self.tokens = tokens or ["Real-time ", "grounded ", "answer [S1]."]
        self.captured_messages = []

    async def stream_with_messages(self, messages, temperature=0.15):
        self.captured_messages = messages
        for tok in self.tokens:
            yield tok


@pytest.fixture
def sample_case():
    return SimpleNamespace(id=uuid.uuid4(), title="State of MP v. Rajesh Sharma", court_name="High Court of MP")


@pytest.fixture
def configured_ecourts():
    c = ECourtsClient(base_url="https://ecourtsindia.com", api_key="test-key")
    c.get_case_by_cnr = AsyncMock(return_value=None)
    c.search_cases = AsyncMock(return_value=[])
    c.search_statutes_and_articles = AsyncMock(return_value=[])
    return c


def test_build_plan_detects_hindi_query_and_expands_ipc_bns_sections(configured_ecourts):
    orch = AgenticCaseRAGOrchestrator(
        case_chat_service=SimpleNamespace(retriever=FakeRetriever(), llm=FakeLLM()),
        ecourts_client=configured_ecourts,
    )
    plan = orch.build_plan(
        query="\u0927\u093e\u0930\u093e 420 \u0915\u0947 \u0924\u0939\u0924 \u0905\u0917\u094d\u0930\u093f\u092e \u091c\u092e\u093e\u0928\u0924 \u0915\u0940 \u0936\u0930\u094d\u0924\u0947\u0902 \u0915\u094d\u092f\u093e \u0939\u0948\u0902?",
        requested_mode="all",
        requested_language=None,
        has_case_docs=True,
    )
    assert plan.language == "hi"
    assert plan.use_case_docs is True
    assert plan.use_ecourts is True
    assert plan.use_web_search is True
    assert any("420" in prov for prov in plan.legal_provisions)


def test_build_plan_detects_english_narrow_doc_query_skips_unnecessary_web_search(configured_ecourts):
    orch = AgenticCaseRAGOrchestrator(
        case_chat_service=SimpleNamespace(retriever=FakeRetriever(), llm=FakeLLM()),
        ecourts_client=configured_ecourts,
    )
    plan = orch.build_plan(
        query="What date was the rent agreement signed according to the uploaded lease?",
        requested_mode="all",
        requested_language="en",
        has_case_docs=True,
    )
    assert plan.language == "en"
    assert plan.use_case_docs is True
    assert plan.use_ecourts is False
    assert plan.use_web_search is False


def test_build_plan_extracts_cnr_and_routes_to_ecourts(configured_ecourts):
    orch = AgenticCaseRAGOrchestrator(
        case_chat_service=SimpleNamespace(retriever=FakeRetriever(), llm=FakeLLM()),
        ecourts_client=configured_ecourts,
    )
    plan = orch.build_plan(
        query="Check status and latest order for CNR MP01020045122024",
        requested_mode="all",
        requested_language=None,
        has_case_docs=False,
    )
    assert plan.cnr_numbers == ["MP01020045122024"]
    assert plan.use_ecourts is True
    assert plan.use_case_docs is False


def test_is_relevant_to_query_filters_unrelated_articles_and_noise():
    q = "anticipatory bail under Section 482 BNSS in cheating dispute"
    assert AgenticCaseRAGOrchestrator._is_relevant_to_query(
        q,
        "Bharatiya Nagarik Suraksha Sanhita \u2014 Section 482",
        "Direction for grant of bail to person apprehending arrest.",
    ) is True
    assert AgenticCaseRAGOrchestrator._is_relevant_to_query(
        q,
        "Motor Vehicles Act \u2014 Section 185",
        "Driving by a drunken person.",
    ) is False


@pytest.mark.asyncio
async def test_ecourts_article_recommendations_exclude_out_of_context_results(sample_case, configured_ecourts):
    configured_ecourts.search_statutes_and_articles = AsyncMock(return_value=[
        {
            "act_name": "Bharatiya Nyaya Sanhita, 2023",
            "section": "Section 318",
            "text": "Cheating and dishonestly inducing delivery of property.",
            "url": "https://ecourtsindia.com/acts/bns-318",
        },
        {
            "act_name": "Companies Act, 2013",
            "section": "Section 135",
            "text": "Corporate Social Responsibility rules.",
            "url": "https://ecourtsindia.com/acts/companies-135",
        },
    ])
    configured_ecourts.search_cases = AsyncMock(return_value=[
        {
            "case_title": "Arnesh Kumar v. State of Bihar",
            "cnr": "BRPT010011222014",
            "court_name": "Supreme Court of India",
            "summary": "Arrest and bail in Section 318 BNS cheating offenses.",
        },
        {
            "case_title": "Unrelated Trademark Suit",
            "cnr": "DLHC010099882022",
            "court_name": "Delhi High Court",
            "summary": "Pharmaceutical packaging dispute.",
        },
    ])
    orch = AgenticCaseRAGOrchestrator(
        case_chat_service=SimpleNamespace(retriever=FakeRetriever(), llm=FakeLLM(["Answer [STATUTE]."])),
        ecourts_client=configured_ecourts,
    )
    events = [
        e async for e in orch.stream_agentic_response(
            query="Explain cheating ingredients under Section 318 BNS",
            case=sample_case,
            processed_documents={},
            mode="all",
            language="en",
            top_k=4,
            history=None,
        )
    ]
    emap = dict(events)
    assert [r["title"] for r in emap["recommendations"]] == ["Bharatiya Nyaya Sanhita, 2023 \u2014 Section 318"]
    assert [c["label"] for c in emap["citations"]] == ["Arnesh Kumar v. State of Bihar"]
    assert emap["done"]["suggested_queries"] == []


@pytest.mark.asyncio
async def test_stream_agentic_response_hindi_document_grounding_and_strict_prompting(sample_case, configured_ecourts):
    doc_id = str(uuid.uuid4())
    txt = "\u092a\u094d\u0930\u0925\u092e \u0938\u0942\u091a\u0928\u093e \u0930\u093f\u092a\u094b\u0930\u094d\u091f \u0938\u0902\u0916\u094d\u092f\u093e 114/2025 \u0925\u093e\u0928\u093e \u090f\u092e\u092a\u0940 \u0928\u0917\u0930 \u092d\u094b\u092a\u093e\u0932 \u092e\u0947\u0902 \u0927\u093e\u0930\u093e 318 BNS \u0915\u0947 \u0905\u0902\u0924\u0930\u094d\u0917\u0924 \u0926\u0930\u094d\u091c \u0915\u0940 \u0917\u0908\u0964"
    docs = {doc_id: {"id": uuid.UUID(doc_id), "filename": "fir.pdf", "normalized_text": txt}}
    ret = FakeRetriever([{"document_id": doc_id, "filename": "fir.pdf", "page_number": 1, "text": txt}])
    llm = FakeLLM(["\u0925\u093e\u0928\u093e \u090f\u092e\u092a\u0940 \u0928\u0917\u0930 \u092d\u094b\u092a\u093e\u0932 \u092e\u0947\u0902 \u0926\u0930\u094d\u091c \u0939\u0948 [S1]\u0964"])
    orch = AgenticCaseRAGOrchestrator(
        case_chat_service=SimpleNamespace(retriever=ret, llm=llm),
        ecourts_client=configured_ecourts,
    )
    events = [
        e async for e in orch.stream_agentic_response(
            query="\u090f\u092b\u0906\u0908\u0906\u0930 \u0915\u093f\u0938 \u0925\u093e\u0928\u0947 \u092e\u0947\u0902 \u0926\u0930\u094d\u091c \u0915\u0940 \u0917\u0908 \u0939\u0948?",
            case=sample_case,
            processed_documents=docs,
            mode="rag",
            language=None,
            top_k=3,
            history=None,
        )
    ]
    assert "\u0925\u093e\u0928\u093e \u090f\u092e\u092a\u0940 \u0928\u0917\u0930 \u092d\u094b\u092a\u093e\u0932" in "".join(p["delta"] for t, p in events if t == "token")
    assert "NEVER suggest follow-up queries" in llm.captured_messages[0]["content"]
    assert dict(events)["done"]["suggested_queries"] == []


@pytest.mark.asyncio
async def test_stream_agentic_response_returns_honest_empty_message_when_no_evidence_matches(sample_case, configured_ecourts):
    orch = AgenticCaseRAGOrchestrator(
        case_chat_service=SimpleNamespace(retriever=FakeRetriever(), llm=FakeLLM()),
        ecourts_client=configured_ecourts,
    )
    events = [
        e async for e in orch.stream_agentic_response(
            query="What is the maritime admiralty salvage award in this case?",
            case=sample_case,
            processed_documents={},
            mode="all",
            language="en",
            top_k=3,
            history=None,
        )
    ]
    assert "No verified records matching" in "".join(p["delta"] for t, p in events if t == "token")
    assert dict(events)["done"]["suggested_queries"] == []
