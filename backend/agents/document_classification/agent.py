from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict

from pydantic import BaseModel, Field

from backend.agents.base import BaseAgent
from backend.agents.document_classification.heuristics import classify_by_heuristics
from backend.agents.document_classification.taxonomy import LegalDocumentCategory
from backend.agents.enums import AgentName, ConfidenceLevel
from backend.agents.schemas import AgentRequest, CitationRef

logger = logging.getLogger(__name__)


class DocumentClassificationOutput(BaseModel):
    document_id: str
    category: LegalDocumentCategory
    confidence: float = Field(ge=0.0, le=1.0)
    classification_method: str
    extracted_metadata: Dict[str, str] = Field(default_factory=dict)


def _safe_parse_json(raw: Any) -> Dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str):
        return {}
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return {}
        return {}


class DocumentClassificationAgent(BaseAgent):
    name = AgentName.DOCUMENT_CLASSIFICATION
    description = "Hybrid bilingual legal document classifier (heuristic fast-path + resilient LLM tie-breaker)."

    def __init__(self, llm_client: Any = None) -> None:
        self.llm_client = llm_client

    async def _llm_classify(
        self, original_snippet: str, parallel_snippet: str = ""
    ) -> tuple[LegalDocumentCategory, float, Dict[str, str]]:
        categories = [c.value for c in LegalDocumentCategory]
        combined_excerpt = original_snippet[:2200]
        if parallel_snippet and parallel_snippet.strip() != original_snippet.strip():
            combined_excerpt += f"\n\n[PARALLEL TRANSLATION]:\n{parallel_snippet[:1200]}"

        prompt = (
            "Classify this Indian legal document excerpt (Hindi/English) into exactly one category from: "
            f"{categories}. Return strict JSON only: "
            '{"category": "<enum_value>", "confidence": 0.85, "court_name": "", "case_number": "", "filing_date": ""}.\n\n'
            f"EXCERPT:\n{combined_excerpt}"
        )

        raw = await self.llm_client.generate_json(prompt)
        parsed = _safe_parse_json(raw)

        cat_str = str(parsed.get("category") or LegalDocumentCategory.OTHER.value).strip()
        try:
            category = LegalDocumentCategory(cat_str)
        except ValueError:
            category = LegalDocumentCategory.OTHER

        raw_conf = parsed.get("confidence")
        try:
            conf = max(0.0, min(1.0, float(raw_conf))) if raw_conf is not None else 0.78
        except (TypeError, ValueError):
            conf = 0.78

        meta = {
            k: str(v).strip()
            for k, v in parsed.items()
            if k not in {"category", "confidence"} and v is not None and str(v).strip()
        }
        return category, round(conf, 3), meta

    async def _execute(self, request: AgentRequest, context: Dict[str, Any]) -> Dict[str, Any]:
        doc_intel = context.get("prior_results", {}).get("document_intelligence", {})
        doc_id = doc_intel.get("document_id") or request.payload.get("document_id", "unknown")
        filename = doc_intel.get("filename") or request.payload.get("filename", f"{doc_id}.pdf")
        primary_lang = doc_intel.get("primary_language") or request.language

        orig_text = doc_intel.get("full_original_text") or request.payload.get("raw_text", "")
        parallel_text = doc_intel.get("full_parallel_text", "")

        if not orig_text.strip() and not parallel_text.strip():
            raise ValueError("No text available from DocumentIntelligenceAgent or request payload.")

        # Evaluate heuristics on both original and parallel text, taking the strongest signal
        category, conf, meta = classify_by_heuristics(orig_text)
        if parallel_text and parallel_text.strip() != orig_text.strip():
            p_cat, p_conf, p_meta = classify_by_heuristics(parallel_text)
            if p_conf > conf:
                category, conf = p_cat, p_conf
            meta = {**p_meta, **meta}

        method = "bilingual_heuristic"
        reasoning_steps = [
            f"Evaluated bilingual statutory/procedural markers (initial heuristic: '{category.value}' at {conf:.2f})."
        ]

        if conf < 0.80 and self.llm_client is not None:
            try:
                llm_cat, llm_conf, llm_meta = await self._llm_classify(orig_text, parallel_text)
                if llm_conf >= conf:
                    category, conf = llm_cat, llm_conf
                    meta.update(llm_meta)
                    method = "hybrid_llm_fallback"
                    reasoning_steps.append(
                        f"Invoked LLM tie-breaker due to low heuristic confidence; confirmed '{category.value}' ({conf:.2f})."
                    )
            except Exception as exc:
                logger.warning("LLM classification fallback failed for doc %s; retaining heuristic: %s", doc_id, exc)
                reasoning_steps.append(
                    f"LLM tie-breaker unavailable ({type(exc).__name__}); safely retained heuristic classification."
                )

        output = DocumentClassificationOutput(
            document_id=doc_id,
            category=category,
            confidence=conf,
            classification_method=method,
            extracted_metadata=meta,
        )

        conf_tier = (
            ConfidenceLevel.HIGH
            if conf >= 0.85
            else ConfidenceLevel.MEDIUM
            if conf >= 0.65
            else ConfidenceLevel.LOW
        )

        header_excerpt = (orig_text or parallel_text).strip()[:220]
        citations = [
            CitationRef(
                source_id=doc_id,
                title=filename,
                page_no=1,
                language=primary_lang,
                excerpt=header_excerpt,
                verified=conf >= 0.65,
            )
        ]

        return {
            "data": output.model_dump(),
            "trace_meta": {
                "reasoning_steps": reasoning_steps,
                "citations": citations,
                "confidence": conf_tier,
                "confidence_score": conf,
            },
        }