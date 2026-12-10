import logging
from uuid import UUID
from fastapi import APIRouter, HTTPException, status, Depends, Query
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.knowledge_graph.connection import verify_neo4j_connection
from backend.knowledge_graph.repository import KnowledgeGraphRepository
from backend.core.dependencies import get_current_user
from backend.core.case_permission import get_authorized_case
from backend.database.models.user import User
from backend.database.models.document import Document
from backend.database.session import get_db

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/knowledge-graph",
    tags=["Knowledge Graph"],
)


@router.get("/health")
async def knowledge_graph_health():
    """Report graph connectivity without exposing credentials."""
    result = await verify_neo4j_connection()
    if not result.get("connected", False):
        return {
            "status": "unavailable",
            "mode": "case_database_projection",
            "connected": False,
            "engine": None,
            "case_graph_fallback": "document_text_projection",
        }
    return {
        "status": "connected",
        **result,
    }


async def _build_case_subgraph_from_db(
    db: AsyncSession,
    case_id: UUID,
    case: Any,
    limit: int = 100,
) -> dict[str, Any]:
    from backend.knowledge_graph.nlp.bilingual_entity_extractor import BilingualLegalEntityExtractor
    from backend.knowledge_graph.nlp.hindi_legal_processor import (
        extract_hindi_legal_entities,
        is_devanagari_text,
    )

    nodes: dict[str, dict[str, Any]] = {}
    links: list[dict[str, Any]] = []

    case_node_id = f"case:{case_id}"
    nodes[case_node_id] = {
        "id": case_node_id,
        "label": getattr(case, "title", "Case Workspace")[:40],
        "type": "case",
    }

    doc_rows = (await db.scalars(select(Document).where(Document.case_id == case_id))).all()
    extractor = BilingualLegalEntityExtractor()

    for doc in doc_rows:
        if len(nodes) >= limit:
            break
        doc_node_id = f"doc:{doc.id}"
        nodes[doc_node_id] = {
            "id": doc_node_id,
            "label": doc.filename or "Document",
            "type": "document",
        }
        links.append({"source": case_node_id, "target": doc_node_id, "type": "HAS_DOCUMENT"})

        text = doc.normalized_text or doc.raw_text or ""
        if not text.strip():
            continue

        entities = extractor.extract_entities(text[:15000])
        for ent in entities[:12]:
            if len(nodes) >= limit:
                break
            ent_node_id = ent.entity_id
            nodes[ent_node_id] = {
                "id": ent_node_id,
                "label": ent.name,
                "type": ent.entity_type.lower(),
            }
            links.append({"source": doc_node_id, "target": ent_node_id, "type": "MENTIONS"})

        if is_devanagari_text(text):
            hindi_ents = extract_hindi_legal_entities(text)
            for sec in hindi_ents.sections[:6]:
                if len(nodes) >= limit:
                    break
                sec_id = f"sec:hi:{sec.section_number}"
                nodes[sec_id] = {
                    "id": sec_id,
                    "label": f"धारा {sec.section_number} ({sec.statute_inferred})",
                    "type": "section",
                }
                links.append({"source": doc_node_id, "target": sec_id, "type": "MENTIONS"})
                if sec.bns_equivalent:
                    bns_id = f"sec:bns:{sec.bns_equivalent}"
                    nodes[bns_id] = {
                        "id": bns_id,
                        "label": f"BNS: {sec.bns_equivalent}",
                        "type": "statute",
                    }
                    links.append({"source": sec_id, "target": bns_id, "type": "BNS_EQUIVALENT"})

            if hindi_ents.police_station:
                ps_id = f"ps:{hindi_ents.police_station}"
                nodes[ps_id] = {
                    "id": ps_id,
                    "label": f"थाना: {hindi_ents.police_station}",
                    "type": "police_station",
                }
                links.append({"source": doc_node_id, "target": ps_id, "type": "JURISDICTION"})

    return {"nodes": list(nodes.values()), "links": links}


# -------------------------------------------------------------------------
# GRAPH 2: GLOBAL PRECEDENT KNOWLEDGE GRAPH (verified landmark cases)
# -------------------------------------------------------------------------

