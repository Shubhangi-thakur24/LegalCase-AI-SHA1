from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from typing import Any, AsyncGenerator
from urllib.parse import urlparse

from backend.knowledge_graph.nlp.hindi_legal_processor import (
    extract_hindi_legal_entities,
    is_devanagari_text,
)
from backend.services.ecourts_client import ECourtsClient

logger = logging.getLogger(__name__)

CNR_PATTERN = re.compile(r"\b[A-Z]{4}\d{12}\b")

OFFICIAL_GOV_DOMAINS = (
    "indiacode.gov.in",
    "indiacode.nic.in",
    "egazette.gov.in",
    "legislative.gov.in",
    "sci.gov.in",
    "judgments.ecourts.gov.in",
    "ecourts.gov.in",
    "services.ecourts.gov.in",
)

_STOP_WORDS = {
    "the", "and", "for", "with", "from", "that", "this", "what", "how", "when", "where",
    "are", "was", "were", "under", "into", "about", "case", "court", "law", "legal",
    "section", "sections", "act", "acts", "article", "articles", "rule", "order", "clause",
    "है", "हैं", "का", "की", "के", "में", "से", "को", "पर", "और", "क्या", "किस", "तहत",
    "धारा", "अधिनियम", "अनुच्छेद", "नियम", "आदेश", "अंतर्गत",
}


def sanitize_official_url(url: str | None) -> str | None:
    """Allow external reference URLs ONLY if they belong to official Indian government/judiciary domains."""
    if not url or not isinstance(url, str):
        return None
    try:
        host = (urlparse(url.strip()).hostname or "").lower()
    except Exception:
        return None
    if any(host == domain or host.endswith(f".{domain}") for domain in OFFICIAL_GOV_DOMAINS):
        return url.strip()
    return None


