from __future__ import annotations

import asyncio
import inspect
import json
import logging
import re
from datetime import date
from typing import Any, Dict, List

from backend.agents.base import BaseAgent
from backend.agents.code_predictor.schemas import (
    CodeAndPrecedentPredictionOutput,
    PredictedPrecedent,
    PredictedStatuteCode,
)
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.schemas import AgentInput, AgentResult, Citation

logger = logging.getLogger(__name__)

CODE_PREDICTOR_AGENT_ID = "code_predictor"

# Core bidirectional BNS/BNSS/BSA <-> IPC/CrPC/IEA crosswalk rules
STATUTE_CROSSWALK = [
    {
        "keywords": ["murder", "homicide", "हत्या"],
        "bns": "BNS Section 103",
        "ipc": "IPC Section 302",
        "title": "Punishment for Murder",
        "ingredients": ["Causing death of a human being", "Intention or knowledge as specified under BNS Sec 100/101"],
    },
    {
        "keywords": ["cheating", "dishonestly inducing", "fraud", "ठगी", "धोखाधड़ी"],
        "bns": "BNS Section 318",
        "ipc": "IPC Section 420",
        "title": "Cheating and Dishonestly Inducing Delivery of Property",
        "ingredients": ["Deception of any person", "Fraudulent or dishonest inducement to deliver property"],
    },
    {
        "keywords": ["anticipatory bail", "apprehension of arrest", "अग्रिम जमानत"],
        "bns": "BNSS Section 482",
        "ipc": "CrPC Section 438",
        "title": "Direction for Grant of Bail to Person Apprehending Arrest",
        "ingredients": ["Reason to believe arrest on accusation of non-bailable offence", "Absence of statutory bar"],
    },
    {
        "keywords": ["regular bail", "custody bail", "जमानत"],
        "bns": "BNSS Section 483",
        "ipc": "CrPC Section 439",
        "title": "Special Powers of High Court or Court of Session Regarding Bail",
        "ingredients": ["Accused in custody", "Consideration of gravity, flight risk, and tampering"],
    },
    {
        "keywords": ["quashing", "inherent powers", "abuse of process", "निरस्त"],
        "bns": "BNSS Section 528",
        "ipc": "CrPC Section 482",
        "title": "Saving of Inherent Powers of High Court",
        "ingredients": ["Prevent abuse of process of any Court", "Secure the ends of justice"],
    },
    {
        "keywords": ["cruelty by husband", "dowry harassment", "498a", "दहेज प्रताड़ना"],
        "bns": "BNS Section 85 & 86",
        "ipc": "IPC Section 498A",
        "title": "Husband or Relative of Husband Subjecting Woman to Cruelty",
        "ingredients": ["Willful conduct driving woman to grave injury", "Unlawful dowry demand coercion"],
    },
]


def _determine_regime(text: str, explicit_date: str | None = None) -> tuple[str, str | None]:
    # Offences on or after 1 July 2024 fall under BNS/BNSS/BSA; pre-1 July 2024 under IPC/CrPC/IEA
    date_str = None
    if explicit_date:
        try:
            date_str = date.fromisoformat(str(explicit_date)).isoformat()
        except ValueError:
            pass
    if not date_str:
        m = re.search(r"\b(?:offen[cs]e|incident|occurrence)\s+date\s*[:=-]\s*(\d{4})[-./](\d{1,2})[-./](\d{1,2})\b", text, re.I)
        if m:
            try:
                date_str = date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
            except ValueError:
                pass
    if not date_str:
        return "TRANSITION_DATE_REQUIRED", None
    if date_str < "2024-07-01":
        return "IPC_CRPC_IEA_SAVINGS", date_str
    return "BNS_BNSS_BSA_2023", date_str


