from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Optional

from backend.agents.base import BaseAgent
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.schemas import AgentInput, AgentResult
from backend.rag.llm.llm_factory import LLMFactory
from backend.rag.llm.llm_provider import OpenAICompatibleLLM
from .schemas import DimensionScore, TulaResult

logger = logging.getLogger(__name__)

TULA_AGENT_ID = "hearing_evaluator"

SYSTEM_PROMPT = (
    "You are Tula, a senior judicial hearing evaluator for an Indian courtroom simulation (Constitution of India, BNS, BNSS, BSA). "
    "Evaluate all 3 rounds of the hearing materials against legal rubric dimensions. "
    "Respond in the requested output language ('en' for English, 'hi' for Hindi). "
    "Return strict JSON only with keys: evaluation_status, dimension_scores (list of "
    "{dimension, score (0-5 int), max_score (5), justification, assessable, deficiencies (list)}), "
    "overall_score (int 0-100 or null), overall_score_explanation, "
    "round_by_round_analysis (list of {round (1-3), summary, key_turning_point, improvement_tip}), "
    "judgment_clarity_additions (list of concrete legal/factual additions, issue framings, and statutory citations that would make the final judgment clearer and stronger), "
    "strengths (list), weaknesses (list), unaddressed_issues (list), unsupported_claims (list), "
    "unverified_authorities (list), unresolved_contradictions (list), missing_information (list), "
    "recommended_improvements (list), limitations (list)."
)


def _safe_parse_json(raw: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (raw or "").strip(), flags=re.IGNORECASE)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            try:
                parsed = json.loads(match.group(0))
                return parsed if isinstance(parsed, dict) else {}
            except json.JSONDecodeError:
                pass
    return {}


class TulaAgent(BaseAgent):
    agent_id = TULA_AGENT_ID

    def __init__(self, llm: Optional[OpenAICompatibleLLM] = None) -> None:
        self._llm = llm

    def _resolve_llm(self, context: AgentContext) -> Any:
        if self._llm is not None:
            return self._llm
        if getattr(context, "llm", None) is not None:
            return context.llm
        self._llm = LLMFactory.create()
        return self._llm

    async def execute(self, agent_input: AgentInput, trace_id: str, context: AgentContext) -> AgentResult:
        started = time.perf_counter()
        merged = {**(getattr(context, "options", {}) or {}), **(agent_input.authorized_context or {})}
        language = (agent_input.language or merged.get("language") or "en").lower()
        user_role = str(merged.get("user_role") or "petitioner").lower()

        materials = merged.get("hearing_materials") or {}
        if not materials:
            transcript = merged.get("transcript_history") or merged.get("previous_hearing") or []
            brief = merged.get("brief") or merged.get("case_context") or {}
            position = merged.get("position") or agent_input.query or ""
            if transcript or brief or str(position).strip():
                materials = {
                    "user_role": user_role,
                    "position": position,
                    "case_brief": brief,
                    "transcript_3_rounds": transcript,
                }

        if not materials:
            return AgentResult(status=AgentStatus.FAILED, errors=["Empty hearing materials."], completed_stages=[])

        llm = self._resolve_llm(context)
        try:
            content = await llm.generate_with_messages(
                [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": f"Output language: {language} | Advocate Role: {user_role}\n\n{json.dumps(materials, ensure_ascii=False)}",
                    },
                ],
                max_tokens=2200,
                temperature=0.2,
            )
        except Exception as exc:
            logger.exception("TulaAgent generation failed on trace %s", trace_id)
            return AgentResult(
                status=AgentStatus.FAILED,
                errors=[f"Generation failed: {exc}"],
                completed_stages=[],
                duration_ms=int((time.perf_counter() - started) * 1000),
            )

        data = _safe_parse_json(content)
        if not data:
            data = {
                "evaluation_status": "partial",
                "dimension_scores": [],
                "overall_score": None,
                "overall_score_explanation": content,
                "round_by_round_analysis": [],
                "judgment_clarity_additions": [],
                "strengths": [],
                "weaknesses": [],
                "unaddressed_issues": [],
                "unsupported_claims": [],
                "unverified_authorities": [],
                "unresolved_contradictions": [],
                "missing_information": [],
                "recommended_improvements": [],
                "limitations": ["Unstructured evaluation fallback."],
            }

        dims = []
        for d in data.get("dimension_scores", []) or []:
            if not isinstance(d, dict):
                continue
            try:
                score_val = int(round(float(d.get("score", 0))))
            except (TypeError, ValueError):
                score_val = 0
            try:
                max_val = int(round(float(d.get("max_score", 5))))
            except (TypeError, ValueError):
                max_val = 5
            dims.append(
                DimensionScore(
                    dimension=str(d.get("dimension", "")),
                    score=max(0, min(max_val, score_val)),
                    max_score=max_val,
                    justification=str(d.get("justification", "")),
                    assessable=bool(d.get("assessable", True)),
                    deficiencies=list(d.get("deficiencies", []) or []),
                )
            )

        raw_overall = data.get("overall_score")
        try:
            overall_score = int(round(float(raw_overall))) if raw_overall is not None else None
        except (TypeError, ValueError):
            overall_score = None

        doc_ids = getattr(agent_input, "document_ids", None) or []
        case_id = doc_ids[0] if doc_ids else (merged.get("case_id") or context.case_id)
        explanation = str(data.get("overall_score_explanation", ""))

        result = TulaResult(
            case_id=case_id,
            user_role=user_role,
            evaluation_status=str(data.get("evaluation_status", "complete")),
            dimension_scores=dims,
            overall_score=overall_score,
            overall_score_explanation=explanation,
            round_by_round_analysis=list(data.get("round_by_round_analysis", []) or []),
            judgment_clarity_additions=list(data.get("judgment_clarity_additions", []) or []),
            strengths=list(data.get("strengths", []) or []),
            weaknesses=list(data.get("weaknesses", []) or []),
            unaddressed_issues=list(data.get("unaddressed_issues", []) or []),
            unsupported_claims=list(data.get("unsupported_claims", []) or []),
            unverified_authorities=list(data.get("unverified_authorities", []) or []),
            unresolved_contradictions=list(data.get("unresolved_contradictions", []) or []),
            missing_information=list(data.get("missing_information", []) or []),
            recommended_improvements=list(data.get("recommended_improvements", []) or []),
            limitations=list(data.get("limitations", []) or []),
            language=language,
        )
        return AgentResult(
            status=AgentStatus.SUCCESS,
            structured_data=result.model_dump(),
            answer=explanation or f"3-Round Hearing Evaluation Complete ({result.evaluation_status}).",
            completed_stages=["hearing_evaluator.evaluate"],
            duration_ms=int((time.perf_counter() - started) * 1000),
        )


HearingEvaluatorAgent = TulaAgent