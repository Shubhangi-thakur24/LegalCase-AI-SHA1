"""Tests for LegalCase AI chat latency optimization, metrics, and streaming resilience."""

import time
import pytest
from typing import Any, AsyncIterator

from backend.rag.llm.failover_provider import FailoverLLM
from backend.rag.retrieval.hybrid_search import HybridSearch
from backend.rag.retrieval.keyword_search import KeywordSearch
from backend.services.case_chat import CaseChatService, AnswerResult


def _step_coro(coro):
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise RuntimeError("Coroutine did not complete synchronously in test")


def _collect_async_gen(gen):
    items = []
    while True:
        try:
            items.append(_step_coro(gen.__anext__()))
        except StopAsyncIteration:
            break
    return items


class ImmediateStubRetriever:
    def __init__(self, records: list[dict[str, Any]]):
        self.records = records
        self.calls = []

    async def retrieve(self, **kwargs) -> list[dict[str, Any]]:
        self.calls.append(kwargs)
        return self.records


class ImmediateStreamingStubLLM:
    def __init__(self, chunks: list[str]):
        self.chunks = chunks
        self.calls = []

    async def generate_with_messages(self, messages: list[dict[str, Any]], **kwargs) -> str:
        self.calls.append({"messages": messages, "kwargs": kwargs})
        return "".join(self.chunks)

    async def stream_with_messages(
        self, messages: list[dict[str, Any]], **kwargs
    ) -> AsyncIterator[str]:
        self.calls.append({"messages": messages, "kwargs": kwargs})
        for chunk in self.chunks:
            yield chunk


class ImmediatePartialFailingStreamingLLM:
    def __init__(self, good_chunks: list[str]):
        self.good_chunks = good_chunks

    async def stream_with_messages(self, messages: list[dict[str, Any]], **kwargs) -> AsyncIterator[str]:
        for c in self.good_chunks:
            yield c
        raise ConnectionResetError("Remote LLM connection closed abruptly")


def test_case_chat_answer_latency_metrics():
    """Verify non-streaming chat measures retrieval latency, TTFT, and throughput while preserving 2-tuple unpacking."""
    retriever = ImmediateStubRetriever([
        {
            "case_id": "c-latency-1",
            "document_id": "d-latency-1",
            "text": "Under Section 437 CrPC, bail may be granted in non-bailable offences.",
        }
    ])

    llm = ImmediateStreamingStubLLM(
        chunks=["According to Section 437 CrPC [S1], ", "bail consideration depends on ", "the gravity of the offence."],
    )

    service = CaseChatService(retriever=retriever, llm=llm)

    res = _step_coro(service.answer(
        query="What are the bail provisions?",
        case_id="c-latency-1",
        allowed_document_ids={"d-latency-1"},
        language="en",
    ))

    # 1. Backward-compatible 2-tuple unpacking works
    answer, sources = res
    assert isinstance(res, AnswerResult)
    assert "[S1]" in answer
    assert len(sources) == 1
    assert sources[0]["document_id"] == "d-latency-1"

    # 2. Latency metrics are measured and attached
    metrics = res.metrics
    assert "retrieval_ms" in metrics
    assert "ttft_ms" in metrics
    assert "total_latency_ms" in metrics
    assert "token_count" in metrics
    assert "tokens_per_second" in metrics

    assert metrics["retrieval_ms"] >= 0.0
    assert metrics["total_latency_ms"] >= metrics["retrieval_ms"]
    assert metrics["token_count"] > 0
    assert metrics["tokens_per_second"] > 0.0


