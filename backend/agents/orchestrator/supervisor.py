from __future__ import annotations

import logging
from typing import Any, Dict, List

try:
    from langgraph.graph import END, StateGraph
except ImportError:  # pragma: no cover - optional dependency when running lightweight supervisor checks
    END = None  # type: ignore[assignment]
    StateGraph = None  # type: ignore[assignment]

from backend.agents.enums import AgentName, WorkflowIntent
from backend.agents.registry import AgentRegistry, get_registry
from backend.agents.schemas import AgentRequest, AgentResult, OrchestratorState

logger = logging.getLogger(__name__)

WORKFLOW_PIPELINES: Dict[WorkflowIntent, List[AgentName]] = {
    WorkflowIntent.INGEST_DOCUMENT: [
        AgentName.DOCUMENT_INTELLIGENCE,
        AgentName.DOCUMENT_CLASSIFICATION,
        AgentName.LEGAL_ENTITY,
        AgentName.FACT_HIGHLIGHTER,
        AgentName.CODE_PREDICTOR,
    ],
    WorkflowIntent.CASE_RAG_CHAT: [
        AgentName.CASE_RETRIEVAL,
        AgentName.CITATION_VERIFICATION,
    ],
    WorkflowIntent.EXTRACT_NER_AND_GRAPH: [
        AgentName.LEGAL_ENTITY,
    ],
    WorkflowIntent.HIGHLIGHT_FACTS: [
        AgentName.FACT_HIGHLIGHTER,
        AgentName.CITATION_VERIFICATION,
    ],
    WorkflowIntent.PREDICT_CODES_AND_PRECEDENTS: [
        AgentName.CODE_PREDICTOR,
        AgentName.SIMILAR_CASE,
        AgentName.CITATION_VERIFICATION,
    ],
    WorkflowIntent.WEB_LEGAL_RESEARCH: [
        AgentName.LEGAL_RESEARCH,
        AgentName.CITATION_VERIFICATION,
    ],
    WorkflowIntent.DRAFT_OR_EDIT: [
        AgentName.CASE_RETRIEVAL,
        AgentName.CODE_PREDICTOR,
        AgentName.CITATION_VERIFICATION,
    ],
    WorkflowIntent.COURTROOM_SIMULATION: [
        AgentName.CASE_RETRIEVAL,
        AgentName.OPPOSING_COUNSEL,
        AgentName.JUDGE,
        AgentName.HEARING_EVALUATOR,
    ],
}


class SupervisorOrchestrator:
    def __init__(self, agent_registry: AgentRegistry | None = None) -> None:
        self.registry = agent_registry or get_registry()
        self.graph = self._build_graph()

    def _plan_route(self, state: OrchestratorState) -> Dict[str, Any]:
        req = state["request"]
        planned = WORKFLOW_PIPELINES.get(req.intent, [])
        # Filter to registered agents while preserving order
        active_plan = [agent for agent in planned if self.registry.has(agent)]
        missing = [agent.value for agent in planned if not self.registry.has(agent)]
        if not active_plan:
            return {
                "error": f"No registered agents available for intent '{req.intent.value}'",
                "route_plan": [],
                "current_step_index": 0,
            }
        return {
            "route_plan": active_plan,
            "current_step_index": 0,
            "error": None,
            "warnings": [f"Workflow agents unavailable: {', '.join(missing)}"] if missing else [],
        }

    async def _execute_next_agent(self, state: OrchestratorState) -> Dict[str, Any]:
        plan = state.get("route_plan", [])
        idx = state.get("current_step_index", 0)
        if idx >= len(plan):
            return {}

        target_name = plan[idx]
        agent = self.registry.get(target_name)
        prior_outputs = state.get("agent_outputs", [])

        context: Dict[str, Any] = {
            "prior_results": {res.agent.value: res.data for res in prior_outputs if res.success},
            "accumulated_citations": [c.model_dump() for c in state.get("citations", [])],
        }

        result: AgentResult = await agent.run(state["request"], context)
        update: Dict[str, Any] = {
            "agent_outputs": [result],
            "citations": result.trace.citations,
            "current_step_index": idx + 1,
        }
        if not result.success:
            update["error"] = f"{target_name.value}: {result.error}"
        return update

    def _should_continue(self, state: OrchestratorState) -> str:
        if state.get("error"):
            return "synthesize"
        if state.get("current_step_index", 0) < len(state.get("route_plan", [])):
            return "execute_next"
        return "synthesize"

    def _synthesize_response(self, state: OrchestratorState) -> Dict[str, Any]:
        outputs = state.get("agent_outputs", [])
        merged_data: Dict[str, Any] = {}
        traces: List[Dict[str, Any]] = []

        for out in outputs:
            if out.success:
                merged_data[out.agent.value] = out.data
            traces.append(out.trace.model_dump())

        return {
            "final_response": {
                "request_id": state["request"].request_id,
                "intent": state["request"].intent.value,
                "success": state.get("error") is None and not state.get("warnings"),
                "error": state.get("error"),
                "warnings": state.get("warnings", []),
                "results": merged_data,
                "explainability_traces": traces,
                "verified_citations": [c.model_dump() for c in state.get("citations", [])],
            }
        }

    def _build_graph(self):
        workflow = StateGraph(OrchestratorState)
        workflow.add_node("plan_route", self._plan_route)
        workflow.add_node("execute_next", self._execute_next_agent)
        workflow.add_node("synthesize", self._synthesize_response)

        workflow.set_entry_point("plan_route")
        workflow.add_conditional_edges(
            "plan_route",
            lambda s: "synthesize" if s.get("error") else "execute_next",
            {"execute_next": "execute_next", "synthesize": "synthesize"},
        )
        workflow.add_conditional_edges(
            "execute_next",
            self._should_continue,
            {"execute_next": "execute_next", "synthesize": "synthesize"},
        )
        workflow.add_edge("synthesize", END)
        return workflow.compile()

    async def run(self, request: AgentRequest) -> Dict[str, Any]:
        initial_state: OrchestratorState = {
            "request": request,
            "route_plan": [],
            "current_step_index": 0,
            "agent_outputs": [],
            "citations": [],
            "final_response": {},
            "error": None,
            "retry_count": 0,
            "warnings": [],
        }
        final_state = await self.graph.ainvoke(initial_state, config={"recursion_limit": 25})
        return final_state["final_response"]
