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
from backend.agents.legal_entity.schemas import (
    GraphRelationEdge,
    LegalEntitySpan,
    LegalNERGraphOutput,
)
from backend.agents.schemas import AgentInput, AgentResult, Citation

logger = logging.getLogger(__name__)

LEGAL_ENTITY_AGENT_ID = "legal_entity"

_STATUTE_PATTERN = re.compile(
    r"\b(?:Section|Sec\.?|धारा|Article|Art\.?|अनुच्छेद)\s*\d+[A-Za-z0-9()\-]*\s*(?:of\s+(?:the\s+)?)?"
    r"(?:BNS|BNSS|BSA|IPC|CrPC|IEA|Constitution|NI Act|NDPS|POCSO)?",
    re.IGNORECASE,
)


def _extract_deterministic_entities(text: str, doc_id: str, lang: str) -> List[LegalEntitySpan]:
    entities: List[LegalEntitySpan] = []
    seen = set()
    for match in _STATUTE_PATTERN.finditer(text):
        raw = match.group(0).strip()
        norm = re.sub(r"\s+", " ", raw).upper()
        if norm in seen:
            continue
        seen.add(norm)
        entities.append(
            LegalEntitySpan(
                entity_id=f"ent_{uuid.uuid4().hex[:10]}",
                text=raw,
                normalized_name=norm,
                label="STATUTE_PROVISION",
                language=lang,
                document_id=doc_id,
                page_no=1,
                char_start=match.start(),
                char_end=match.end(),
                confidence=0.92,
            )
        )
    return entities


class LegalEntityAgent(BaseAgent):
    agent_id = LEGAL_ENTITY_AGENT_ID

    async def execute(
        self, agent_input: AgentInput, trace_id: str, context: AgentContext
    ) -> AgentResult:
        auth_ctx = agent_input.authorized_context or {}
        doc_intel = auth_ctx.get("document_intelligence", {})
        doc_id = str(doc_intel.get("document_id") or auth_ctx.get("document_id") or "unknown_doc")
        case_id = auth_ctx.get("case_id")
        lang = doc_intel.get("primary_language") or auth_ctx.get("language", "en")
        text = (
            doc_intel.get("full_original_text")
            or auth_ctx.get("raw_text")
            or agent_input.query
            or ""
        )

        if not text.strip():
            return AgentResult(
                status=AgentStatus.FAILED,
                structured_data={},
                errors=["No text provided for Legal NER and Knowledge Graph extraction."],
            )

        entities = _extract_deterministic_entities(text, doc_id, lang)
        relationships: List[GraphRelationEdge] = []
        warnings: List[str] = []

        # LLM-assisted deep bilingual NER & relationship extraction
        llm = getattr(context, "llm", None)
        if llm is not None:
            prompt = (
                "Extract Indian legal entities and Knowledge Graph relationships from this Hindi/English legal text. "
                "Entity labels: PARTY_ROLE, JUDICIAL_AUTHORITY, STATUTE_PROVISION, CASE_CITATION, "
                "LEGAL_EVENT_DATE, EVIDENCE_ITEM. "
                "Relationship types: FILED_BY, TESTIFIED_AGAINST, CONTRADICTS, CORROBORATES, CHARGED_UNDER, OCCURRED_ON. "
                'Return strict JSON: {"entities": [{"text": "", "normalized_name": "", "label": "", "role_or_subtype": "", "page_no": 1}], '
                '"relationships": [{"source": "", "relation_type": "", "target": "", "evidence_excerpt": ""}]}.\n\n'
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

                    name_to_id: Dict[str, str] = {e.normalized_name.lower(): e.entity_id for e in entities}
                    for item in parsed.get("entities", []):
                        norm = str(item.get("normalized_name") or item.get("text") or "").strip()
                        if not norm:
                            continue
                        key = norm.lower()
                        if key not in name_to_id:
                            eid = f"ent_{uuid.uuid4().hex[:10]}"
                            name_to_id[key] = eid
                            entities.append(
                                LegalEntitySpan(
                                    entity_id=eid,
                                    text=str(item.get("text") or norm),
                                    normalized_name=norm,
                                    label=str(item.get("label") or "PARTY_ROLE"),
                                    role_or_subtype=item.get("role_or_subtype"),
                                    language=lang,
                                    document_id=doc_id,
                                    page_no=int(item.get("page_no") or 1),
                                    confidence=0.86,
                                )
                            )

                    for rel in parsed.get("relationships", []):
                        src_id = name_to_id.get(str(rel.get("source", "")).strip().lower())
                        tgt_id = name_to_id.get(str(rel.get("target", "")).strip().lower())
                        if src_id and tgt_id and src_id != tgt_id:
                            relationships.append(
                                GraphRelationEdge(
                                    source_entity_id=src_id,
                                    relation_type=str(rel.get("relation_type") or "RELATED_TO"),
                                    target_entity_id=tgt_id,
                                    document_id=doc_id,
                                    evidence_excerpt=str(rel.get("evidence_excerpt") or "")[:240],
                                )
                            )
            except Exception as exc:
                logger.warning("LLM NER enrichment failed; using deterministic entities: %s", exc)
                warnings.append(f"Deep LLM NER degraded ({type(exc).__name__}); retained regex statutory entities.")

        # Persist to Neo4j / Knowledge Graph service if attached on context
        graph_persisted = False
        kg_service = getattr(context, "knowledge_graph_service", None) or getattr(context, "neo4j_service", None)
        if kg_service is not None:
            try:
                upsert_fn = getattr(kg_service, "upsert_document_graph", None)
                if upsert_fn is not None:
                    payload = {
                        "case_id": case_id,
                        "document_id": doc_id,
                        "entities": [e.model_dump() for e in entities],
                        "relationships": [r.model_dump() for r in relationships],
                    }
                    if inspect.iscoroutinefunction(upsert_fn):
                        await upsert_fn(**payload)
                    else:
                        await asyncio.to_thread(upsert_fn, **payload)
                    graph_persisted = True
            except Exception as exc:
                logger.warning("Knowledge Graph persistence failed for doc %s: %s", doc_id, exc)
                warnings.append(f"Knowledge Graph sync deferred ({type(exc).__name__}).")

        output = LegalNERGraphOutput(
            case_id=case_id,
            document_id=doc_id,
            entities=entities,
            relationships=relationships,
            graph_persisted=graph_persisted,
            cypher_summary={
                "node_count": len(entities),
                "edge_count": len(relationships),
                "contradiction_edges": sum(1 for r in relationships if r.relation_type == "CONTRADICTS"),
            },
        )

        citations = [
            Citation(
                citation_id=f"ner_{doc_id}_{idx}",
                source_ref=doc_id,
                passage=f"{e.label}: {e.text} (Page {e.page_no})",
            )
            for idx, e in enumerate(entities[:15], start=1)
        ]

        return AgentResult(
            status=AgentStatus.SUCCESS,
            structured_data=output.model_dump(),
            citations=citations,
            completed_stages=["legal_entity.ner_and_graph"],
            warnings=warnings,
        )