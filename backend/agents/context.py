"""The scope and the services an agent is allowed to work with.

An agent never decides what it may see. The context carries the
authorization scope that the request layer already checked, so an agent
called with a document outside that scope refuses the work instead of
reading it.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class AgentContext:
    """The authorized scope and the services available to an agent."""

    user_id: str
    case_id: Optional[str] = None
    authorized_document_ids: frozenset[str] = field(default_factory=frozenset)
    db: Any = None
    llm: Any = None
    legal_research_service: Any = None
    ecourts_service: Any = None
    indian_kanoon_service: Any = None
    graph_retriever: Any = None
    case_retrieval_agent: Any = None
    entity_service: Any = None
    classification_service: Any = None
    precedent_service: Any = None
    web_research_service: Any = None
    knowledge_graph_service: Any = None
    neo4j_service: Any = None
    options: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        raw_ids: Iterable[Any] = self.authorized_document_ids or ()
        normalized = frozenset(
            str(item).strip()
            for item in raw_ids
            if item is not None and str(item).strip()
        )
        object.__setattr__(self, "authorized_document_ids", normalized)

    def is_document_authorized(self, document_id: Any) -> bool:
        """Return whether the document is inside the authorized scope."""
        if not self.authorized_document_ids or document_id is None:
            return False

        normalized_id = str(document_id).strip()
        if not normalized_id:
            return False

        return normalized_id in self.authorized_document_ids


__all__ = ["AgentContext"]