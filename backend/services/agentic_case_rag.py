"""Agentic RAG orchestrator for bilingual (Hindi/English) legal case chat with eCourts & Web tools."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, AsyncGenerator

from backend.knowledge_graph.nlp.bilingual_entity_extractor import BilingualLegalEntityExtractor
from backend.knowledge_graph.nlp.hindi_legal_processor import (
    extract_hindi_legal_entities,
    is_devanagari_text,
)
from backend.services.ecourts_client import ECourtsClient

logger = logging.getLogger(__name__)

# Standard Indian 16-character CNR format: 2-letter state + 2-char district/est + 12 digits (e.g. MP01020045122024 or MHMM160031392012)
CNR_PATTERN = re.compile(r"\b[A-Z]{2}[A-Z0-9]{2}\d{12}\b")

_GENERIC_STOP_WORDS = {
    "the", "and", "for", "with", "from", "that", "this", "what", "how", "when", "where",
    "are", "was", "were", "under", "into", "about", "according", "signed", "date",
    "case", "court", "law", "legal", "document", "section", "sections", "act", "acts",
    "article", "articles", "rule", "rules", "order", "orders", "clause", "explain",
    "है", "हैं", "का", "की", "के", "में", "से", "को", "पर", "और", "क्या", "किस", "तहत",
    "धारा", "अधिनियम", "अनुच्छेद", "नियम", "आदेश", "अंतर्गत",
}


@dataclass
class AgentExecutionPlan:
    language: str  # "hi", "en", or "mixed"
    search_queries: list[str]
    cnr_numbers: list[str] = field(default_factory=list)
    use_case_docs: bool = True
    use_ecourts: bool = False
    use_web_search: bool = False
    legal_provisions: list[str] = field(default_factory=list)


class AgenticCaseRAGOrchestrator:
    """Plans tool calls, gathers bilingual evidence + eCourts/web documents, and streams real-time answers."""

    def __init__(self, case_chat_service: Any, ecourts_client: ECourtsClient | None = None) -> None:
        self.case_chat_service = case_chat_service
        self.ecourts = ecourts_client or ECourtsClient()
        self.entity_extractor = BilingualLegalEntityExtractor()

    def build_plan(
        self,
        query: str,
        requested_mode: str,
        requested_language: str | None,
        has_case_docs: bool,
    ) -> AgentExecutionPlan:
        """Analyze the user's query to decide exact tools and cross-lingual search terms."""
        q_clean = query.strip()
        has_hindi = is_devanagari_text(q_clean)
        lang = requested_language if requested_language in {"en", "hi", "mixed"} else ("hi" if has_hindi else "en")

        cnrs = CNR_PATTERN.findall(q_clean.upper())
        provisions: list[str] = []
        search_queries = [q_clean]

        if has_hindi:
            hindi_entities = extract_hindi_legal_entities(q_clean)
            for sec in hindi_entities.sections:
                provisions.append(f"Section {sec.section_number} {sec.statute_inferred}")
                if sec.bns_equivalent:
                    provisions.append(sec.bns_equivalent)
                    search_queries.append(f"Section {sec.section_number} {sec.statute_inferred} {sec.bns_equivalent}")

        try:
            extracted = self.entity_extractor.extract_entities(q_clean)
            for ent in extracted:
                if ent.entity_type.upper() in {"STATUTE", "SECTION", "ARTICLE", "PRECEDENT"}:
                    provisions.append(ent.name)
        except Exception as exc:
            logger.debug("Entity extraction fallback note: %s", exc)

        q_lower = q_clean.lower()
        needs_external_law = bool(
            cnrs
            or provisions
            or any(
                kw in q_lower
                for kw in (
                    "precedent",
                    "judgment",
                    "supreme court",
                    "high court",
                    "ecourt",
                    "cnr",
                    "section",
                    "article",
                    "act",
                    "bns",
                    "ipc",
                    "crpc",
                    "bnss",
                    "bail",
                    "धारा",
                    "अनुच्छेद",
                    "निर्णय",
                    "फैसला",
                    "अधिनियम",
                    "जमानत",
                )
            )
        )

        use_case_docs = has_case_docs and requested_mode != "web"
        # Only invoke eCourts & Web Search when explicitly in web mode, no case docs exist, or query asks for external law/precedents/CNR
        use_ecourts = self.ecourts.is_configured and (
            requested_mode == "web" or needs_external_law or (requested_mode == "all" and not has_case_docs)
        )
        use_web = requested_mode == "web" or (requested_mode == "all" and (not has_case_docs or needs_external_law))

        return AgentExecutionPlan(
            language=lang,
            search_queries=list(dict.fromkeys(search_queries)),
            cnr_numbers=cnrs,
            use_case_docs=use_case_docs,
            use_ecourts=use_ecourts,
            use_web_search=use_web,
            legal_provisions=list(dict.fromkeys(provisions)),
        )

    @staticmethod
    def _is_relevant_to_query(query: str, title: str, text: str) -> bool:
        """Strict substantive keyword/number overlap check so out-of-context statutes/articles are discarded."""
        q_tokens = {
            tok.lower()
            for tok in re.findall(r"[\w\u0900-\u097F]+", query)
            if len(tok) >= 2 and tok.lower() not in _GENERIC_STOP_WORDS
        }
        if not q_tokens:
            return True

        haystack_tokens = {
            tok.lower()
            for tok in re.findall(r"[\w\u0900-\u097F]+", f"{title} {text}")
            if len(tok) >= 2 and tok.lower() not in _GENERIC_STOP_WORDS
        }
        overlap = q_tokens.intersection(haystack_tokens)
        if not overlap:
            return False

        # If the query specifies exact section/article numbers (e.g. 318, 482, 420), require at least one matching number or 2+ substantive terms
        q_numbers = {t for t in q_tokens if t.isdigit()}
        if q_numbers and not q_numbers.intersection(haystack_tokens) and len(overlap) < 2:
            return False

        return True

    async def _fetch_multi_source_legal_evidence(
        self,
        query: str,
        plan: AgentExecutionPlan,
        db: Any | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Concurrently retrieve cases & statutes from eCourts, Open Indian Law, Indian Kanoon, and Knowledge Graph."""
        citations: list[dict[str, Any]] = []
        recommended_articles: list[dict[str, Any]] = []

        search_term = " ".join(plan.legal_provisions[:2]) if plan.legal_provisions else query

        async def _ecourts_task():
            if not self.ecourts.is_configured:
                return [], []
            ec_cites, ec_acts = [], []
            for cnr in plan.cnr_numbers[:2]:
                rec = await self.ecourts.get_case_by_cnr(cnr)
                if rec:
                    title = rec.get("case_title") or rec.get("title") or cnr
                    ec_cites.append({
                        "source_ref": f"EC-{len(ec_cites) + 1}",
                        "kind": "ecourts",
                        "label": title,
                        "case_name": title,
                        "court": rec.get("court_name"),
                        "judgment_date": rec.get("next_hearing_date") or rec.get("filing_date"),
                        "quote": str(rec.get("full_text") or rec.get("case_status") or title)[:1200],
                        "source_url": rec.get("official_reference_url"),
                        "verified": True,
                        "verification_status": "verified",
                    })
            cases = await self.ecourts.search_cases(search_term, limit=4)
            for item in cases:
                title = item.get("title") or item.get("cnr") or ""
                excerpt = item.get("excerpt") or item.get("full_text") or ""
                if not title or not self._is_relevant_to_query(query, title, excerpt):
                    continue
                ec_cites.append({
                    "source_ref": f"EC-{len(ec_cites) + 1}",
                    "kind": "ecourts",
                    "label": title,
                    "case_name": title,
                    "court": item.get("court"),
                    "judgment_date": item.get("judgment_date"),
                    "quote": str(excerpt or title)[:1200],
                    "source_url": item.get("official_reference_url"),
                    "verified": True,
                    "verification_status": "verified",
                })
            acts = await self.ecourts.search_statutes_and_articles(search_term, limit=4)
            for act_item in acts:
                full_title = act_item.get("title") or ""
                prov_text = act_item.get("full_text") or act_item.get("excerpt") or ""
                if full_title and self._is_relevant_to_query(query, full_title, prov_text):
                    ec_acts.append({
                        "title": full_title,
                        "statute": act_item.get("statute"),
                        "provision": act_item.get("provision"),
                        "excerpt": str(prov_text)[:500],
                        "source": act_item.get("source", "eCourts Statute Book"),
                        "url": act_item.get("official_reference_url"),
                    })
            return ec_cites, ec_acts

        async def _open_law_task():
            if db is None:
                return []
            from backend.legal_research.open_law_service import search_verified_catalog
            records, _ = await search_verified_catalog(
                db,
                search_term,
                categories=["supreme_court", "high_courts", "statutes"],
                limit=4,
            )
            hits = []
            for idx, item in enumerate(records, start=1):
                hits.append({
                    "source_ref": f"OL-{idx}",
                    "kind": "open_indian_law",
                    "label": f"{item.title} ({item.citation_or_number or 'Verified Catalog'})",
                    "case_name": item.title,
                    "court": item.court_or_authority,
                    "judgment_date": item.publication_date,
                    "quote": (item.full_text or "")[:1400],
                    "source_url": item.source_url,
                    "verified": True,
                    "verification_status": "verified",
                })
            return hits

        async def _indian_kanoon_task():
            from backend.web_research.bootstrap import build_registry
            registry = build_registry()
            ik_connector = registry.get("indian_kanoon")
            if ik_connector is None:
                return []
            raw = await ik_connector.search(query=search_term, top_k=4)
            hits = []
            for idx, item in enumerate(raw or [], start=1):
                data = item if isinstance(item, dict) else item.__dict__
                title = data.get("title") or f"Indian Kanoon Judgment {idx}"
                excerpt = data.get("excerpt") or data.get("headline") or data.get("text") or ""
                if not self._is_relevant_to_query(query, title, excerpt):
                    continue
                hits.append({
                    "source_ref": f"IK-{idx}",
                    "kind": "indian_kanoon",
                    "label": title,
                    "case_name": title,
                    "court": data.get("court") or data.get("docsource"),
                    "judgment_date": data.get("date"),
                    "quote": str(excerpt)[:1200],
                    "source_url": data.get("url") or data.get("source_url"),
                    "verified": True,
                    "verification_status": "verified",
                })
            return hits

        async def _knowledge_graph_task():
            from backend.knowledge_graph.global_corpus_graph import get_global_legal_corpus_graph
            cg = get_global_legal_corpus_graph()
            matches = await asyncio.to_thread(cg.search, search_term, 4)
            hits = []
            for idx, m in enumerate(matches or [], start=1):
                title = m.get("title") or m.get("citation") or f"KG Precedent {idx}"
                ratio = m.get("ratio") or m.get("summary") or ""
                hits.append({
                    "source_ref": f"KG-{idx}",
                    "kind": "knowledge_graph",
                    "label": f"{title} ({m.get('citation', '')})".strip(),
                    "case_name": title,
                    "court": m.get("court", "Supreme Court of India"),
                    "quote": str(ratio)[:1200],
                    "verified": True,
                    "verification_status": "verified",
                })
            return hits

        ec_res, ol_res, ik_res, kg_res = await asyncio.gather(
            _ecourts_task(),
            _open_law_task(),
            _indian_kanoon_task(),
            _knowledge_graph_task(),
            return_exceptions=True,
        )

        if not isinstance(ec_res, Exception):
            ec_cites, ec_acts = ec_res
            citations.extend(ec_cites)
            recommended_articles.extend(ec_acts)
        if not isinstance(ol_res, Exception):
            citations.extend(ol_res)
        if not isinstance(ik_res, Exception):
            citations.extend(ik_res)
        if not isinstance(kg_res, Exception):
            citations.extend(kg_res)

        return citations[:8], recommended_articles[:4]

    async def stream_agentic_response(
        self,
        *,
        query: str,
        case: Any,
        processed_documents: dict[str, dict[str, Any]],
        mode: str,
        language: str | None,
        top_k: int,
        history: list[dict[str, Any]] | None,
        db:Any| None = None,
        web_search_fn: Any | None = None,
        is_disconnected_fn: Any | None = None,
    ) -> AsyncGenerator[tuple[str, Any], None]:
        """Execute Agentic RAG steps and yield SSE events (`agent_step`, `citations`, `recommendations`, `token`, `done`)."""
        t_start = time.perf_counter()
        plan = self.build_plan(
            query=query,
            requested_mode=mode,
            requested_language=language,
            has_case_docs=bool(processed_documents),
        )

        yield (
            "agent_step",
            {
                "step": "planning",
                "language": plan.language,
                "tools": [
                    t
                    for t, enabled in [
                        ("case_documents", plan.use_case_docs),
                        ("ecourts_api", plan.use_ecourts),
                        ("web_search", plan.use_web_search),
                    ]
                    if enabled
                ],
            },
        )

        ecourts_task = (
            asyncio.create_task(self._fetch_multi_source_legal_evidence(query, plan, db=db))
            if (plan.use_ecourts or plan.use_web_search or not plan.use_case_docs)
            else None
        )
        web_task = (
            asyncio.create_task(web_search_fn(query, plan.language))
            if (plan.use_web_search and web_search_fn is not None)
            else None
        )

        doc_citations: list[dict[str, Any]] = []
        doc_evidence_chunks: list[dict[str, Any]] = []

        if plan.use_case_docs:
            yield ("agent_step", {"step": "retrieving_case_documents", "language": plan.language})
            allowed_ids = set(processed_documents.keys())
            fallback_docs = [
                {
                    "case_id": str(case.id),
                    "document_id": doc_id,
                    "text": (doc_item.get("normalized_text") or "")[:3000],
                    "filename": doc_item.get("filename", "Case Document"),
                    "page_number": 1,
                }
                for doc_id, doc_item in processed_documents.items()
            ]
            retriever = getattr(self.case_chat_service, "retriever", None)
            if retriever and hasattr(retriever, "retrieve"):
                raw_chunks = await retriever.retrieve(
                    query=plan.search_queries[0],
                    case_id=str(case.id),
                    allowed_document_ids=allowed_ids,
                    top_k=top_k,
                    fallback_documents=fallback_docs,
                )
            else:
                raw_chunks = fallback_docs[:top_k]

            for idx, chunk in enumerate(raw_chunks[:top_k], start=1):
                doc_id = str(chunk.get("document_id") or "")
                doc_meta = processed_documents.get(doc_id)
                if not doc_meta:
                    continue
                quote = (chunk.get("text") or "").strip()
                if not quote:
                    continue
                doc_evidence_chunks.append(chunk)
                doc_citations.append(
                    {
                        "id": f"S{idx}",
                        "sourceRef": f"S{idx}",
                        "documentId": doc_id,
                        "filename": doc_meta["filename"],
                        "pageNumber": chunk.get("page_number", 1),
                        "quote": quote[:500],
                        "kind": "evidence",
                        "caseName": getattr(case, "title", None),
                        "court": getattr(case, "court_name", None),
                        "verified": True,
                        "verificationStatus": "verified",
                    }
                )

        ecourts_citations, recommended_articles = (await ecourts_task) if ecourts_task else ([], [])
        web_results = (await web_task) if web_task else None

        web_citations: list[dict[str, Any]] = []
        web_context_blocks: list[str] = []
        if web_results and getattr(web_results, "sources", None):
            for idx, src in enumerate(web_results.sources[:4], start=1):
                label = src.label or f"Web Source {idx}"
                excerpt = src.excerpt or ""
                if not self._is_relevant_to_query(query, label, excerpt):
                    continue
                web_citations.append(
                    {
                        "id": f"W{idx}",
                        "sourceRef": f"W{idx}",
                        "label": label,
                        "filename": label,
                        "sourceUrl": src.url,
                        "kind": "web",
                        "quote": excerpt[:400],
                        "verified": bool(src.url),
                        "verification_status": "verified" if src.url else "partially_verified",
                    }
                )
                web_context_blocks.append(f"[W{idx}] {label}: {excerpt[:800]}")

        all_citations = doc_citations + ecourts_citations + web_citations
        if all_citations:
            yield ("citations", all_citations)

        if recommended_articles:
            yield ("recommendations", recommended_articles)

        if not all_citations and not recommended_articles:
            msg = (
                f"आपके प्रश्न '{query}' से संबंधित कोई प्रमाण इस केस के दस्तावेज़ों, eCourts रिकॉर्ड या वेब स्रोतों में नहीं मिला।"
                if plan.language == "hi"
                else f"No verified records matching '{query}' were found in the uploaded case documents, eCourts records, or web sources."
            )
            yield ("token", {"delta": msg})
            yield ("done", {"status": "complete", "suggested_queries": []})
            return

        context_sections: list[str] = []
        for idx, c in enumerate(doc_evidence_chunks, start=1):
            context_sections.append(f"[S{idx}] ({c.get('filename', 'Document')}): {c.get('text', '')[:1800]}")
        for ec in ecourts_citations:
            context_sections.append(f"[{ec['source_ref']}] eCourts Record - {ec['label']}: {ec['quote'][:1200]}")
        for art in recommended_articles:
            context_sections.append(f"[STATUTE] {art['title']}: {art['excerpt']}")
        context_sections.extend(web_context_blocks)

        if plan.language == "hi":
            lang_and_format_instruction = (
                "उपयोगकर्ता के प्रश्न की भाषा के अनुसार **शुद्ध हिंदी (देवनागरी लिपि)** में उत्तर दें (कानूनी धाराओं और केस साइटेशन को सटीक रखें)।\n"
                "उत्तर की संरचना स्पष्ट और संक्षिप्त रखें:\n"
                "1. **सीधा उत्तर (Direct Answer):** पहले 1–2 वाक्यों में प्रश्न का सटीक निष्कर्ष और इनलाइन स्रोत टैग ([S1], [EC-1], [STATUTE], [W1]) दें।\n"
                "2. **मुख्य कानूनी बिंदु व साक्ष्य (Key Legal Points & Evidence):** बुलेट पॉइंट्स में दस्तावेज़ के तथ्य, लागू धाराएँ (IPC/BNS/CrPC/BNSS), और न्यायालय के निर्णय स्पष्ट करें।\n"
                "3. **पढ़ने योग्य संबंधित धाराएँ / लेख (Recommended Provisions to Read):** केवल तभी शामिल करें जब संदर्भ में [STATUTE] या [EC-1] उपलब्ध हो।"
            )
        else:
            lang_and_format_instruction = (
                "Respond in the exact language of the user's query (English, or bilingual Hindi/English if mixed).\n"
                "Structure the response cleanly for a practicing lawyer:\n"
                "1. **Direct Answer:** Lead with a clear 1–2 sentence answer directly resolving the user's question with inline citations ([S1], [EC-1], [STATUTE], [W1]).\n"
                "2. **Key Legal Analysis & Evidence:** Concise bullet points linking case facts, applicable statutory provisions (IPC/BNS/CrPC/BNSS), and judicial precedents.\n"
                "3. **Recommended Provisions & Precedents to Read:** Include only when [STATUTE] or [EC-1] items are present in the retrieved context."
            )

        system_prompt = (
            "You are a real-time Indian legal research and case-analysis AI agent.\n"
            f"{lang_and_format_instruction}\n"
            "Strict Guardrails:\n"
            "- Ground EVERY factual claim, date, section number, and holding strictly in the retrieved context below.\n"
            "- NEVER fabricate citations, case names, or statutory provisions.\n"
            "- NEVER suggest follow-up queries, next questions, or out-of-context topics at the end of your response."
        )

        messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        if history:
            for turn in history[-6:]:
                if turn.get("role") in {"user", "assistant"} and turn.get("content"):
                    messages.append({"role": turn["role"], "content": str(turn["content"])[:2000]})

        user_prompt = (
            f"User Query: {query}\n\n"
            f"Retrieved Evidence & eCourts/Statutory Context:\n"
            + "\n\n".join(context_sections)
        )
        messages.append({"role": "user", "content": user_prompt})

        llm = getattr(self.case_chat_service, "llm", None)
        if llm is None:
            raise RuntimeError("Real-time LLM client is not configured on CaseChatService.")

        yield ("agent_step", {"step": "generating_realtime_answer", "language": plan.language})

        if hasattr(llm, "stream_with_messages"):
            async for token_delta in llm.stream_with_messages(messages, temperature=0.15):
                if is_disconnected_fn and await is_disconnected_fn():
                    break
                if token_delta:
                    yield ("token", {"delta": token_delta})
        else:
            full_answer = await llm.generate_with_messages(messages, temperature=0.15)
            for i in range(0, len(full_answer), 32):
                if is_disconnected_fn and await is_disconnected_fn():
                    break
                yield ("token", {"delta": full_answer[i : i + 32]})
                await asyncio.sleep(0.002)

        total_ms = round((time.perf_counter() - t_start) * 1000, 2)
        yield (
            "done",
            {
                "status": "complete",
                "metrics": {"total_latency_ms": total_ms},
                "recommended_articles": recommended_articles,
                "suggested_queries": [],
            },
        )