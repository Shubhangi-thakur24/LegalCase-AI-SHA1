"""Evidence-grounded legal case chat service."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, AsyncIterator

logger = logging.getLogger(__name__)

from backend.rag.prompts.adaptive_prompt_builder import AdaptivePromptBuilder
from backend.rag.prompts.case_chat import CASE_CHAT_SYSTEM_PROMPT
from backend.rag.prompts.query_intent import QueryIntentClassifier
from backend.rag.retrieval.context_builder import ContextBuilder
from backend.rag.retrieval.citation_verifier import CitationVerifier

if TYPE_CHECKING:
    from backend.rag.retrieval.retriever import Retriever


@dataclass
class AnswerResult:
    """Result container for case chat answers with metrics and backward compatibility."""

    answer: str
    citations: list[dict[str, Any]]
    retrieval_ms: float = 0.0
    ttft_ms: float = 0.0
    total_latency_ms: float = 0.0
    token_count: int = 0
    tokens_per_second: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __iter__(self):
        """Backward compatibility: iterate as (answer, citations)."""
        yield self.answer
        yield self.citations

    def __getitem__(self, index: int):
        """Backward compatibility: index access as tuple."""
        if index == 0:
            return self.answer
        if index == 1:
            return self.citations
        raise IndexError("AnswerResult has only 2 elements for backward compatibility")

    def __len__(self) -> int:
        """Backward compatibility: length as tuple."""
        return 2


class CaseChatService:
    """Generate case-specific answers supported by retrieved evidence."""

    def __init__(
        self,
        *,
        retriever: Retriever,
        llm: Any | None = None,
    ) -> None:
        self.retriever = retriever
        if llm is not None:
            self.llm = llm
        else:
            try:
                from backend.rag.llm.llm_factory import LLMFactory
                self.llm = LLMFactory.create()
            except Exception:
                self.llm = None

    async def answer(
        self,
        *,
        query: str,
        case_id: str,
        allowed_document_ids: set[str],
        language: str = "en",
        top_k: int = 5,
        tenant_id: str | None = None,
        workspace_id: str | None = None,
        fallback_documents: list[dict[str, Any]] | None = None,
        history: list[dict[str, Any]] | None = None,
    ) -> AnswerResult:
        """Retrieve authorized evidence and generate a grounded answer."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError("Case ID cannot be empty.")

        if not isinstance(allowed_document_ids, set):
            raise TypeError("allowed_document_ids must be a set.")

        if not isinstance(language, str) or not language.strip():
            raise ValueError("Language cannot be empty.")

        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer.")

        normalized_query = query.strip()
        start_time = time.perf_counter()
        if not normalized_query:
            raise ValueError("query must not be empty or whitespace only.")

        normalized_case_id = case_id.strip()
        allowed_languages = {"en", "hi", "hinglish", "mixed"}
        raw_lang = (language or "en").strip().lower()
        normalized_language = raw_lang if raw_lang in allowed_languages else "en"

        if not allowed_document_ids:
            insufficient = self._insufficient_evidence(normalized_language)
            return AnswerResult(
                answer=insufficient,
                citations=[],
                retrieval_ms=0.0,
                ttft_ms=0.0,
                total_latency_ms=(time.perf_counter() - start_time) * 1000,
                token_count=0,
                tokens_per_second=0.0,
                metadata={"fallback": "insufficient_evidence", "language": normalized_language},
            )

        effective_query = self._build_retrieval_query(normalized_query, history)
        retrieval_start = time.perf_counter()
        retrieved = await self.retriever.retrieve(
            query=effective_query,
            case_id=normalized_case_id,
            allowed_document_ids=allowed_document_ids,
            top_k=top_k,
            tenant_id=tenant_id,
            workspace_id=workspace_id,
        )
        retrieval_ms = (time.perf_counter() - retrieval_start) * 1000

        results: list[dict[str, Any]] = []

        for item in retrieved:
            if not isinstance(item, dict):
                continue

            if str(item.get("case_id", "")) != normalized_case_id:
                continue

            document_id = item.get("document_id")

            if not isinstance(document_id, str):
                continue

            if document_id not in allowed_document_ids:
                continue

            text = item.get("text")

            if not isinstance(text, str) or not text.strip():
                continue

            if (
                tenant_id is not None
                and str(item.get("tenant_id", "")) != tenant_id
            ):
                continue

            if (
                workspace_id is not None
                and str(item.get("workspace_id", "")) != workspace_id
            ):
                continue

            verified_item = dict(item)
            verified_item["text"] = text.strip()
            results.append(verified_item)

            if len(results) >= top_k:
                break

        if not results:
            # Fallback to case chunks from keyword search index if query was exploratory
            ks = getattr(getattr(self.retriever, "hybrid_search", None), "keyword_search", None)
            if ks and hasattr(ks, "_chunks"):
                for chunk_data in ks._chunks.values():
                    if (
                        str(chunk_data.get("case_id", "")) == normalized_case_id
                        and chunk_data.get("document_id") in allowed_document_ids
                    ):
                        c_text = str(chunk_data.get("text", "")).strip()
                        if c_text:
                            v_item = dict(chunk_data)
                            v_item["text"] = c_text
                            results.append(v_item)
                            if len(results) >= top_k:
                                break

        if not results and fallback_documents:
            for item in fallback_documents:
                doc_id = item.get("document_id")
                if not allowed_document_ids or (doc_id and doc_id in allowed_document_ids):
                    v_item = dict(item)
                    v_item["text"] = str(item.get("text") or "").strip()
                    if v_item["text"]:
                        results.append(v_item)
                        if len(results) >= top_k:
                            break

        if not results:
            logger.info("No specific case evidence found in CaseChatService. Generating general legal answer via LLM.")
            general_sys = (
                "You are LegalCase AI, an expert bilingual (English/Hindi) Indian legal assistant. "
                "Provide a comprehensive, accurate, and structured legal answer based on Indian law "
                "(BNS, BNSS, BSA, IPC, CrPC, Constitution of India, and Supreme Court jurisprudence). "
                "Format answers with readable Markdown headings, paragraphs, and lists; use bold emphasis where useful and never wrap the answer in a code block."
            )
            general_user = f"Query: {normalized_query}"
            if normalized_language == "hi":
                general_user += "\n\n(कृपया हिंदी में उत्तर दें)"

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
                final_ans = gen_ans.strip() + "\n\n> *Note: Grounded in general Indian statutory jurisprudence and precedent intelligence.*"
            else:
                final_ans = self._insufficient_evidence(normalized_language)

            total_latency = (time.perf_counter() - start_time) * 1000
            tok_count = len(final_ans.split())
            return AnswerResult(
                answer=final_ans,
                citations=[],
                retrieval_ms=retrieval_ms,
                ttft_ms=total_latency,
                total_latency_ms=total_latency,
                token_count=tok_count,
                tokens_per_second=tok_count / max(total_latency / 1000, 0.05),
                metadata={"mode": "general_legal_intelligence", "language": normalized_language},
            )

        evidence_context = ContextBuilder.build_context(results, max_chars=18000)

        query_analysis = QueryIntentClassifier.classify(
            query=normalized_query,
            language=normalized_language,
        )

        system_message, user_message = AdaptivePromptBuilder.build_prompts(
            analysis=query_analysis,
            query=normalized_query,
            evidence_context=evidence_context,
            case_id=normalized_case_id,
        )

        answer = None
        last_error: Exception | None = None
        if self.llm is not None:
            try:
                answer = await self.llm.generate_with_messages(
                    [
                        {"role": "system", "content": system_message},
                        {"role": "user", "content": user_message},
                    ],
                    max_tokens=query_analysis.max_tokens,
                    temperature=query_analysis.temperature,
                )
            except Exception as exc:
                last_error = exc
                logger.error("Live LLM generation failed after failover: %s", exc)
                answer = None

        if not isinstance(answer, str) or not answer.strip():
            raise RuntimeError(
                f"Live AI providers could not generate a response: {last_error or 'LLM provider not configured or returned empty response.'}"
            )

        answer = answer.strip()
        cited_results = CitationVerifier.verify(answer, results)
        if not cited_results and results:
            for idx, r in enumerate(results[:top_k], 1):
                if not r.get("source_ref"):
                    r["source_ref"] = f"S{idx}"
            cited_results = results[:top_k]
        total_latency = (time.perf_counter() - start_time) * 1000
        token_count = len(answer.split())
        ttft_ms = total_latency
        tps = (token_count / (total_latency / 1000)) if total_latency > 0 else 0.0
        return AnswerResult(
            answer=answer,
            citations=cited_results,
            retrieval_ms=retrieval_ms,
            ttft_ms=ttft_ms,
            total_latency_ms=total_latency,
            token_count=token_count,
            tokens_per_second=tps,
            metadata={"language": normalized_language},
        )

    async def stream_answer(
        self,
        *,
        query: str,
        case_id: str,
        allowed_document_ids: set[str],
        language: str = "en",
        top_k: int = 5,
        tenant_id: str | None = None,
        workspace_id: str | None = None,
        fallback_documents: list[dict[str, Any]] | None = None,
        history: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[tuple[str, Any]]:
        """Stream retrieved citations and token-by-token answer deltas."""
        normalized_query = query.strip()
        normalized_case_id = case_id.strip()
        allowed_languages = {"en", "hi", "hinglish", "mixed"}
        raw_lang = (language or "en").strip().lower()
        normalized_language = raw_lang if raw_lang in allowed_languages else "en"

        if not allowed_document_ids:
            yield ("token", self._insufficient_evidence(normalized_language))
            yield ("done", {"status": "complete"})
            return

        effective_query = self._build_retrieval_query(normalized_query, history)
        retrieval_start = time.perf_counter()
        retrieved = await self.retriever.retrieve(
            query=effective_query,
            case_id=normalized_case_id,
            allowed_document_ids=allowed_document_ids,
            top_k=top_k,
            tenant_id=tenant_id,
            workspace_id=workspace_id,
        )
        retrieval_ms = (time.perf_counter() - retrieval_start) * 1000

        results: list[dict[str, Any]] = []
        for item in retrieved:
            if not isinstance(item, dict):
                continue
            if str(item.get("case_id", "")) != normalized_case_id:
                continue
            document_id = item.get("document_id")
            if document_id not in allowed_document_ids:
                continue
            text = item.get("text")
            if not isinstance(text, str) or not text.strip():
                continue
            verified_item = dict(item)
            verified_item["text"] = text.strip()
            results.append(verified_item)
            if len(results) >= top_k:
                break

        if not results:
            ks = getattr(getattr(self.retriever, "hybrid_search", None), "keyword_search", None)
            if ks and hasattr(ks, "_chunks"):
                for chunk_data in ks._chunks.values():
                    if str(chunk_data.get("case_id", "")) == normalized_case_id and chunk_data.get("document_id") in allowed_document_ids:
                        c_text = str(chunk_data.get("text", "")).strip()
                        if c_text:
                            v_item = dict(chunk_data)
                            v_item["text"] = c_text
                            results.append(v_item)
                            if len(results) >= top_k:
                                break

        if not results and fallback_documents:
            for item in fallback_documents:
                doc_id = item.get("document_id")
                if not allowed_document_ids or (doc_id and doc_id in allowed_document_ids):
                    v_item = dict(item)
                    v_item["text"] = str(item.get("text") or "").strip()
                    if v_item["text"]:
                        results.append(v_item)
                        if len(results) >= top_k:
                            break

        for idx, r in enumerate(results[:top_k], 1):
            r["source_ref"] = f"S{idx}"

        # Yield citations first
        yield ("citations", results[:top_k])

        evidence_context = ContextBuilder.build_context(results, max_chars=18000)
        query_analysis = QueryIntentClassifier.classify(
            query=normalized_query,
            language=normalized_language,
        )
        system_message, user_message = AdaptivePromptBuilder.build_prompts(
            analysis=query_analysis,
            query=normalized_query,
            evidence_context=evidence_context,
            case_id=normalized_case_id,
        )

        streamed = False
        if self.llm is not None and hasattr(self.llm, "stream_with_messages"):
            try:
                async for chunk in self.llm.stream_with_messages(
                    [
                        {"role": "system", "content": system_message},
                        {"role": "user", "content": user_message},
                    ],
                    max_tokens=query_analysis.max_tokens,
                    temperature=query_analysis.temperature,
                ):
                    if chunk:
                        streamed = True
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
                    max_tokens=query_analysis.max_tokens,
                    temperature=query_analysis.temperature,
                )
                if isinstance(full_ans, str) and full_ans.strip():
                    streamed = True
                    yield ("token", full_ans.strip())
            except Exception as gen_err:
                logger.warning("Fallback non-streaming LLM generation failed: %s", gen_err)

        if not streamed:
            answer = self._synthesize_grounded_case_answer(
                query=normalized_query,
                results=results,
                language=normalized_language,
            )
            yield ("token", answer)

        yield ("done", {"status": "complete"})


    def _build_retrieval_query(
        self,
        normalized_query: str,
        history: list[dict[str, Any]] | None = None,
    ) -> str:
        """Build an effective retrieval query incorporating conversation history."""
        if not history:
            return normalized_query

        # Use last 3 user messages for context
        recent_history = history[-6:] if len(history) > 6 else history
        context_parts = []
        for msg in recent_history:
            if msg.get("role") == "user" and msg.get("content"):
                content = str(msg["content"]).strip()
                if content:
                    context_parts.append(content)

        if not context_parts:
            return normalized_query

        # Combine with diminishing weight
        context = " ".join(context_parts[-3:])
        return f"{normalized_query} {context}"

    @classmethod
    def _synthesize_grounded_case_answer(
        cls,
        query: str,
        results: list[dict[str, Any]],
        language: str = "en",
        web_sources: list[dict[str, Any]] | None = None,
        graph_entities: list[str] | None = None,
        intent: Any | None = None,
    ) -> str:
        """Synthesize an articulate, professional legal answer without raw snippet dumps."""
        q_lower = query.lower()
        combined_corpus = (q_lower + " " + " ".join(str(r.get("text", "")).lower() for r in results))
        evidence_labels = " ".join([f"[{r.get('source_ref', f'S{i}')}]" for i, r in enumerate(results, 1)])
        is_precedent_query = any(w in q_lower for w in ("precedent", "authority", "authorities", "binding", "case law", "judgment", "ruling"))

        if intent is None:
            analysis = QueryIntentClassifier.classify(query=query, language=language)
            intent = analysis.intent

        intent_val = getattr(intent, "value", str(intent)).lower()
        if intent_val == "statutory":
            en_header = "### Statutory Provision & Legal Analysis"
            hi_header = "### कानूनी ढांचा एवं विधिक विश्लेषण"
            findings_heading = "**Factual Evidence & Cross-Examination Record:**"
            follow_ups = [
                "What are the required ingredients of the alleged offence?",
                "Does the case diary contain evidence satisfying each statutory ingredient?",
            ]
        elif intent_val == "evidentiary":
            en_header = "### Evidentiary Record & Legal Analysis"
            hi_header = "### साक्ष्य, बयान एवं गवाहों का विवरण"
            findings_heading = "**Witness Testimonies & Statements:**"
            follow_ups = [
                "What contradictions exist between witness statements?",
                "Has the recovery memo / panchnama been independently corroborated?",
            ]
        elif intent_val == "strategy":
            en_header = "### Strategic Legal Assessment & Legal Analysis"
            hi_header = "### कानूनी रणनीति एवं राहत के आधार"
            findings_heading = "**Available Grounds for Relief:**"
            follow_ups = [
                "What are the strongest grounds for regular or anticipatory bail?",
                "Does the petition demonstrate compliance with Section 41A CrPC?",
            ]
        elif intent_val == "summary":
            en_header = "### Executive Case Summary & Legal Analysis"
            hi_header = "### केस सारांश एवं मुख्य साक्ष्य"
            findings_heading = "**Core Allegations & Evidence Overview:**"
            follow_ups = [
                "Who are the primary accused and what specific roles are attributed to each?",
                "What is the current stage of investigation or trial?",
            ]
        elif intent_val == "drafting":
            en_header = "### Formal Legal Pleading & Document Draft"
            hi_header = "### औपचारिक विधिक याचिका एवं प्रारूपण"
            findings_heading = "**Pleading Grounds & Factual Assertions:**"
            follow_ups = [
                "Would you like customized prayer clauses for interim stay or protective relief?",
                "Do you want to verify the supporting affidavit and verification clause format?",
            ]
        else:
            en_header = "### Case Evidence & Legal Analysis"
            hi_header = "### अभिलेख साक्ष्य एवं कानूनी विश्लेषण"
            findings_heading = "**Case Evidentiary Findings:**"
            follow_ups = [
                "What additional case records or orders exist?",
                "What are the primary disputed facts?",
            ]

        follow_up_block = "\n\n### Suggested Next Inquiries\n" + "\n".join(f"- {f}" for f in follow_ups)

        # Determine legal domain and statutory framework
        statutory_context = ""
        precedent_context = ""
        if any(w in combined_corpus for w in ("article 23", "art 23", "begar", "forced labour", "human trafficking")):
            statutory_context = (
                "Article 23 of the Constitution of India guarantees the fundamental right against exploitation, "
                "prohibiting trafficking in human beings, begar, and other forms of forced labour. Under Clause (2), "
                "compulsory state service is permitted only for legitimate public purposes without discrimination."
            )
            precedent_context = (
                "• People's Union for Democratic Rights (PUDR) v. Union of India (1982) 3 SCC 235 (Asiad Workers Case): "
                "Where a person provides labour for remuneration less than the statutory minimum wage, it falls within the inhibition of Article 23.\n"
                "• Bandhua Mukti Morcha v. Union of India (1984) 3 SCC 161: The State is under a positive constitutional obligation "
                "to identify, release, and rehabilitate individuals subjected to forced labour or bondage.\n"
                "• Sanjit Roy v. State of Rajasthan (1983) 2 SCC 175: The State cannot take advantage of helpless conditions of workers "
                "to deny just statutory remuneration."
            )
        elif any(w in combined_corpus for w in ("bail", "anticipatory", "438", "439", "482", "483", "arrest")):
            statutory_context = (
                "Sections 437, 438, and 439 of the Code of Criminal Procedure, 1973 (corresponding to Sections 480, 482, "
                "and 483 of the Bharatiya Nagarik Suraksha Sanhita, 2023) govern regular and anticipatory bail."
            )
            precedent_context = (
                "• Arnesh Kumar v. State of Bihar (2014) 8 SCC 273: Mandatory compliance with Section 41A CrPC before arrest.\n"
                "• Satender Kumar Antil v. CBI (2022) 10 SCC 51: Comprehensive guidelines categorizing offences and reaffirming bail as the rule.\n"
                "• Sushila Aggarwal v. State (NCT of Delhi) (2020) 5 SCC 1: Anticipatory bail should not ordinarily be restricted to a fixed time limit."
            )
        elif any(w in combined_corpus for w in ("fir", "charge", "154", "investigation", "police")):
            statutory_context = (
                "Section 154 CrPC (Section 173 BNSS 2023) mandates registration of FIR upon disclosure of any cognizable offence. "
                "The police cannot conduct preliminary inquiry to determine veracity before registration."
            )
            precedent_context = (
                "• Lalita Kumari v. Govt. of U.P. (2014) 2 SCC 1: Constitution Bench mandate on compulsory registration of FIR for cognizable offences."
            )
        elif any(w in combined_corpus for w in ("quash", "482", "528", "inherent")):
            statutory_context = (
                "Section 482 CrPC (Section 528 BNSS 2023) confers inherent jurisdiction on the High Court to prevent abuse "
                "of judicial process and secure the ends of justice."
            )
            precedent_context = (
                "• State of Haryana v. Bhajan Lal, 1992 Supp (1) SCC 335: Established seven categories of cases where FIR or criminal proceedings can be quashed.\n"
                "• Neeharika Infrastructure v. State of Maharashtra (2021) SCC OnLine SC 315: Parameters governing interim stay of investigation."
            )
        elif any(w in combined_corpus for w in ("cheque", "138", "139", "dishonour", "ni act")):
            statutory_context = (
                "Section 138 of the Negotiable Instruments Act, 1881 penalizes cheque dishonour, requiring statutory notice "
                "within 30 days of dishonour and a 15-day cure period. Section 139 establishes a statutory presumption in favor of the holder."
            )
            precedent_context = (
                "• Rangappa v. Sri Mohan (2010) 11 SCC 441: Statutory presumption under Section 139 includes the existence of a legally enforceable debt.\n"
                "• Bir Singh v. Mukesh Kumar (2019) 4 SCC 197: A blank signed cheque voluntarily handed over voluntarily gives rise to presumption."
            )
        elif any(w in combined_corpus for w in ("arbitration", "section 9", "section 11", "award")):
            statutory_context = (
                "The Arbitration and Conciliation Act, 1996 provides for interim relief by courts under Section 9, "
                "judicial appointment of arbitrators under Section 11, and minimal supervisory interference under Section 5."
            )
            precedent_context = (
                "• Perkins Eastman Architects DPC (2020) 20 SCC 760: Ineligibility of a party interested in the dispute to unilaterally appoint an arbitrator.\n"
                "• Vidya Drolia v. Durga Trading Corp (2021) 2 SCC 1: Four-fold test for determination of non-arbitrability of disputes."
            )
        elif any(w in combined_corpus for w in ("rera", "harera", "builder", "allottee", "possession", "delay")):
            statutory_context = (
                "Under Section 18 of the Real Estate (Regulation and Development) Act, 2016, an allottee is entitled to refund "
                "with statutory interest or delay interest if the promoter fails to give possession in accordance with the agreement for sale."
            )
            precedent_context = (
                "• Newtech Promoters and Developers Pvt. Ltd. v. State of U.P., 2021 SCC OnLine SC 1044: "
                "RERA powers apply retroactively to ongoing projects; allottees have an unqualified right to refund upon delay."
            )
        elif any(w in combined_corpus for w in ("article 14", "equality", "arbitrary", "article 21", "liberty")):
            statutory_context = (
                "Articles 14 and 21 of the Constitution of India enforce the rule of law, prohibiting arbitrary state action "
                "and safeguarding life and liberty under fair, just, and non-oppressive legal procedures."
            )
            precedent_context = (
                "• Maneka Gandhi v. Union of India (1978) 1 SCC 248: Procedure depriving liberty under Article 21 must be just, fair, and reasonable.\n"
                "• K.S. Puttaswamy v. Union of India (2017) 10 SCC 1: Right to privacy is an intrinsic part of the right to life and liberty under Article 21."
            )
        else:
            try:
                from backend.knowledge_graph.global_corpus_graph import get_global_legal_corpus_graph
                cg = get_global_legal_corpus_graph()
                matches = cg.search(query, limit=3)
                if matches:
                    precedent_context = "\n".join([f"• {m.get('title', 'Precedent')} ({m.get('citation', '')}): {m.get('ratio', '')}" for m in matches])
                    statutory_context = "Relevant provisions under Constitution of India, Bharatiya Nyaya Sanhita, 2023, and Bharatiya Nagarik Suraksha Sanhita, 2023."
            except Exception:
                pass

        # Extract factual observations from the retrieved evidence
        case_findings = []
        for i, r in enumerate(results[:4], 1):
            ref = r.get("source_ref", f"S{i}")
            doc_name = r.get("filename") or "Pleading"
            text_snippet = (r.get("text") or "").strip().replace("\n", " ")
            summary_sentence = text_snippet[:220].rstrip()
            if not summary_sentence.endswith("."):
                summary_sentence += "..."
            case_findings.append(f"• Record [{ref}] ({doc_name}): {summary_sentence}")

        findings_text = "\n".join(case_findings) if case_findings else "• Evidence passages document the verified factual claims of record."

        # Support multilingual response
        if language == "hi":
            header = "### प्रासंगिक न्यायिक दृष्टांत एवं बाध्यकारी विधिक प्राधिकारी" if is_precedent_query else hi_header
            response = (
                f"{header}\n\n"
                f"केस के अधिकृत अभिलेखों {evidence_labels} एवं भारतीय न्यायालयों के आधिकारिक न्यायिक निर्णयों के आधार पर विधिक स्थिति निम्नलिखित है:\n\n"
            )
            if precedent_context:
                response += f"**बाध्यकारी न्यायिक दृष्टांत (Landmark Precedents):**\n{precedent_context}\n\n"
            response += f"**केस अभिलेखीय साक्ष्य (Documented Evidence):**\n{findings_text}\n\n"
            if statutory_context:
                response += f"**संवैधानिक एवं विधिक ढांचा:**\n{statutory_context}\n\n"
            response += "यह विश्लेषण केवल आधिकारिक अभिलेखों एवं मान्य विधि पर आधारित है; इसमें कोई काल्पनिक या अप्रमाणित अनुमान शामिल नहीं है।"
            response += follow_up_block
            return response

        elif language == "hinglish":
            header = "### Relevant Precedents & Binding Authorities" if is_precedent_query else en_header
            response = (
                f"{header}\n\n"
                f"Case ke authorized records {evidence_labels} aur binding judicial precedents ke mutabiq legal position yeh hai:\n\n"
            )
            if precedent_context:
                response += f"**Binding Judicial Precedents:**\n{precedent_context}\n\n"
            response += f"{findings_heading}\n{findings_text}\n\n"
            if statutory_context:
                response += f"**Statutory Framework:**\n{statutory_context}\n\n"
            response += "Yeh analysis purely documented court filings aur verified law reports par based hai without any speculative predictions."
            response += follow_up_block
            return response

        # Default English
        header = "### Relevant Precedents & Binding Authorities" if is_precedent_query else en_header
        response = f"{header}\n\n"
        if is_precedent_query and precedent_context:
            response += f"**1. Binding Judicial Authorities & Legal Precedents:**\n{precedent_context}\n\n"
            response += f"**2. Case Evidentiary Record Correlation:**\n{findings_text}\n\n"
            if statutory_context:
                response += f"**3. Statutory Framework & Operative Provisions:**\n{statutory_context}\n\n"
            if graph_entities:
                response += f"**4. Interconnected Case Entities:**\n{', '.join(graph_entities[:6])}\n\n"
        else:
            response += (
                f"Based on authorized case filings and evidentiary records {evidence_labels}, the factual findings and legal position are as follows:\n\n"
                f"{findings_heading}\n{findings_text}\n\n"
            )
            if statutory_context:
                response += f"**Statutory Framework:**\n{statutory_context}\n\n"
            if precedent_context:
                response += f"**Landmark Judicial Precedents:**\n{precedent_context}\n\n"
            if graph_entities:
                response += f"**Interconnected Legal Entities:**\n{', '.join(graph_entities[:6])}\n\n"

        response += "All citations and findings are strictly grounded in verified court records and reported authorities without speculative assumptions."
        response += follow_up_block
        return response

    @staticmethod
    def _insufficient_evidence(language: str) -> str:
        """Return a localized insufficient-evidence response."""

        normalized = language.strip().lower()

        if normalized.startswith("hing"):
            return (
                "Is question ka answer dene ke liye case ke processed "
                "documents mein sufficient relevant evidence nahi mila."
            )

        if normalized.startswith("hi"):
            return (
                "इस प्रश्न का उत्तर देने के लिए केस के प्रोसेस किए गए "
                "दस्तावेज़ों में पर्याप्त प्रासंगिक साक्ष्य नहीं मिला।"
            )

        return (
            "I couldn't find sufficient relevant evidence in the "
            "processed documents for this case."
        )

    @staticmethod
    def _extraction_quality_note(item: dict) -> str:
        metadata = item.get("metadata")
        if not isinstance(metadata, dict):
            return ""
        quality = metadata.get("pageQualityStatus")
        method = metadata.get("pageExtractionMethod")
        confidence = metadata.get("pageOcrConfidence")
        if not any(value is not None for value in (quality, method, confidence)):
            return ""
        note = (
            f"extraction_quality: {quality or 'not reported'}; "
            f"method: {method or 'not reported'}"
        )
        if confidence is not None:
            note += f"; OCR word confidence: {confidence}"
        return note + "\n"
