from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from backend.agents.context import AgentContext
from backend.agents.enums import SourceType, VerificationStatus
from backend.agents.schemas import EvidenceItem

logger = logging.getLogger(__name__)


@dataclass
class UnifiedCaseHit:
    source_provider: str          # "ecourts" | "knowledge_graph" | "open_indian_law" | "indian_kanoon"
    source_id: str                # CNR, Neo4j node ID, IK doc_id, or OpenLaw slug
    title: str
    passage_text: str
    court_name: Optional[str] = None
    case_type: Optional[str] = None
    filing_year: Optional[int] = None
    decision_year: Optional[int] = None
    acts_and_sections: list[str] = field(default_factory=list)
    full_text_retrieved: bool = False
    source_url: Optional[str] = None
    raw_score: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


async def fetch_from_ecourts(
    query: str,
    context: AgentContext,
    page_size: int = 5,
    page_number: int = 1,
) -> tuple[list[UnifiedCaseHit], list[str]]:
    service = getattr(context, "ecourts_service", None)
    if service is None:
        return [], ["eCourts service is not attached to context; skipped."]

    try:
        response = await service.search_cases(
            query, page_size=page_size, page_number=page_number
        )
        from backend.ecourts.client import render_case_record

        hits: list[UnifiedCaseHit] = []
        for rec in response.cases:
            identifier = rec.case_identifier or rec.cnr or rec.id or "unknown"
            hits.append(
                UnifiedCaseHit(
                    source_provider="ecourts",
                    source_id=str(identifier),
                    title=f"{rec.case_type or 'Case'} {rec.registration_number or identifier}",
                    passage_text=render_case_record(rec),
                    court_name=rec.court_name,
                    case_type=rec.case_type,
                    filing_year=rec.filing_year,
                    decision_year=rec.decision_year,
                    acts_and_sections=list(rec.acts_and_sections or []),
                    full_text_retrieved=False,
                    raw_score=0.5,
                    metadata={
                        "cnr": rec.cnr,
                        "case_status": rec.case_status,
                        "judges": list(rec.judges or []),
                        "has_judgments": rec.has_judgments,
                        "has_orders": rec.has_orders,
                    },
                )
            )
        return hits, list(response.warnings or [])
    except Exception as exc:
        logger.warning("eCourts retrieval degraded: %s", exc)
        return [], [f"eCourts lookup skipped ({type(exc).__name__})."]


async def fetch_from_knowledge_graph(
    query: str,
    context: AgentContext,
    limit: int = 5,
) -> tuple[list[UnifiedCaseHit], list[str]]:
    """Query Neo4j graph retriever (Precedents, Statutes, Cited_By edges)."""
    kg_service = getattr(context, "graph_retriever", None) or getattr(context, "neo4j_service", None)
    if kg_service is None:
        try:
            from backend.legal_research.graph_retriever import GraphRetriever
            kg_service = GraphRetriever()
        except Exception:
            return [], ["Knowledge Graph service unavailable; skipped."]

    try:
        # Supports either async or sync retriever methods
        if asyncio.iscoroutinefunction(getattr(kg_service, "search", None)):
            records = await kg_service.search(query=query, limit=limit)
        elif hasattr(kg_service, "search"):
            records = await asyncio.to_thread(kg_service.search, query, limit)
        else:
            records = await asyncio.to_thread(kg_service.retrieve, query, limit)

        hits: list[UnifiedCaseHit] = []
        for idx, item in enumerate(records or [], start=1):
            data = item if isinstance(item, dict) else item.__dict__
            node_id = str(data.get("id") or data.get("citation") or f"kg-{idx}")
            hits.append(
                UnifiedCaseHit(
                    source_provider="knowledge_graph",
                    source_id=node_id,
                    title=data.get("title") or data.get("case_name") or node_id,
                    passage_text=data.get("summary") or data.get("text") or data.get("passage", ""),
                    court_name=data.get("court") or data.get("court_name"),
                    case_type=data.get("case_type", "Judgment"),
                    decision_year=data.get("year") or data.get("decision_year"),
                    acts_and_sections=list(data.get("sections") or data.get("acts_and_sections") or []),
                    full_text_retrieved=bool(data.get("text")),
                    raw_score=float(data.get("score", 0.75)),
                    metadata={"graph_relations": data.get("relations", [])},
                )
            )
        return hits, []
    except Exception as exc:
        logger.warning("Knowledge Graph retrieval failed: %s", exc)
        return [], [f"Knowledge Graph lookup skipped ({type(exc).__name__})."]