class CodePredictorAgent(BaseAgent):
    agent_id = CODE_PREDICTOR_AGENT_ID

    async def execute(
        self, agent_input: AgentInput, trace_id: str, context: AgentContext
    ) -> AgentResult:
        auth_ctx = agent_input.authorized_context or {}
        doc_intel = auth_ctx.get("document_intelligence", {})
        doc_id = str(doc_intel.get("document_id") or auth_ctx.get("document_id") or "")
        text = (
            doc_intel.get("full_original_text")
            or doc_intel.get("full_parallel_text")
            or agent_input.query
            or ""
        )

        if not text.strip():
            return AgentResult(
                status=AgentStatus.FAILED,
                structured_data={},
                errors=["No case facts or text provided for statutory code and precedent prediction."],
            )

        regime, detected_date = _determine_regime(text, auth_ctx.get("offense_date"))
        lowered = text.lower()
        predicted_codes: List[PredictedStatuteCode] = []
        predicted_precedents: List[PredictedPrecedent] = []
        warnings: List[str] = []

        if regime == "TRANSITION_DATE_REQUIRED":
            warnings.append("Offense date is missing or invalid; applicable criminal code cannot be determined.")
        else:
            warnings.append("Statute candidates use keyword matching; statutory elements and applicability require review.")

        for entry in (STATUTE_CROSSWALK if regime != "TRANSITION_DATE_REQUIRED" else []):
            if any(kw in lowered for kw in entry["keywords"]):
                primary = entry["bns"] if regime == "BNS_BNSS_BSA_2023" else entry["ipc"]
                counterpart = entry["ipc"] if regime == "BNS_BNSS_BSA_2023" else entry["bns"]
                predicted_codes.append(
                    PredictedStatuteCode(
                        primary_code=primary,
                        counterpart_code=counterpart,
                        governing_regime=regime,
                        offense_title=entry["title"],
                        satisfied_ingredients=[],
                        missing_ingredients=[],
                        confidence=0.45,
                        applicability_context="Keyword candidate only; legal elements have not been assessed.",
                    )
                )

        # LLM ingredient audit & Supporting/Adverse Precedent Prediction
        llm = getattr(context, "llm", None)
        if llm is not None:
            prompt = (
                f"Analyze these Indian case facts under governing regime '{regime}' (transition date: 1 July 2024). "
                "If the offense date is missing or invalid, do not select a governing criminal code; state that the transition date is required. "
                "Predict applicable BNS/BNSS/BSA (and legacy IPC/CrPC/IEA) sections with satisfied/missing ingredients, "
                "plus top SUPPORTING and ADVERSE Supreme Court/High Court precedents. "
                'Return strict JSON: {"codes": [{"primary_code": "", "counterpart_code": "", "offense_title": "", '
                '"satisfied_ingredients": [], "missing_ingredients": [], "confidence": 0.85}], '
                '"precedents": [{"case_title": "", "citation": "", "court": "", "stance": "SUPPORTING", '
                '"ratio_decidendi": "", "distinguishing_or_applying_note": "", "confidence": 0.82}]}.\n\n'
                f"FACTS:\n{text[:5500]}"
            )
            try:
                gen_fn = getattr(llm, "generate_json", None) or getattr(llm, "generate", None)
                if gen_fn is not None:
                    raw = (
                        await gen_fn(prompt)
                        if inspect.iscoroutinefunction(gen_fn)
                        else await asyncio.to_thread(gen_fn, prompt)
                    )
                    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(raw).strip(), flags=re.IGNORECASE)
                    parsed = json.loads(cleaned)

                    existing_primaries = {c.primary_code.lower() for c in predicted_codes}
                    for c in parsed.get("codes", []):
                        p_code = str(c.get("primary_code") or "").strip()
                        if p_code and regime != "TRANSITION_DATE_REQUIRED" and p_code.lower() not in existing_primaries:
                            existing_primaries.add(p_code.lower())
                            predicted_codes.append(
                                PredictedStatuteCode(
                                    primary_code=p_code,
                                    counterpart_code=str(c.get("counterpart_code") or ""),
                                    governing_regime=regime,
                                    offense_title=str(c.get("offense_title") or p_code),
                                    satisfied_ingredients=list(c.get("satisfied_ingredients") or []),
                                    missing_ingredients=list(c.get("missing_ingredients") or []),
                                    confidence=max(0.0, min(1.0, float(c.get("confidence", 0.80)))),
                                )
                            )

                    for p in parsed.get("precedents", []):
                        title = str(p.get("case_title") or "").strip()
                        if title:
                            predicted_precedents.append(
                                PredictedPrecedent(
                                    case_title=title,
                                    citation=str(p.get("citation") or "Citation pending verification"),
                                    court=str(p.get("court") or "Supreme Court of India"),
                                    stance=str(p.get("stance") or "SUPPORTING").upper(),
                                    ratio_decidendi=str(p.get("ratio_decidendi") or ""),
                                    distinguishing_or_applying_note=str(
                                        p.get("distinguishing_or_applying_note") or ""
                                    ),
                                    confidence=max(0.0, min(1.0, float(p.get("confidence", 0.78)))),
                                )
                            )
            except Exception as exc:
                logger.warning("LLM precedent/code prediction failed; using crosswalk rules: %s", exc)
                warnings.append(f"Deep precedent prediction degraded ({type(exc).__name__}).")

        output = CodeAndPrecedentPredictionOutput(
            document_id=doc_id or None,
            offense_date_detected=detected_date,
            governing_statutory_regime=regime,
            predicted_codes=predicted_codes,
            predicted_precedents=predicted_precedents,
        )

        citations = [
            Citation(
                citation_id=f"pred_prec_{idx}",
                source_ref=p.citation,
                passage=f"[{p.stance}] {p.case_title}: {p.ratio_decidendi}",
            )
            for idx, p in enumerate(predicted_precedents[:10], start=1)
        ]

        return AgentResult(
            status=AgentStatus.PARTIAL if warnings else AgentStatus.SUCCESS,
            structured_data=output.model_dump(),
            citations=citations,
            completed_stages=["code_predictor.predict"],
            warnings=warnings,
        )
