"""Sutradhar — the orchestrator that runs a workflow of agents.

The workflow that analyzes a case needs the agents that read the case,
that retrieve the law and that check the citations. Those agents are
not part of this build.

The orchestrator reports that it is not available. It does not return a
report that was never produced.
"""

from __future__ import annotations

from backend.agent_orchestration.context import AgentContext
from backend.agent_orchestration.enums import AgentStatus
from backend.agent_orchestration.schemas import AgentInput, WorkflowResult

CASE_ANALYSIS_UNAVAILABLE = (
    "The case analysis workflow is not available on this server."
)


class CaseAnalysisOrchestrator:
    """Runs the workflow that analyzes a case."""

    async def run(
        self,
        agent_input: AgentInput,
        context: AgentContext,
    ) -> WorkflowResult:
        """Report that the workflow cannot run.

        The workflow is not replaced by something that stands in for it.
        """

        return WorkflowResult(
            status=AgentStatus.FAILED,
            errors=[CASE_ANALYSIS_UNAVAILABLE],
        )


__all__ = ["CASE_ANALYSIS_UNAVAILABLE", "CaseAnalysisOrchestrator"]