@router.get("/global")
async def get_global_knowledge_graph_summary(
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve summary metrics from Neo4j primary, falling back to Supabase PostgreSQL."""
    from backend.knowledge_graph.global_corpus_graph import get_global_legal_corpus_graph
    from backend.knowledge_graph.connection import get_neo4j_driver
    from backend.legal_research.open_law_service import count_open_law_catalog

    summary = get_global_legal_corpus_graph().get_summary()
    driver = get_neo4j_driver()
    if driver is not None:
        try:
            async with driver.session() as neo_session:
                res = await neo_session.run("MATCH (d:LegalCaseDocument) RETURN count(d) AS total")
                rec = await res.single()
                if rec and rec["total"]:
                    summary["backend"] = "neo4j"
                    summary["indexed_documents"] = int(rec["total"])
                    return summary
        except Exception as exc:
            logger.info("Neo4j global summary failed, falling back to Supabase: %s", exc)

    try:
        sb_count = await count_open_law_catalog(db)
        summary["backend"] = "supabase_postgres"
        summary["indexed_documents"] = sb_count
    except Exception:
        summary["backend"] = "in_memory_graph"
    return summary


@router.get("/global/search")
async def search_global_knowledge_graph(
    q: str = Query(default="", min_length=0, max_length=500),
    limit: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Search Hindi & English legal documents in Neo4j primary with automatic Supabase PostgreSQL fallback."""
    from backend.knowledge_graph.global_corpus_graph import get_global_legal_corpus_graph
    from backend.knowledge_graph.connection import get_neo4j_driver
    from backend.legal_research.open_law_service import search_open_law_catalog

    driver = get_neo4j_driver()
    if driver is not None:
        try:
            async with driver.session() as neo_session:
                res = await neo_session.run(
                    """
                    MATCH (d:LegalCaseDocument)
                    WHERE $q = '' OR toLower(d.title) CONTAINS toLower($q)
                       OR toLower(coalesce(d.citation, '')) CONTAINS toLower($q)
                       OR toLower(coalesce(d.text, '')) CONTAINS toLower($q)
                    RETURN d.doc_id AS id, d.title AS title, d.citation AS citation,
                           d.court AS court, d.year AS year, d.language AS language,
                           d.source_url AS source_url, left(coalesce(d.text, ''), 320) AS ratio
                    LIMIT $limit
                    """,
                    {"q": q.strip(), "limit": limit},
                )
                rows = [dict(r) async for r in res]
                if rows:
                    return {
                        "query": q,
                        "backend": "neo4j",
                        "total_results": len(rows),
                        "total_corpus_cases": len(rows),
                        "results": rows,
                    }
        except Exception as exc:
            logger.info("Neo4j global search failed, falling back to Supabase: %s", exc)

    try:
        sb_rows = await search_open_law_catalog(db, q, limit=limit)
        if sb_rows:
            results = [
                {
                    "id": r.doc_id,
                    "title": r.title,
                    "citation": r.citation_or_number,
                    "court": r.court_or_authority,
                    "year": r.publication_date,
                    "language": r.language,
                    "source_url": r.source_url,
                    "ratio": (r.full_text or "")[:320],
                }
                for r in sb_rows
            ]
            return {
                "query": q,
                "backend": "supabase_postgres",
                "total_results": len(results),
                "total_corpus_cases": len(results),
                "results": results,
            }
    except Exception as exc:
        logger.info("Supabase global KG fallback unavailable: %s", exc)

    corpus = get_global_legal_corpus_graph()
    results = corpus.search(query=q, limit=limit)
    return {
        "query": q,
        "backend": "in_memory_graph",
        "total_results": len(results),
        "total_corpus_cases": len(corpus.nodes),
        "results": results,
    }


@router.get("/global/subgraph")
async def get_global_knowledge_graph_subgraph(
    center_id: str | None = Query(default=None),
    cluster: str | None = Query(default=None),
    limit: int = Query(default=60, ge=10, le=200),
) -> dict[str, Any]:
    """Retrieve nodes and links from the global verified precedent graph for visual explorer."""
    from backend.knowledge_graph.global_corpus_graph import get_global_legal_corpus_graph
    corpus = get_global_legal_corpus_graph()
    return corpus.get_subgraph(center_id=center_id, cluster=cluster, limit=limit)


# -------------------------------------------------------------------------
# GRAPH 1: INDIVIDUAL CASE KNOWLEDGE GRAPH
# -------------------------------------------------------------------------

@router.get("/cases/{case_id}")
async def get_case_graph(
    case_id: UUID,
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve nodes and edges for individual case visual knowledge graph exploration."""
    case = await get_authorized_case(
        case_id=case_id,
        user=current_user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    try:
        repo = KnowledgeGraphRepository()
        if repo.driver is not None:
            return await repo.get_case_subgraph(case_id=str(case_id), limit=limit)
    except Exception as exc:
        logger.info("Neo4j driver not available, generating graph from case repository: %s", exc)

    return await _build_case_subgraph_from_db(db, case_id=case_id, case=case, limit=limit)

