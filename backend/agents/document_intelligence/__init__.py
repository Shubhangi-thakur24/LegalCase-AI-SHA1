"""Dox — the document intelligence agent.

Dox reads an authorized legal document and reports what was read: the
pages, the language, the optical character recognition when it was
needed, and what could not be read.

The service that does the reading lives in ``backend.document_intelligence``.
It is a general purpose service, and the agent is the part of it that a
workflow calls.
"""

from backend.agents.document_intelligence.agent import (
    DOC_AGENT_ID,
    DocAgent,
    DocAgentInputError,
)

__all__ = [
    "DOC_AGENT_ID",
    "DocAgent",
    "DocAgentInputError",
]
