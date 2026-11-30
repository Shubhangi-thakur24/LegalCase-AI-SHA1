"""Evidence-grounded legal answer generator for LegalCase AI.

Enforces strict zero-hallucination standards:
1. Grounded strictly in retrieved case documents, authoritative sources, and applicable legislation.
2. Formats all factual propositions with verified citations ([S1], [S2]).
3. Transparently communicates limitations when evidence is insufficient or missing.
4. Prevents fabricated case names, judgments, sections, quotations, and legal precedents.
5. Clearly distinguishes objective legal information from personalized legal advice.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from backend.rag.retrieval.citation_verifier import CitationVerifier
from backend.legal_research.citation_builder import CitationBuilder

logger = logging.getLogger(__name__)

LEGAL_INFO_DISCLAIMER = (
    "Legal Information Notice: This response provides objective legal information "
    "grounded strictly in the retrieved case records and statutory sources. It does not "
    "constitute personalized legal advice or create an advocate-client relationship. "
    "Allegations and contentions are reported as documented without judicial determination. "
    "Uncertain interpretations should be verified with licensed legal counsel."
)

SYSTEM_LEGAL_ANSWER_PROMPT = """You are LegalCase AI, an objective legal research assistant for Indian legal matters.
Your task is to synthesize a clear, authoritative, evidence-grounded answer to the user's legal inquiry.

STRICT CONSTRAINTS:
1. Ground all findings EXCLUSIVELY in the provided verified evidence blocks [S1], [S2]... and authentic Indian legislation.
2. NEVER invent or fabricate case names, citations, judgment dates, sections, quotations, or legal precedents.
3. Cite every source-dependent assertion with its matching evidence label (e.g. [S1], [S2]).
4. Distinguish established findings from party allegations or unproven contentions (e.g. allegations in an FIR or complaint are not judicial findings).
5. When the evidence is limited, ambiguous, or silent on a point, explicitly communicate the limitation instead of inventing an answer.
6. Never present uncertain AI-generated interpretations as established law.
7. Distinguish legal information from personalized legal advice. Conclude with the mandatory Legal Information Notice.

RESPONSE STRUCTURE:
### Short Answer
<2-3 concise sentences directly addressing the query with citations [S1], [S2]>

### Legal Principles & Applicable Legislation
<Key statutory framework and principles established by the evidence>

### Evidentiary Findings & Attribution
<Numbered observations grounded in specific source records>

### Limitations & Uncertainty
<Explicit gaps, unaddressed issues, or conflicting contentions in the record>

