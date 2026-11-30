from backend.agents.context import AgentContext
from backend.agents.enums import AgentName, AgentStatus, WorkflowIntent
from backend.agents.orchestrator import SupervisorOrchestrator
from backend.agents.schemas import AgentInput, AgentRequest
from backend.agents.code_predictor.agent import CodePredictorAgent, _determine_regime
from backend.agents.similar_case.agent import SamanAgent, SimilarCaseAgent
from backend.agents.witness.agent import SakshiAgent


def test_similar_case_registry_name_resolves_to_implemented_agent():
    assert SimilarCaseAgent is SamanAgent


def test_code_predictor_requires_a_valid_offense_date_for_transition():
    assert _determine_regime("murder reported on 2023-02-10") == ("TRANSITION_DATE_REQUIRED", None)
    assert _determine_regime("offense date: 2019-02-10") == ("IPC_CRPC_IEA_SAVINGS", "2019-02-10")
    assert _determine_regime("facts", "2024-07-01") == ("BNS_BNSS_BSA_2023", "2024-07-01")


async def test_code_predictor_does_not_select_a_code_without_transition_date():
    result = await CodePredictorAgent().execute(
        AgentInput(query="murder", authorized_context={}),
        "request-1",
        AgentContext(user_id="user-1"),
    )

    assert result.status == AgentStatus.PARTIAL
    assert result.structured_data["predicted_codes"] == []
    assert result.structured_data["governing_statutory_regime"] == "TRANSITION_DATE_REQUIRED"


def test_workflow_marks_missing_agent_as_partial():
    class Registry:
        def has(self, name):
            return name in {AgentName.CODE_PREDICTOR, AgentName.CITATION_VERIFICATION}

    orchestrator = object.__new__(SupervisorOrchestrator)
    orchestrator.registry = Registry()
    request = AgentRequest(
        request_id="request-1",
        user_id="user-1",
        intent=WorkflowIntent.PREDICT_CODES_AND_PRECEDENTS,
    )
    planned = orchestrator._plan_route({"request": request})
    response = orchestrator._synthesize_response({
        "request": request,
        "route_plan": planned["route_plan"],
        "agent_outputs": [],
        "citations": [],
        "warnings": planned["warnings"],
        "error": None,
    })["final_response"]

    assert "similar_case" in planned["warnings"][0]
    assert response["success"] is False
    assert response["warnings"] == planned["warnings"]


async def test_witness_agent_does_not_invent_testimony_without_evidence():
    result = await SakshiAgent().execute(
        AgentInput(query="Question the investigating officer", authorized_context={"brief": {"title": "Matter"}}),
        "request-1",
        AgentContext(user_id="user-1"),
    )

    assert result.status == AgentStatus.PARTIAL
    assert "No witness testimony generated" in result.structured_data["testimony"]
    assert "panchnama" not in result.structured_data["testimony"]
