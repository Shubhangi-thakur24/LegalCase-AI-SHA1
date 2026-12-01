from __future__ import annotations

import logging
import time
from typing import Any, Optional

from backend.agents.base import BaseAgent
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.schemas import AgentInput, AgentResult
from .schemas import CitationVerificationResult
from .verifier import verify, verify_authoritative_source

logger = logging.getLogger(__name__)

SATYA_AGENT_ID = "citation_verification"


class SatyaAgent(BaseAgent):
    agent_id = SATYA_AGENT_ID

    async def execute(self, agent_input, trace_id, context):
        started = time.perf_counter()
        merged = {**(getattr(context, "options", {}) or {}), **(agent_input.authorized_context or {})}
        citation = agent_input.query or merged.get("citation") or ""
        claim = merged.get("claim", "")
        passage = merged.get("passage", "")
        source_id = merged.get("source_id")
        if not citation.strip():
            return AgentResult(status=AgentStatus.FAILED, errors=["Empty citation."], completed_stages=[])
        result = verify(citation, claim=claim, source_passage=passage, source_id=source_id)
        result = await verify_authoritative_source(citation, result)
        return AgentResult(
            status=AgentStatus.SUCCESS,
            structured_data=result.model_dump(),
            completed_stages=["citation_verification.verify"],
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
