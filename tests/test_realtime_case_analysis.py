import pytest
from uuid import uuid4
from backend.agents.schemas import AgentInput
from backend.agents.enums import AgentStatus


@pytest.mark.asyncio
async def test_case_analysis_orchestrator_contract(monkeypatch):
    """Verify CaseAnalysisOrchestrator.run delegates to SutradharAgent and returns a WorkflowResult."""
    from unittest.mock import AsyncMock
    from backend.agents.orchestrator import CaseAnalysisOrchestrator, SutradharAgent
    from backend.agents.context import AgentContext
    from backend.agents.schemas import WorkflowResult

    orchestrator = CaseAnalysisOrchestrator()
    agent_input = AgentInput(
        request_id=uuid4().hex,
        workflow_id=uuid4().hex,
        case_id="case-test-1",
        document_ids=["doc-1"],
        query="Analyze the legal issues and bail prospects under Section 420 IPC / Section 318 BNS",
        language="en",
        authorized_context={
            "case_title": "State of U.P. v. Rohit Sharma",
            "case_number": "BAIL-4021-2026",
            "court": "Allahabad High Court",
        },
    )

    context = AgentContext(
        user_id="user-1",
        case_id="case-test-1",
        authorized_document_ids={"doc-1"},
    )

    expected = WorkflowResult(
        status=AgentStatus.SUCCESS,
        structured_data={"workflow": "case_analysis", "stages": ["legal_research"], "agent_results": {}},
        answer="Preliminary bail analysis for Section 420 IPC / Section 318 BNS.",
        completed_stages=["legal_research"],
    )
    monkeypatch.setattr(SutradharAgent, "execute", AsyncMock(return_value=expected))

    result = await orchestrator.run(agent_input=agent_input, context=context)

    assert result.status == AgentStatus.SUCCESS
    assert result.answer is not None
    assert "Sarah Thornton" not in result.answer
    assert "Meridian Health" not in result.answer
    assert "420" in result.answer or "318" in result.answer
