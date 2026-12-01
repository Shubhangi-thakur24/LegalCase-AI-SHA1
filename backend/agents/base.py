from __future__ import annotations

from abc import ABC
import logging
import time
from typing import Any, Dict

from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.schemas import AgentInput, AgentResult

logger = logging.getLogger(__name__)


class AgentError(Exception):
    """Base exception for agent execution failures."""


class AgentNotAvailableError(AgentError):
    """Raised when a requested agent or required backend dependency is unavailable."""


class AgentExecutionError(AgentError):
    """Raised when an agent fails during execution."""


class BaseAgent(ABC):
    """Unified base class for all EMALIS-RAG agents supporting standard execute() and run() wrappers."""

    agent_id: str = "base_agent"
    description: str = ""

    async def execute(
        self,
        agent_input: AgentInput,
        trace_id: str,
        context: AgentContext,
    ) -> AgentResult:
        """Primary execution entrypoint used by SutradharAgent and all domain agents."""
        if hasattr(self, "_execute"):
            started = time.perf_counter()
            try:
                raw = await self._execute(agent_input, {"trace_id": trace_id, "context": context})  # type: ignore[attr-defined]
                data = raw.get("data", raw) if isinstance(raw, dict) else {"result": raw}
                return AgentResult(
                    status=AgentStatus.SUCCESS,
                    structured_data=data,
                    completed_stages=[f"{self.agent_id}.execute"],
                    duration_ms=int((time.perf_counter() - started) * 1000),
                )
            except Exception as exc:
                logger.exception("Agent %s failed on trace %s", self.agent_id, trace_id)
                return AgentResult(
                    status=AgentStatus.FAILED,
                    structured_data={},
                    errors=[f"{type(exc).__name__}: {exc}"],
                    duration_ms=int((time.perf_counter() - started) * 1000),
                )
        raise NotImplementedError(f"{self.__class__.__name__} must implement async def execute(...)")