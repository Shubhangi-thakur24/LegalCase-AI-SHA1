"""High-Performance Batch Ingestion Engine for Neo4j Knowledge Graph.

Ingests large collections of legal statutes, sections, and precedent documents
using optimized UNWIND Cypher transactions with streaming batch chunking.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Callable, Optional

from backend.knowledge_graph.connection import _resolve_neo4j_config, get_neo4j_driver
from backend.knowledge_graph.datasets.legal_corpus_loader import RawLegalRecord
from backend.knowledge_graph.nlp.bilingual_entity_extractor import BilingualLegalEntityExtractor
from backend.knowledge_graph.nlp.citation_extractor import ACT_CODE_MAP
from backend.web_research.security import clean_official_reference_url

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_RE = re.compile(r"[A-Za-z]")


def _detect_bilingual_lang(text: str, explicit: Optional[str] = None) -> str:
    if explicit and explicit.lower() in {"en", "hi", "mixed"}:
        return explicit.lower()
    sample = (text or "")[:2000]
    has_hi = bool(_DEVANAGARI_RE.search(sample))
    has_en = bool(_LATIN_RE.search(sample))
    if has_hi and has_en:
        return "mixed"
    if has_hi:
        return "hi"
    return "en"

logger = logging.getLogger(__name__)

BATCH_SIZE = 500


class BatchKnowledgeGraphIngestor:
    """Streams and ingests legal documents into Neo4j in high-throughput batches."""

    def __init__(self, database: Optional[str] = None) -> None:
        self.database = database or _resolve_neo4j_config()["database"]
        self.driver = get_neo4j_driver()
        self.extractor = BilingualLegalEntityExtractor()
        # In-memory graph cache fallback when Neo4j is offline
        self._cached_nodes: dict[str, dict[str, Any]] = {}
        self._cached_links: list[dict[str, Any]] = []

    async def ingest_records(self, records: list[RawLegalRecord]) -> dict[str, int]:
        """Ingest a list of verified legal records into the Knowledge Graph."""
        if not records:
            return {"statutes": 0, "sections": 0, "precedents": 0}

        statutes_batch: list[dict[str, Any]] = []
        sections_batch: list[dict[str, Any]] = []
        precedents_batch: list[dict[str, Any]] = []
        seen_statutes: set[str] = set()

        for rec in records:
            # Handle Statutes & Sections
            if rec.source_type == "STATUTE" and rec.act_code and rec.section_number:
                if rec.act_code not in seen_statutes:
                    seen_statutes.add(rec.act_code)
                    meta = ACT_CODE_MAP.get(rec.act_code, {})
                    statutes_batch.append({
                        "act_id": rec.act_code,
                        "title_en": meta.get("en", rec.title_en),
                        "title_hi": meta.get("hi", rec.title_hi),
                        "year": rec.year,
                        "authority": rec.court_or_authority,
                    })

                sections_batch.append({
                    "section_id": f"{rec.act_code}:{rec.section_number.replace(' ', '_')}",
                    "act_id": rec.act_code,
                    "section_number": rec.section_number,
                    "title_en": rec.metadata.get("title_en", rec.title_en),
                    "title_hi": rec.metadata.get("title_hi", rec.title_hi),
                    "content_text": rec.content_text,
                    "year": rec.year,
                })

            # Handle Landmark Precedents
            elif rec.source_type == "JUDGMENT" and rec.citation:
                precedents_batch.append({
                    "citation": rec.citation,
                    "title_en": rec.title_en,
                    "title_hi": rec.title_hi,
                    "court": rec.court_or_authority,
                    "year": rec.year,
                    "ratio_en": rec.metadata.get("ratio_en", ""),
                    "ratio_hi": rec.metadata.get("ratio_hi", ""),
                    "content_text": rec.content_text,
                })

        # Save to local cache fallback
        for s in statutes_batch:
            self._cached_nodes[s["act_id"]] = {"id": s["act_id"], "label": s["title_en"], "type": "Statute", "meta": s}
        for sec in sections_batch:
            self._cached_nodes[sec["section_id"]] = {"id": sec["section_id"], "label": f"{sec['act_id']} {sec['section_number']}", "type": "Section", "meta": sec}
            self._cached_links.append({"source": sec["section_id"], "target": sec["act_id"], "type": "PART_OF_ACT"})
        for p in precedents_batch:
            self._cached_nodes[p["citation"]] = {"id": p["citation"], "label": f"{p['title_en']} ({p['citation']})", "type": "Precedent", "meta": p}

        # If live Neo4j driver is available, execute UNWIND transactions
        if self.driver is not None:
            try:
                async with self.driver.session(database=self.database) as session:
                    # Ingest Statutes
                    if statutes_batch:
                        await session.run(
                            """
                            UNWIND $batch AS item
                            MERGE (s:Statute {act_id: item.act_id})
                            SET s.title_en = item.title_en,
                                s.title_hi = item.title_hi,
                                s.year = item.year,
                                s.authority = item.authority,
                                s.updated_at = datetime()
                            """,
                            {"batch": statutes_batch},
                        )

                    # Ingest Sections and link to Statute
                    if sections_batch:
                        await session.run(
                            """
                            UNWIND $batch AS item
                            MERGE (sec:Section {section_id: item.section_id})
                            SET sec.act_id = item.act_id,
                                sec.section_number = item.section_number,
                                sec.title_en = item.title_en,
                                sec.title_hi = item.title_hi,
                                sec.content_text = item.content_text,
                                sec.year = item.year,
                                sec.updated_at = datetime()
                            WITH sec, item
                            MERGE (s:Statute {act_id: item.act_id})
                            MERGE (sec)-[:PART_OF_ACT]->(s)
                            """,
                            {"batch": sections_batch},
                        )

                    # Ingest Landmark Precedents
                    if precedents_batch:
                        await session.run(
                            """
                            UNWIND $batch AS item
                            MERGE (p:LandmarkPrecedent {citation: item.citation})
                            SET p.title_en = item.title_en,
                                p.title_hi = item.title_hi,
                                p.court = item.court,
                                p.year = item.year,
                                p.ratio_en = item.ratio_en,
                                p.ratio_hi = item.ratio_hi,
                                p.content_text = item.content_text,
                                p.updated_at = datetime()
                            """,
                            {"batch": precedents_batch},
                        )
            except Exception as exc:
                logger.warning("Neo4j UNWIND batch ingestion fell back to cache: %s", exc)

        return {
            "statutes": len(statutes_batch),
            "sections": len(sections_batch),
            "precedents": len(precedents_batch),
        }

    async def ingest_pehchaan_entities(self, case_id: str, entities: list[dict[str, Any]]) -> dict[str, int]:
        """Ingest entities extracted by Pehchaan (NER) and wire them to the Case node."""
        if not entities or not case_id:
            return {"nodes": 0, "relationships": 0}

        case_node_id = f"Case:{case_id}"
        self._cached_nodes[case_node_id] = {"id": case_node_id, "label": f"Case {case_id}", "type": "Case"}
        node_count = 0
        rel_count = 0

        for ent in entities:
            text = ent.get("text", "").strip()
            label = ent.get("label", "ENTITY").upper()
            if not text:
                continue

            node_id = f"{label}:{text.replace(' ', '_')}"
            self._cached_nodes[node_id] = {"id": node_id, "label": text, "type": label}
            node_count += 1

            rel_type = "CITES" if "STATUTE" in label or "SECTION" in label else "HEARD_BY" if "BENCH" in label or "JUDGE" in label else "PARTY_TO"
            self._cached_links.append({"source": case_node_id, "target": node_id, "type": rel_type})
            rel_count += 1

        if self.driver is not None:
            try:
                async with self.driver.session(database=self.database) as session:
                    await session.run(
                        """
                        MERGE (c:Case {case_id: $case_id})
                        WITH c
                        UNWIND $entities AS item
                        MERGE (e:LegalEntity {entity_id: item.node_id})
                        SET e.name = item.text, e.type = item.label
                        MERGE (c)-[r:ASSOCIATED_WITH {relationship: item.rel_type}]->(e)
                        """,
                        {
                            "case_id": case_id,
                            "entities": [
                                {
                                    "node_id": f"{e.get('label', 'ENTITY').upper()}:{e.get('text', '').strip().replace(' ', '_')}",
                                    "text": e.get("text", "").strip(),
                                    "label": e.get("label", "ENTITY").upper(),
                                    "rel_type": "CITES" if "STATUTE" in e.get("label", "").upper() else "PARTY_TO",
                                }
                                for e in entities if e.get("text", "").strip()
                            ],
                        },
                    )
            except Exception as exc:
                logger.warning("Neo4j Pehchaan entity ingestion fell back to cache: %s", exc)

        return {"nodes": node_count, "relationships": rel_count}

    def get_cached_graph(self) -> dict[str, Any]:
        """Return the in-memory cached graph of statutes and precedents."""
        return {
            "nodes": list(self._cached_nodes.values()),
            "links": list(self._cached_links),
        }

    async def ingest_open_law_records(
        self,
        records: list[Any],
        *,
        session_factory: Optional[Callable[[], Any]] = None,
        fallback_to_supabase: bool = True,
        mirror_to_supabase: bool = False,
    ) -> dict[str, Any]:
        """Ingest Hindi & English official legal records into Neo4j; fall back to Supabase on connection failure."""
        if not records:
            return {"backend": "none", "fallback_triggered": False, "upserted": 0, "duplicates_skipped": 0}

        neo4j_batch: list[dict[str, Any]] = []
        for rec in records:
            text = (getattr(rec, "text", None) or getattr(rec, "content_text", None) or "").strip()
            lang = _detect_bilingual_lang(
                f"{getattr(rec, 'title_en', '')}\n{text}",
                explicit=(getattr(rec, "metadata", {}) or {}).get("language"),
            )
            official_url = clean_official_reference_url(
                getattr(rec, "source_url", None) or getattr(rec, "pdf_url", None)
            )
            neo4j_batch.append({
                "doc_id": getattr(rec, "doc_id", None) or getattr(rec, "citation", None) or getattr(rec, "title_en", ""),
                "title": (getattr(rec, "title_en", "") or "")[:500],
                "source_type": getattr(rec, "source_type", "JUDGMENT"),
                "court": getattr(rec, "court", None) or getattr(rec, "court_or_authority", None) or "Official Indian Legal Source",
                "jurisdiction": getattr(rec, "jurisdiction", None) or "India",
                "year": getattr(rec, "year", None),
                "citation": getattr(rec, "citation", None),
                "act_id": getattr(rec, "act_id", None),
                "section_number": getattr(rec, "section_number", None),
                "language": lang,
                "source_url": official_url,
                "text": text[:20_000],
            })

        neo4j_error: Optional[str] = None
        neo4j_written = False
        if self.driver is not None:
            try:
                async with self.driver.session(database=self.database) as session:
                    await session.run(
                        """
                        UNWIND $batch AS item
                        MERGE (d:LegalCaseDocument {doc_id: item.doc_id})
                        SET d.title = item.title,
                            d.source_type = item.source_type,
                            d.court = item.court,
                            d.jurisdiction = item.jurisdiction,
                            d.year = item.year,
                            d.citation = item.citation,
                            d.act_id = item.act_id,
                            d.section_number = item.section_number,
                            d.language = item.language,
                            d.source_url = item.source_url,
                            d.text = item.text,
                            d.updated_at = datetime()
                        FOREACH (_ IN CASE WHEN item.court IS NOT NULL AND item.court <> '' THEN [1] ELSE [] END |
                            MERGE (c:Court {name: item.court})
                            MERGE (d)-[:ADJUDICATED_BY]->(c)
                        )
                        FOREACH (_ IN CASE WHEN item.act_id IS NOT NULL AND item.act_id <> '' THEN [1] ELSE [] END |
                            MERGE (s:Statute {act_id: item.act_id})
                            MERGE (d)-[:INTERPRETS_STATUTE]->(s)
                        )
                        """,
                        {"batch": neo4j_batch},
                    )
                neo4j_written = True
            except Exception as exc:
                neo4j_error = str(exc)
                logger.warning("Neo4j batch ingestion failed (%s); falling back to Supabase PostgreSQL.", exc)
        else:
            neo4j_error = "Neo4j driver unavailable or disabled."

        if not neo4j_written and not fallback_to_supabase and not mirror_to_supabase:
            raise RuntimeError(f"Neo4j ingestion failed and Supabase fallback disabled: {neo4j_error}")

        if neo4j_written and not mirror_to_supabase:
            return {"backend": "neo4j", "fallback_triggered": False, "upserted": len(neo4j_batch), "duplicates_skipped": 0}

        from backend.legal_research.open_law_service import ingest_open_law_records_batch

        if session_factory is None:
            import backend.database.session as _db_session
            session_factory = (
                getattr(_db_session, "async_session_factory", None)
                or getattr(_db_session, "AsyncSessionLocal", None)
            )
            if session_factory is None:
                from sqlalchemy.ext.asyncio import async_sessionmaker
                engine = getattr(_db_session, "engine", None) or getattr(_db_session, "async_engine", None)
                if engine is None:
                    raise RuntimeError(f"Neo4j failed ({neo4j_error}) and no Supabase SQLAlchemy engine found.")
                session_factory = async_sessionmaker(engine, expire_on_commit=False)

        async with session_factory() as db_session:
            stats = await ingest_open_law_records_batch(db_session, records)
        return {
            "backend": "neo4j+supabase_postgres" if neo4j_written else "supabase_postgres",
            "fallback_triggered": not neo4j_written,
            "neo4j_reason": neo4j_error,
            "upserted": max(stats.get("upserted", 0), len(neo4j_batch) if neo4j_written else 0),
            "duplicates_skipped": stats.get("duplicates_skipped", 0),
        }
