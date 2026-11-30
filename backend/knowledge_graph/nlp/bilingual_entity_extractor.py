"""Bilingual Legal Entity Extraction and Normalization.

Extracts structured legal entities (Statutes, Sections, Precedents, Courts, Judges, Parties)
with deterministic normalization and bilingual support for Knowledge Graph ingestion.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from backend.knowledge_graph.nlp.citation_extractor import (
    KNOWN_STATUTES,
    extract_judicial_citations,
    extract_statutory_invocations,
)


@dataclass
class ExtractedEntity:
    """A verified legal entity ready for Knowledge Graph insertion."""

    entity_id: str
    entity_type: str  # Statute, Section, Precedent, Court, Judge, Party
    name: str
    normalized_name: str
    language: str  # en, hi
    properties: dict[str, Any] = field(default_factory=dict)


def _make_id(prefix: str, value: str) -> str:
    """Generate a stable deterministic ID for an entity."""
    clean = value.strip().lower()
    digest = hashlib.sha256(clean.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}:{digest}"


class BilingualLegalEntityExtractor:
    """Extracts verified legal entities from bilingual legal documents."""

    # Major Indian Courts mapping
    COURT_PATTERNS = [
        ("Supreme Court of India", "भारत का सर्वोच्च न्यायालय", [r"supreme court of india", r"supreme court", r"सर्वोच्च न्यायालय", r"उच्चतम न्यायालय"]),
        ("Delhi High Court", "दिल्ली उच्च न्यायालय", [r"delhi high court", r"high court of delhi", r"दिल्ली उच्च न्यायालय"]),
        ("Bombay High Court", "बॉम्बे उच्च न्यायालय", [r"bombay high court", r"high court of bombay", r"बॉम्बे उच्च न्यायालय"]),
        ("Allahabad High Court", "इलाहाबाद उच्च न्यायालय", [r"allahabad high court", r"इलाहाबाद उच्च न्यायालय"]),
        ("Madras High Court", "मद्रास उच्च न्यायालय", [r"madras high court", r"मद्रास उच्च न्यायालय"]),
        ("Calcutta High Court", "कलकत्ता उच्च न्यायालय", [r"calcutta high court", r"कलकत्ता उच्च न्यायालय"]),
    ]

    # Judge extraction patterns
    _EN_JUDGE_PATTERNS = [
        re.compile(r"\b(?:Hon(?:'ble|\.ble)?\s+)?(?:Mr\.|Ms\.|Mrs\.)?\s*(?:Chief\s+)?Justice\s+([A-Z][a-zA-Z\.\s]{2,40}?)(?=[,\.\n\r]|\s+and|\s+held|\s+observed|\s+sitting|\b)", re.IGNORECASE),
        re.compile(r"\b([A-Z][a-zA-Z\.\s]{2,30}?),\s*(?:C\.J\.|J\.)\b"),
        re.compile(r"\b(?:Coram|Before)\s*:\s*(?:Hon(?:'ble|\.ble)?\s+)?(?:Chief\s+)?Justice\s+([A-Z][a-zA-Z\.\s]{2,40}?)(?=[,\.\n\r]|\b)", re.IGNORECASE),
    ]
    _HI_JUDGE_PATTERNS = [
        re.compile(r"(?:माननीय\s+)?(?:मुख्य\s+)?न्यायमूर्ति\s+([A-Za-z\u0900-\u097F\.\s]{2,40}?)(?=[,\.\n\r]|\s+और|\s+ने|\s+द्वारा|\b)"),
    ]

    # Versus / Party patterns
    _EN_VERSUS_PATTERN = re.compile(r"\b([A-Z][a-zA-Z0-9\s,\.\-&]{2,45}?)\s+(?:versus|v\.|vs\.)\s+([A-Z][a-zA-Z0-9\s,\.\-&]{2,45}?)(?=[,\.\n\r]|\s+and|\b)", re.IGNORECASE)
    _HI_VERSUS_PATTERN = re.compile(r"([A-Za-z\u0900-\u097F0-9\s,\.\-&]{2,45}?)\s+(?:बनाम|विरुद्ध)\s+([A-Za-z\u0900-\u097F0-9\s,\.\-&]{2,45}?)(?=[,\.\n\r]|\s+और|\b)")

    def extract_entities(self, text: str, default_language: str = "en") -> list[ExtractedEntity]:
        """Extract all legal entities from a document chunk."""
        if not text or not text.strip():
            return []

        entities: list[ExtractedEntity] = []
        seen_ids: set[str] = set()

        # Detect primary script/language
        is_hindi = bool(re.search(r"[\u0900-\u097F]", text))
        lang = "hi" if is_hindi else default_language

        # 1. Judicial Precedents & Citations
        citations = extract_judicial_citations(text)
        for cite in citations:
            eid = f"precedent:{cite.canonical_citation.replace(' ', '_').lower()}"
            if eid not in seen_ids:
                seen_ids.add(eid)
                entities.append(
                    ExtractedEntity(
                        entity_id=eid,
                        entity_type="Precedent",
                        name=cite.canonical_citation,
                        normalized_name=cite.canonical_citation,
                        language="en",
                        properties={
                            "reporter": cite.reporter,
                            "year": cite.year,
                            "court": cite.court,
                            "volume": cite.volume,
                            "page": cite.page,
                            "canonical_citation": cite.canonical_citation,
                        },
                    )
                )

        # 2. Statutory Invocations (Sections & Acts)
        statutes = extract_statutory_invocations(text)
        for inv in statutes:
            # Add Statute node
            statute_id = f"statute:{inv.act_code.lower()}"
            if statute_id not in seen_ids:
                seen_ids.add(statute_id)
                entities.append(
                    ExtractedEntity(
                        entity_id=statute_id,
                        entity_type="Statute",
                        name=inv.act_name_hi if is_hindi else inv.act_name_en,
                        normalized_name=inv.act_name_en,
                        language=lang,
                        properties={
                            "act_code": inv.act_code,
                            "title_en": inv.act_name_en,
                            "title_hi": inv.act_name_hi,
                        },
                    )
                )

            # Add Section node
            clean_sec = inv.section_number.replace(" ", "_").lower()
            section_id = f"section:{inv.act_code.lower()}_{clean_sec}"
            if section_id not in seen_ids:
                seen_ids.add(section_id)
                entities.append(
                    ExtractedEntity(
                        entity_id=section_id,
                        entity_type="Section",
                        name=inv.section_number,
                        normalized_name=f"{inv.act_code} {inv.section_number}",
                        language=lang,
                        properties={
                            "act_code": inv.act_code,
                            "section_number": inv.section_number,
                            "statute_id": statute_id,
                            "act_name_en": inv.act_name_en,
                            "act_name_hi": inv.act_name_hi,
                        },
                    )
                )

        # 3. Courts
        text_lower = text.lower()
        for court_en, court_hi, patterns in self.COURT_PATTERNS:
            for pat in patterns:
                regex = pat if re.search(r"[\u0900-\u097F]", pat) else r"\b" + pat + r"\b"
                if re.search(regex, text_lower if not is_hindi else text, re.IGNORECASE):
                    cid = _make_id("court", court_en)
                    if cid not in seen_ids:
                        seen_ids.add(cid)
                        entities.append(
                            ExtractedEntity(
                                entity_id=cid,
                                entity_type="Court",
                                name=court_hi if is_hindi else court_en,
                                normalized_name=court_en,
                                language=lang,
                                properties={
                                    "name_en": court_en,
                                    "name_hi": court_hi,
                                },
                            )
                        )
                    break

        # 4. Judges (Bilingual)
        if is_hindi:
            hi_prefix = re.compile(r"(?:माननीय\s+)?(?:मुख्य\s+)?न्यायमूर्ति\s+")
            hi_stops = {"की", "के", "का", "ने", "द्वारा", "और", "तथा", "एवं", "खंडपीठ", "अदालत", "पीठ"}
            for m in hi_prefix.finditer(text):
                tail = text[m.end():]
                tokens = []
                for word in tail.split():
                    clean = word.strip(".,;:()[]\"'।")
                    if not clean or clean in hi_stops:
                        break
                    tokens.append(clean)
                    if len(tokens) >= 4:
                        break
                if tokens:
                    raw_name = " ".join(tokens)
                    jid = _make_id("judge", raw_name)
                    if jid not in seen_ids:
                        seen_ids.add(jid)
                        entities.append(
                            ExtractedEntity(
                                entity_id=jid,
                                entity_type="Judge",
                                name=raw_name,
                                normalized_name=raw_name,
                                language="hi",
                                properties={"role": "judge"},
                            )
                        )
        else:
            en_prefix = re.compile(r"\b(?:Hon(?:'ble|\.ble)?\s+)?(?:Mr\.|Ms\.|Mrs\.)?\s*(?:Chief\s+)?Justice\s+", re.IGNORECASE)
            stop_words = {"and", "held", "observed", "sitting", "coram", "bench", "delivered", "on", "in", "with", "the", "v.", "vs", "versus"}
            for m in en_prefix.finditer(text):
                tail = text[m.end():]
                tokens = []
                for word in tail.split():
                    clean = word.strip(".,;:()[]\"'।")
                    if not clean or clean.lower() in stop_words or not clean[0].isupper():
                        break
                    tokens.append(clean)
                    if len(tokens) >= 4:
                        break
                if tokens:
                    raw_name = " ".join(tokens)
                    jid = _make_id("judge", raw_name)
                    if jid not in seen_ids:
                        seen_ids.add(jid)
                        entities.append(
                            ExtractedEntity(
                                entity_id=jid,
                                entity_type="Judge",
                                name=raw_name,
                                normalized_name=raw_name,
                                language="en",
                                properties={"role": "judge"},
                            )
                        )

        # 5. Parties (Petitioner vs Respondent)
        if is_hindi:
            m_vs = re.search(r"([A-Za-z\u0900-\u097F0-9\s,\.\-&]{2,50}?)\s+(?:बनाम|विरुद्ध)\s+([A-Za-z\u0900-\u097F0-9\s,\.\-&]{2,50}?)(?=[,\.\n\r]|\s+(?:में|और)\b|$)", text)
            if m_vs:
                p_raw = m_vs.group(1).strip().strip(".,-–—()[]\"'")
                r_raw = m_vs.group(2).strip().strip(".,-–—()[]\"'")
                if len(p_raw) >= 3:
                    pid = _make_id("party", p_raw)
                    if pid not in seen_ids:
                        seen_ids.add(pid)
                        entities.append(
                            ExtractedEntity(
                                entity_id=pid,
                                entity_type="Party",
                                name=p_raw,
                                normalized_name=p_raw,
                                language="hi",
                                properties={"role": "petitioner"},
                            )
                        )
                if len(r_raw) >= 3:
                    rid = _make_id("party", r_raw)
                    if rid not in seen_ids:
                        seen_ids.add(rid)
                        entities.append(
                            ExtractedEntity(
                                entity_id=rid,
                                entity_type="Party",
                                name=r_raw,
                                normalized_name=r_raw,
                                language="hi",
                                properties={"role": "respondent"},
                            )
                        )
        else:
            m_vs = re.search(r"\b([A-Z][a-zA-Z0-9\s,\.\-&]{2,50}?)\s+(?:versus|v\.|vs\.)\s+([A-Z][a-zA-Z0-9\s,\.\-&]{2,50}?)(?=[,\.\n\r]|\s+(?:in|and\s+Anr)\b|$)", text, re.IGNORECASE)
            if m_vs:
                p_raw = m_vs.group(1).strip().strip(".,-–—()[]\"'")
                r_raw = m_vs.group(2).strip().strip(".,-–—()[]\"'")
                if len(p_raw) >= 3:
                    pid = _make_id("party", p_raw)
                    if pid not in seen_ids:
                        seen_ids.add(pid)
                        entities.append(
                            ExtractedEntity(
                                entity_id=pid,
                                entity_type="Party",
                                name=p_raw,
                                normalized_name=p_raw,
                                language="en",
                                properties={"role": "petitioner"},
                            )
                        )
                if len(r_raw) >= 3:
                    rid = _make_id("party", r_raw)
                    if rid not in seen_ids:
                        seen_ids.add(rid)
                        entities.append(
                            ExtractedEntity(
                                entity_id=rid,
                                entity_type="Party",
                                name=r_raw,
                                normalized_name=r_raw,
                                language="en",
                                properties={"role": "respondent"},
                            )
                        )

        return entities

