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
from .schemas import SimilarCaseComparison, ComparisonFinding, EvidenceReference

logger = logging.getLogger(__name__)

SAMAN_AGENT_ID = "similar_case"

SYSTEM_PROMPT = (
    "You are Saman, a similar case comparison agent for Indian legal documents. "
    "Compare the target and candidate using only supplied material. "
    "Return JSON with keys: candidate_title, evidence_coverage, overall_assessment, "
    "limitations (list), and arrays factual_similarities, legal_issue_similarities, "
    "statutory_similarities, procedural_similarities, reasoning_comparisons, "
    "material_differences. Each item: {dimension, finding_type, description, "
    "target_evidence:[{case_id,source_id,document_id,page_number,paragraph_id,chunk_id,citation,excerpt}], "
    "candidate_evidence:[same], limitations:[str]}."
)


class SamanAgent(BaseAgent):
    agent_id = SAMAN_AGENT_ID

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
        merged = {**(getattr(context, "options", {}) or {}), **(agent_input.authorized_context or {})}
        target = merged.get("target") or agent_input.query or ""
        candidates = merged.get("candidates") or []
        if not target.strip():
            return AgentResult(status=AgentStatus.FAILED, errors=["Empty target case."], completed_stages=[])
        if not candidates:
            return AgentResult(status=AgentStatus.FAILED, errors=["Empty candidate list."], completed_stages=[])

        llm = self._resolve_llm(context)
        prompt = f"Target:\n{target}\n\nCandidates:\n{json.dumps(candidates, ensure_ascii=False)}\n"
        try:
            content = await llm.generate_with_messages(
                [{"role": "system", "content": SYSTEM_PROMPT},
                 {"role": "user", "content": prompt}],
                max_tokens=2000, temperature=0.1,
            )
        except Exception as exc:
            return AgentResult(status=AgentStatus.FAILED, errors=[f"Generation failed: {exc}"], completed_stages=[])

        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            data = {"candidate_title": None, "evidence_coverage": "insufficient_evidence",
                    "overall_assessment": content, "limitations": [], "factual_similarities": [],
                    "legal_issue_similarities": [], "statutory_similarities": [],
                    "procedural_similarities": [], "reasoning_comparisons": [], "material_differences": []}

        def parse_findings(key):
            out = []
            for f in data.get(key, []) or []:
                te = [EvidenceReference(**e) for e in (f.get("target_evidence") or [])]
                ce = [EvidenceReference(**e) for e in (f.get("candidate_evidence") or [])]
                out.append(ComparisonFinding(
                    dimension=str(f.get("dimension", key)),
                    finding_type=str(f.get("finding_type", "unknown")),
                    description=str(f.get("description", "")),
                    target_evidence=te,
                    candidate_evidence=ce,
                    limitations=list(f.get("limitations", []) or []),
                ))
            return out

        cand = candidates[0] if isinstance(candidates, list) and candidates else {}
        comparison = SimilarCaseComparison(
            target_case_id=agent_input.document_ids[0] if agent_input.document_ids else None,
            candidate_case_id=cand.get("case_id") if isinstance(cand, dict) else None,
            candidate_title=data.get("candidate_title") or (cand.get("title") if isinstance(cand, dict) else None),
            retrieval_rank=cand.get("rank") if isinstance(cand, dict) else None,
            retrieval_score=cand.get("score") if isinstance(cand, dict) else None,
            retrieval_method=cand.get("method") if isinstance(cand, dict) else None,
            factual_similarities=parse_findings("factual_similarities"),
            legal_issue_similarities=parse_findings("legal_issue_similarities"),
            statutory_similarities=parse_findings("statutory_similarities"),
            procedural_similarities=parse_findings("procedural_similarities"),
            reasoning_comparisons=parse_findings("reasoning_comparisons"),
            material_differences=parse_findings("material_differences"),
            evidence_coverage=str(data.get("evidence_coverage", "insufficient_evidence")),
            overall_assessment=str(data.get("overall_assessment", "")),
            limitations=list(data.get("limitations", []) or []),
        )
        return AgentResult(
            status=AgentStatus.SUCCESS,
            structured_data=comparison.model_dump(),
            completed_stages=["similar_case.compare"],
            duration_ms=int((time.perf_counter() - started) * 1000),
        )


SimilarCaseAgent = SamanAgent
