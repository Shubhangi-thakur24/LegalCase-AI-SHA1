from __future__ import annotations
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.schemas import AgentInput, WorkflowResult
from backend.agents.orchestrator.agent import SutradharAgent

import logging

logger = logging.getLogger(__name__)

CASE_ANALYSIS_UNAVAILABLE = "The case analysis workflow is not available on this server."

class CaseAnalysisOrchestrator:
    async def run(self, agent_input, context):
        try:
            return await SutradharAgent().execute(agent_input, getattr(agent_input, "request_id", ""), context)
        except Exception as exc:
            logger.exception("CaseAnalysisOrchestrator encountered an unhandled exception")
            return WorkflowResult(
                status=AgentStatus.FAILED,
                errors=["The case analysis workflow could not be completed."],
            )

    async def analyze_pleadings(self, agent_input, context, documents_text: dict[str, str], filenames: dict[str, str]):
        return await SutradharAgent().analyze_direct(agent_input, getattr(agent_input, "request_id", ""), context, documents_text, filenames)
