from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

from backend.agents.enums import AgentStatus, SourceType
from backend.agents.legal_research.agent import (
    Khoj,
    OUTCOME_ANSWERED,
    OUTCOME_NO_EVIDENCE,
)
from backend.agents.legal_research.learning import ResearchLearningStore
from backend.agents.schemas import AgentInput


@dataclass
class FakeContext:
    case_id: str = "case_001"
    authorized_document_ids: set[str] = field(default_factory=lambda: {"doc_1"})
    legal_research_service: Any = None
    precedent_service: Any = None
    case_retrieval_agent: Any = None
    live_legal_source_service: Any = None
    research_learning_store: Any = None
    llm: Any = None

    def is_document_authorized(self, doc_id: str) -> bool:
        return doc_id in self.authorized_document_ids


class EmptyResearchService:
    async def search(self, query: str, **kwargs: Any) -> Any:
        return SimpleNamespace(evidence=[], warnings=[])


class FakeLiveRetriever:
    def __init__(self, batches: list[list[dict[str, Any]]]) -> None:
        self._batches = batches
        self.calls = 0

    async def search_multi_angle(self, **kwargs: Any) -> list[dict[str, Any]]:
        idx = min(self.calls, len(self._batches) - 1)
        self.calls += 1
        return self._batches[idx]


class FakeLLM:
    def __init__(self, responses: list[str]) -> None:
        self._responses = responses
        self.calls = 0

    async def generate_with_messages(self, messages: list[dict[str, str]], **kwargs: Any) -> str:
        idx = min(self.calls, len(self._responses) - 1)
        self.calls += 1
        return self._responses[idx]


def test_reflexion_recovers_via_live_source_and_filters_overruled() -> None:
    store = ResearchLearningStore(":memory:", min_samples_for_promotion=2)
    store.mark_overruled("https://indiankanoon.org/doc/overruled/")

    live = FakeLiveRetriever(
        [
            [
                {
                    "source_id": "ik_old",
                    "title": "Overruled Judgment",
                    "court": "High Court",
                    "citation": "1999 HC 1",
                    "url": "https://indiankanoon.org/doc/overruled/",
                    "raw_excerpt": "Old superseded rule.",
                }
            ],
            [
                {
                    "source_id": "ik_new",
                    "title": "State vs Example",
                    "court": "Supreme Court of India",
                    "citation": "2025 SCC OnLine SC 482",
                    "url": "https://indiankanoon.org/doc/482/",
                    "raw_excerpt": "Under BNSS Section 482 anticipatory bail requires custody assessment.",
                }
            ],
        ]
    )
    llm = FakeLLM(
        [
            "BNSS 482 anticipatory bail Supreme Court",
            "SHORT ANSWER\nAnticipatory bail under BNSS Section 482 requires assessing custody need [S1].",
        ]
    )
    ctx = FakeContext(
        legal_research_service=EmptyResearchService(),
        live_legal_source_service=live,
        research_learning_store=store,
        llm=llm,
    )
    khoj = Khoj()

    result = asyncio.run(
        khoj.execute(
            AgentInput(
                request_id="req_1",
                workflow_id="wf_1",
                case_id="case_001",
                query="What are the standards for anticipatory bail under BNSS 482?",
                language="en",
                authorized_context={"domain_tag": "bail"},
            ),
            trace_id="trace_1",
            context=ctx,
        )
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.structured_data["outcome"] == OUTCOME_ANSWERED
    assert result.structured_data["reflection"]["attempts"] == 2
    assert len(result.evidence) == 1
    assert result.evidence[0].source_type == SourceType.RETRIEVED_JUDGMENT


def test_feedback_learning_promotes_and_blocks_private_templates() -> None:
    store = ResearchLearningStore(":memory:", min_samples_for_promotion=2)
    khoj = Khoj(learning_store=store)

    r1 = asyncio.run(
        khoj.record_feedback(
            trace_id="t1",
            case_id="case_001",
            source_type="lawyer_explicit",
            signal_value=1.0,
            reason_code="HELPFUL_AUTHORITY",
            domain_tag="bail",
            source_domain="indiankanoon.org",
            suggested_template="FIR 44 Ramesh vs State {issue}",
        )
    )
    assert r1["template_accepted"] is False

    r2 = asyncio.run(
        khoj.record_feedback(
            trace_id="t2",
            case_id="case_001",
            source_type="bench_evaluator",
            signal_value=0.9,
            reason_code="STRONG_PRECEDENT",
            domain_tag="bail",
            source_domain="indiankanoon.org",
            suggested_template="{issue} BNSS 482 Supreme Court",
        )
    )
    assert r2["template_accepted"] is True
    assert r2["promoted_version"] == 1
    assert store.get_active_playbook("bail")["source_weights"]["indiankanoon.org"] > 1.0


def test_fail_closed_no_evidence_when_all_sources_empty() -> None:
    ctx = FakeContext(
        legal_research_service=EmptyResearchService(),
        live_legal_source_service=FakeLiveRetriever([[], []]),
        llm=FakeLLM(["broadened query"]),
    )
    khoj = Khoj()

    result = asyncio.run(
        khoj.execute(
            AgentInput(
                request_id="req_2",
                workflow_id="wf_2",
                case_id="case_001",
                query="Unindexed issue with no authorities",
                language="en",
            ),
            trace_id="trace_2",
            context=ctx,
        )
    )

    assert result.status == AgentStatus.PARTIAL
    assert result.structured_data["outcome"] == OUTCOME_NO_EVIDENCE
    assert result.answer is None