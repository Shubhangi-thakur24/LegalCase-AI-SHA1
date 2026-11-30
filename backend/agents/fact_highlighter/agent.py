from __future__ import annotations

import asyncio
import inspect
import json
import logging
import re
import uuid
from typing import Any, Dict, List

from backend.agents.base import BaseAgent
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.fact_highlighter.schemas import (
    COLOR_MAP,
    FactHighlightOutput,
    FactHighlightSpan,
    HighlightCategory,
)
from backend.agents.schemas import AgentInput, AgentResult, Citation

logger = logging.getLogger(__name__)

FACT_HIGHLIGHTER_AGENT_ID = "fact_highlighter"

_PROCEDURAL_CUES = [
    (
        re.compile(r"\b(?:without\s+(?:any\s+)?(?:search\s+)?warrant|no\s+videography|absence\s+of\s+independent\s+witness)\b", re.IGNORECASE),
        HighlightCategory.PROCEDURAL_LAPSE,
        "Potential non-compliance with BNSS Section 105 mandatory audio-video recording of search and seizure.",
        "BNSS Section 105",
    ),
    (
        re.compile(r"\b(?:electronic\s+record|cctv|cdr|whatsapp|call\s+detail|without\s+certificate)\b", re.IGNORECASE),
        HighlightCategory.PROCEDURAL_LAPSE,
        "Electronic/digital record admissibility requires a structured certificate under Section 63 of Bharatiya Sakshya Adhiniyam (BSA).",
        "BSA Section 63",
    ),
    (
        re.compile(r"\b(?:held\s+that|ratio\s+decidendi|we\s+are\s+of\s+the\s+considered\s+view|निर्णित\s+किया\s+जाता\s+है)\b", re.IGNORECASE),
        HighlightCategory.RATIO_DECIDENDI,
        "Operative judicial holding / binding ratio decidendi.",
        None,
    ),
]


class FactHighlighterAgent(BaseAgent):
    agent_id = FACT_HIGHLIGHTER_AGENT_ID

    async def execute(
        self, agent_input: AgentInput, trace_id: str, context: AgentContext
    ) -> AgentResult:
        auth_ctx = agent_input.authorized_context or {}
        doc_intel = auth_ctx.get("document_intelligence", {})
        doc_id = str(doc_intel.get("document_id") or auth_ctx.get("document_id") or "unknown_doc")
        text = doc_intel.get("full_original_text") or auth_ctx.get("raw_text") or agent_input.query or ""

        if not text.strip():
            return AgentResult(
                status=AgentStatus.FAILED,
                structured_data={},
                errors=["No document text available for fact and issue highlighting."],
            )

        highlights: List[FactHighlightSpan] = []
        warnings: List[str] = []

        # 1. Deterministic sentence-level legal cue highlighting
        for sentence_match in re.finditer(r"[^.\n।]+[.\n।]?", text):
            sent = sentence_match.group(0).strip()
            if len(sent) < 20:
                continue
            for pattern, cat, explanation, statute in _PROCEDURAL_CUES:
                if pattern.search(sent):
                    highlights.append(
                        FactHighlightSpan(
                            highlight_id=f"hl_{uuid.uuid4().hex[:8]}",
                            category=cat,
                            color_hex=COLOR_MAP[cat],
                            page_no=1,
                            char_start=sentence_match.start(),
                            char_end=sentence_match.end(),
                            exact_quote=sent[:350],
                            why_it_matters=explanation,
                            confidence=0.88,
                            linked_statute_or_node=statute,
                        )
                    )
                    break

        # 2. LLM semantic fact, contradiction, and issue extraction anchored to exact offsets
        llm = getattr(context, "llm", None)
        if llm is not None:
            prompt = (
                "Identify key spans in this Indian legal text (Hindi/English) across categories: "
                "[MATERIAL_FACT, RATIO_DECIDENDI, ADMISSION_OR_CONTRADICTION, PROCEDURAL_LAPSE, ISSUE_FRAMED]. "
                'Return strict JSON: {"highlights": [{"category": "", "exact_quote": "", "why_it_matters": "", "linked_statute": ""}]}.\n\n'
                f"TEXT:\n{text[:6000]}"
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
                    for item in parsed.get("highlights", []):
                        quote = str(item.get("exact_quote") or "").strip()
                        if not quote:
                            continue
                        idx = text.find(quote)
                        if idx == -1:
                            continue  # Discard ungrounded quotes that do not exist verbatim in document
                        try:
                            cat = HighlightCategory(str(item.get("category")))
                        except ValueError:
                            cat = HighlightCategory.MATERIAL_FACT
                        highlights.append(
                            FactHighlightSpan(
                                highlight_id=f"hl_{uuid.uuid4().hex[:8]}",
                                category=cat,
                                color_hex=COLOR_MAP[cat],
                                page_no=1,
                                char_start=idx,
                                char_end=idx + len(quote),
                                exact_quote=quote,
                                why_it_matters=str(item.get("why_it_matters") or "Key legal span."),
                                confidence=0.86,
                                linked_statute_or_node=item.get("linked_statute") or None,
                            )
                        )
            except Exception as exc:
                logger.warning("LLM fact highlighting failed; retaining deterministic spans: %s", exc)
                warnings.append(f"Semantic highlight enrichment degraded ({type(exc).__name__}).")

        output = FactHighlightOutput(
            document_id=doc_id,
            total_highlights=len(highlights),
            highlights=highlights,
        )

        citations = [
            Citation(
                citation_id=h.highlight_id,
                source_ref=doc_id,
                passage=f"[{h.category.value}] {h.exact_quote}",
            )
            for h in highlights[:15]
        ]

        return AgentResult(
            status=AgentStatus.SUCCESS,
            structured_data=output.model_dump(),
            citations=citations,
            completed_stages=["fact_highlighter.annotate"],
            warnings=warnings,
        )