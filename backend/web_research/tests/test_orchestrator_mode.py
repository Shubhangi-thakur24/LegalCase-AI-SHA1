"""Tests for orchestrator mode decision."""

from __future__ import annotations

from backend.agents.schemas import AgentInput
from backend.web_research.orchestrator import WebResearchOrchestrator


class FakeContext:
    authorized_document_ids = {"doc1"}


def test_explicit_web_hint_triggers_combined():
    orch = WebResearchOrchestrator()
    input = AgentInput(
        request_id="r1",
        workflow_id="w1",
        case_id="c1",
        query="search the web for recent Supreme Court judgment",
        language="en",
        authorized_context={},
    )
    mode = orch._decide_mode(input, FakeContext())
    assert mode == "combined"


def test_time_sensitive_triggers_combined():
    orch = WebResearchOrchestrator()
    input = AgentInput(
        request_id="r1",
        workflow_id="w1",
        case_id="c1",
        query="What is the latest amendment to the Constitution?",
        language="en",
        authorized_context={},
    )
    mode = orch._decide_mode(input, FakeContext())
    assert mode == "combined"


def test_no_documents_web_only():
    orch = WebResearchOrchestrator()
    input = AgentInput(
        request_id="r1",
        workflow_id="w1",
        case_id="c1",
        query="What is Section 420?",
        language="en",
        authorized_context={},
    )
    ctx = FakeContext()
    ctx.authorized_document_ids = set()
    mode = orch._decide_mode(input, ctx)
    assert mode == "web_only"


def test_default_combined():
    orch = WebResearchOrchestrator()
    input = AgentInput(
        request_id="r1",
        workflow_id="w1",
        case_id="c1",
        query="What is Section 420?",
        language="en",
        authorized_context={},
    )
    mode = orch._decide_mode(input, FakeContext())
    assert mode == "combined"
