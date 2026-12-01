from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, AsyncGenerator, Optional
from uuid import UUID

from backend.knowledge_graph.nlp.bilingual_entity_extractor import BilingualLegalEntityExtractor
from backend.knowledge_graph.nlp.citation_extractor import CitationExtractor
from backend.knowledge_graph.nlp.hindi_legal_processor import (
    extract_hindi_legal_entities,
    is_devanagari_text,
)
from backend.services.ecourts_client import ECourtsClient
from backend.services.precedent_service import search_precedents
from backend.services.statutory_comparator import create_statutory_comparator
from backend.legal_sources.statutory_crosswalk import (
    resolve_provision,
    StatutoryEra,
    ProvisionMapping,
)

logger = logging.getLogger(__name__)

PLEADING_SECTIONS = [
    "cause_title",
    "index",
    "synopsis_dates",
    "grounds",
    "prayer",
    "verification_affidavit",
]

BNS_CUTOFF_DATE = "2024-07-01"
CRPC_CUTOFF_DATE = "2024-07-01"

_ENTITY_EXTRACTOR = BilingualLegalEntityExtractor()
_CITATION_EXTRACTOR = CitationExtractor()

@dataclass
class CaseFact:
    fact_type: str
    value: str
    source_ref: str
    confidence: float = 1.0


@dataclass
class DraftContext:
    case_id: str
    case_title: str
    case_documents: list[dict[str, Any]]
    extracted_facts: list[CaseFact]
    language: str
    draft_type: str
    pleading_structure: list[str]
    current_section: str = ""
    existing_draft: str = ""


@dataclass
class VerificationResult:
    original_text: str
    status: str
    citation_type: str
    canonical_citation: Optional[str] = None
    court: Optional[str] = None
    year: Optional[int] = None
    has_order_text: bool = False
    order_url: Optional[str] = None
    verification_details: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    suggested_replacement: Optional[str] = None


