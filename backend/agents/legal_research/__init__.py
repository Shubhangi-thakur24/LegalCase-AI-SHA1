"""Khoj — the legal research agent.

Khoj answers a legal research question from the passages the platform
already holds. It retrieves, it asks the configured model to write an
answer that stands on those passages, and it reports the sources behind
the answer without claiming they were verified.
"""

from backend.agents.legal_research.agent import (
    ERROR_MESSAGES,
    LEGAL_RESEARCH_AGENT_ID,
    OUTCOME_ANSWERED,
    OUTCOME_GENERATION_FAILED,
    OUTCOME_INSUFFICIENT,
    OUTCOME_NO_EVIDENCE,
    RESEARCH_STAGE,
    ResearchInputError,
    Khoj,
)
from backend.agents.legal_research.prompts import (
    RESEARCH_SECTION_HEADINGS,
    RESEARCH_SYSTEM_PROMPT,
)

__all__ = [
    "ERROR_MESSAGES",
    "Khoj",
    "LEGAL_RESEARCH_AGENT_ID",
    "OUTCOME_ANSWERED",
    "OUTCOME_GENERATION_FAILED",
    "OUTCOME_INSUFFICIENT",
    "OUTCOME_NO_EVIDENCE",
    "RESEARCH_SECTION_HEADINGS",
    "RESEARCH_STAGE",
    "RESEARCH_SYSTEM_PROMPT",
    "ResearchInputError",
]
