"""The contract every agent implements."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

from backend.agent_orchestration.context import AgentContext
from backend.agent_orchestration.schemas import AgentInput, AgentResult


class AgentNotAvailableError(RuntimeError):
    """Raised when an agent a workflow needs has not been implemented.

    An agent that is missing is reported as missing. It is never
    replaced by something that stands in for it and returns a result
    that was never produced.
    """


class BaseAgent(ABC):
    """The base every agent in the platform derives from."""

    agent_id: ClassVar[str] = ""

    @abstractmethod
    async def execute(
        self,
        agent_input: AgentInput,
        trace_id: str,
        context: AgentContext,
    ) -> AgentResult:
        """Run the agent and report what it produced."""


__all__ = ["AgentNotAvailableError", "BaseAgent"]