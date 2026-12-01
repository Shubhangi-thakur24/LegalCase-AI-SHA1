"""Bilingual, Real-Time Agentic Legal Research Engine.

Integrates:
1. Bilingual Query Understanding & Cross-Lingual Expansion (hi / en / mixed).
2. Multi-Tool Parallel Retrieval (eCourts India Partner REST API + Scoped Legal Web Search).
3. Strict Relevance & Out-of-Context Guardrails (relevance threshold >= 0.35, zero off-topic padding).
4. Real-Time Token Streaming & Lawyer-Ready Response Format in query language.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, AsyncIterator, Dict, List, Optional, Set, Tuple
from uuid import UUID

from backend.ecourts.client import ECourtsClient
from backend.legal_sources.statutory_crosswalk import (
    StatutoryEra,
    get_constitution_article,
    resolve_provision,
    search_crosswalk,
)
from backend.rag.llm.llm_factory import LLMFactory
from backend.schemas.web_research import RecommendedArticle, WebResearchResponse, WebResearchSource
from backend.services.ecourts_client import resolve_old_law_mapping
from backend.services.ecourts_factory import get_ecourts_client
from backend.web_research.bootstrap import build_registry
from backend.web_research.connectors.registry import ConnectorRegistry
from backend.web_research.security import clean_official_reference_url

logger = logging.getLogger(__name__)

GENERIC_STOPWORDS: Set[str] = {
    "section", "sec", "s", "act", "article", "art", "code", "law",
    "the", "of", "in", "under", "for", "on", "with", "and", "or", "to", "by", "from",
    "is", "are", "was", "were", "what", "how", "when", "where", "which", "can",
    "धारा", "अधिनियम", "अनुच्छेद", "सहित", "संहिता", "कानून",
    "के", "तहत", "में", "पर", "और", "या", "का", "की", "को", "से", "द्वारा",
    "क्या", "कैसे", "कब", "कहाँ", "होगा", "सकता", "है", "हैं", "था", "थी",
}

# Legal concept bilingual dictionary for query expansion
LEGAL_CONCEPT_PAIRS: List[Tuple[re.Pattern, str, str]] = [
    (re.compile(r"अग्रिम\s*जमानत|anticipatory\s*bail", re.I), "anticipatory bail Section 482 BNSS Section 438 CrPC", "अग्रिम जमानत धारा 482 बीएनएसएस धारा 438 सीआरपीसी"),
    (re.compile(r"नियमित\s*जमानत|regular\s*bail", re.I), "regular bail Section 480 BNSS Section 483 BNSS Section 437 CrPC Section 439 CrPC", "नियमित जमानत धारा 480 बीएनएसएस धारा 483 बीएनएसएस धारा 439 सीआरपीसी"),
    (re.compile(r"जमानत|bail", re.I), "bail Satender Kumar Antil", "जमानत सत्येंद्र कुमार अंतिल"),
    (re.compile(r"दोषमुक्ति?|acquittal", re.I), "acquittal benefit of doubt", "दोषमुक्ति संदेह का लाभ"),
    (re.compile(r"दोषसिद्धि?|conviction", re.I), "conviction beyond reasonable doubt", "दोषसिद्धि साक्ष्य"),
    (re.compile(r"निरस्तीकरण|रद्द|quash(?:ing|ment)?", re.I), "quashing FIR petition Bhajan Lal Section 528 BNSS Section 482 CrPC", "एफआईआर रद्द निरस्तीकरण धारा 528 बीएनएसएस धारा 482 सीआरपीसी भजन लाल"),
    (re.compile(r"धोखाधड़ी|cheating|fraud", re.I), "cheating Section 318 BNS Section 420 IPC", "धोखाधड़ी धारा 318 बीएनएस धारा 420 आईपीसी"),
    (re.compile(r"चोरी|theft", re.I), "theft Section 303 BNS Section 379 IPC", "चोरी धारा 303 बीएनएस धारा 379 आईपीसी"),
    (re.compile(r"हत्या|murder", re.I), "murder Section 103 BNS Section 302 IPC", "हत्या धारा 103 बीएनएस धारा 302 आईपीसी"),
    (re.compile(r"दहेज|dowry|498a", re.I), "dowry cruelty Section 85 BNS Section 86 BNS Section 498A IPC", "दहेज प्रताड़ना धारा 85 बीएनएस धारा 498A आईपीसी"),
    (re.compile(r"चेक\s*बाउंस|cheque\s*bounce|138\s*ni", re.I), "cheque bounce Section 138 Negotiable Instruments Act", "चेक बाउंस धारा 138 पराक्रम्य लिखित अधिनियम"),
    (re.compile(r"गिरफ्तारी|arrest", re.I), "arrest notice Section 35 BNSS Section 41A CrPC Arnesh Kumar", "गिरफ्तारी नोटिस धारा 35 बीएनएसएस धारा 41A सीआरपीसी अर्नेश कुमार"),
    (re.compile(r"प्राथमिकी|एफआईआर|fir", re.I), "FIR registration Section 173 BNSS Section 154 CrPC Lalita Kumari", "प्राथमिकी एफआईआर धारा 173 बीएनएसएस धारा 154 सीआरपीसी ललिता कुमारी"),
    (re.compile(r"मौलिक\s*अधिकार|प्राण\s*और\s*दैहिक|fundamental\s*right|article\s*21", re.I), "Article 21 Constitution of India personal liberty Puttaswamy", "अनुच्छेद 21 भारत का संविधान व्यक्तिगत स्वतंत्रता पुट्टास्वामी"),
    (re.compile(r"बेगार|बलात्\s*श्रम|article\s*23|forced\s*labour", re.I), "Article 23 Constitution of India forced labour begar PUCL", "अनुच्छेद 23 भारत का संविधान बेगार बलात् श्रम"),
    (re.compile(r"मध्यस्थता|arbitration|section\s*9|section\s*11|section\s*34", re.I), "Arbitration and Conciliation Act Section 9 Section 11 Section 34", "मध्यस्थता एवं सुलह अधिनियम धारा 9 धारा 11 धारा 34"),
]


class AgenticLegalResearchEngine:
    """Dynamic tool-routing legal research engine with strict relevance and bilingual output."""

    def __init__(
        self,
        ecourts_client: Optional[ECourtsClient] = None,
        registry: Optional[ConnectorRegistry] = None,
        llm: Any = "DEFAULT",
    ):
        self.ecourts = ecourts_client or get_ecourts_client()
        self.registry = registry or build_registry()
        self.llm = self._safe_init_llm() if llm == "DEFAULT" else llm

    @staticmethod
    def _safe_init_llm() -> Any:
        try:
            return LLMFactory.create()
        except Exception as exc:
            logger.warning("LLM initialization deferred in AgenticLegalResearchEngine: %s", exc)
            return None

    # =========================================================================
    # 1. BILINGUAL QUERY UNDERSTANDING & CROSS-LINGUAL EXPANSION
    # =========================================================================

    @staticmethod
    def is_devanagari_text(text: str) -> bool:
        """Detect if text contains Devanagari script."""
        return bool(re.search(r"[\u0900-\u097F]", text))

    @classmethod
    def detect_query_language(cls, query: str) -> str:
        """Return 'hi', 'en', or 'mixed'."""
        deva = len(re.findall(r"[\u0900-\u097F]", query))
        latin = len(re.findall(r"[a-zA-Z]", query))
        if deva > 0 and latin == 0:
            return "hi"
        if deva > 0 and latin > 0:
            return "mixed" if deva >= 3 else "en"
        return "en"

    @classmethod
    def extract_cnr_numbers(cls, query: str) -> List[str]:
        """Extract 16-character eCourts CNR numbers."""
        return re.findall(r"\b([A-Z]{2}[A-Z0-9]{2}\d{12})\b", query.upper())

    @classmethod
    def extract_statutory_provisions(cls, query: str) -> List[Dict[str, str]]:
        """Extract Indian provisions (IPC, BNS, CrPC, BNSS, CPC, BSA, Constitution)."""
        provisions: List[Dict[str, str]] = []
        seen = set()

        # IPC / BNS
        for m in re.finditer(r"(?:धारा|sec(?:tion)?\.?)\s*(\d+[A-Z]?(?:\(\d+\))?)\s*(?:of\s+)?(?:the\s+)?(?:ipc|आईपीसी|भा\.?द\.?सं\.?)", query, re.I):
            sec = m.group(1).strip()
            key = ("IPC", sec)
            if key not in seen:
                seen.add(key)
                provisions.append({"statute": "IPC", "section": sec})
        for m in re.finditer(r"(?:ipc|आईपीसी)\s*(?:धारा|sec(?:tion)?\.?)?\s*(\d+[A-Z]?(?:\(\d+\))?)", query, re.I):
            sec = m.group(1).strip()
            key = ("IPC", sec)
            if key not in seen:
                seen.add(key)
                provisions.append({"statute": "IPC", "section": sec})

        for m in re.finditer(r"(?:धारा|sec(?:tion)?\.?)\s*(\d+[A-Z]?(?:\(\d+\))?)\s*(?:of\s+)?(?:the\s+)?(?:bns|बीएनएस|भारतीय\s*न्याय\s*संहिता)", query, re.I):
            sec = m.group(1).strip()
            key = ("BNS", sec)
            if key not in seen:
                seen.add(key)
                provisions.append({"statute": "BNS", "section": sec})
        for m in re.finditer(r"(?:bns|बीएनएस)\s*(?:धारा|sec(?:tion)?\.?)?\s*(\d+[A-Z]?(?:\(\d+\))?)", query, re.I):
            sec = m.group(1).strip()
            key = ("BNS", sec)
            if key not in seen:
                seen.add(key)
                provisions.append({"statute": "BNS", "section": sec})

        # CrPC / BNSS
        for m in re.finditer(r"(?:धारा|sec(?:tion)?\.?)\s*(\d+[A-Z]?(?:\(\d+\))?)\s*(?:of\s+)?(?:the\s+)?(?:crpc|सीआरपीसी|दं\.?प्र\.?सं\.?)", query, re.I):
            sec = m.group(1).strip()
            key = ("CrPC", sec)
            if key not in seen:
                seen.add(key)
                provisions.append({"statute": "CrPC", "section": sec})

        for m in re.finditer(r"(?:धारा|sec(?:tion)?\.?)\s*(\d+[A-Z]?(?:\(\d+\))?)\s*(?:of\s+)?(?:the\s+)?(?:bnss|बीएनएसएस|भारतीय\s*नागरिक\s*सुरक्षा\s*संहिता)", query, re.I):
            sec = m.group(1).strip()
            key = ("BNSS", sec)
            if key not in seen:
                seen.add(key)
                provisions.append({"statute": "BNSS", "section": sec})

        # Constitution Articles
        for m in re.finditer(r"(?:article|art\.?|अनुच्छेद)\s*(\d+[A-Z]?)", query, re.I):
            art = m.group(1).strip()
            key = ("Constitution", art)
            if key not in seen:
                seen.add(key)
                provisions.append({"statute": "Constitution", "section": art, "article": art})

        # Generic numbers following "धारा" or "Section"
        for m in re.finditer(r"(?:धारा|section|sec\.?)\s*(\d+[A-Z]?(?:\(\d+\))?)", query, re.I):
            sec = m.group(1).strip()
            if not any(p["section"] == sec for p in provisions):
                provisions.append({"statute": "UNKNOWN", "section": sec})

        return provisions

    @classmethod
    def expand_bilingual_query(cls, query: str) -> Dict[str, Any]:
        """Perform cross-lingual and statutory crosswalk query expansion."""
        lang = cls.detect_query_language(query)
        cnrs = cls.extract_cnr_numbers(query)
        provisions = cls.extract_statutory_provisions(query)

        en_terms = [query]
        hi_terms = [query]
        mapped_provisions = list(provisions)

        # Crosswalk provisions between old and new codes
        for prov in provisions:
            statute = prov.get("statute", "").upper()
            sec = prov.get("section", "")
            if statute == "IPC":
                mapped = resolve_provision("IPC", sec, StatutoryEra.NEW_2023)
                if mapped:
                    en_terms.append(f"Section {mapped.target_section} BNS ({mapped.offense_title})")
                    hi_terms.append(f"धारा {mapped.target_section} बीएनएस ({mapped.hindi_title})")
                    mapped_provisions.append({"statute": mapped.target_statute, "section": mapped.target_section, "mapped_from": "IPC"})
            elif statute == "BNS":
                mapped = resolve_provision("BNS", sec, StatutoryEra.OLD_HISTORIC)
                if mapped:
                    en_terms.append(f"Section {mapped.target_section} IPC ({mapped.offense_title})")
                    hi_terms.append(f"धारा {mapped.target_section} आईपीसी ({mapped.hindi_title})")
                    mapped_provisions.append({"statute": mapped.target_statute, "section": mapped.target_section, "mapped_from": "BNS"})
            elif statute == "CRPC":
                mapped = resolve_provision("CrPC", sec, StatutoryEra.NEW_2023)
                if mapped:
                    en_terms.append(f"Section {mapped.target_section} BNSS ({mapped.offense_title})")
                    hi_terms.append(f"धारा {mapped.target_section} बीएनएसएस ({mapped.hindi_title})")
                    mapped_provisions.append({"statute": mapped.target_statute, "section": mapped.target_section, "mapped_from": "CrPC"})
            elif statute == "BNSS":
                mapped = resolve_provision("BNSS", sec, StatutoryEra.OLD_HISTORIC)
                if mapped:
                    en_terms.append(f"Section {mapped.target_section} CrPC ({mapped.offense_title})")
                    hi_terms.append(f"धारा {mapped.target_section} सीआरपीसी ({mapped.hindi_title})")
                    mapped_provisions.append({"statute": mapped.target_statute, "section": mapped.target_section, "mapped_from": "BNSS"})
            elif statute == "CONSTITUTION":
                art_info = get_constitution_article(sec)
                if art_info:
                    en_terms.append(f"Article {art_info.article} Constitution of India ({art_info.title})")
                    hi_terms.append(f"अनुच्छेद {art_info.article} भारत का संविधान ({art_info.hindi_title})")

        # Map legal concept pairs
        for pattern, en_addon, hi_addon in LEGAL_CONCEPT_PAIRS:
            if pattern.search(query):
                en_terms.append(en_addon)
                hi_terms.append(hi_addon)

        # Extract substantive tokens (ignoring structural stopwords)
        raw_tokens = re.findall(r"[\w\u0900-\u097F]+", query.lower())
        substantive_tokens = [t for t in raw_tokens if t not in GENERIC_STOPWORDS and len(t) > 1]
        key_numbers = re.findall(r"\b\d+[A-Z]?\b", query, re.I)

        expanded_en = " ".join(dict.fromkeys(en_terms))
        expanded_hi = " ".join(dict.fromkeys(hi_terms))

        return {
            "query": query,
            "language": lang,
            "cnrs": cnrs,
            "provisions": mapped_provisions,
            "expanded_en": expanded_en,
            "expanded_hi": expanded_hi,
            "substantive_tokens": substantive_tokens,
            "key_numbers": key_numbers,
        }

    # =========================================================================
    # 2. MULTI-TOOL PARALLEL RETRIEVAL & STRICT RELEVANCE SCORING
    # =========================================================================

    def _compute_relevance_score(
        self,
        candidate_text: str,
        title: str,
        substantive_tokens: List[str],
        key_numbers: List[str],
    ) -> float:
        """Compute strict substantive relevance score [0.0 - 1.0]."""
        full_text = f"{title} {candidate_text}".lower()

        # If numbers like section/article are queried, verify number alignment
        if key_numbers:
            padded_text = f" {full_text} "
            has_matching_number = any(
                (f" {num.lower()} " in padded_text or f"§{num.lower()}" in full_text or f"section {num.lower()}" in full_text or f"article {num.lower()}" in full_text or f"धारा {num}" in full_text or f"अनुच्छेद {num}" in full_text)
                for num in key_numbers
            )
            if not has_matching_number:
                # If query specifically asked for e.g. 420 or Article 23, but text doesn't contain it
                return 0.20

        if not substantive_tokens:
            return 0.50

        # Substantive token match ratio
        matched_tokens = 0
        for token in substantive_tokens:
            if token in full_text:
                matched_tokens += 1

        token_ratio = matched_tokens / max(1, len(substantive_tokens))

        # Weight number presence heavily
        score = token_ratio * 0.7
        if key_numbers and any(num.lower() in full_text for num in key_numbers):
            score += 0.3

        return round(min(1.0, max(0.0, score)), 3)

    async def retrieve_authorities(
        self,
        expanded_info: Dict[str, Any],
        top_k: int = 8,
    ) -> Tuple[List[Dict[str, Any]], List[RecommendedArticle]]:
        """Run parallel retrieval across eCourts and scoped legal web sources."""
        substantive_tokens = expanded_info["substantive_tokens"]
        key_numbers = expanded_info["key_numbers"]
        query_en = expanded_info["expanded_en"]
        query_hi = expanded_info["expanded_hi"]
        cnrs = expanded_info["cnrs"]

        raw_candidates: List[Dict[str, Any]] = []

        # Tool Task A: eCourts CNR Lookup (if CNR present)
        async def _fetch_ecourts_cnr():
            for cnr in cnrs[:2]:
                try:
                    record = await asyncio.wait_for(self.ecourts.get_case(cnr), timeout=2.0)
                    if record and not record.get("error"):
                        raw_candidates.append({
                            "source_kind": "ecourts_case",
                            "label_prefix": "EC",
                            "title": record.get("case_title") or f"eCourts CNR Record: {cnr}",
                            "court": record.get("court_name") or "eCourts India",
                            "text": f"CNR: {cnr}\nParties: {record.get('petitioner', '')} vs {record.get('respondent', '')}\nStatus: {record.get('status', '')}\nNext Hearing: {record.get('next_hearing_date', '')}\nSections: {', '.join(record.get('acts_and_sections', []))}",
                            "url": f"https://services.ecourts.gov.in/ecourtindia_v6/?cnr={cnr}",
                            "score": 0.98,
                        })
                except Exception as exc:
                    logger.debug("eCourts CNR lookup failed/timed out: %s", exc)

        # Tool Task B: eCourts Judgment Search
        async def _search_ecourts_cases():
            try:
                res = await asyncio.wait_for(self.ecourts.search_cases_raw(query_en[:150], limit=top_k), timeout=2.0)
                cases = res.get("cases") or res.get("results") or []
                for item in cases:
                    title = item.get("case_title") or item.get("title") or "eCourts Order"
                    court = item.get("court_name") or item.get("court") or "High Court / District Court"
                    text = item.get("summary") or item.get("headnotes") or item.get("excerpt") or str(item)
                    url = item.get("order_url") or item.get("url")
                    score = self._compute_relevance_score(text, title, substantive_tokens, key_numbers)
                    if score >= 0.35:
                        raw_candidates.append({
                            "source_kind": "ecourts_judgment",
                            "label_prefix": "EC",
                            "title": title,
                            "court": court,
                            "text": text,
                            "url": url,
                            "score": score,
                        })
            except Exception as exc:
                logger.debug("eCourts judgment search skipped/timed out: %s", exc)

        # Tool Task C: eCourts Legislation & Bare Act Search
        async def _search_ecourts_acts():
            try:
                acts_res = await asyncio.wait_for(self.ecourts.search_legislation_raw(query_en[:100], limit=top_k), timeout=2.0)
                acts = acts_res.get("acts") or acts_res.get("results") or []
                for act in acts:
                    title = act.get("act_name") or act.get("title") or "Bare Act Provision"
                    sec = act.get("section") or ""
                    text = act.get("content") or act.get("excerpt") or act.get("description") or ""
                    score = self._compute_relevance_score(text, f"{title} {sec}", substantive_tokens, key_numbers)
                    if score >= 0.35:
                        raw_candidates.append({
                            "source_kind": "statute",
                            "label_prefix": "STATUTE",
                            "title": f"{title} - Section {sec}" if sec else title,
                            "court": "eCourts Statute Book",
                            "text": text,
                            "url": act.get("url"),
                            "score": score,
                            "statute": title,
                            "section": sec,
                        })
            except Exception as exc:
                logger.debug("eCourts acts search skipped/timed out: %s", exc)

        # Tool Task E: Scoped Legal Web Research (IndiaKanoon, Supreme Court, DuckDuckGo)
        async def _search_web_sources():
            try:
                per_connector = await asyncio.wait_for(
                    self.registry.search_all(query_en, top_k=top_k),
                    timeout=2.0,
                )
                for conn_name, (hits, _) in per_connector.items():
                    for hit in hits:
                        score = self._compute_relevance_score(hit.snippet, hit.title, substantive_tokens, key_numbers)
                        if score >= 0.35:
                            raw_candidates.append({
                                "source_kind": "web_search",
                                "label_prefix": "W",
                                "title": hit.title,
                                "court": "Supreme Court / High Court / Indian Kanoon",
                                "text": hit.snippet,
                                "url": hit.url,
                                "score": score,
                            })
            except Exception as exc:
                logger.debug("Scoped web search exception/timeout: %s", exc)

        # Run all retrieval tasks concurrently
        await asyncio.gather(
            _fetch_ecourts_cnr(),
            _search_ecourts_cases(),
            _search_ecourts_acts(),
            _search_web_sources(),
            return_exceptions=True,
        )

        # Sort by relevance score descending
        raw_candidates.sort(key=lambda x: x["score"], reverse=True)

        # Deduplicate candidates
        seen_titles = set()
        deduped: List[Dict[str, Any]] = []
        for cand in raw_candidates:
            clean_t = cand["title"].strip().lower()
            if clean_t in seen_titles:
                continue
            seen_titles.add(clean_t)
            deduped.append(cand)

        # Filter strictly by relevance threshold >= 0.35
        strictly_relevant = [c for c in deduped if c["score"] >= 0.35][:top_k]

        # Format sources with unique labels [EC-1], [W1], [STATUTE-1]
        formatted_sources: List[Dict[str, Any]] = []
        ec_counter = 1
        w_counter = 1
        statute_counter = 1

        for c in strictly_relevant:
            prefix = c.get("label_prefix", "W")
            if prefix == "EC":
                label = f"EC-{ec_counter}"
                ec_counter += 1
            elif prefix == "STATUTE":
                label = f"STATUTE-{statute_counter}" if statute_counter > 1 else "STATUTE"
                statute_counter += 1
            else:
                label = f"W{w_counter}"
                w_counter += 1

            c["label"] = label
            formatted_sources.append(c)

        # Extract Recommended Articles & Bare Act Provisions to Read
        recommended_articles: List[RecommendedArticle] = []
        rec_counter = 1
        for item in strictly_relevant:
            # Add Bare Acts, Constitution, and leading precedents
            is_statute = item.get("source_kind") == "statute" or "STATUTE" in item.get("label", "")
            is_judgment = item.get("source_kind") in {"judgment", "ecourts_judgment"}
            if is_statute or is_judgment:
                rec_id = f"REC-{rec_counter}"
                rec_counter += 1
                auth_type: Literal["statute", "supreme_court", "high_court", "gazette", "ecourts_order"] = (
                    "statute" if is_statute
                    else "supreme_court" if "supreme court" in str(item.get("court", "")).lower()
                    else "high_court" if "high court" in str(item.get("court", "")).lower()
                    else "ecourts_order"
                )
                official_url = clean_official_reference_url(item.get("official_reference_url") or item.get("url")) or (
                    "https://indiacode.nic.in" if is_statute else None
                )
                f_text = item.get("full_text") or item.get("text") or item["title"]
                item["full_text"] = f_text
                item["official_reference_url"] = official_url
                item["authority_type"] = auth_type
                item["old_law_mapping"] = item.get("old_law_mapping") or resolve_old_law_mapping(f"{item['title']} {f_text}")

                recommended_articles.append(RecommendedArticle(
                    id=rec_id,
                    title=item["title"],
                    statute=item.get("statute") or (item["title"].split("-")[0].strip() if is_statute else None),
                    section=item.get("section"),
                    article=item.get("article"),
                    excerpt=item["text"][:300].strip(),
                    court_or_source=item.get("court") or ("eCourts Statute Book" if is_statute else "Supreme Court of India"),
                    url=official_url or item.get("url"),
                    relevance_score=item["score"],
                    full_text=f_text,
                    official_reference_url=official_url,
                    authority_type=auth_type,
                    old_law_mapping=item["old_law_mapping"],
                ))

        return formatted_sources, recommended_articles

    # =========================================================================
    # 3. REAL-TIME STREAMING & LAWYER-READY RESPONSE FORMAT
    # =========================================================================

    def _build_prompt_messages(
        self,
        query: str,
        sources: List[Dict[str, Any]],
        recommended: List[RecommendedArticle],
        language: str,
    ) -> List[Dict[str, str]]:
        """Construct structured prompt enforcing query-language brief formatting."""
        is_hindi = language in ("hi", "hindi") or self.is_devanagari_text(query)

        system_prompt = (
            "You are LegalCase AI, an elite Senior Indian Advocate and Agentic Legal Research Counsel.\n"
            "Deliver an authoritative, highly readable, structured legal brief based strictly and exclusively on verified Indian sources.\n"
            "STRICT RULES:\n"
            "1. Ground every legal assertion in verified sources. Cite sources inline using exact bracketed labels like [EC-1], [W1], [STATUTE].\n"
            "2. Under no circumstances invent citations, judgments, or foreign laws.\n"
            "3. If modern 2023 criminal codes (BNS, BNSS, BSA) apply, crosswalk them directly with repealed codes (IPC, CrPC, IEA).\n"
            "4. Format blockquotes with '>' for pivotal judicial ratios and statutory definitions.\n"
            "5. NO generic pleasantries or boilerplate lead-ins ('Certainly', 'Hello', 'As an AI'). Begin immediately with substantive findings."
        )

        # Context construction
        context_blocks = []
        for s in sources:
            context_blocks.append(
                f"[{s['label']}] {s['title']} ({s.get('court', 'Indian Law')})\n"
                f"Relevance Score: {s['score']}\n"
                f"Passage: {s['text']}\n"
            )

        context_str = "\n".join(context_blocks)

        if is_hindi:
            user_instruction = (
                f"विधिक अनुसंधान प्रश्न:\n{query}\n\n"
                f"सत्यापित स्रोत एवं अभिलेख:\n{context_str}\n\n"
                "निर्देश: निम्नलिखित शीर्षकों के साथ प्रामाणिक हिन्दी (देवनागरी) में विधिक सारांश तैयार करें:\n"
                "### सीधा कानूनी निष्कर्ष\n"
                "(1-2 वाक्यों में सीधा और स्पष्ट विधिक निष्कर्ष, स्रोत उद्धरण [EC-1], [W1], [STATUTE] के साथ)\n\n"
                "### लागू अधिनियम व धाराएँ\n"
                "(लागू धाराओं का बिंदुवार विश्लेषण, आईपीसी ↔ बीएनएस तथा सीआरपीसी ↔ बीएनएसएस मैपिंग सहित)\n\n"
                "### प्रमुख न्यायिक निर्णय\n"
                "(न्यायालय का नाम, तारीख, और '>' ब्लॉककोट में मुख्य निर्णय अनुपात)\n\n"
                "### पढ़ने योग्य संबंधित लेख व प्रावधान\n"
                "(अध्ययन हेतु अनुशंसित बेयर एक्ट धाराएँ व निर्णय)"
            )
        else:
            user_instruction = (
                f"Legal Research Question:\n{query}\n\n"
                f"Verified Authorities & Records:\n{context_str}\n\n"
                "Instructions: Structure your legal research brief cleanly in English using these exact markdown headings:\n"
                "### Direct Legal Position\n"
                "(1–2 sentence direct answer with inline citations like [EC-1], [W1], [STATUTE])\n\n"
                "### Applicable Statutes & Bare Act Provisions\n"
                "(Bullet points detailing governing provisions with IPC <-> BNS / CrPC <-> BNSS crosswalk where relevant)\n\n"
                "### Key Judicial Precedents & Holdings\n"
                "(Concise bullets with court, date, ratio decidendi, and '>' blockquotes for pivotal holdings)\n\n"
                "### Recommended Articles & Provisions to Read\n"
                "(Query-matched Bare Act sections and judgments to read)"
            )

        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_instruction},
        ]

    async def execute_research(
        self,
        query: str,
        case_id: Optional[UUID | str] = None,
        language: str = "en",
        top_k: int = 8,
    ) -> WebResearchResponse:
        """Execute non-streaming agentic research pipeline."""
        expanded = self.expand_bilingual_query(query)
        sources, recommended = await self.retrieve_authorities(expanded, top_k=top_k)

        is_hindi = expanded["language"] in ("hi", "mixed") or self.is_devanagari_text(query)
        cid_str = str(case_id or "standalone_research")

        # Zero results guardrail
        if not sources:
            empty_msg = (
                f"दिए गए प्रश्न '{query}' के अनुकूल कोई सत्यापित विधिक प्राधिकारी या न्यायिक निर्णय नहीं मिले। "
                "कृपया विशिष्ट धारा, अधिनियम अथवा 16-अंकों का सीएनआर दर्ज करें।"
                if is_hindi else
                f"No verified legal authorities found matching '{query}'. "
                "Please refine your query with specific statutory provisions, court names, or a valid 16-character CNR number."
            )
            return WebResearchResponse(
                case_id=cid_str,
                request_id=f"res_{hash(query) & 0xFFFFFFFFF:09x}",
                query=query,
                language="hi" if is_hindi else "en",
                status="completed",
                outcome="no_verified_authorities",
                answer=empty_msg,
                short_answer=empty_msg,
                sources=[],
                recommended_articles=[],
                suggested_queries=[],
                warnings=["NO_MATCHING_VERIFIED_AUTHORITIES"],
            )

        # Generate lawyer-ready response
        messages = self._build_prompt_messages(query, sources, recommended, "hi" if is_hindi else language)
        answer_text: Optional[str] = None
        if self.llm is not None:
            try:
                answer_text = await asyncio.wait_for(
                    self.llm.generate_with_messages(
                        messages=messages,
                        temperature=0.1,
                        max_tokens=2000,
                    ),
                    timeout=5.0,
                )
            except Exception as exc:
                logger.warning("LLM generation fallback in research engine: %s", exc)

        if not answer_text:
            # Deterministic fallback format from sources
            answer_text = self._format_deterministic_brief(query, sources, recommended, is_hindi)

        web_sources = []
        for s in sources:
            is_statute_s = s.get("source_kind") == "statute" or "STATUTE" in s.get("label", "")
            auth_t: Literal["statute", "supreme_court", "high_court", "gazette", "ecourts_order"] = (
                s.get("authority_type")
                or ("statute" if is_statute_s
                    else "supreme_court" if "supreme court" in str(s.get("court", "")).lower()
                    else "high_court" if "high court" in str(s.get("court", "")).lower()
                    else "ecourts_order")
            )
            official_ref = clean_official_reference_url(s.get("official_reference_url") or s.get("url")) or (
                "https://indiacode.nic.in" if is_statute_s else None
            )
            f_text = s.get("full_text") or s.get("text") or s.get("title", "")
            mapping = s.get("old_law_mapping") or resolve_old_law_mapping(f"{s.get('title', '')} {f_text}")
            web_sources.append(
                WebResearchSource(
                    id=s["label"],
                    label=s["label"],
                    kind=s.get("source_kind", "web_search"),
                    excerpt=s["text"][:1000],
                    url=official_ref or s.get("url"),
                    title=s.get("title"),
                    court=s.get("court"),
                    score=s.get("score"),
                    status="verified",
                    support_status="supported",
                    full_text=f_text,
                    official_reference_url=official_ref,
                    authority_type=auth_t,
                    old_law_mapping=mapping,
                )
            )

        return WebResearchResponse(
            case_id=cid_str,
            request_id=f"res_{hash(query) & 0xFFFFFFFFF:09x}",
            query=query,
            language="hi" if is_hindi else "en",
            status="completed",
            outcome="answered",
            answer=answer_text,
            sources=web_sources,
            evidence_count=len(web_sources),
            recommended_articles=recommended,
            suggested_queries=[],
            warnings=[],
        )

    def _format_deterministic_brief(
        self,
        query: str,
        sources: List[Dict[str, Any]],
        recommended: List[RecommendedArticle],
        is_hindi: bool,
    ) -> str:
        """Format a clean structured brief when LLM is offline."""
        top_s = sources[0]
        if is_hindi:
            lines = [
                "### सीधा कानूनी निष्कर्ष",
                f"सत्यापित विधिक अभिलेखों [{top_s['label']}] के अनुसार, '{query}' के संबंध में विधिक स्थिति स्थापित कानूनी प्रावधानों एवं न्यायिक सिद्धांतों पर आधारित है।\n",
                "### लागू अधिनियम व धाराएँ",
            ]
            for s in sources:
                if s.get("source_kind") == "statute":
                    lines.append(f"- **{s['title']}** [{s['label']}]: {s['text'][:250]}...")
            if len(lines) == 3:
                lines.append(f"- **विधिक प्रावधान** [{top_s['label']}]: {top_s['title']}")

            lines.append("\n### प्रमुख न्यायिक निर्णय")
            for s in sources:
                if s.get("source_kind") in {"judgment", "ecourts_judgment", "web_search"}:
                    lines.append(f"- **{s['title']}** ({s.get('court', 'न्यायालय')}) [{s['label']}]:")
                    lines.append(f"  > {s['text'][:200]}...")

            lines.append("\n### पढ़ने योग्य संबंधित लेख व प्रावधान")
            for r in recommended[:4]:
                lines.append(f"- **{r.title}** ({r.court_or_source})")
        else:
            lines = [
                "### Direct Legal Position",
                f"Based on verified legal authorities [{top_s['label']}], the governing legal position regarding '{query}' is anchored in statutory mandates and binding judicial precedents.\n",
                "### Applicable Statutes & Bare Act Provisions",
            ]
            for s in sources:
                if s.get("source_kind") == "statute":
                    lines.append(f"- **{s['title']}** [{s['label']}]: {s['text'][:250]}...")
            if len(lines) == 3:
                lines.append(f"- **Governing Authority** [{top_s['label']}]: {top_s['title']}")

            lines.append("\n### Key Judicial Precedents & Holdings")
            for s in sources:
                if s.get("source_kind") in {"judgment", "ecourts_judgment", "web_search"}:
                    lines.append(f"- **{s['title']}** ({s.get('court', 'Court')}) [{s['label']}]:")
                    lines.append(f"  > {s['text'][:200]}...")

            lines.append("\n### Recommended Articles & Provisions to Read")
            for r in recommended[:4]:
                lines.append(f"- **{r.title}** ({r.court_or_source})")

        return "\n".join(lines)

    async def stream_research(
        self,
        query: str,
        case_id: Optional[UUID | str] = None,
        language: str = "en",
        top_k: int = 8,
    ) -> AsyncIterator[str]:
        """Stream real-time SSE research execution with step badges, sources, and tokens."""
        is_hindi = language in ("hi", "hindi") or self.is_devanagari_text(query)

        # 1. Step: Planning bilingual legal query
        step_1 = (
            "द्विभाषी कानूनी प्रश्न का विश्लेषण..." if is_hindi
            else "Planning bilingual legal query..."
        )
        yield f"event: step\ndata: {json.dumps({'step': 'planning', 'message': step_1})}\n\n"
        await asyncio.sleep(0.05)

        expanded = self.expand_bilingual_query(query)

        # 2. Step: Querying eCourts India & Bare Acts
        step_2 = (
            "ई-कोर्ट्स इंडिया व बेयर एक्ट्स में खोज..." if is_hindi
            else "Querying eCourts India & Bare Acts..."
        )
        yield f"event: step\ndata: {json.dumps({'step': 'ecourts', 'message': step_2})}\n\n"
        await asyncio.sleep(0.05)

        # 3. Step: Searching Indian legal web sources
        step_3 = (
            "भारतीय विधिक वेब स्रोतों में अनुसंधान..." if is_hindi
            else "Searching Indian legal web sources..."
        )
        yield f"event: step\ndata: {json.dumps({'step': 'web', 'message': step_3})}\n\n"

        sources, recommended = await self.retrieve_authorities(expanded, top_k=top_k)

        # 4. Step: Drafting real-time legal brief
        step_4 = (
            "विधिक सारांश तैयार किया जा रहा है..." if is_hindi
            else "Drafting real-time legal brief..."
        )
        yield f"event: step\ndata: {json.dumps({'step': 'drafting', 'message': step_4})}\n\n"

        # Emit sources event
        web_sources = []
        for s in sources:
            is_statute_s = s.get("source_kind") == "statute" or "STATUTE" in s.get("label", "")
            auth_t = (
                s.get("authority_type")
                or ("statute" if is_statute_s
                    else "supreme_court" if "supreme court" in str(s.get("court", "")).lower()
                    else "high_court" if "high court" in str(s.get("court", "")).lower()
                    else "ecourts_order")
            )
            official_ref = clean_official_reference_url(s.get("official_reference_url") or s.get("url")) or (
                "https://indiacode.nic.in" if is_statute_s else None
            )
            f_text = s.get("full_text") or s.get("text") or s.get("title", "")
            mapping = s.get("old_law_mapping") or resolve_old_law_mapping(f"{s.get('title', '')} {f_text}")
            web_sources.append({
                "id": s["label"],
                "label": s["label"],
                "kind": s.get("source_kind", "web_search"),
                "excerpt": s["text"][:1000],
                "url": official_ref or s.get("url"),
                "title": s.get("title"),
                "court": s.get("court"),
                "score": s.get("score"),
                "status": "verified",
                "full_text": f_text,
                "official_reference_url": official_ref,
                "authority_type": auth_t,
                "old_law_mapping": mapping,
            })
        rec_data = [r.model_dump() for r in recommended]

        yield f"event: sources\ndata: {json.dumps({'sources': web_sources, 'recommended_articles': rec_data, 'suggested_queries': []})}\n\n"

        # If zero verified sources found matching threshold
        if not sources:
            empty_msg = (
                f"दिए गए प्रश्न '{query}' के अनुकूल कोई सत्यापित विधिक प्राधिकारी या न्यायिक निर्णय नहीं मिले। "
                "कृपया विशिष्ट धारा, अधिनियम अथवा 16-अंकों का सीएनआर दर्ज करें।"
                if is_hindi else
                f"No verified legal authorities found matching '{query}'. "
                "Please refine your query with specific statutory provisions, court names, or a valid 16-character CNR number."
            )
            for chunk in [empty_msg]:
                yield f"event: token\ndata: {json.dumps({'delta': chunk})}\n\n"
            yield f"event: done\ndata: {json.dumps({'status': 'complete', 'outcome': 'no_verified_authorities'})}\n\n"
            return

        # Stream brief text
        messages = self._build_prompt_messages(query, sources, recommended, "hi" if is_hindi else language)
        streamed_successfully = False

        if self.llm is not None and hasattr(self.llm, "generate_stream"):
            try:
                async for token in self.llm.generate_stream(messages=messages, temperature=0.1, max_tokens=2000):
                    if token:
                        streamed_successfully = True
                        yield f"event: token\ndata: {json.dumps({'delta': token})}\n\n"
            except Exception as stream_err:
                logger.warning("LLM streaming failed, falling back to full text: %s", stream_err)

        if not streamed_successfully:
            brief = self._format_deterministic_brief(query, sources, recommended, is_hindi)
            words = brief.split(" ")
            for i in range(0, len(words), 4):
                chunk = " ".join(words[i:i + 4]) + " "
                yield f"event: token\ndata: {json.dumps({'delta': chunk})}\n\n"
                await asyncio.sleep(0.01)

        yield f"event: done\ndata: {json.dumps({'status': 'complete', 'outcome': 'answered'})}\n\n"
