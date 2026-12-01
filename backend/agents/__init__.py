"""The agents of LegalCase AI.

Every agent of the platform lives under this one folder. An agent has
its own subpackage and its own job:

``document_intelligence``
    Dox reads a document and reports what was read.
``legal_entity``
    Pehchaan reads the legal entities and the relations of a document.
``document_classification``
    Varg decides what kind of document a text is.
``legal_research``
    Khoj answers a legal question from the passages of a case.
``case_retrieval``
    Milaan retrieves and ranks the case records a court publishes.
``orchestrator``
    Sutradhar runs a workflow of agents.

The contracts that every agent shares are here as well: the input an
agent is given, the result it returns, the context that carries the
authorized scope, and the enumerations that describe a status or a
source.

An agent that has not been implemented is not here. The folder holds
the agents that exist, not the ones that are planned.
"""

from backend.agents.base import (
    AgentNotAvailableError,
    BaseAgent,
)
from backend.agents.context import AgentContext
from backend.agents.enums import (
    AgentStatus,
    SourceType,
    SupportStatus,
    VerificationStatus,
)
from backend.agents.schemas import (
    AgentInput,
    AgentResult,
    AnalysisSection,
    CaseAnalysis,
    Citation,
    Claim,
    EvidenceItem,
    WorkflowResult,
)

__all__ = [
    "AgentContext",
    "AgentInput",
    "AgentNotAvailableError",
    "AgentResult",
    "AgentStatus",
    "AnalysisSection",
    "BaseAgent",
    "CaseAnalysis",
    "Citation",
    "Claim",
    "EvidenceItem",
    "SourceType",
    "SupportStatus",
    "VerificationStatus",
    "WorkflowResult",
]


