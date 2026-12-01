from __future__ import annotations
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.schemas import AgentInput, WorkflowResult
from backend.agents.orchestrator.agent import SutradharAgent
from backend.agents.orchestrator.supervisor import SupervisorOrchestrator, WORKFLOW_PIPELINES

CASE_ANALYSIS_UNAVAILABLE = "The case analysis workflow is not available on this server."

__all__ = [
    "CASE_ANALYSIS_UNAVAILABLE",
    "CaseAnalysisOrchestrator",
    "SupervisorOrchestrator",
    "WORKFLOW_PIPELINES",
]

class CaseAnalysisOrchestrator:
    async def run(self, agent_input, context):
        try:
            return await SutradharAgent().execute(agent_input, getattr(agent_input, "request_id", ""), context)
        except Exception as exc:
            return WorkflowResult(status=AgentStatus.FAILED, errors=[str(exc)])
