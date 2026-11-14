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
                        language=inv.language,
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
                        language=inv.language,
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
                if re.search(r"\b" + pat + r"\b", text_lower if not is_hindi else text, re.IGNORECASE):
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

        return entities
