from __future__ import annotations

import json
import logging
import time
from typing import Any, Optional

from backend.agents.base import BaseAgent
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.schemas import AgentInput, AgentResult
from backend.rag.llm.llm_provider import OpenAICompatibleLLM
from backend.rag.llm.llm_factory import LLMFactory
from .prompts import SYSTEM_PROMPT, build_user_prompt
from .schemas import LegalSummary, SummarySection

logger = logging.getLogger(__name__)

SAAR_AGENT_ID = "summarization"

SUPPORTED_LANGUAGES = ("en", "hi", "mixed")
SUMMARY_TYPES = ("executive", "detailed", "document", "issue_wise", "plain_language")
DETAIL_LEVELS = ("brief", "standard", "detailed")

MAX_INPUT_CHARS = 18000


class SaarAgent(BaseAgent):
    agent_id = SAAR_AGENT_ID

    def __init__(self, llm: Optional[OpenAICompatibleLLM] = None) -> None:
        self._llm = llm

    def _resolve_llm(self, context):
        if self._llm is not None:
            return self._llm
        if getattr(context, "llm", None) is not None:
            return context.llm
        self._llm = LLMFactory.create()
        return self._llm

    async def execute(self, agent_input, trace_id, context):
        started = time.perf_counter()
        opts = getattr(context, "options", {}) or {}
        ac = agent_input.authorized_context or {}
        merged = {**opts, **ac}
        language = (agent_input.language or merged.get("language") or "en").lower()
        if language not in SUPPORTED_LANGUAGES:
            return AgentResult(status=AgentStatus.FAILED, errors=[f"Unsupported language: {language}"], completed_stages=[])

        summary_type = str(merged.get("summary_type", "executive"))
        detail_level = str(merged.get("detail_level", "standard"))
        if summary_type not in SUMMARY_TYPES:
            summary_type = "executive"
        if detail_level not in DETAIL_LEVELS:
            detail_level = "standard"

        text = agent_input.query or merged.get("text") or ""
        if not text.strip():
            return AgentResult(status=AgentStatus.FAILED, errors=["Empty source text."], completed_stages=[])

        text = text[:MAX_INPUT_CHARS]
        llm = self._resolve_llm(context)
        try:
            content = await llm.generate_with_messages(
                [{"role": "system", "content": SYSTEM_PROMPT},
                 {"role": "user", "content": build_user_prompt(text, summary_type, detail_level, language)}],
                max_tokens=1500, temperature=0.1,
            )
        except Exception as exc:
            return AgentResult(status=AgentStatus.FAILED, errors=[f"Generation failed: {exc}"], completed_stages=[])

        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            data = {"title": None, "overview": content, "sections": [], "key_points": [], "unresolved_questions": [], "limitations": []}

        sections = []
        for s in data.get("sections", []) or []:
            sections.append(SummarySection(
                section_id=str(s.get("section_id", f"sec_{len(sections)+1}")),
                heading=str(s.get("heading", "Section")),
                content=str(s.get("content", "")),
                source_references=list(s.get("source_references", []) or []),
                uncertainty_notes=list(s.get("uncertainty_notes", []) or []),
            ))

        summary = LegalSummary(
            document_id=agent_input.document_ids[0] if agent_input.document_ids else None,
            summary_type=summary_type,
            output_language=language,
            detail_level=detail_level,
            title=data.get("title"),
            overview=str(data.get("overview", "")),
            sections=sections,
            key_points=list(data.get("key_points", []) or []),
            unresolved_questions=list(data.get("unresolved_questions", []) or []),
            limitations=list(data.get("limitations", []) or []),
            generation_metadata={"model": llm.model, "trace_id": trace_id},
        )

        return AgentResult(
            status=AgentStatus.SUCCESS,
            structured_data=summary.model_dump(),
            completed_stages=["summarization.generate"],
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
