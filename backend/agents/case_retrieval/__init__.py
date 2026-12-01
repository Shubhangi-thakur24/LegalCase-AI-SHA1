"""Milaan — the case retrieval agent.

Milaan retrieves and ranks the case records a court publishes. It is the
agent that answers a question about the docket of a court, and it is the
part of the eCourts client that a workflow calls.

It filters the records by the metadata the register carries, orders them
by a deterministic relevance score, removes the records that repeat one
another, and reports the ranked result with the provenance of each
record. It does not synthesise a legal answer, and it does not verify a
citation.

The client itself lives in ``backend.ecourts``. It is a general purpose
service, and the agent is the part of it that a workflow calls.
"""

from backend.agents.case_retrieval.agent import (
    ECOURTS_AGENT_ID,
    MILAAN_AGENT_ID,
    RANKING_METHOD,
    RETRIEVAL_METHOD,
    ECourtsAgent,
    MilaanAgent,
)
from backend.agents.case_retrieval.filters import (
    SUPPORTED_FILTERS,
    UNSUPPORTED_FILTERS,
    apply_filters,
    rank_records,
    relevance_score,
)

__all__ = [
    "ECOURTS_AGENT_ID",
    "MILAAN_AGENT_ID",
    "RANKING_METHOD",
    "RETRIEVAL_METHOD",
    "SUPPORTED_FILTERS",
    "UNSUPPORTED_FILTERS",
    "ECourtsAgent",
    "MilaanAgent",
    "apply_filters",
    "rank_records",
    "relevance_score",
]
