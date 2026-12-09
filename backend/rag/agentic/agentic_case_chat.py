from __future__ import annotations

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator
from urllib.parse import urlparse
from uuid import UUID

from backend.agents.legal_research.learning import ResearchLearningStore
from backend.rag.agentic.query_classifier import AgenticQueryClassifier, QueryAnalysis
from backend.rag.agentic.tool_router import ToolRouter
from backend.rag.prompts.adaptive_prompt_builder import AdaptivePromptBuilder
from backend.rag.retrieval.context_builder import ContextBuilder
from backend.rag.retrieval.citation_verifier import CitationVerifier
from backend.services.case_chat_factory import get_case_chat_service

logger = logging.getLogger(__name__)


@dataclass
class AgenticAnswerResult:
    """Result container for agentic case chat answers."""
    answer: str
    citations: list[dict[str, Any]]
    tool_results: dict[str, Any] = field(default_factory=dict)
    retrieval_ms: float = 0.0
    ttft_ms: float = 0.0
    total_latency_ms: float = 0.0
    token_count: int = 0
    tokens_per_second: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


class AgenticCaseChatService:
    """Agentic RAG service with Plan → Retrieve & Verify → Stream loop."""
    
    def __init__(
        self,
        *,
        retriever: Any,
        tool_router: ToolRouter,
        llm: Any | None = None,
        learning_store: ResearchLearningStore | None = None,
    ) -> None:
        self.retriever = retriever
        self.tool_router = tool_router
        if learning_store is not None:
            self.learning_store = learning_store
        else:
            try:
                storage_root = Path(__file__).resolve().parents[3] / "storage"
                self.learning_store = ResearchLearningStore(
                    db_path=storage_root / "agent_learning.db",
                    allowed_root=storage_root,
                )
            except Exception:
                self.learning_store = ResearchLearningStore(":memory:")
        if llm is not None:
            self.llm = llm
        else:
            try:
                from backend.rag.llm.llm_factory import LLMFactory
                self.llm = LLMFactory.create()
            except Exception:
                self.llm = None

    def _rank_with_learned_weights(
        self,
        evidence: list[dict[str, Any]],
        domain_tag: str,
    ) -> list[dict[str, Any]]:
        """Apply learned source weights and filter overruled URLs from ResearchLearningStore."""
        try:
            playbook = self.learning_store.get_active_playbook(domain_tag)
            weights = playbook.get("source_weights") or {}
            filtered: list[dict[str, Any]] = []
            for item in evidence:
                url = str(item.get("source_url") or item.get("url") or item.get("official_reference_url") or "")
                if url and self.learning_store.is_overruled(url):
                    continue
                domain = urlparse(url).netloc.lower().lstrip("www.") if url else ""
                item_copy = dict(item)
                item_copy["_learned_weight"] = float(weights.get(domain, 1.0)) if domain else 1.0
                filtered.append(item_copy)
            filtered.sort(key=lambda x: x.get("_learned_weight", 1.0), reverse=True)
            return filtered
        except Exception:
            return evidence

    def _record_learning_outcome(
        self,
        *,
        query: str,
        case_id: str,
        domain_tag: str,
        evidence: list[dict[str, Any]],
        citations: list[dict[str, Any]],
    ) -> None:
        """Record trajectory and positive source signals so future agentic runs improve."""
        try:
            trace_id = uuid.uuid4().hex
            outcome = "answered" if citations else "no_citations"
            self.learning_store.log_trajectory(
                trace_id=trace_id,
                case_id=case_id,
                domain_tag=domain_tag,
                query=query,
                attempt_num=1,
                outcome=outcome,
                critique_codes=[],
                evidence_count=len(evidence),
                citation_count=len(citations),
            )
            for cit in citations[:3]:
                url = str(cit.get("source_url") or cit.get("url") or "")
                if url:
                    domain = urlparse(url).netloc.lower().lstrip("www.")
                    if domain:
                        self.learning_store.record_feedback(
                            trace_id=trace_id,
                            case_id=case_id,
                            source_type="auto_citation",
                            signal_value=1.0,
                            reason_code="grounded_citation",
                            domain_tag=domain_tag,
                            source_domain=domain,
                        )
        except Exception as exc:
            logger.debug("Learning outcome recording skipped: %s", exc)

    @staticmethod
    def _collect_evidence(tool_results: dict[Any, Any]) -> list[dict[str, Any]]:
        evidence: list[dict[str, Any]] = []
        by_chunk: dict[tuple[str, str], dict[str, Any]] = {}
        for tool, result in tool_results.items():
            if not result.success or not result.data:
                continue
            items = result.data if isinstance(result.data, list) else [result.data]
            for item in items:
                if not isinstance(item, dict):
                    continue
                item["source_tool"] = tool.value
                key = (str(item.get("document_id") or ""), str(item.get("chunk_id") or ""))
                previous = by_chunk.get(key) if all(key) else None
                if previous is None:
                    evidence.append(item)
                    if all(key):
                        by_chunk[key] = item
                    continue
                old_metadata = previous.get("metadata") or {}
                new_metadata = item.get("metadata") or {}
                entities = list(dict.fromkeys([
                    *old_metadata.get("linked_entities", []),
                    *new_metadata.get("linked_entities", []),
                ]))
                if entities:
                    previous["metadata"] = {**old_metadata, "linked_entities": entities}
        return evidence
    
    async def answer(
        self,
        *,
        query: str,
        case_id: str,
        allowed_document_ids: set[str],
        language: str = "en",
        top_k: int = 10,
        tenant_id: str | None = None,
        workspace_id: str | None = None,
        fallback_documents: list[dict[str, Any]] | None = None,
        history: list[dict[str, Any]] | None = None,
        request: Any = None,
        user: Any = None,
        db: Any = None,
        mode: str = "all",
        allow_external_tools: bool = True,
    ) -> AgenticAnswerResult:
        """Execute the full Plan → Retrieve & Verify → Stream loop (non-streaming)."""
        
        start_time = time.perf_counter()
        
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")
        
        normalized_query = query.strip()
        normalized_case_id = case_id.strip()
        
        # STEP 1: PLAN - Classify intent and determine tool routing
        analysis = AgenticQueryClassifier.classify(normalized_query, language)
        logger.info("Query classified: intent=%s, language=%s, tools=%s", 
                    analysis.intent.value, analysis.language, [t.value for t in analysis.required_tools])
        
        # STEP 2: RETRIEVE & VERIFY - Execute tools in parallel
        retrieval_start = time.perf_counter()
        tool_results = await self.tool_router.execute_plan(
            query=normalized_query,
            case_id=normalized_case_id,
            allowed_document_ids=allowed_document_ids,
            analysis=analysis,
            top_k=top_k,
            language=language,
            request=request,
            user=user,
            db=db,
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            fallback_documents=fallback_documents,
            mode=mode,
            allow_external_tools=allow_external_tools,
        )
        retrieval_ms = (time.perf_counter() - retrieval_start) * 1000
        
        # Collect and verify all evidence
        all_evidence = self._collect_evidence(tool_results)
        
        if not all_evidence:
            # Fall back to general legal reasoning via LLM
            logger.info("No specific case evidence found. Answering with general legal intelligence via LLM.")
            general_sys = (
                "You are LegalCase AI, an expert bilingual (English/Hindi) Indian legal assistant. "
                "Provide a comprehensive, accurate, and structured legal answer based on Indian law "
                "(BNS, BNSS, BSA, IPC, CrPC, Constitution of India, and Supreme Court jurisprudence). "
                "Use only general legal knowledge when no retrieved sources are supplied. Do not invent case names, citations, dates, quotations, or claim that sources were retrieved. "
                "If the question requires current verification, say that current sources were unavailable."
            )
            general_user = f"User Question: {normalized_query}"
            if language == "hi":
                general_user += "\n\n(कृपया हिंदी में उत्तर दें)"
            elif language == "hinglish":
                general_user += "\n\n(Hinglish / mixed language me answer karein)"

            gen_ans = None
            if self.llm is not None and hasattr(self.llm, "generate_with_messages"):
                try:
                    gen_ans = await self.llm.generate_with_messages(
                        [
                            {"role": "system", "content": general_sys},
                            {"role": "user", "content": general_user},
                        ],
                        max_tokens=1500,
                        temperature=0.2,
                    )
                except Exception as gen_err:
                    logger.warning("General legal answer generation failed: %s", gen_err)

            if isinstance(gen_ans, str) and gen_ans.strip():
                final_ans = gen_ans.strip() + "\n\n> *Note: Grounded in general Indian statutory jurisprudence and precedent intelligence. Upload case documents to cross-examine against specific case filings.*"
            else:
                final_ans = self._insufficient_evidence(language, normalized_query)

            total_latency = (time.perf_counter() - start_time) * 1000
            tok_count = len(final_ans.split())
            suggested_queries = self._build_document_linked_queries(
                query=normalized_query,
                evidence=[],
                language=language,
                entities=analysis.entities,
            )
            return AgenticAnswerResult(
                answer=final_ans,
                citations=[],
                retrieval_ms=retrieval_ms,
                ttft_ms=total_latency,
                total_latency_ms=total_latency,
                token_count=tok_count,
                tokens_per_second=tok_count / max(total_latency / 1000, 0.05),
                metadata={
                    "mode": "general_legal_intelligence",
                    "language": language,
                    "intent": analysis.intent.value,
                    "tools_used": [tool.value for tool in tool_results],
                    "suggested_queries": suggested_queries,
                },
            )
        
        # STEP 3: STREAM REAL-TIME ANSWER - Generate grounded response
        # Build context from all verified evidence
        evidence_context = ContextBuilder.build_context(all_evidence, max_chars=18000)
        
        # Build prompts
        system_message, user_message = AdaptivePromptBuilder.build_prompts(
            analysis=analysis,
            query=normalized_query,
            evidence_context=evidence_context,
            case_id=normalized_case_id,
            history=history,
        )
        
        # Generate answer using LLM
        answer = None
        if self.llm is not None:
            try:
                answer = await self.llm.generate_with_messages(
                    [
                        {"role": "system", "content": system_message},
                        {"role": "user", "content": user_message},
                    ],
                    max_tokens=analysis.max_tokens,
                    temperature=analysis.temperature,
                )
            except Exception as exc:
                logger.warning("Live LLM generation failed: %s. Engaging dynamic fallback.", exc)
                answer = None
        
        if not isinstance(answer, str) or not answer.strip():
            # Dynamic fallback synthesis (not static _synthesize_grounded_case_answer)
            answer = await self._dynamic_synthesis(
                query=normalized_query,
                evidence=all_evidence,
                language=language,
                intent=analysis.intent,
            )
        
        answer = answer.strip()
        
        # Verify citations
        cited_results = CitationVerifier.verify(answer, all_evidence)
        if not cited_results and all_evidence:
            for idx, r in enumerate(all_evidence[:top_k], 1):
                if not r.get("source_ref"):
                    r["source_ref"] = f"S{idx}"
            cited_results = all_evidence[:top_k]
        
        total_latency = (time.perf_counter() - start_time) * 1000
        token_count = len(answer.split())
        ttft_ms = total_latency  # For non-streaming, TTFT = total latency
        tps = (token_count / (total_latency / 1000)) if total_latency > 0 else 0.0
        suggested_queries = self._build_document_linked_queries(
            query=normalized_query,
            evidence=cited_results or all_evidence,
            language=language,
            entities=analysis.entities,
        )
        
        return AgenticAnswerResult(
            answer=answer,
            citations=cited_results,
            tool_results={k: {"success": v.success, "latency_ms": v.latency_ms, "data_count": len(v.data) if isinstance(v.data, list) else 1} for k, v in tool_results.items()},
            retrieval_ms=retrieval_ms,
            ttft_ms=ttft_ms,
            total_latency_ms=total_latency,
            token_count=token_count,
            tokens_per_second=tps,
            metadata={
                "language": language,
                "intent": analysis.intent.value,
                "tools_used": [tool.value for tool in tool_results],
                "entities": analysis.entities,
                "is_focused": analysis.is_focused,
                "suggested_queries": suggested_queries,
            },
        )
    
    async def stream_answer(
        self,
        *,
        query: str,
        case_id: str,
        allowed_document_ids: set[str],
        language: str = "en",
        top_k: int = 10,
        tenant_id: str | None = None,
        workspace_id: str | None = None,
        fallback_documents: list[dict[str, Any]] | None = None,
        history: list[dict[str, Any]] | None = None,
        request: Any = None,
        user: Any = None,
        db: Any = None,
        mode: str = "all",
        allow_external_tools: bool = True,
    ) -> AsyncIterator[tuple[str, Any]]:
        """Execute the full Plan → Retrieve & Verify → Stream loop (streaming)."""
        
        start_time = time.perf_counter()
        normalized_query = query.strip()
        normalized_case_id = case_id.strip()
        
        # STEP 1: PLAN
        analysis = AgenticQueryClassifier.classify(normalized_query, language)
        logger.info("Stream query classified: intent=%s, language=%s, tools=%s", 
                    analysis.intent.value, analysis.language, [t.value for t in analysis.required_tools])
        yield ("agent_step", {
            "step": "planning",
            "language": analysis.language,
            "intent": analysis.intent.value,
            "tools": [t.value for t in analysis.required_tools],
        })
        
        # STEP 2: RETRIEVE & VERIFY
        yield ("agent_step", {
            "step": "retrieving_case_documents",
            "language": analysis.language,
            "tools": [t.value for t in analysis.required_tools],
        })
        retrieval_start = time.perf_counter()
        tool_results = await self.tool_router.execute_plan(
            query=normalized_query,
            case_id=normalized_case_id,
            allowed_document_ids=allowed_document_ids,
            analysis=analysis,
            top_k=max(top_k, 10),
            language=language,
            request=request,
            user=user,
            db=db,
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            fallback_documents=fallback_documents,
            mode=mode,
            allow_external_tools=allow_external_tools,
        )
        retrieval_ms = (time.perf_counter() - retrieval_start) * 1000
        
        # Collect, rank with learned weights, and verify all evidence
        domain_tag = getattr(analysis.intent, "value", "general_india_law") or "general_india_law"
        all_evidence = self._rank_with_learned_weights(self._collect_evidence(tool_results), domain_tag)
        yield ("agent_step", {
            "step": "verifying_citations",
            "language": analysis.language,
            "evidence_count": len(all_evidence),
        })
        
        if not all_evidence:
            logger.info("No specific case evidence found. Streaming general legal intelligence via LLM.")
            yield ("citations", [])
            general_sys = (
                "You are LegalCase AI, an expert bilingual (English/Hindi) Indian legal assistant. "
                "Provide a comprehensive, accurate, and structured legal answer based on Indian law "
                "(BNS, BNSS, BSA, IPC, CrPC, Constitution of India, and Supreme Court jurisprudence). "
                "Clearly outline legal principles, relevant statutory sections, procedures, and landmark precedents."
            )
            general_user = f"User Question: {normalized_query}"
            if language == "hi":
                general_user += "\n\n(कृपया हिंदी में उत्तर दें)"
            elif language == "hinglish":
                general_user += "\n\n(Hinglish / mixed language me answer karein)"

            streamed = False
            if self.llm is not None and hasattr(self.llm, "stream_with_messages"):
                try:
                    async for chunk in self.llm.stream_with_messages(
                        [
                            {"role": "system", "content": general_sys},
                            {"role": "user", "content": general_user},
                        ],
                        max_tokens=1500,
                        temperature=0.2,
                    ):
                        if chunk:
                            streamed = True
                            yield ("token", chunk)
                except Exception as stream_err:
                    logger.warning("General streaming fallback failed: %s", stream_err)

            if not streamed and self.llm is not None and hasattr(self.llm, "generate_with_messages"):
                try:
                    full_ans = await self.llm.generate_with_messages(
                        [
                            {"role": "system", "content": general_sys},
                            {"role": "user", "content": general_user},
                        ],
                        max_tokens=1500,
                        temperature=0.2,
                    )
                    if isinstance(full_ans, str) and full_ans.strip():
                        streamed = True
                        yield ("token", full_ans.strip())
                except Exception as gen_err:
                    logger.warning("General generation fallback failed: %s", gen_err)

            if not streamed:
                insufficient_msg = self._insufficient_evidence(language, normalized_query)
                yield ("token", insufficient_msg)
            else:
                footnote = "\n\n> *General legal information only: no case documents or live legal sources were available to verify this answer. Upload processed documents or retry research for a cited analysis.*"
                yield ("token", footnote)

            suggested_queries = self._build_document_linked_queries(
                query=normalized_query,
                evidence=[],
                language=language,
                entities=analysis.entities,
            )
            yield ("done", {
                "status": "complete",
                "suggested_queries": suggested_queries,
                "metadata": {
                    "retrieval_ms": retrieval_ms,
                    "total_latency_ms": (time.perf_counter() - start_time) * 1000,
                    "intent": analysis.intent.value,
                    "mode": "general_legal_intelligence",
                }
            })
            return
        
        # Yield citations from all tools (at least 10 most-related when available, ensuring linked web/doc sources are included)
        citation_limit = max(top_k, 10)
        selected_citations = list(all_evidence[:citation_limit])
        linked_extras = [
            item for item in all_evidence[citation_limit:]
            if item.get("source_url") or item.get("url") or item.get("official_reference_url") or item.get("document_id")
        ]
        if linked_extras and sum(1 for c in selected_citations if c.get("source_url") or c.get("url") or c.get("official_reference_url")) < 5:
            selected_citations = selected_citations[:5] + linked_extras[: max(5, citation_limit - 5)]

        for idx, r in enumerate(selected_citations, 1):
            r["source_ref"] = r.get("source_ref") or f"S{idx}"
            if not r.get("source_url"):
                resolved_url = r.get("url") or r.get("official_reference_url")
                if resolved_url:
                    r["source_url"] = resolved_url
        
        yield ("citations", selected_citations)
        yield ("agent_step", {
            "step": "generating_realtime_answer",
            "language": analysis.language,
            "citation_count": len(selected_citations),
        })
        
        # STEP 3: STREAM REAL-TIME ANSWER
        evidence_context = ContextBuilder.build_context(all_evidence, max_chars=18000)
        
        system_message, user_message = AdaptivePromptBuilder.build_prompts(
            analysis=analysis,
            query=normalized_query,
            evidence_context=evidence_context,
            case_id=normalized_case_id,
            history=history,
        )
        
        streamed = False
        streamed_parts: list[str] = []
        if self.llm is not None and hasattr(self.llm, "stream_with_messages"):
            try:
                async for chunk in self.llm.stream_with_messages(
                    [
                        {"role": "system", "content": system_message},
                        {"role": "user", "content": user_message},
                    ],
                    max_tokens=analysis.max_tokens,
                    temperature=analysis.temperature,
                ):
                    if chunk:
                        streamed = True
                        streamed_parts.append(chunk)
                        yield ("token", chunk)
            except Exception as stream_err:
                logger.warning("Streaming LLM generation failed: %s. Engaging dynamic fallback.", stream_err)
        
        if not streamed and self.llm is not None and hasattr(self.llm, "generate_with_messages"):
            try:
                full_ans = await self.llm.generate_with_messages(
                    [
                        {"role": "system", "content": system_message},
                        {"role": "user", "content": user_message},
                    ],
                    max_tokens=analysis.max_tokens,
                    temperature=analysis.temperature,
                )
                if isinstance(full_ans, str) and full_ans.strip():
                    streamed = True
                    clean_full = full_ans.strip()
                    streamed_parts.append(clean_full)
                    yield ("token", clean_full)
            except Exception as gen_err:
                logger.warning("Fallback non-streaming LLM generation failed: %s", gen_err)
        
        if not streamed:
            answer = await self._dynamic_synthesis(
                query=normalized_query,
                evidence=all_evidence,
                language=language,
                intent=analysis.intent,
            )
            streamed_parts.append(answer)
            yield ("token", answer)
        
        verified_cites = CitationVerifier.verify("".join(streamed_parts), selected_citations)
        yield ("agent_step", {
            "step": "verified_citations",
            "language": analysis.language,
            "evidence_count": len(verified_cites) if verified_cites else len(selected_citations),
        })
        suggested_queries = self._build_document_linked_queries(
            query=normalized_query,
            evidence=selected_citations,
            language=language,
            entities=analysis.entities,
        )
        self._record_learning_outcome(
            query=normalized_query,
            case_id=normalized_case_id,
            domain_tag=domain_tag,
            evidence=all_evidence,
            citations=selected_citations,
        )
        yield ("done", {
            "status": "complete",
            "suggested_queries": suggested_queries,
            "metadata": {
                "retrieval_ms": retrieval_ms,
                "total_latency_ms": (time.perf_counter() - start_time) * 1000,
                "intent": analysis.intent.value,
                "tools_used": [tool.value for tool in tool_results],
            }
        })
    
    async def _dynamic_synthesis(
        self,
        query: str,
        evidence: list[dict[str, Any]],
        language: str = "en",
        intent: Any = None,
    ) -> str:
        """Dynamic synthesis - replaces static _synthesize_grounded_case_answer.
        
        This generates a response dynamically from the LLM with evidence context,
        rather than using a static template-based synthesis.
        """
        # For now, use a minimal dynamic synthesis that still leverages the LLM
        # In production, this could use a smaller/faster model for synthesis
        if self.llm is not None and hasattr(self.llm, "generate_with_messages"):
            try:
                # Build minimal context for synthesis
                evidence_text = "\n\n".join([
                    f"[{e.get('source_ref', f'S{i}')}] {e.get('filename', 'Document')}: {str(e.get('text', ''))[:500]}"
                    for i, e in enumerate(evidence[:5], 1)
                ])
                
                synthesis_prompt = (
                    "You are a legal research assistant. Synthesize a concise, grounded answer "
                    "to the user's query using ONLY the provided evidence. "
                    "Do not add information not present in the evidence. "
                    f"Respond in {language}.\n\n"
                    f"Query: {query}\n\n"
                    f"Evidence:\n{evidence_text}\n\n"
                    "Answer:"
                )
                
                answer = await self.llm.generate_with_messages(
                    [{"role": "user", "content": synthesis_prompt}],
                    max_tokens=1500,
                    temperature=0.0,
                )
                if isinstance(answer, str) and answer.strip():
                    return answer.strip()
            except Exception as exc:
                logger.debug("Dynamic synthesis failed: %s", exc)
        
        # Fallback to simple evidence summary if LLM unavailable
        return self._simple_evidence_summary(query, evidence, language)
    
    def _simple_evidence_summary(
        self,
        query: str,
        evidence: list[dict[str, Any]],
        language: str,
    ) -> str:
        """Simple evidence summary when LLM is unavailable."""
        if language == "hi":
            header = "साक्ष्य-आधारित उत्तर"
            intro = "आपके प्रश्न का उत्तर निम्नलिखित साक्ष्य के आधार पर है:"
            no_evidence = "कोई प्रासंगिक साक्ष्य नहीं मिला।"
        elif language == "hinglish":
            header = "Evidence-Based Answer"
            intro = "Aapke sawal ka jawab neeche diye evidence par based hai:"
            no_evidence = "Koi relevant evidence nahi mila."
        else:
            header = "Evidence-Based Answer"
            intro = "Based on the retrieved evidence, the answer to your query is:"
            no_evidence = "No relevant evidence found."
        
        if not evidence:
            return f"{header}\n\n{no_evidence}"
        
        findings = []
        for i, e in enumerate(evidence[:5], 1):
            ref = e.get("source_ref", f"S{i}")
            filename = e.get("filename", "Document")
            text = str(e.get("text", "")).strip()[:300]
            findings.append(f"[{ref}] {filename}: {text}")
        
        return f"{header}\n\n{intro}\n\n" + "\n\n".join(findings)
    
    @staticmethod
    def _build_document_linked_queries(
        *,
        query: str,
        evidence: list[dict[str, Any]],
        language: str = "en",
        entities: list[str] | None = None,
    ) -> list[str]:
        """Build 3-4 concise follow-up queries grounded in retrieved documents and legal provisions."""
        lang = (language or "en").strip().lower()
        is_hi = lang.startswith("hi") and not lang.startswith("hing")

        doc_names: list[str] = []
        provisions: list[str] = []
        case_names: list[str] = []

        for item in evidence:
            if not isinstance(item, dict):
                continue
            fname = str(item.get("filename") or "").strip()
            if fname and fname not in doc_names and item.get("document_id"):
                doc_names.append(fname)
            prov = str(item.get("legal_provision") or item.get("provision") or item.get("section_title") or "").strip()
            if prov and prov not in provisions:
                provisions.append(prov)
            cname = str(item.get("case_name") or "").strip()
            if cname and cname not in case_names and item.get("source_tool") in {"ecourts_api", "web_search", "graph_rag"}:
                case_names.append(cname)

        for ent in (entities or []):
            s_ent = str(ent).strip()
            if s_ent and s_ent not in provisions:
                provisions.append(s_ent)

        suggestions: list[str] = []
        primary_doc = doc_names[0] if doc_names else None
        secondary_doc = doc_names[1] if len(doc_names) > 1 else None
        primary_prov = provisions[0] if provisions else None
        primary_case = case_names[0] if case_names else None

        if is_hi:
            if primary_doc:
                suggestions.append(f'"{primary_doc}" में मुख्य तथ्य, तिथियाँ और मांगी गई राहत का सार बताएं')
                suggestions.append(f'"{primary_doc}" में कोई प्रक्रियात्मक या वैधानिक कमी जांचें')
            if secondary_doc and primary_doc:
                suggestions.append(f'"{primary_doc}" और "{secondary_doc}" के तथ्यों की तुलना करें')
            if primary_prov:
                suggestions.append(f'{primary_prov} इस मामले के तथ्यों पर कैसे लागू होता है?')
            if primary_case:
                suggestions.append(f'"{primary_case}" के निर्णय की तुलना इस केस से करें')
            if not suggestions:
                suggestions = [
                    "इस मामले में लागू होने वाली प्रमुख BNS/BNSS धाराओं का विश्लेषण करें",
                    "संबंधित सर्वोच्च न्यायालय के निर्णयों की सूची दिखाएं",
                    "मामले के मुख्य तथ्यों और समयरेखा का सार तैयार करें",
                ]
        else:
            if primary_doc:
                suggestions.append(f'Summarize key dates, parties, and relief sought in "{primary_doc}"')
                suggestions.append(f'Check statutory compliance gaps or contradictions in "{primary_doc}"')
            if secondary_doc and primary_doc:
                suggestions.append(f'Compare facts and claims between "{primary_doc}" and "{secondary_doc}"')
            if primary_prov:
                target = f'"{primary_doc}"' if primary_doc else "this case"
                suggestions.append(f'How does {primary_prov} apply to the facts in {target}?')
            if primary_case:
                suggestions.append(f'Compare the ratio of {primary_case} with this case')
            if not suggestions:
                suggestions = [
                    "Analyze applicable BNS/BNSS/IPC/CrPC provisions for this query",
                    "Find binding Supreme Court and High Court precedents",
                    "Draft a structured legal argument and relief checklist",
                ]

        deduped = list(dict.fromkeys(s for s in suggestions if s.lower() != query.strip().lower()))
        return deduped[:4]

    @staticmethod
    def _insufficient_evidence(language: str, query: str) -> str:
        """Return a localized insufficient-evidence response with query context."""
        normalized = language.strip().lower()
        
        if normalized.startswith("hing"):
            return (
                f"'{query}' is sawal ka answer dene ke liye case ke processed "
                "documents, eCourts records, aur web sources mein sufficient "
                "relevant evidence nahi mila. Kripya case documents upload karein "
                "ya query ko aur specific banayein."
            )
        
        if normalized.startswith("hi"):
            return (
                f"'{query}' इस प्रश्न का उत्तर देने के लिए केस के प्रोसेस किए गए "
                "दस्तावेज़ों, eCourts रिकॉर्ड्स, और वेब स्रोतों में पर्याप्त "
                "प्रासंगिक साक्ष्य नहीं मिला। कृपया केस डॉक्यूमेंट्स अपलोड करें "
                "या क्वेरी को और विशिष्ट बनाएं।"
            )
        
        return (
            f"I couldn't find sufficient relevant evidence in the processed "
            f"documents, eCourts records, or web sources for this case to "
            f"answer: '{query}'. Please upload case documents or make your "
            f"query more specific."
        )


__all__ = ["AgenticCaseChatService", "AgenticAnswerResult"]
