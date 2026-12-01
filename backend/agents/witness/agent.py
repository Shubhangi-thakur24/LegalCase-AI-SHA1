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

logger = logging.getLogger(__name__)

WITNESS_AGENT_ID = "witness"

SYSTEM_PROMPT = (
    "You are Sakshi, an Indian Courtroom Witness Simulation Agent. "
    "You generate hypothetical examination-in-chief and cross-examination testimony "
    "strictly derived from the factual matrix of the case records, FIR, charge-sheet, or affidavits. "
    "Under no circumstance should you contradict documentary evidence on record. "
    "Return strict JSON with keys: 'disclaimer', 'witness_name', 'witness_type', 'testimony', 'credibility_notes'."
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


class SakshiAgent(BaseAgent):
    agent_id = WITNESS_AGENT_ID

    async def execute(
        self,
        input_data: AgentInput,
        request_id: str,
        context: Optional[AgentContext] = None,
    ) -> AgentResult:
        start_time = time.perf_counter()
        auth_ctx = input_data.authorized_context or {}
        submission = input_data.query or ""
        evidence = auth_ctx.get("evidence")

        fallback_data = {
            "disclaimer": "AI-generated hypothetical witness deposition for courtroom simulation; not legal evidence.",
            "witness_name": "Unspecified witness",
            "witness_type": "Not established from supplied record",
            "testimony": "No witness testimony generated because no authorized case-record evidence was supplied.",
            "credibility_notes": "Not assessed; supporting testimony or record evidence is required.",
        }

        if context and context.llm and isinstance(evidence, list) and evidence:
            try:
                user_prompt = (
                    f"Authorized record evidence: {json.dumps(evidence, ensure_ascii=False, default=str)[:12000]}\n"
                    f"Submission: {submission}\n"
                    f"Generate witness testimony in response to this submission under Indian law standards."
                )
                raw_resp = await context.llm.generate(
                    prompt=user_prompt,
                    system_prompt=SYSTEM_PROMPT,
                    max_tokens=600,
                    temperature=0.2,
                )
                parsed = _safe_parse_json(raw_resp)
                if parsed.get("testimony"):
                    return AgentResult(
                        agent_id=self.agent_id,
                        status=AgentStatus.SUCCESS,
                        structured_data={
                            "disclaimer": parsed.get("disclaimer", fallback_data["disclaimer"]),
                            "witness_name": parsed.get("witness_name", fallback_data["witness_name"]),
                            "witness_type": parsed.get("witness_type", fallback_data["witness_type"]),
                            "testimony": parsed.get("testimony", fallback_data["testimony"]),
                            "credibility_notes": parsed.get("credibility_notes", fallback_data["credibility_notes"]),
                        },
                        execution_time=round(time.perf_counter() - start_time, 3),
                    )
            except Exception as exc:
                logger.warning("SakshiAgent LLM generation failed (%s); using grounded fallback.", exc)

        return AgentResult(
            agent_id=self.agent_id,
            status=AgentStatus.PARTIAL,
            structured_data=fallback_data,
            warnings=[
                "Witness testimony was not generated because authorized record evidence is unavailable."
                if not isinstance(evidence, list) or not evidence
                else "Witness testimony generation failed; no unsupported testimony was substituted."
            ],
            execution_time=round(time.perf_counter() - start_time, 3),
        )


WitnessAgent = SakshiAgent
