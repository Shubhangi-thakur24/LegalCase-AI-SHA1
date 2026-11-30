"""Tests for the Legal Research UI-to-Backend contract, security, and Khoj structured_data."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.legal_research.agent import (
    OUTCOME_ANSWERED,
    OUTCOME_NO_EVIDENCE,
    Khoj,
)
from backend.agents.schemas import AgentInput
from backend.schemas.legal_research import LegalResearchResponse


class _EmptyRetrievalService:
    async def search(self, query, **kwargs):
        return SimpleNamespace(
            evidence=[],
            method="hybrid_semantic_keyword",
            warnings=[],
        )


class _MixedAuthRetrievalService:
    async def search(self, query, **kwargs):
        return SimpleNamespace(
            evidence=[
                SimpleNamespace(
                    document_id="unauth-doc",
                    chunk_id="c-unauth",
                    source_text="SECRET UNAUTHORIZED PASSAGE",
                    page_number=1,
                    score=0.95,
                    rank=1,
                    filename="secret.pdf",
                    provenance={"retrieval_source": "case_documents"},
                ),
                SimpleNamespace(
                    document_id="auth-doc",
                    chunk_id="c-auth",
                    source_text="Section 420 IPC deals with cheating and dishonestly inducing delivery of property.",
                    page_number=2,
                    score=0.90,
                    rank=2,
                    filename="charge_sheet.pdf",
                    provenance={"retrieval_source": "case_documents"},
                ),
            ],
            method="hybrid_semantic_keyword",
            warnings=[],
        )


class _FakeLLM:
    async def generate_with_messages(self, messages, **kwargs):
        joined = "\n".join(str(m.get("content", "")) for m in messages)
        assert "SECRET UNAUTHORIZED PASSAGE" not in joined
        return (
            "SHORT ANSWER\n"
            "Section 420 IPC applies to cheating as recorded in [S1].\n\n"
            "LEGAL PRINCIPLES\n"
            "Dishonest inducement is required [S1].\n\n"
            "SUPPORTING SOURCES\n"
            "[S1] charge_sheet.pdf, page 2.\n\n"
            "CONFLICTS AND GAPS\n"
            "None.\n\n"
            "LIMITATIONS\n"
            "Verify against original case file."
        )


@pytest.mark.asyncio
async def test_khoj_no_evidence_returns_deterministic_ui_contract_and_bilingual_fallback():
    agent = Khoj(llm=_FakeLLM(), research_service=_EmptyRetrievalService())
    context = AgentContext(
        user_id="user-1",
        case_id="case-1",
        authorized_document_ids={"auth-doc"},
    )
    agent_input = AgentInput(
        request_id="req-1",
        workflow_id="wf-1",
        case_id="case-1",
        document_ids=["auth-doc"],
        query="What is the bail standard under Section 437 CrPC?",
        language="hi",
    )

    result = await agent.execute(agent_input, "trace-1", context)

    assert result.status == AgentStatus.PARTIAL
    assert result.answer is None
    sd = result.structured_data
    assert sd["outcome"] == OUTCOME_NO_EVIDENCE
    assert isinstance(sd["user_message"], str) and len(sd["user_message"]) > 10
    assert set(sd["sections"].keys()) == {
        "short_answer",
        "legal_principles",
        "supporting_sources",
        "conflicts_and_gaps",
        "limitations",
    }
    assert sd["verified_citations"] == []
    assert any(
        cw["source_statute"] == "CrPC" and cw["target_statute"] == "BNSS"
        for cw in sd["statutory_crosswalk"]
    )


@pytest.mark.asyncio
async def test_khoj_filters_unauthorized_documents_and_builds_verified_citations_and_crosswalk():
    agent = Khoj(llm=_FakeLLM(), research_service=_MixedAuthRetrievalService())
    context = AgentContext(
        user_id="user-1",
        case_id="case-1",
        authorized_document_ids={"auth-doc"},
    )
    agent_input = AgentInput(
        request_id="req-2",
        workflow_id="wf-2",
        case_id="case-1",
        document_ids=["auth-doc"],
        query="Explain Section 420 IPC in this case.",
        language="en",
    )

    result = await agent.execute(agent_input, "trace-2", context)

    assert result.status == AgentStatus.SUCCESS
    sd = result.structured_data
    assert sd["outcome"] == OUTCOME_ANSWERED
    assert all(ev.document_id == "auth-doc" for ev in result.evidence)
    assert len(sd["verified_citations"]) >= 1
    first_cit = sd["verified_citations"][0]
    assert {"title", "citation", "source_type", "url", "document_id", "excerpt", "verification_status"} <= set(
        first_cit.keys()
    )
    assert any(
        cw["source_statute"] == "IPC" and cw["source_section"] == "420" and cw["target_statute"] == "BNS"
        for cw in sd["statutory_crosswalk"]
    )

    # Validate LegalResearchResponse Pydantic schema accepts the structured payload
    resp = LegalResearchResponse(
        case_id="case-1",
        request_id="req-2",
        query=agent_input.query or "",
        language="en",
        status=result.status.value,
        outcome=sd["outcome"],
        user_message=sd["user_message"],
        answer=result.answer,
        short_answer=sd["sections"]["short_answer"],
        legal_principles=sd["sections"]["legal_principles"],
        supporting_sources=sd["sections"]["supporting_sources"],
        conflicts_and_gaps=sd["sections"]["conflicts_and_gaps"],
        limitations=sd["sections"]["limitations"],
        sources=[],
        verified_citations=sd["verified_citations"],
        statutory_crosswalk=sd["statutory_crosswalk"],
        evidence_count=len(result.evidence),
        warnings=result.warnings,
    )
    assert resp.outcome == OUTCOME_ANSWERED
    assert len(resp.verified_citations) >= 1


@pytest.mark.asyncio
async def test_web_research_blocks_private_cases_with_403(monkeypatch):
    from backend.api import web_research as web_research_api
    from backend.schemas.web_research import WebResearchRequest

    async def fake_get_authorized_case(**kwargs):
        return SimpleNamespace(id=kwargs["case_id"], security_level="PRIVATE")

    monkeypatch.setattr(web_research_api, "get_authorized_case", fake_get_authorized_case)

    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/cases/1/web-research",
            "headers": [],
            "client": ("127.0.0.1", 12345),
        }
    )
    payload = WebResearchRequest(query="What is Section 420 IPC?", language="en")
    user = SimpleNamespace(id=uuid.uuid4())
    db = MagicMock()

    with pytest.raises(HTTPException) as exc_info:
        await web_research_api.web_research_case(
            request=request,
            case_id=uuid.uuid4(),
            payload=payload,
            user=user,
            db=db,
        )

    assert exc_info.value.status_code == 403
    assert "PRIVATE" in str(exc_info.value.detail)


@pytest.mark.asyncio
async def test_khoj_marks_non_answering_synthesis_as_insufficient_evidence():
    class _NonAnsweringLLM:
        async def generate_with_messages(self, messages, **kwargs):
            return (
                "SHORT ANSWER\n"
                "The retrieved evidence does not contain any information regarding contradictions between an FIR and a charge sheet [S1].\n\n"
                "LEGAL PRINCIPLES\n"
                "None.\n\n"
                "SUPPORTING SOURCES\n"
                "[S1] charge_sheet.pdf, page 2.\n\n"
                "CONFLICTS AND GAPS\n"
                "Retrieved documents discuss other topics.\n\n"
                "LIMITATIONS\n"
                "Upload relevant FIR/charge sheet documents."
            )

    agent = Khoj(llm=_NonAnsweringLLM(), research_service=_MixedAuthRetrievalService())
    context = AgentContext(
        user_id="user-1",
        case_id="case-1",
        authorized_document_ids={"auth-doc"},
    )
    agent_input = AgentInput(
        request_id="req-3",
        workflow_id="wf-3",
        case_id="case-1",
        document_ids=["auth-doc"],
        query="What are the contradictions between the FIR and charge sheet?",
        language="en",
    )

    result = await agent.execute(agent_input, "trace-3", context)
    assert result.structured_data["outcome"] == "insufficient_evidence"
    assert "sufficient grounded evidence" in result.structured_data["user_message"].lower()
