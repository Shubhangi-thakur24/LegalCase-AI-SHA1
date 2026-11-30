"""ReAct Agent Schemas.

Data structures for the ReAct (Reasoning + Acting) agent loop.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    ERROR = "error"


@dataclass
class Step:
    """A single step in the ReAct loop."""
    id: str
    label: str
    status: StepStatus = StepStatus.PENDING
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    elapsed_ms: int = 0
    tool_name: Optional[str] = None
    tool_args: dict[str, Any] = field(default_factory=dict)
    tool_result: Optional[Any] = None
    error: Optional[str] = None


@dataclass
class Thought:
    """LLM internal reasoning/thought."""
    content: str
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class Action:
    """Tool invocation action."""
    tool_name: str
    arguments: dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class Observation:
    """Tool execution result."""
    tool_name: str
    result: Any
    timestamp: datetime = field(default_factory=datetime.now)
    truncated: bool = False


@dataclass
class ReActState:
    """Complete state of the ReAct loop."""
    query: str
    steps: list[Step] = field(default_factory=list)
    thoughts: list[Thought] = field(default_factory=list)
    actions: list[Action] = field(default_factory=list)
    observations: list[Observation] = field(default_factory=list)
    current_round: int = 0
    max_rounds: int = 3
    final_answer: Optional[str] = None
    sources_emitted: list[dict[str, Any]] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)