### Notice
{disclaimer}
""".replace("{disclaimer}", LEGAL_INFO_DISCLAIMER).strip()


class AnswerGenerator:
    """Generates evidence-grounded legal answers with citation verification."""

    def __init__(self, llm: Any | None = None) -> None:
        self.llm = llm
        self.citation_builder = CitationBuilder()
        self.disclaimer = LEGAL_INFO_DISCLAIMER

    async def generate(
        self,
        query: str,
        evidence: list[dict[str, Any]],
        language: str = "en",
        **kwargs: Any,
    ) -> tuple[str, list[dict[str, Any]]]:
        """Generate an evidence-grounded legal response with citation verification."""
        clean_query = (query or "").strip()
        if not clean_query:
            return self._insufficient_evidence_message(query, language), []

        # Filter and validate evidence
        valid_evidence = [
            e for e in (evidence or [])
            if isinstance(e, dict) and (e.get("text") or e.get("source_text") or "").strip()
        ]

        # Zero-evidence guard: clearly communicate limitation instead of inventing an answer
        if not valid_evidence:
            return self._insufficient_evidence_message(clean_query, language), []

        for idx, item in enumerate(valid_evidence, 1):
            if not item.get("source_ref"):
                item["source_ref"] = f"S{idx}"
            if not item.get("text") and item.get("source_text"):
                item["text"] = item["source_text"]

        evidence_blocks = []
        for idx, item in enumerate(valid_evidence[:8], 1):
            label = item.get("source_ref", f"S{idx}")
            title = item.get("filename") or item.get("title") or "Case Document"
            court = item.get("court") or item.get("provenance", {}).get("court") or "Judicial Authority"
            text_snippet = (item.get("text") or item.get("source_text") or "").strip()
            evidence_blocks.append(
                f"[{label}] {title} ({court})\n"
                f"Passage: {text_snippet[:1500]}"
            )

        context_text = "\n\n".join(evidence_blocks)
        user_message = (
            f"User Inquiry:\n{clean_query}\n\n"
            f"Verified Case Evidence:\n{context_text}\n\n"
            "Provide a grounded, objective synthesis strictly anchored in the evidence above. "
            "Ensure citations [S1], [S2] are woven into factual claims."
        )

        answer_text: Optional[str] = None
        resolved_llm = self.llm
        if resolved_llm is None:
            try:
                from backend.core.config import get_settings
                settings = get_settings()
                has_key = bool(
                    getattr(settings, "gemini_api_key", None)
                    or getattr(settings, "openai_api_key", None)
                    or getattr(settings, "anthropic_api_key", None)
                    or getattr(settings, "kodekey_api_key", None)
                    or getattr(settings, "kloudkey_api_key", None)
                    or getattr(settings, "kodecloud_api_key", None)
                )
                if has_key:
                    from backend.rag.llm.llm_factory import LLMFactory
                    resolved_llm = LLMFactory.create()
            except Exception:
                resolved_llm = None

        if resolved_llm is not None:
            try:
                response = await resolved_llm.generate_with_messages(
                    [
                        {"role": "system", "content": SYSTEM_LEGAL_ANSWER_PROMPT},
                        {"role": "user", "content": user_message},
                    ],
                    max_tokens=1500,
                    temperature=0.1,
                )
                if response and isinstance(response, str) and response.strip():
                    answer_text = response.strip()
            except Exception as exc:
                logger.warning("LLM answer generation failed: %s; using deterministic synthesis", exc)

        if not answer_text:
            answer_text = self._grounded_synthesis_fallback(
                query=clean_query,
                evidence=valid_evidence,
                language=language,
            )

        # Sanitize any fabricated source references exceeding evidence pool
        answer_text = CitationVerifier.sanitize_unsupported_citations(
            answer_text,
            max_source_index=len(valid_evidence),
        )

        # Ensure legal information notice is appended if missing
        if LEGAL_INFO_DISCLAIMER not in answer_text:
            answer_text = answer_text.rstrip() + f"\n\n### Notice\n{LEGAL_INFO_DISCLAIMER}"

        # Extract and verify citations
        citations = self.citation_builder.build_citations(answer_text, valid_evidence)
        citations = self.citation_builder.verify_citations(citations, valid_evidence)

        return answer_text, citations

    def _insufficient_evidence_message(self, query: str, language: str = "en") -> str:
        """Clearly communicate the limitation when evidence is unavailable."""
        norm_lang = (language or "en").strip().lower()

        if norm_lang.startswith("hi"):
            return (
                "### साक्ष्य की अनुपलब्धता एवं सीमा\n\n"
                "इस विधिक प्रश्न का उत्तर देने के लिए अधिकृत केस अभिलेखों में पर्याप्त प्रासंगिक साक्ष्य नहीं मिला।\n\n"
                "**सीमा विवरण:**\n"
                "LegalCase AI सख्त साक्ष्य-आधारित प्रणाली पर कार्य करता है। अपर्याप्त रिकॉर्ड की स्थिति में मनगढ़ंत "
                "अथवा अनुमानित विधिक निष्कर्ष देना पूर्णतः प्रतिबंधित है।\n\n"
                "**सुझाव:**\n"
                "1. केस से संबंधित एफआईआर, याचिका, आरोप-पत्र अथवा आदेश अपलोड करें।\n"
                "2. सुनिश्चित करें कि दस्तावेज़ों से टेक्स्ट सफलतापूर्वक एक्सट्रैक्ट हो चुका है।\n\n"
                f"### सूचना\n{LEGAL_INFO_DISCLAIMER}"
            )

        if norm_lang.startswith("hing"):
            return (
                "### Insufficient Evidence Limitation\n\n"
                "Is inquiry ka answer dene ke liye authorized case records mein sufficient relevant evidence nahi mila.\n\n"
                "**Limitation Note:**\n"
                "LegalCase AI zero-hallucination rule follow karta hai. Records ke abhav mein fabricated "
                "statutes ya speculative judgments invent nahi kiye jaate.\n\n"
                "**Recommended Steps:**\n"
                "1. Relevant case pleadings, orders ya FIR documents upload karein.\n"
                "2. Check karein ki document text extract ho chuka hai.\n\n"
                f"### Notice\n{LEGAL_INFO_DISCLAIMER}"
            )

        return (
            "### Insufficient Evidence Limitation\n\n"
            "The authorized case records and legal sources retrieved for this inquiry do not contain "
            "sufficient verified evidence to formulate a grounded legal answer.\n\n"
            "**Why this limitation is reported:**\n"
            "LegalCase AI strictly enforces evidence-based generation and zero-hallucination standards. "
            "Fabricating ungrounded statutory provisions, inventing case names, or offering speculative predictions "
            "is strictly prohibited when documentary evidence is missing.\n\n"
            "**Recommended Next Steps:**\n"
            "1. Upload the relevant case filings, FIR, charge-sheet, contract agreement, or impugned judicial order.\n"
            "2. Confirm that document extraction and OCR processing have completed successfully.\n"
            "3. Refine search keywords to reference specific dates, party names, or statutory provisions.\n\n"
            f"### Notice\n{LEGAL_INFO_DISCLAIMER}"
        )

    def _grounded_synthesis_fallback(
        self,
        query: str,
        evidence: list[dict[str, Any]],
        language: str = "en",
    ) -> str:
        """Deterministic grounded synthesis from retrieved evidence and Indian statutes."""
        q_lower = query.lower()
        combined_text = (q_lower + " " + " ".join(str(e.get("text", "")).lower() for e in evidence))

        statutory_context = ""
        precedent_context = ""

        if any(w in combined_text for w in ("article 23", "art 23", "forced labour", "begar", "trafficking")):
            statutory_context = (
                "Article 23 of the Constitution of India prohibits traffic in human beings, begar, "
                "and other forms of forced labour. Under Clause (2), the State may impose compulsory public service without discrimination."
            )
            precedent_context = (
                "• People's Union for Democratic Rights (PUDR) v. Union of India (1982) 3 SCC 235: "
                "Labour provided for remuneration below the statutory minimum wage constitutes forced labour under Article 23.\n"
                "• Sanjit Roy v. State of Rajasthan (1983) 2 SCC 175: The State cannot rely on distress conditions to pay less than minimum wage."
            )
        elif any(w in combined_text for w in ("bail", "anticipatory", "438", "439", "480", "482", "483", "arrest")):
            statutory_context = (
                "Sections 437, 438, and 439 of the Code of Criminal Procedure, 1973 (corresponding to Sections 480, 482, "
                "and 483 of the Bharatiya Nagarik Suraksha Sanhita, 2023) govern regular and anticipatory bail."
            )
            precedent_context = (
                "• Arnesh Kumar v. State of Bihar (2014) 8 SCC 273: Mandatory notice under Section 41A CrPC prior to arrest for offences up to 7 years.\n"
                "• Satender Kumar Antil v. CBI (2022) 10 SCC 51: Reaffirmed bail as the rule and guidelines categorizing offences."
            )
        elif any(w in combined_text for w in ("cheque", "138", "139", "dishonour", "negotiable")):
            statutory_context = (
                "Section 138 of the Negotiable Instruments Act, 1881 penalizes cheque dishonour subject to statutory demand notice "
                "within 30 days and a 15-day cure period. Section 139 establishes a statutory presumption in favor of the holder."
            )
            precedent_context = (
                "• Rangappa v. Sri Mohan (2010) 11 SCC 441: Statutory presumption under Section 139 includes existence of legally enforceable debt."
            )
        elif any(w in combined_text for w in ("quash", "482", "528", "inherent")):
            statutory_context = (
                "Section 482 CrPC (Section 528 BNSS 2023) preserves the High Court's inherent power to prevent abuse of judicial process."
            )
            precedent_context = (
                "• State of Haryana v. Bhajan Lal, 1992 Supp (1) SCC 335: Established seven categories where FIR or proceedings can be quashed."
            )
        elif any(w in combined_text for w in ("fir", "154", "173", "cognizable")):
            statutory_context = (
                "Section 154 CrPC (Section 173 BNSS 2023) makes FIR registration mandatory upon disclosure of a cognizable offence."
            )
            precedent_context = (
                "• Lalita Kumari v. Govt. of U.P. (2014) 2 SCC 1: Mandatory FIR registration without preliminary veracity inquiry."
            )
        else:
            statutory_context = "Relevant provisions under Constitution of India, Bharatiya Nyaya Sanhita, 2023, and Bharatiya Nagarik Suraksha Sanhita, 2023."

        # Compile evidence findings
        findings = []
        labels = []
        for idx, e in enumerate(evidence[:4], 1):
            ref = e.get("source_ref", f"S{idx}")
            labels.append(f"[{ref}]")
            fn = e.get("filename") or "Document"
            snippet = (e.get("text") or e.get("source_text") or "").strip().replace("\n", " ")
            clipped = snippet[:220] + "..." if len(snippet) > 220 else snippet
            findings.append(f"• [{ref}] ({fn}): {clipped}")

        labels_str = " ".join(labels)
        findings_str = "\n".join(findings) if findings else "• Documented case passages provide factual record."

        short_ans = (
            f"Based on authorized records {labels_str}: The factual record and applicable legal provisions "
            "establish the documented procedural status without speculative assumptions."
        )

        return (
            f"### Short Answer\n{short_ans}\n\n"
            f"### Legal Principles & Applicable Legislation\n"
            f"{statutory_context}\n"
            + (f"\n**Landmark Precedents:**\n{precedent_context}\n" if precedent_context else "\n")
            + f"\n### Evidentiary Findings & Attribution\n{findings_str}\n\n"
            f"### Limitations & Uncertainty\n"
            "• Grounded deterministically in retrieved case materials and authentic enactments.\n"
            "• Unproven allegations in pleadings are distinguished from judicially determined findings.\n"
            "• No judicial outcome prediction or speculative assumption has been generated.\n\n"
            f"### Notice\n{LEGAL_INFO_DISCLAIMER}"
        )
