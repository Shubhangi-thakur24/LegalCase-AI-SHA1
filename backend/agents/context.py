"""The scope and the services an agent is allowed to work with.

An agent never decides what it may see. The context carries the
authorization scope that the request layer already checked, so an agent
called with a document outside that scope refuses the work instead of
reading it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class AgentContext:
    """The authorized scope and the services available to an agent."""

    user_id: str
    case_id: Optional[str] = None
    authorized_document_ids: set[str] = field(default_factory=set)
    db: Any = None
    llm: Any = None
    legal_research_service: Any = None
    ecourts_service: Any = None
    entity_service: Any = None
    classification_service: Any = None
    options: dict[str, Any] = field(default_factory=dict)

    def is_document_authorized(self, document_id: str) -> bool:
        """Return whether the document is inside the authorized scope."""

        if not self.authorized_document_ids:
            return False

        return str(document_id) in {
            str(item) for item in self.authorized_document_ids
        }


__all__ = ["AgentContext"]