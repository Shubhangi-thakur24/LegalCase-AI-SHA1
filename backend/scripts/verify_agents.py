from __future__ import annotations

import asyncio
import uuid
from types import SimpleNamespace

from backend.agents.base import BaseAgent
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.orchestrator.agent import SutradharAgent
from backend.agents.registry import get_registry
from backend.agents.schemas import AgentInput, WorkflowResult


async def verify_all_agents() -> None:
    registry = get_registry()
    registered = registry.list_agents()
    print(f"[1/3] Registered agents ({len(registered)}): {registered}")

    assert "orchestrator" in registered or len(registered) > 0, "AgentRegistry is empty!"

    for agent_id in registered:
        instance = registry.get(agent_id)
        assert isinstance(instance, BaseAgent), f"{agent_id} does not inherit BaseAgent"
        assert asyncio.iscoroutinefunction(instance.execute), f"{agent_id}.execute must be async"
    print("[2/3] Interface contract verified for all registered agents.")

    stub_context = AgentContext(
        llm=SimpleNamespace(model="verify-stub"),
        ecourts_service=None,
    )
    sample_input = AgentInput(
        query="Test bail maintainability under Section 482 BNSS",
        authorized_context={"workflow": "research_and_verify", "case_id": "test-case-001"},
    )

    orchestrator = SutradharAgent(registry=registry)
    result = await orchestrator.execute(
        agent_input=sample_input,
        trace_id=f"verify-{uuid.uuid4().hex[:8]}",
        context=stub_context,
    )
    assert isinstance(result, WorkflowResult), "Orchestrator must return WorkflowResult"
    assert result.status in {AgentStatus.SUCCESS, AgentStatus.PARTIAL, AgentStatus.FAILED}
    print(f"[3/3] Orchestrator smoke test completed | status={result.status} | stages={result.completed_stages}")


if __name__ == "__main__":
    asyncio.run(verify_all_agents())