async def fetch_from_open_indian_law(
    query: str,
    context: AgentContext,
    limit: int = 5,
) -> tuple[list[UnifiedCaseHit], list[str]]:
    """Query local/indexed Open Indian Law repo (backend/legal_research/open_law_service.py)."""
    open_law = getattr(context, "open_law_service", None)
    if open_law is None:
        try:
            from backend.legal_research.open_law_service import OpenLawService
            open_law = OpenLawService()
        except Exception:
            return [], ["Open Indian Law service unavailable; skipped."]

    try:
        if asyncio.iscoroutinefunction(getattr(open_law, "search", None)):
            results = await open_law.search(query=query, limit=limit)
        else:
            results = await asyncio.to_thread(open_law.search, query, limit)

        hits: list[UnifiedCaseHit] = []
        for idx, doc in enumerate(results or [], start=1):
            data = doc if isinstance(doc, dict) else doc.__dict__
            doc_id = str(data.get("id") or data.get("citation") or f"openlaw-{idx}")
            hits.append(
                UnifiedCaseHit(
                    source_provider="open_indian_law",
                    source_id=doc_id,
                    title=data.get("title") or data.get("case_title") or doc_id,
                    passage_text=data.get("text") or data.get("excerpt") or "",
                    court_name=data.get("court") or "Supreme Court / High Court",
                    case_type=data.get("doc_type") or "Judgment",
                    decision_year=data.get("year"),
                    acts_and_sections=list(data.get("sections") or []),
                    full_text_retrieved=True,
                    source_url=data.get("url"),
                    raw_score=float(data.get("score", 0.70)),
                    metadata={"citation": data.get("citation")},
                )
            )
        return hits, []
    except Exception as exc:
        logger.warning("Open Indian Law retrieval failed: %s", exc)
        return [], [f"Open Indian Law lookup skipped ({type(exc).__name__})."]


async def fetch_from_indian_kanoon(
    query: str,
    context: AgentContext,
    limit: int = 5,
) -> tuple[list[UnifiedCaseHit], list[str]]:
    """Query Indian Kanoon API / client."""
    ik_service = getattr(context, "indian_kanoon_service", None)
    if ik_service is None:
        return [], ["Indian Kanoon service not configured; skipped."]

    try:
        if asyncio.iscoroutinefunction(getattr(ik_service, "search", None)):
            docs = await ik_service.search(query=query, max_results=limit)
        else:
            docs = await asyncio.to_thread(ik_service.search, query, limit)

        hits: list[UnifiedCaseHit] = []
        for idx, doc in enumerate(docs or [], start=1):
            data = doc if isinstance(doc, dict) else doc.__dict__
            tid = str(data.get("tid") or data.get("doc_id") or f"ik-{idx}")
            hits.append(
                UnifiedCaseHit(
                    source_provider="indian_kanoon",
                    source_id=tid,
                    title=data.get("title") or f"Indian Kanoon Doc {tid}",
                    passage_text=data.get("headline") or data.get("fragment") or data.get("text", ""),
                    court_name=data.get("docsource") or data.get("court"),
                    case_type="Judgment",
                    decision_year=data.get("year"),
                    acts_and_sections=list(data.get("sections") or []),
                    full_text_retrieved=bool(data.get("full_text")),
                    source_url=data.get("url") or f"https://indiankanoon.org/doc/{tid}/",
                    raw_score=float(data.get("score", 0.65)),
                    metadata={"tid": tid, "numcites": data.get("numcites", 0)},
                )
            )
        return hits, []
    except Exception as exc:
        logger.warning("Indian Kanoon retrieval failed: %s", exc)
        return [], [f"Indian Kanoon lookup skipped ({type(exc).__name__})."]