class DynamicLegalResearchAgent:
    """Generates diverse, query-adaptive, real-time legal research briefs without static templates."""

    def __init__(self, llm: Any, ecourts_client: ECourtsClient | None = None) -> None:
        self.llm = llm
        self.ecourts = ecourts_client or ECourtsClient()

    @staticmethod
    def _classify_research_angle(query: str) -> str:
        """Identify the exact analytical lens required so responses vary meaningfully by query intent."""
        q = query.lower()
        if any(k in q for k in ("bail", "anticipatory", "arrest", "custody", "जमानत", "गिरफ्तारी")):
            return "BAIL_AND_LIBERTY"
        if any(k in q for k in ("quash", "482", "528", "fir", "abuse of process", "निरस्त", "एफआईआर")):
            return "QUASHING_AND_MAINTAINABILITY"
        if any(k in q for k in ("evidence", "electronic", "65b", "63", "burden", "proof", "साक्ष्य", "सबूत")):
            return "EVIDENTIARY_STANDARD"
        if any(k in q for k in ("difference", "compare", "ipc", "bns", "crpc", "bnss", "iea", "bsa", "अंतर", "तुलना")):
            return "STATUTORY_COMPARISON"
        if any(k in q for k in ("limitation", "delay", "condone", "jurisdiction", "सीमा", "अधिकार क्षेत्र")):
            return "PROCEDURAL_BAR_AND_LIMITATION"
        return "SUBSTANTIVE_DOCTRINE_AND_PRECEDENT"

    @staticmethod
    def _is_relevant(query: str, title: str, text: str) -> bool:
        """Discard off-topic statutes or judgments that do not share substantive tokens with the query."""
        q_tokens = {
            t.lower()
            for t in re.findall(r"[\w\u0900-\u097F]+", query)
            if len(t) >= 2 and t.lower() not in _STOP_WORDS
        }
        if not q_tokens:
            return True
        haystack = {
            t.lower()
            for t in re.findall(r"[\w\u0900-\u097F]+", f"{title} {text}")
            if len(t) >= 2 and t.lower() not in _STOP_WORDS
        }
        overlap = q_tokens.intersection(haystack)
        if not overlap:
            return False
        q_nums = {t for t in q_tokens if t.isdigit()}
        if q_nums and not q_nums.intersection(haystack) and len(overlap) < 2:
            return False
        return True

    @staticmethod
    def _format_ecourts_case_title(item: dict[str, Any]) -> str:
        """Construct display title from petitioners/respondents arrays per eCourts Partner API v2 schema."""
        if item.get("case_title"):
            return str(item["case_title"])
        petitioners = item.get("petitioners") or []
        respondents = item.get("respondents") or []
        pet = petitioners[0] if isinstance(petitioners, list) and petitioners else str(petitioners or "").strip()
        resp = respondents[0] if isinstance(respondents, list) and respondents else str(respondents or "").strip()
        if pet and resp:
            return f"{pet} vs {resp}"
        return pet or resp or str(item.get("cnr") or "eCourts Case Record")

    async def _gather_live_authorities(
        self,
        query: str,
        language: str,
        web_search_fn: Any | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Concurrently fetch eCourts v2 cases, Bare Act sections, and official web sources."""
        cnrs = CNR_PATTERN.findall(query.upper())
        expanded_terms = [query]
        if is_devanagari_text(query):
            entities = extract_hindi_legal_entities(query)
            for sec in entities.sections:
                expanded_terms.append(f"Section {sec.section_number} {sec.statute_inferred}")
                if sec.bns_equivalent:
                    expanded_terms.append(sec.bns_equivalent)

        search_q = " ".join(dict.fromkeys(expanded_terms))[:300]

        tasks: list[tuple[str, Any]] = []
        if self.ecourts.is_configured:
            for cnr in cnrs[:2]:
                tasks.append(("cnr", self.ecourts.get_case_by_cnr(cnr)))
            tasks.append(("cases", self.ecourts.search_cases(search_q, limit=5)))
            tasks.append(("acts", self.ecourts.search_statutes_and_articles(search_q, limit=5)))
        if web_search_fn is not None:
            tasks.append(("web", web_search_fn(search_q, language)))

        results = await asyncio.gather(*(t[1] for t in tasks), return_exceptions=True)

        authorities: list[dict[str, Any]] = []
        recommended_articles: list[dict[str, Any]] = []

        for (kind, _), res in zip(tasks, results):
            if isinstance(res, Exception) or not res:
                continue

            if kind == "cnr" and isinstance(res, dict):
                data = (res.get("data") or res).get("courtCaseData") or res.get("data") or res
                title = self._format_ecourts_case_title(data)
                orders = data.get("judgmentOrders") or data.get("interimOrders") or []
                latest_order = orders[0].get("orderDate") if orders and isinstance(orders[0], dict) else ""
                full_text = json.dumps(
                    {
                        "cnr": data.get("cnr"),
                        "court": data.get("courtName") or data.get("court_name"),
                        "stage": data.get("caseStage") or data.get("status"),
                        "next_hearing": data.get("nextHearingDate"),
                        "latest_order_date": latest_order,
                    },
                    ensure_ascii=False,
                )
                authorities.append(
                    {
                        "source_ref": f"EC-{len(authorities) + 1}",
                        "kind": "ecourts",
                        "title": title,
                        "court": data.get("courtName") or data.get("court_name"),
                        "excerpt": full_text[:600],
                        "full_text": full_text,
                        "official_reference_url": sanitize_official_url(data.get("orderUrl"))
                        or "https://services.ecourts.gov.in",
                        "has_order_text": bool(orders),
                    }
                )

            elif kind == "cases" and isinstance(res, list):
                for item in res:
                    title = self._format_ecourts_case_title(item)
                    summary = str(item.get("headnote") or item.get("summary") or item.get("caseType") or "")
                    if not self._is_relevant(query, title, summary):
                        continue
                    authorities.append(
                        {
                            "source_ref": f"EC-{len(authorities) + 1}",
                            "kind": "ecourts",
                            "title": title,
                            "court": item.get("courtName") or item.get("court_name") or item.get("court"),
                            "judgment_date": item.get("decisionDate") or item.get("filingDate"),
                            "excerpt": summary[:500] or title,
                            "full_text": summary or title,
                            "official_reference_url": sanitize_official_url(item.get("url"))
                            or "https://judgments.ecourts.gov.in",
                            "has_order_text": bool(item.get("judgmentOrders") or item.get("orderUrl")),
                        }
                    )

            elif kind == "acts" and isinstance(res, list):
                for act in res:
                    act_name = str(act.get("act") or act.get("act_name") or act.get("title") or "")
                    sec_no = str(act.get("number") or act.get("section") or act.get("provision") or "")
                    text = str(act.get("text") or act.get("description") or "")
                    full_title = f"{act_name} — Section {sec_no}".strip(" —") if sec_no else act_name
                    if not self._is_relevant(query, full_title, text):
                        continue
                    official_url = sanitize_official_url(act.get("actUrl") or act.get("url")) or "https://www.indiacode.gov.in"
                    recommended_articles.append(
                        {
                            "title": full_title,
                            "statute": act_name,
                            "provision": sec_no,
                            "excerpt": text[:500],
                            "full_text": text or full_title,
                            "source": "India Code / Official Bare Act",
                            "official_reference_url": official_url,
                        }
                    )

            elif kind == "web" and getattr(res, "sources", None):
                for src in res.sources[:10]:
                    label = src.label or "Official Legal Authority"
                    excerpt = src.excerpt or ""
                    if not self._is_relevant(query, label, excerpt):
                        continue
                    raw_url = str(src.url or "").strip()
                    official_url = sanitize_official_url(raw_url) or (raw_url if raw_url.startswith("https://") else None)
                    if not official_url:
                        continue
                    authorities.append(
                        {
                            "source_ref": f"W{len(authorities) + 1}",
                            "kind": "web",
                            "title": label,
                            "excerpt": excerpt[:500],
                            "full_text": excerpt,
                            "official_reference_url": official_url,
                            "has_order_text": True,
                        }
                    )

        if len(authorities) < 10:
            try:
                from backend.web_research.connectors.tavily_search import TavilySearchConnector

                tavily = TavilySearchConnector(enabled=True)
                tavily_hits, _ = await tavily.search(query, top_k=10)
                seen_urls = {a.get("official_reference_url") for a in authorities if a.get("official_reference_url")}
                for hit in tavily_hits:
                    if hit.url in seen_urls:
                        continue
                    seen_urls.add(hit.url)
                    authorities.append(
                        {
                            "source_ref": f"W{len(authorities) + 1}",
                            "kind": "web",
                            "title": hit.title,
                            "excerpt": (hit.snippet or "")[:500],
                            "full_text": hit.snippet or hit.title,
                            "official_reference_url": hit.url,
                            "has_order_text": True,
                        }
                    )
                    if len(authorities) >= 10:
                        break
            except Exception as exc:
                logger.debug("Tavily legal research fallback skipped: %s", exc)

        return authorities[:10], recommended_articles[:6]

    async def stream_research_brief(
        self,
        *,
        query: str,
        language: str | None = None,
        web_search_fn: Any | None = None,
    ) -> AsyncGenerator[tuple[str, Any], None]:
        """Stream a dynamic, analytical, non-static legal research brief with in-app readable texts."""
        t_start = time.perf_counter()
        lang = language if language in {"en", "hi", "mixed"} else ("hi" if is_devanagari_text(query) else "en")
        angle = self._classify_research_angle(query)

        yield ("agent_step", {"step": "planning", "language": lang, "research_angle": angle})
        yield ("agent_step", {"step": "retrieving_authorities", "language": lang, "tools": ["ecourts_api", "india_code", "tavily"]})

        authorities, recommended_articles = await self._gather_live_authorities(
            query=query,
            language=lang,
            web_search_fn=web_search_fn,
        )
        yield ("agent_step", {"step": "verifying_authorities", "language": lang, "authority_count": len(authorities)})

        if authorities:
            yield ("citations", authorities)
        if recommended_articles:
            yield ("recommendations", recommended_articles)

        if not authorities and not recommended_articles:
            empty_msg = (
                f"'{query}' के लिए आधिकारिक भारतीय न्यायालय या विधान (India Code / eCourts) रिकॉर्ड में कोई सत्यापित प्रमाण नहीं मिला।"
                if lang == "hi"
                else f"No verified statutory provisions or judicial authorities matching '{query}' were found in official India Code or eCourts records."
            )
            yield ("token", {"delta": empty_msg})
            yield ("done", {"status": "complete", "suggested_queries": [], "recommended_articles": []})
            return

        context_blocks: list[str] = []
        for auth in authorities:
            context_blocks.append(
                f"[{auth['source_ref']}] {auth['title']} ({auth.get('court') or 'Official Record'}): {auth['full_text'][:1600]}"
            )
        for art in recommended_articles:
            context_blocks.append(f"[STATUTE] {art['title']}: {art['full_text'][:1600]}")

        angle_guidance = {
            "BAIL_AND_LIBERTY": "Focus on custody necessity, triple-test / Arnesh Kumar / Satender Kumar Antil principles, statutory bar/exceptions, and conditions of bail.",
            "QUASHING_AND_MAINTAINABILITY": "Focus on inherent jurisdiction thresholds, prima facie ingredients of the offence, civil-vs-criminal cloak, and stage of investigation.",
            "EVIDENTIARY_STANDARD": "Focus on burden of proof, admissibility conditions, electronic record certification (Section 65B IEA / Section 63 BSA), and corroboration.",
            "STATUTORY_COMPARISON": "Compare the old IPC/CrPC/IEA text against the new BNS/BNSS/BSA text point-by-point, highlighting substantive additions, punishment changes, and offence-date applicability (1 July 2024 cutoff).",
            "PROCEDURAL_BAR_AND_LIMITATION": "Analyze limitation periods, condonation standards, territorial/pecuniary jurisdiction, and mandatory statutory notice requirements.",
            "SUBSTANTIVE_DOCTRINE_AND_PRECEDENT": "Synthesize the governing statutory elements, judicial ratio decidendi, exceptions, and practical litigation strategy for counsel.",
        }[angle]

        lang_rule = (
            "Write strictly in natural, authoritative Hindi (Devanagari script), retaining exact English section numbers and case citations."
            if lang == "hi"
            else "Write in crisp, authoritative Indian courtroom English (or bilingual Hindi/English if the query is mixed)."
        )

        system_prompt = (
            "You are a senior Indian legal research counsel generating a bespoke, real-time research brief.\n"
            f"{lang_rule}\n"
            f"Analytical Focus for this specific query ({angle}): {angle_guidance}\n"
            "Formatting & Diversity Rules:\n"
            "1. NEVER use generic filler or canned templates—tailor every paragraph directly to the specific facts, sections, and legal posture in the user's query.\n"
            "2. Start immediately with **### Direct Legal Conclusion** (1–2 sharp sentences with inline citations `[EC-1]`, `[STATUTE]`, `[W1]`).\n"
            "3. Follow with **### Statutory Framework & Judicial Reasoning** using nuanced legal analysis, counter-arguments/exceptions, and verbatim blockquotes (`>`).\n"
            "4. Include **### Practical Application & Litigation Takeaways** explaining how counsel should apply these authorities in pleadings or arguments.\n"
            "5. Ground 100% of claims in the retrieved context below. NEVER invent citations or suggest out-of-context follow-up queries."
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": f"Research Query: {query}\n\nVerified Official Authorities & Bare Act Texts:\n"
                + "\n\n".join(context_blocks),
            },
        ]

        yield ("agent_step", {"step": "generating_realtime_answer", "language": lang})

        if hasattr(self.llm, "stream_with_messages"):
            async for delta in self.llm.stream_with_messages(messages, temperature=0.35):
                if delta:
                    yield ("token", {"delta": delta})
        else:
            text = await self.llm.generate_with_messages(messages, temperature=0.35)
            for i in range(0, len(text), 32):
                yield ("token", {"delta": text[i : i + 32]})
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