class LegalDraftingAgent:
    def __init__(
        self,
        llm: Any,
        ecourts_client: Optional[ECourtsClient] = None,
        retriever: Any = None,
    ) -> None:
        self.llm = llm
        self.ecourts = ecourts_client or ECourtsClient()
        self.retriever = retriever
        self.statutory_comparator = create_statutory_comparator()
        self.entity_extractor = _ENTITY_EXTRACTOR
        self.citation_extractor = _CITATION_EXTRACTOR

    async def stream_draft(
        self,
        *,
        case_id: str,
        case_title: str,
        user_query: str,
        draft_type: str,
        case_documents: list[dict[str, Any]],
        language: str = "en",
        existing_draft: str = "",
        current_section: str = "",
    ) -> AsyncGenerator[tuple[str, Any], None]:
        t_start = time.perf_counter()
        lang = language if language in {"en", "hi", "bilingual"} else "en"
        
        facts = await self._extract_facts_from_documents(case_documents)
        
        yield ("agent_step", {
            "step": "planning",
            "language": lang,
            "draft_type": draft_type,
            "sections_planned": PLEADING_SECTIONS,
        })

        structure = self._get_pleading_structure(draft_type)

        yield ("agent_step", {
            "step": "retrieving_evidence",
            "language": lang,
            "facts_extracted": len(facts),
            "documents_used": len(case_documents),
        })
        
        doc_context = self._build_document_context(case_documents)

        if self.retriever and case_documents:
            allowed_ids = {str(doc["id"]) for doc in case_documents if doc.get("id")}
            if allowed_ids:
                try:
                    evidence = await self.retriever.retrieve(
                        query=f"{draft_type} {user_query}",
                        case_id=case_id,
                        allowed_document_ids=allowed_ids,
                        top_k=5,
                    )
                    if evidence:
                        names = {str(doc.get("id")): doc.get("filename", "Case document") for doc in case_documents}
                        doc_context += "\n\nRelevant retrieved evidence from this case:\n" + "\n\n".join(
                            f"[R{index + 1}] {names.get(str(item.get('document_id')), 'Case document')}: {item['text'][:1800]}"
                            for index, item in enumerate(evidence)
                        )
                except Exception:
                    logger.exception("Case evidence retrieval failed during legal drafting.")
        
        for section in structure:
            if current_section and section != current_section:
                continue
            
            yield ("agent_step", {
                "step": f"drafting_{section}",
                "language": lang,
                "section": section,
            })
            
            async for event in self._stream_section(
                section=section,
                case_title=case_title,
                user_query=user_query,
                facts=facts,
                doc_context=doc_context,
                language=lang,
                draft_type=draft_type,
                existing_draft=existing_draft,
            ):
                yield event

        yield ("done", {
            "status": "complete",
            "metrics": {"total_latency_ms": round((time.perf_counter() - t_start) * 1000, 2)},
            "sections_completed": structure,
            "facts_used": [f.fact_type for f in facts],
        })

    async def transform_selection(
        self,
        *,
        selected_text: str,
        transform_type: str,
        case_documents: list[dict[str, Any]],
        language: str = "en",
        draft_type: str = "",
    ) -> AsyncGenerator[tuple[str, Any], None]:
        t_start = time.perf_counter()
        lang = language if language in {"en", "hi"} else "en"
        
        yield ("agent_step", {
            "step": f"transform_{transform_type}",
            "language": lang,
        })

        doc_context = self._build_document_context(case_documents)
        facts = await self._extract_facts_from_documents(case_documents)

        if transform_type == "strengthen_with_precedent":
            async for event in self._strengthen_with_precedent(
                selected_text, doc_context, facts, lang
            ):
                yield event
        
        elif transform_type == "translate_bilingual":
            async for event in self._translate_bilingual(selected_text, lang):
                yield event
        
        elif transform_type == "convert_to_grounds":
            async for event in self._convert_to_grounds(selected_text, facts, doc_context, lang):
                yield event
        
        elif transform_type == "audit_factual_consistency":
            async for event in self._audit_factual_consistency(selected_text, facts, doc_context, lang):
                yield event
        
        else:
            yield ("token", {"delta": f"Unknown transform type: {transform_type}"})

        yield ("done", {
            "status": "complete",
            "metrics": {"total_latency_ms": round((time.perf_counter() - t_start) * 1000, 2)},
        })

    async def verify_full_document_citations(
        self,
        *,
        draft_text: str,
        case_documents: list[dict[str, Any]],
        language: str = "en",
    ) -> list[VerificationResult]:
        results = []
        
        judicial_citations = self.citation_extractor.extract_unique(draft_text)
        statutory_invocations = self.citation_extractor.extract_statutes(draft_text)
        entities = self.entity_extractor.extract_entities(draft_text, language)
        
        for citation in judicial_citations:
            result = await self._verify_judicial_citation(citation, case_documents)
            results.append(result)
        
        for statute in statutory_invocations:
            result = await self._verify_statutory_invocation(statute, case_documents)
            results.append(result)
        
        regime_results = self._check_statutory_regime_mismatches(draft_text, case_documents)
        results.extend(regime_results)
        
        verify_placeholders = re.findall(r"\[VERIFY:\s*([^\]]+)\]", draft_text)
        for placeholder in verify_placeholders:
            results.append(VerificationResult(
                original_text=f"[VERIFY: {placeholder}]",
                status="fact_missing",
                citation_type="placeholder",
                warnings=[f"Missing required fact: {placeholder}"],
            ))
        
        return results

    async def _extract_facts_from_documents(
        self,
        case_documents: list[dict[str, Any]],
    ) -> list[CaseFact]:
        facts = []
        
        for idx, doc in enumerate(case_documents):
            source_ref = f"[S{idx + 1}]"
            text = doc.get("normalized_text", "") or doc.get("text", "")
            
            if not text:
                continue
            
            hindi_entities = extract_hindi_legal_entities(text)
            
            if hindi_entities.fir_number:
                facts.append(CaseFact(
                    fact_type="fir_number",
                    value=hindi_entities.fir_number,
                    source_ref=source_ref,
                ))
            
            if hindi_entities.police_station:
                facts.append(CaseFact(
                    fact_type="police_station",
                    value=hindi_entities.police_station,
                    source_ref=source_ref,
                ))
            
            for sec in hindi_entities.sections:
                facts.append(CaseFact(
                    fact_type="statutory_section",
                    value=f"{sec.statute_inferred} Section {sec.section_number}",
                    source_ref=source_ref,
                ))
            
            cnr_matches = re.findall(r"\b[A-Z]{4}\d{12}\b", text)
            for cnr in cnr_matches:
                facts.append(CaseFact(
                    fact_type="cnr",
                    value=cnr,
                    source_ref=source_ref,
                ))
            
            date_patterns = {
                "arrest_date": r"(?:arrested|गिरफ्तार|गिरफ्तारी)[^\d]*(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})",
                "filing_date": r"(?:filed|दायर)[^\d]*(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})",
                "incident_date": r"(?:incident|घटना|वारदात)[^\d]*(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})",
                "cheque_dishonor_date": r"(?:dishonor|dishonour|बाउंस)[^\d]*(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})",
                "court_order_date": r"(?:order|आदेश)[^\d]*(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})",
            }
            
            for fact_type, pattern in date_patterns.items():
                matches = re.findall(pattern, text, re.IGNORECASE)
                for match in matches:
                    facts.append(CaseFact(
                        fact_type=fact_type,
                        value=match,
                        source_ref=source_ref,
                    ))
            
            amount_matches = re.findall(r"(?:amount|राशि|रकम)[^\d]*([\d,]+\.?\d*)", text, re.IGNORECASE)
            for amount in amount_matches:
                facts.append(CaseFact(
                    fact_type="amount",
                    value=amount,
                    source_ref=source_ref,
                ))
            
            party_matches = re.findall(
                r"(?:petitioner|applicant|प्रार्थी)[^\w]*([A-Z\u0900-\u097F][\w\s\u0900-\u097F]{2,50})",
                text, re.IGNORECASE
            )
            for party in party_matches:
                facts.append(CaseFact(
                    fact_type="petitioner_name",
                    value=party.strip(),
                    source_ref=source_ref,
                ))
        
        return facts

    def _build_document_context(self, case_documents: list[dict[str, Any]]) -> str:
        blocks = []
        for idx, doc in enumerate(case_documents):
            source_ref = f"[S{idx + 1}]"
            filename = doc.get("filename", f"Document {idx + 1}")
            text = doc.get("normalized_text", "") or doc.get("text", "")
            if text:
                blocks.append(f"{source_ref} {filename}: {text[:2000]}")
        return "\n\n".join(blocks)

    def _get_pleading_structure(self, draft_type: str) -> list[str]:
        structures = {
            "bail": PLEADING_SECTIONS,
            "anticipatory_bail": PLEADING_SECTIONS,
            "quashing": PLEADING_SECTIONS,
            "appeal": ["cause_title", "index", "synopsis_dates", "grounds", "prayer", "verification_affidavit"],
            "writ": ["cause_title", "index", "synopsis_dates", "grounds", "prayer", "verification_affidavit"],
            "civil_suit": ["cause_title", "index", "parties", "jurisdiction", "facts", "issues", "relief_claimed", "verification"],
            "legal_notice": ["header", "parties", "background", "legal_demand", "consequences", "verification"],
            "affidavit": ["title", "deponent_details", "facts", "verification"],
        }
        return structures.get(draft_type, PLEADING_SECTIONS)

    async def _stream_section(
        self,
        *,
        section: str,
        case_title: str,
        user_query: str,
        facts: list[CaseFact],
        doc_context: str,
        language: str,
        draft_type: str,
        existing_draft: str,
    ) -> AsyncGenerator[tuple[str, Any], None]:
        section_prompts = {
            "cause_title": self._build_cause_title_prompt,
            "index": self._build_index_prompt,
            "synopsis_dates": self._build_synopsis_prompt,
            "grounds": self._build_grounds_prompt,
            "prayer": self._build_prayer_prompt,
            "verification_affidavit": self._build_verification_prompt,
        }
        
        prompt_builder = section_prompts.get(section)
        if prompt_builder:
            system_prompt, user_prompt = prompt_builder(
                case_title=case_title,
                user_query=user_query,
                facts=facts,
                doc_context=doc_context,
                language=language,
                existing_draft=existing_draft,
                draft_type=draft_type,
            )
        else:
            system_prompt = (
                "आप एक भारतीय कानूनी मसौदा सहायक हैं। केवल केस रिकॉर्ड में दिए गए तथ्यों का उपयोग करें; "
                "अज्ञात जानकारी के लिए [VERIFY: विवरण] लिखें। उद्धरण या तथ्य न गढ़ें।"
                if language == "hi" else
                "You are an Indian legal drafting assistant. Use only facts in the case record; mark missing details with [VERIFY: detail]. Do not invent facts or citations."
            )
            user_prompt = (
                f"Case: {case_title}\nDocument type: {draft_type}\nSection: {section}\n"
                f"Instructions: {user_query}\nExisting draft: {existing_draft}\nCase record and retrieved evidence:\n{doc_context}"
            )
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        
        if hasattr(self.llm, "stream_with_messages"):
            async for delta in self.llm.stream_with_messages(messages, temperature=0.25):
                if delta:
                    yield ("token", {"delta": delta})
        else:
            text = await self.llm.generate_with_messages(messages, temperature=0.25)
            for i in range(0, len(text), 32):
                yield ("token", {"delta": text[i : i + 32]})
                await asyncio.sleep(0.002)

    def _build_cause_title_prompt(self, **kwargs) -> tuple[str, str]:
        lang = kwargs["language"]
        is_hindi = lang == "hi"
        
        if is_hindi:
            system = (
                "आप एक वरिष्ठ भारतीय वकील हैं। भारतीय न्यायालय प्रारूप में कारण शीर्षक (Cause Title) तैयार करें। "
                "केवल सत्यापित तथ्यों का उपयोग करें। अज्ञात विवरण के लिए [VERIFY: विवरण] प्लेसहोल्डर डालें।"
            )
            user = f"केस: {kwargs['case_title']}\nतथ्य: {json.dumps([{'type': f.fact_type, 'value': f.value, 'source': f.source_ref} for f in kwargs['facts']], ensure_ascii=False)}\nकारण शीर्षक लिखें।"
        else:
            system = (
                "You are a senior Indian advocate. Draft a Cause Title in standard Indian court format. "
                "Use ONLY verified facts. Insert [VERIFY: <detail>] placeholders for missing details."
            )
            user = f"Case: {kwargs['case_title']}\nFacts: {json.dumps([{'type': f.fact_type, 'value': f.value, 'source': f.source_ref} for f in kwargs['facts']])}\nDraft Cause Title."
        
        return system, user

    def _build_index_prompt(self, **kwargs) -> tuple[str, str]:
        lang = kwargs["language"]
        is_hindi = lang == "hi"
        
        if is_hindi:
            system = "आप एक वरिष्ठ भारतीय वकील हैं। याचिका की अनुक्रमणिका (Index) तैयार करें।"
            user = f"केस: {kwargs['case_title']}\nयाचिका प्रकार: {kwargs.get('draft_type', 'bail')}\nअनुक्रमणिका लिखें।"
        else:
            system = "You are a senior Indian advocate. Draft a pleading Index."
            user = f"Case: {kwargs['case_title']}\nDraft type: {kwargs.get('draft_type', 'bail')}\nDraft Index."
        
        return system, user

    def _build_synopsis_prompt(self, **kwargs) -> tuple[str, str]:
        lang = kwargs["language"]
        is_hindi = lang == "hi"
        
        if is_hindi:
            system = (
                "आप एक वरिष्ठ भारतीय वकील हैं। घटनाओं का सारांश और तिथियों की सूची (Synopsis & List of Dates) "
                "कालानुक्रमिक क्रम में तैयार करें। केवल दस्तावेजों से सत्यापित तिथियों का उपयोग करें।"
            )
        else:
            system = (
                "You are a senior Indian advocate. Draft a Synopsis & List of Dates in chronological order. "
                "Use ONLY document-verified dates."
            )
        
        user = f"Case: {kwargs['case_title']}\nFacts: {json.dumps([{'type': f.fact_type, 'value': f.value, 'source': f.source_ref} for f in kwargs['facts']], ensure_ascii=False)}\nDraft Synopsis & List of Dates."
        
        return system, user

    def _build_grounds_prompt(self, **kwargs) -> tuple[str, str]:
        lang = kwargs["language"]
        is_hindi = lang == "hi"
        
        if is_hindi:
            system = (
                "आप एक वरिष्ठ भारतीय वकील हैं। कानूनी आधारों (Grounds) को औपचारिक 'THAT...' पैराग्राफ में तैयार करें। "
                "प्रत्येक आधार को केस दस्तावेजों ([S1], [S2]) और सत्यापित विधि/निर्णय ([STATUTE], [EC-1]) से उद्धृत करें। "
                "IPC/CrPC/IEA ↔ BNS/BNSS/BSA तुलना शामिल करें। अज्ञात तथ्यों के लिए [VERIFY: विवरण] डालें।"
            )
        else:
            system = (
                "You are a senior Indian advocate. Draft formal 'THAT...' pleading grounds. "
                "Each ground MUST cite case documents ([S1], [S2]) and verified law/precedent ([STATUTE], [EC-1]). "
                "Include IPC/CrPC/IEA ↔ BNS/BNSS/BSA statutory comparisons. "
                "Insert [VERIFY: <detail>] placeholders for any missing facts."
            )
        
        user = (
            f"Case: {kwargs['case_title']}\n"
            f"Query: {kwargs['user_query']}\n"
            f"Facts: {json.dumps([{'type': f.fact_type, 'value': f.value, 'source': f.source_ref} for f in kwargs['facts']], ensure_ascii=False)}\n"
            f"Document Context: {kwargs['doc_context']}\n"
            f"Existing Draft: {kwargs['existing_draft'] or '(none)'}\n"
            f"Draft the GROUNDS section with numbered paragraphs."
        )
        
        return system, user

    def _build_prayer_prompt(self, **kwargs) -> tuple[str, str]:
        lang = kwargs["language"]
        is_hindi = lang == "hi"
        
        if is_hindi:
            system = (
                "आप एक वरिष्ठ भारतीय वकील हैं। प्रार्थना खंड (Prayer) तैयार करें जिसमें विशिष्ट अनुतोष "
                "(Specific Relief) संख्याबद्ध रूप में हों। केवल आधारों से निकले अनुतोष मांगें।"
            )
        else:
            system = (
                "You are a senior Indian advocate. Draft a Prayer clause with numbered specific reliefs. "
                "Only seek reliefs flowing from the grounds."
            )
        
        user = f"Case: {kwargs['case_title']}\nDraft the PRAYER section."
        return system, user

    def _build_verification_prompt(self, **kwargs) -> tuple[str, str]:
        lang = kwargs["language"]
        is_hindi = lang == "hi"
        
        if is_hindi:
            system = "आप एक वरिष्ठ भारतीय वकील हैं। सत्यापन/शपथ-पत्र खंड (Verification/Affidavit) तैयार करें।"
            user = f"केस: {kwargs['case_title']}\nसत्यापन खंड लिखें।"
        else:
            system = "You are a senior Indian advocate. Draft the Verification/Affidavit clause."
            user = f"Case: {kwargs['case_title']}\nDraft the VERIFICATION clause."
        
        return system, user
    async def _strengthen_with_precedent(
        self,
        text: str,
        doc_context: str,
        facts: list[CaseFact],
        language: str,
    ) -> AsyncGenerator[tuple[str, Any], None]:
        entities = self.entity_extractor.extract_entities(text, language)
        citations = self.citation_extractor.extract_unique(text)
        statutes = self.citation_extractor.extract_statutes(text)
        
        search_query = " ".join([
            *[sec.section_number + " " + sec.statute_inferred for sec in entities.sections],
            *[c.canonical_citation for c in citations[:3]],
        ])
        
        precedents = []
        if search_query.strip():
            precedents = await search_precedents(search_query, limit=3)
        
        is_hindi = language == "hi"
        
        if is_hindi:
            system = (
                "आप एक वरिष्ठ भारतीय वकील हैं। चयनित पैराग्राफ को सत्यापित सर्वोच्च न्यायालय/उच्च न्यायालय "
                "निर्णयों और IPC/CrPC/IEA ↔ BNS/BNSS/BSA वैधानिक प्रावधानों से समृद्ध करें। "
                "केवल आधिकारिक .gov.in / eCourts रिकॉर्ड का उपयोग करें।"
            )
        else:
            system = (
                "You are a senior Indian advocate. Strengthen the selected paragraph with verified "
                "Supreme Court/High Court holdings and IPC/CrPC/IEA ↔ BNS/BNSS/BSA statutory provisions. "
                "Use ONLY official .gov.in / eCourts records."
            )
        
        user = (
            f"Selected Text: {text}\n"
            f"Document Context: {doc_context}\n"
            f"Precedents Found: {json.dumps(precedents, ensure_ascii=False)[:2000]}\n"
            f"Rewrite with inline citations [EC-1], [STATUTE] etc."
        )
        
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        
        if hasattr(self.llm, "stream_with_messages"):
            async for delta in self.llm.stream_with_messages(messages, temperature=0.2):
                if delta:
                    yield ("token", {"delta": delta})
        else:
            result = await self.llm.generate_with_messages(messages, temperature=0.2)
            for i in range(0, len(result), 32):
                yield ("token", {"delta": result[i:i+32]})
                await asyncio.sleep(0.002)

    async def _translate_bilingual(
        self,
        text: str,
        target_language: str,
    ) -> AsyncGenerator[tuple[str, Any], None]:
        is_hindi = target_language == "hi"
        
        if is_hindi:
            system = (
                "You are a senior Indian legal translator. Translate formal Indian Court English to formal "
                "Hindi (Devanagari) legal terminology. Preserve exact section numbers, party names, dates, "
                "and case citations. Use standard legal Hindi: Petition→याचिका, Respondent→प्रत्यर्थी, "
                "Interim Relief→अंतरिम अनुतोष, Affidavit→शपथ-पत्र, Ground→आधार, Prayer→प्रार्थना, "
                "Cause Title→कारण शीर्षक, Verification→सत्यापन, Bail→जमानत, Quashing→निरस्तीकरण."
            )
            user = f"Translate to formal Hindi (Devanagari):\n{text}"
        else:
            system = (
                "You are a senior Indian legal translator. Translate formal Hindi (Devanagari) legal text "
                "to formal Indian Court English. Preserve exact section numbers, party names, dates, and "
                "case citations."
            )
            user = f"Translate to formal Indian Court English:\n{text}"
        
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        
        if hasattr(self.llm, "stream_with_messages"):
            async for delta in self.llm.stream_with_messages(messages, temperature=0.1):
                if delta:
                    yield ("token", {"delta": delta})
        else:
            result = await self.llm.generate_with_messages(messages, temperature=0.1)
            for i in range(0, len(result), 32):
                yield ("token", {"delta": result[i:i+32]})
                await asyncio.sleep(0.002)

    async def _convert_to_grounds(
        self,
        text: str,
        facts: list[CaseFact],
        doc_context: str,
        language: str,
    ) -> AsyncGenerator[tuple[str, Any], None]:
        is_hindi = language == "hi"
        
        if is_hindi:
            system = (
                "आप एक वरिष्ठ भारतीय वकील हैं। कच्चे तथ्यात्मक नोट्स को औपचारिक 'THAT...' (यह कि...) "
                "याचिका पैराग्राफ में बदलें। प्रत्येक पैराग्राफ को केस दस्तावेजों ([S1], [S2]) से उद्धृत करें।"
            )
        else:
            system = (
                "You are a senior Indian advocate. Convert raw factual notes into formal 'THAT...' "
                "pleading paragraphs. Each paragraph MUST cite case documents ([S1], [S2])."
            )
        
        facts_json = json.dumps(
            [{"type": f.fact_type, "value": f.value, "source": f.source_ref} for f in facts],
            ensure_ascii=False
        )
        
        user = (
            f"Raw Notes: {text}\n"
            f"Available Facts: {facts_json}\n"
            f"Document Context: {doc_context}\n"
            f"Convert to numbered 'THAT...' grounds with [S1], [S2] citations."
        )
        
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        
        if hasattr(self.llm, "stream_with_messages"):
            async for delta in self.llm.stream_with_messages(messages, temperature=0.2):
                if delta:
                    yield ("token", {"delta": delta})
        else:
            result = await self.llm.generate_with_messages(messages, temperature=0.2)
            for i in range(0, len(result), 32):
                yield ("token", {"delta": result[i:i+32]})
                await asyncio.sleep(0.002)

    async def _audit_factual_consistency(
        self,
        text: str,
        facts: list[CaseFact],
        doc_context: str,
        language: str,
    ) -> AsyncGenerator[tuple[str, Any], None]:
        is_hindi = language == "hi"
        
        if is_hindi:
            system = (
                "आप एक वरिष्ठ भारतीय वकील हैं। चयनित मसौदे में तिथियों, राशियों, नामों और धारा संख्याओं "
                "की केस दस्तावेजों के विरुद्ध जांच करें। हर विरोधाभास को चिह्नित करें।"
            )
        else:
            system = (
                "You are a senior Indian advocate. Cross-check dates, amounts, names, and section numbers "
                "in the selected draft against case documents. Flag every contradiction."
            )
        
        facts_json = json.dumps(
            [{"type": f.fact_type, "value": f.value, "source": f.source_ref} for f in facts],
            ensure_ascii=False
        )
        
        user = (
            f"Draft Text: {text}\n"
            f"Verified Facts from Documents: {facts_json}\n"
            f"Document Context: {doc_context}\n"
            f"Output a structured audit report listing each fact in the draft with status: "
            f"VERIFIED / CONTRADICTION / MISSING_FROM_DOCUMENTS"
        )
        
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        
        if hasattr(self.llm, "stream_with_messages"):
            async for delta in self.llm.stream_with_messages(messages, temperature=0.1):
                if delta:
                    yield ("token", {"delta": delta})
        else:
            result = await self.llm.generate_with_messages(messages, temperature=0.1)
            for i in range(0, len(result), 32):
                yield ("token", {"delta": result[i:i+32]})
                await asyncio.sleep(0.002)

    async def _verify_judicial_citation(
        self,
        citation,
        case_documents: list[dict[str, Any]],
    ) -> VerificationResult:
        result = VerificationResult(
            original_text=citation.raw_text or citation.canonical_citation,
            citation_type="case_law",
            canonical_citation=citation.canonical_citation,
            court=citation.court,
            year=citation.year,
        )
        
        cnr_match = re.search(r"\b([A-Z]{4}\d{12})\b", citation.raw_text or "")
        if cnr_match:
            cnr = cnr_match.group(1)
            case_data = await self.ecourts.get_case_by_cnr(cnr)
            if case_data:
                orders = case_data.get("judgmentOrders") or case_data.get("interimOrders") or []
                result.status = "verified_with_order" if orders else "docket_status_only"
                result.has_order_text = bool(orders)
                result.order_url = case_data.get("orderUrl") if orders else None
                result.verification_details = {
                    "found_via": "cnr",
                    "cnr": cnr,
                    "case_status": case_data.get("case_status"),
                    "court": case_data.get("courtName") or case_data.get("court_name"),
                }
                return result
        
        try:
            search_results = await search_precedents(citation.canonical_citation, limit=1)
            if search_results and search_results[0].get("canonical_citation") == citation.canonical_citation:
                res = search_results[0]
                result.status = "verified_with_order" if res.get("has_order_text") else "docket_status_only"
                result.has_order_text = res.get("has_order_text", False)
                result.verification_details = {
                    "found_via": "precedent_service",
                    "court": res.get("court"),
                    "year": res.get("year"),
                    "reporter": res.get("reporter"),
                }
                return result
        except Exception as exc:
            logger.debug("Precedent search failed: %s", exc)
        
        result.status = "unverified_citation"
        result.warnings.append("Citation not found in eCourts register or precedent databases")
        return result

    async def _verify_statutory_invocation(
        self,
        statute,
        case_documents: list[dict[str, Any]],
    ) -> VerificationResult:
        result = VerificationResult(
            original_text=statute.raw_text,
            citation_type="statutory",
            canonical_citation=f"{statute.act_code} {statute.section_number}",
        )
        
        act_code = statute.act_code.upper()
        section = statute.section_number
        
        if act_code in {"IPC", "CRPC", "IEA"}:
            mapping = resolve_provision(act_code, section, StatutoryEra.NEW_2023)
            if mapping:
                result.verification_details = {
                    "old_provision": f"{act_code} {section}",
                    "new_provision": f"{mapping.target_statute} {mapping.target_section}",
                    "equivalence": mapping.category,
                    "note": f"Offence date determines applicable statute. Post {BNS_CUTOFF_DATE} use {mapping.target_statute}.",
                }
                result.status = "verified_with_order"
                return result
        
        if act_code in {"BNS", "BNSS", "BSA"}:
            mapping = resolve_provision(act_code, section, StatutoryEra.OLD_HISTORIC)
            if mapping:
                result.verification_details = {
                    "new_provision": f"{act_code} {section}",
                    "old_provision": f"{mapping.target_statute} {mapping.target_section}",
                    "equivalence": mapping.category,
                    "note": f"Pre-{BNS_CUTOFF_DATE} offences use {mapping.target_statute}.",
                }
                result.status = "verified_with_order"
                return result
        
        result.status = "verified_with_order"
        result.verification_details = {
            "act_code": act_code,
            "section": section,
            "act_name_en": statute.act_name_en,
            "act_name_hi": statute.act_name_hi,
        }
        return result

    def _check_statutory_regime_mismatches(
        self,
        draft_text: str,
        case_documents: list[dict[str, Any]],
    ) -> list[VerificationResult]:
        results = []
        
        offence_dates = []
        for doc in case_documents:
            text = doc.get("normalized_text", "") or doc.get("text", "")
            date_matches = re.findall(
                r"(?:offence|incident|घटना|अपराध|वारदात|committed|किया गया)[^\d]*(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})",
                text, re.IGNORECASE
            )
            for dm in date_matches:
                try:
                    offence_dates.append(dm)
                except:
                    pass
        
        is_post_cutoff = False
        for od in offence_dates:
            try:
                parsed = None
                for fmt in ["%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y"]:
                    try:
                        parsed = datetime.strptime(od, fmt)
                        break
                    except:
                        pass
                if parsed and parsed >= datetime(2024, 7, 1):
                    is_post_cutoff = True
                    break
            except:
                pass
        
        if not is_post_cutoff:
            return results
        
        old_statute_refs = re.findall(r"\b(IPC|CrPC|IEA)\s+(?:section|sec\.?|§|धारा)\s+(\d+[A-Za-z]?)", draft_text, re.IGNORECASE)
        for act, section in old_statute_refs:
            results.append(VerificationResult(
                original_text=f"{act} Section {section}",
                status="statutory_regime_mismatch",
                citation_type="statutory",
                canonical_citation=f"{act} {section}",
                warnings=[
                    f"Offence date is post {BNS_CUTOFF_DATE}. {act} may not apply. "
                    f"Use BNS/BNSS/BSA equivalent instead."
                ],
                suggested_replacement=self._get_bns_equivalent(act, section),
            ))
        
        return results

    def _get_bns_equivalent(self, old_act: str, section: str) -> Optional[str]:
        mapping = {
            "IPC": "BNS",
            "CrPC": "BNSS",
            "IEA": "BSA",
        }
        new_act = mapping.get(old_act.upper())
        if not new_act:
            return None
        
        mapping_result = resolve_provision(old_act.upper(), section, StatutoryEra.NEW_2023)
        if mapping_result:
            return f"{new_act} {mapping_result.target_section}"
        return f"{new_act} (equivalent of {old_act} {section})"


def create_legal_drafting_agent(
    llm: Any,
    ecourts_client: Optional[ECourtsClient] = None,
    retriever: Any = None,
) -> LegalDraftingAgent:
    return LegalDraftingAgent(llm=llm, ecourts_client=ecourts_client, retriever=retriever)
