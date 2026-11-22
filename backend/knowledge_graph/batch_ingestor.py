"""High-Performance Batch Ingestion Engine for Neo4j Knowledge Graph.

Ingests large collections of legal statutes, sections, and precedent documents
using optimized UNWIND Cypher transactions with streaming batch chunking.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from backend.knowledge_graph.connection import get_neo4j_driver
from backend.knowledge_graph.datasets.legal_corpus_loader import RawLegalRecord
from backend.knowledge_graph.nlp.bilingual_entity_extractor import BilingualLegalEntityExtractor
from backend.knowledge_graph.nlp.citation_extractor import KNOWN_STATUTES

logger = logging.getLogger(__name__)

BATCH_SIZE = 500


class BatchKnowledgeGraphIngestor:
    """Streams and ingests legal documents into Neo4j in high-throughput batches."""

    def __init__(self, database: str = "neo4j") -> None:
        self.database = database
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
                    meta = KNOWN_STATUTES.get(rec.act_code, {})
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