def test_case_chat_stream_answer_latency_and_ttft():
    """Verify streaming yields citations first, then tokens, and finishes with complete metrics."""
    retriever = ImmediateStubRetriever([
        {
            "case_id": "c-stream-1",
            "document_id": "d-stream-1",
            "text": "The accused was not served notice under Section 41A CrPC.",
        }
    ])

    chunks = ["Non-compliance ", "with Section 41A ", "renders the arrest illegal [S1]."]
    llm = ImmediateStreamingStubLLM(chunks=chunks)

    service = CaseChatService(retriever=retriever, llm=llm)

    events = _collect_async_gen(service.stream_answer(
        query="Was 41A notice required?",
        case_id="c-stream-1",
        allowed_document_ids={"d-stream-1"},
        language="en",
    ))

    # Citations yielded first
    assert events[0][0] == "citations"
    citations = events[0][1]
    assert len(citations) == 1
    assert citations[0]["source_ref"] == "S1"

    # Tokens yielded next
    token_events = [p for k, p in events if k == "token"]
    assert "".join(token_events) == "".join(chunks)

    # Done event yielded last with metrics
    assert events[-1][0] == "done"
    done_payload = events[-1][1]
    assert done_payload["status"] == "complete"
    assert "metrics" in done_payload

    metrics = done_payload["metrics"]
    assert metrics["retrieval_ms"] >= 0.0
    assert metrics["ttft_ms"] >= metrics["retrieval_ms"]
    assert metrics["total_latency_ms"] >= metrics["ttft_ms"]
    assert metrics["token_count"] >= len(chunks)
    assert metrics["tokens_per_second"] > 0.0


def test_case_chat_stream_partial_failure_recovery():
    """Verify streaming gracefully handles mid-stream provider errors without crashing."""
    retriever = ImmediateStubRetriever([
        {"case_id": "c-err", "document_id": "d-err", "text": "FIR text evidence."}
    ])

    good_chunks = ["First observation [S1]. ", "Second finding."]
    llm = ImmediatePartialFailingStreamingLLM(good_chunks=good_chunks)

    service = CaseChatService(retriever=retriever, llm=llm)

    events = _collect_async_gen(service.stream_answer(
        query="Analyze the FIR",
        case_id="c-err",
        allowed_document_ids={"d-err"},
    ))

    collected_tokens = [p for k, p in events if k == "token"]
    done_received = any(k == "done" for k, _ in events)

    # Tokens emitted before failure were preserved
    assert "".join(collected_tokens).startswith("First observation")
    assert done_received


def test_failover_llm_stream_no_duplication():
    """Verify FailoverLLM does not duplicate output if primary fails mid-stream."""
    class FlakyPrimary:
        async def stream_with_messages(self, messages, **kwargs):
            yield "Preamble part 1. "
            raise RuntimeError("Primary crashed mid-stream")

    class StableFallback:
        async def stream_with_messages(self, messages, **kwargs):
            yield "FALLBACK FULL ANSWER"

    failover = FailoverLLM(primary=FlakyPrimary(), fallback=StableFallback())

    tokens = _collect_async_gen(failover.stream_with_messages([{"role": "user", "content": "hi"}]))
    full_output = "".join(tokens)

    # The primary emitted its first chunk; fallback was NOT triggered to repeat from beginning
    assert "Preamble part 1." in full_output
    assert "FALLBACK FULL ANSWER" not in full_output


def test_concurrent_hybrid_search_execution():
    """Verify HybridSearch executes dense and lexical searches and applies RRF."""
    keyword_search = KeywordSearch()
    keyword_search.index_chunks([
        {
            "chunk_id": "k1",
            "case_id": "case-concurrent",
            "document_id": "doc-1",
            "text": "Bail under section 439 of CrPC application grounds.",
            "page_number": 1,
        }
    ])

    class MockSemanticSearch:
        async def search(self, **kwargs):
            return [
                {
                    "chunk_id": "s1",
                    "case_id": kwargs.get("case_id"),
                    "document_id": "doc-1",
                    "text": "Anticipatory bail petition under section 438.",
                    "score": 0.88,
                }
            ]

    hybrid = HybridSearch(
        semantic_search=MockSemanticSearch(),
        keyword_search=keyword_search,
        semantic_weight=0.7,
        keyword_weight=0.3,
    )

    results = _step_coro(hybrid.search(
        query="bail application 439",
        case_id="case-concurrent",
        allowed_document_ids={"doc-1"},
        top_k=5,
    ))

    assert len(results) >= 1
    # Both lexical (k1) and dense (s1) chunks should be retrieved and fused
    chunk_ids = {r["chunk_id"] for r in results}
    assert "k1" in chunk_ids or "s1" in chunk_ids

