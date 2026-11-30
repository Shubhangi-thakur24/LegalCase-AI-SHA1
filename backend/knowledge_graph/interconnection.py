"""Case Subgraph Isolation and Global Knowledge Graph Interconnection.

Manages individual case subgraphs and constructs bidirectional bridge
relationships connecting private case workspaces to the global legal knowledge
graph (Landmark Precedents, Statutes, Sections, and Peer Cases).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from backend.knowledge_graph.connection import get_neo4j_driver
from backend.knowledge_graph.nlp.citation_extractor import (
    LegalCitation,
    StatutoryInvocation,
    extract_judicial_citations,
    extract_statutory_invocations,
)

logger = logging.getLogger(__name__)


@dataclass
class CaseGraphData:
    """Nodes and links representing an interconnected case subgraph."""

    case_id: str
    nodes: list[dict[str, Any]] = field(default_factory=list)
    links: list[dict[str, Any]] = field(default_factory=list)
    connected_precedents: list[str] = field(default_factory=list)
    connected_sections: list[str] = field(default_factory=list)
    peer_case_ids: list[str] = field(default_factory=list)


# Process-wide memory fallback for case subgraphs and bridges
_LOCAL_CASE_GRAPHS: dict[str, dict[str, Any]] = {}
_LOCAL_GLOBAL_PRECEDENTS: dict[str, set[str]] = {}  # citation -> set of case_ids
_LOCAL_GLOBAL_SECTIONS: dict[str, set[str]] = {}    # section_id -> set of case_ids


class CaseSubgraphBridge:
    """Connects local case matters to the global legal precedent & statutory graph."""

    def __init__(self, database: str = "neo4j") -> None:
        self.database = database
        self.driver = get_neo4j_driver()

    async def link_case(
        self,
        case_id: str,
        case_title: str,
        citations: list[LegalCitation],
        sections: list[StatutoryInvocation],
        security_level: str = "PRIVATE",
        language: str = "en",
    ) -> CaseGraphData:
        """Link a case to global precedent and statutory nodes and find peer case connections."""
        case_node = {
            "id": f"case:{case_id}",
            "label": case_title,
            "type": "Case",
            "security_level": security_level,
            "language": language,
        }

        nodes_map: dict[str, dict[str, Any]] = {case_node["id"]: case_node}
        links: list[dict[str, Any]] = []
        connected_precedents: list[str] = []
        connected_sections: list[str] = []
        peer_case_ids: set[str] = set()

        # 1. Process Precedents
        for cite in citations:
            pid = f"precedent:{cite.canonical_citation.replace(' ', '_').lower()}"
            connected_precedents.append(cite.canonical_citation)
            nodes_map[pid] = {
                "id": pid,
                "label": cite.canonical_citation,
                "type": "Precedent",
                "court": cite.court,
                "year": cite.year,
            }
            links.append({
                "source": case_node["id"],
                "target": pid,
                "type": "CITES_PRECEDENT",
            })

            # Check peer cases
            if cite.canonical_citation in _LOCAL_GLOBAL_PRECEDENTS:
                for peer in _LOCAL_GLOBAL_PRECEDENTS[cite.canonical_citation]:
                    if peer != case_id:
                        peer_case_ids.add(peer)
            _LOCAL_GLOBAL_PRECEDENTS.setdefault(cite.canonical_citation, set()).add(case_id)

        # 2. Process Sections & Statutes
        for sec in sections:
            sid = f"section:{sec.act_code.lower()}_{sec.section_number.replace(' ', '_').lower()}"
            act_id = f"statute:{sec.act_code.lower()}"
            connected_sections.append(f"{sec.act_code} {sec.section_number}")

            nodes_map[sid] = {
                "id": sid,
                "label": f"{sec.act_code} {sec.section_number}",
                "type": "Section",
                "act_code": sec.act_code,
                "section_number": sec.section_number,
                "act_name_en": sec.act_name_en,
                "act_name_hi": sec.act_name_hi,
            }
            nodes_map[act_id] = {
                "id": act_id,
                "label": sec.act_name_en,
                "type": "Statute",
                "act_code": sec.act_code,
                "title_en": sec.act_name_en,
                "title_hi": sec.act_name_hi,
            }
            links.append({
                "source": case_node["id"],
                "target": sid,
                "type": "INVOKES_SECTION",
            })
            links.append({
                "source": sid,
                "target": act_id,
                "type": "PART_OF_ACT",
            })

            # Check peer cases
            sec_key = f"{sec.act_code}:{sec.section_number}"
            if sec_key in _LOCAL_GLOBAL_SECTIONS:
                for peer in _LOCAL_GLOBAL_SECTIONS[sec_key]:
                    if peer != case_id:
                        peer_case_ids.add(peer)
            _LOCAL_GLOBAL_SECTIONS.setdefault(sec_key, set()).add(case_id)

        # Add peer case relationships
        for peer_id in peer_case_ids:
            links.append({
                "source": case_node["id"],
                "target": f"case:{peer_id}",
                "type": "PRECEDENT_OVERLAP",
            })

        # Save to local in-memory fallback with incremental merge
        if case_id in _LOCAL_CASE_GRAPHS:
            prev = _LOCAL_CASE_GRAPHS[case_id]
            existing_nodes = {n["id"]: n for n in prev.get("nodes", [])}
            existing_nodes.update(nodes_map)

            link_keys = {(l["source"], l["target"], l["type"]) for l in prev.get("links", [])}
            merged_links = list(prev.get("links", []))
            for l in links:
                key = (l["source"], l["target"], l["type"])
                if key not in link_keys:
                    link_keys.add(key)
                    merged_links.append(l)

            merged_precedents = list(dict.fromkeys(prev.get("connected_precedents", []) + connected_precedents))
            merged_sections = list(dict.fromkeys(prev.get("connected_sections", []) + connected_sections))
            merged_peers = list(dict.fromkeys(prev.get("peer_case_ids", []) + list(peer_case_ids)))

            _LOCAL_CASE_GRAPHS[case_id] = {
                "case_id": case_id,
                "nodes": list(existing_nodes.values()),
                "links": merged_links,
                "connected_precedents": merged_precedents,
                "connected_sections": merged_sections,
                "peer_case_ids": merged_peers,
            }
        else:
            _LOCAL_CASE_GRAPHS[case_id] = {
                "case_id": case_id,
                "nodes": list(nodes_map.values()),
                "links": links,
                "connected_precedents": connected_precedents,
                "connected_sections": connected_sections,
                "peer_case_ids": list(peer_case_ids),
            }

        # If live Neo4j driver is active, merge into graph
        if self.driver is not None:
            try:
                async with self.driver.session(database=self.database) as session:
                    # Merge Case Node
                    await session.run(
                        """
                        MERGE (c:Case {case_id: $case_id})
                        SET c.title = $title,
                            c.security_level = $security_level,
                            c.language = $language,
                            c.updated_at = datetime()
                        """,
                        {
                            "case_id": case_id,
                            "title": case_title,
                            "security_level": security_level,
                            "language": language,
                        },
                    )

                    # Link Documents to Case
                    await session.run(
                        """
                        MATCH (c:Case {case_id: $case_id}), (d:LegalDocument {case_id: $case_id})
                        MERGE (c)-[:HAS_DOCUMENT]->(d)
                        """,
                        {"case_id": case_id},
                    )

                    # Batch Link Precedents via UNWIND
                    if citations:
                        c_batch = [
                            {"citation": cite.canonical_citation, "court": cite.court, "year": cite.year}
                            for cite in citations
                        ]
                        await session.run(
                            """
                            UNWIND $batch AS cite
                            MATCH (c:Case {case_id: $case_id})
                            MERGE (p:LandmarkPrecedent {citation: cite.citation})
                            SET p.court = cite.court, p.year = cite.year, p.updated_at = datetime()
                            MERGE (c)-[:CITES_PRECEDENT]->(p)
                            """,
                            {"case_id": case_id, "batch": c_batch},
                        )

                    # Batch Link Sections via UNWIND
                    if sections:
                        s_batch = [
                            {
                                "act_id": sec.act_code,
                                "act_name_en": sec.act_name_en,
                                "act_name_hi": sec.act_name_hi,
                                "section_id": f"{sec.act_code}:{sec.section_number.replace(' ', '_')}",
                                "section_number": sec.section_number,
                            }
                            for sec in sections
                        ]
                        await session.run(
                            """
                            UNWIND $batch AS sec
                            MATCH (c:Case {case_id: $case_id})
                            MERGE (s:Statute {act_id: sec.act_id})
                            SET s.title_en = sec.act_name_en, s.title_hi = sec.act_name_hi, s.updated_at = datetime()
                            MERGE (section:Section {section_id: sec.section_id})
                            SET section.section_number = sec.section_number, section.act_id = sec.act_id, section.updated_at = datetime()
                            MERGE (section)-[:PART_OF_ACT]->(s)
                            MERGE (c)-[:INVOKES_SECTION]->(section)
                            """,
                            {"case_id": case_id, "batch": s_batch},
                        )
            except Exception as exc:
                logger.warning("Neo4j case linking fell back to local cache: %s", exc)

        return CaseGraphData(
            case_id=case_id,
            nodes=list(nodes_map.values()),
            links=links,
            connected_precedents=connected_precedents,
            connected_sections=connected_sections,
            peer_case_ids=list(peer_case_ids),
        )

    async def get_interconnected_case_graph(self, case_id: str) -> CaseGraphData:
        """Fetch the complete case subgraph and interconnected bridge nodes."""
        # 1. Check Neo4j if available
        if self.driver is not None:
            try:
                async with self.driver.session(database=self.database) as session:
                    query = """
                    MATCH (c:Case {case_id: $case_id})
                    OPTIONAL MATCH (c)-[r1:CITES_PRECEDENT]->(p:LandmarkPrecedent)
                    OPTIONAL MATCH (c)-[r2:INVOKES_SECTION]->(sec:Section)-[:PART_OF_ACT]->(s:Statute)
                    OPTIONAL MATCH (other:Case)-[:CITES_PRECEDENT]->(p) WHERE other.case_id <> $case_id
                    RETURN c, collect(DISTINCT p) AS precedents,
                           collect(DISTINCT sec) AS sections,
                           collect(DISTINCT s) AS statutes,
                           collect(DISTINCT other.case_id) AS peers
                    """
                    result = await session.run(query, {"case_id": case_id})
                    record = await result.single()
                    if record and record["c"]:
                        case = record["c"]
                        nodes = [{
                            "id": f"case:{case_id}",
                            "label": case.get("title", f"Case {case_id}"),
                            "type": "Case",
                        }]
                        links = []
                        precedents = []
                        sections = []

                        for p in record["precedents"]:
                            pid = f"precedent:{p['citation']}"
                            precedents.append(p["citation"])
                            nodes.append({"id": pid, "label": p["citation"], "type": "Precedent"})
                            links.append({"source": f"case:{case_id}", "target": pid, "type": "CITES_PRECEDENT"})

                        for sec in record["sections"]:
                            sid = f"section:{sec['section_id']}"
                            sections.append(sec["section_id"])
                            nodes.append({"id": sid, "label": sec.get("section_number", sid), "type": "Section"})
                            links.append({"source": f"case:{case_id}", "target": sid, "type": "INVOKES_SECTION"})

                        for s in record["statutes"]:
                            aid = f"statute:{s['act_id']}"
                            nodes.append({"id": aid, "label": s.get("title_en", aid), "type": "Statute"})

                        peers = [p for p in record["peers"] if p]
                        for peer_id in peers:
                            links.append({"source": f"case:{case_id}", "target": f"case:{peer_id}", "type": "PRECEDENT_OVERLAP"})

                        return CaseGraphData(
                            case_id=case_id,
                            nodes=nodes,
                            links=links,
                            connected_precedents=precedents,
                            connected_sections=sections,
                            peer_case_ids=peers,
                        )
            except Exception as exc:
                logger.warning("Neo4j get_interconnected_case_graph fell back to cache: %s", exc)

        # 2. Fallback to local cache
        if case_id in _LOCAL_CASE_GRAPHS:
            raw = _LOCAL_CASE_GRAPHS[case_id]
            return CaseGraphData(
                case_id=case_id,
                nodes=raw["nodes"],
                links=raw["links"],
                connected_precedents=raw["connected_precedents"],
                connected_sections=raw["connected_sections"],
                peer_case_ids=raw["peer_case_ids"],
            )

        return CaseGraphData(case_id=case_id, nodes=[], links=[])
