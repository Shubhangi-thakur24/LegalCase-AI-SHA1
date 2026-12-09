from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from backend.rag.agentic.query_classifier import ToolType, QueryAnalysis
from backend.ecourts.client import ECourtsClient
from backend.ecourts.schemas import CaseRecord
from backend.services.ecourts_factory import get_ecourts_client
from backend.api.web_research import web_research_case
from backend.schemas.web_research import WebResearchRequest

logger = logging.getLogger(__name__)


@dataclass
class ToolResult:
    """Result from a single tool execution."""
    tool: ToolType
    success: bool
    data: Any = None
    error: str | None = None
    latency_ms: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


class ToolRouter:
    """Routes queries to appropriate retrieval tools based on intent."""
    
    def __init__(
        self,
        retriever: Any,
        graph_retriever: Any = None,
        ecourts_client: ECourtsClient | None = None,
    ) -> None:
        self.retriever = retriever
        self.graph_retriever = graph_retriever
        self._ecourts_client = ecourts_client
    
    async def execute_plan(
        self,
        *,
        query: str,
        case_id: str,
        allowed_document_ids: set[str],
        analysis: QueryAnalysis,
        top_k: int = 5,
        language: str = "en",
        request: Any = None,
        user: Any = None,
        db: Any = None,
        tenant_id: str | None = None,
        workspace_id: str | None = None,
        fallback_documents: list[dict[str, Any]] | None = None,
        mode: str = "all",
        allow_external_tools: bool = True,
    ) -> dict[ToolType, ToolResult]:
        """Execute the retrieval plan by running required tools in parallel."""

        required_tools = [ToolType.CASE_DOCS]
        if mode in {"all", "graph"} and self.graph_retriever is not None:
            required_tools.append(ToolType.KNOWLEDGE_GRAPH)
        if mode == "all" and allow_external_tools:
            required_tools.extend(
                tool for tool in analysis.required_tools
                if tool not in {ToolType.CASE_DOCS, ToolType.WEB_SEARCH}
            )
            required_tools.append(ToolType.WEB_SEARCH)

        tasks = []
        
        # Tool 1: case_docs - Always run first
        if ToolType.CASE_DOCS in required_tools:
            tasks.append(self._run_case_docs(
                query=query,
                case_id=case_id,
                allowed_document_ids=allowed_document_ids,
                top_k=top_k,
                tenant_id=tenant_id,
                workspace_id=workspace_id,
                fallback_documents=fallback_documents,
            ))

        if ToolType.KNOWLEDGE_GRAPH in required_tools:
            tasks.append(self._run_knowledge_graph(
                query=query,
                case_id=case_id,
                allowed_document_ids=allowed_document_ids,
                top_k=top_k,
            ))
        
        # Tool 2: ecourts_api - For precedents, CNR lookup, statutory provisions
        if ToolType.ECOURTS_API in required_tools:
            tasks.append(self._run_ecourts_api(
                query=query,
                analysis=analysis,
                top_k=top_k,
            ))
        
        # Tool 3: web_search - Fallback for broader commentary
        if ToolType.WEB_SEARCH in required_tools:
            tasks.append(self._run_web_search(
                query=query,
                case_id=case_id,
                language=language,
                top_k=top_k,
                request=request,
                user=user,
                db=db,
            ))
        
        # Run all tools in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        tool_results = {}
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error("Tool execution failed: %s", result)
                continue
            tool_results[result.tool] = result
        
        return tool_results

    async def _run_knowledge_graph(
        self,
        *,
        query: str,
        case_id: str,
        allowed_document_ids: set[str],
        top_k: int,
    ) -> ToolResult:
        start = time.perf_counter()
        try:
            results = await self.graph_retriever.retrieve(
                query=query,
                case_id=case_id,
                allowed_document_ids=allowed_document_ids,
                top_k=top_k,
            )
            return ToolResult(
                tool=ToolType.KNOWLEDGE_GRAPH,
                success=True,
                data=results,
                latency_ms=(time.perf_counter() - start) * 1000,
            )
        except Exception as exc:
            logger.warning("Case knowledge-graph retrieval failed: %s", exc)
            return ToolResult(
                tool=ToolType.KNOWLEDGE_GRAPH,
                success=False,
                error=str(exc),
                latency_ms=(time.perf_counter() - start) * 1000,
            )
    
    async def _run_case_docs(
        self,
        *,
        query: str,
        case_id: str,
        allowed_document_ids: set[str],
        top_k: int,
        tenant_id: str | None,
        workspace_id: str | None,
        fallback_documents: list[dict[str, Any]] | None,
    ) -> ToolResult:
        """Run case documents retrieval."""
        start = time.perf_counter()
        retrieval_error = None
        try:
            retrieved = await self.retriever.retrieve(
                query=query,
                case_id=case_id,
                allowed_document_ids=allowed_document_ids,
                top_k=top_k,
                tenant_id=tenant_id,
                workspace_id=workspace_id,
            )
        except Exception as exc:
            logger.warning("case_docs retrieval failed; trying authorized text fallback: %s", exc)
            retrieved, retrieval_error = [], str(exc)

        if not retrieved:
            retrieved = [
                item for item in fallback_documents or []
                if str(item.get("case_id")) == case_id
                and str(item.get("document_id")) in allowed_document_ids
                and isinstance(item.get("text"), str)
                and item["text"].strip()
            ][:top_k]
        return ToolResult(
            tool=ToolType.CASE_DOCS,
            success=bool(retrieved) or retrieval_error is None,
            data=retrieved,
            error=retrieval_error if not retrieved else None,
            latency_ms=(time.perf_counter() - start) * 1000,
        )
    
    async def _run_ecourts_api(
        self,
        *,
        query: str,
        analysis: QueryAnalysis,
        top_k: int,
    ) -> ToolResult:
        """Run eCourts API for precedents, CNR lookup, statutory provisions."""
        start = time.perf_counter()
        
        if self._ecourts_client is None:
            try:
                self._ecourts_client = get_ecourts_client()
            except Exception as exc:
                logger.warning("eCourts client unavailable (%s); trying Kanoon fallback.", exc)
                self._ecourts_client = None
        
        try:
            results = []
            entities = analysis.entities
            
            # CNR-based lookup if CNR found in query
            if self._ecourts_client is not None and "cnr" in entities:
                for cnr in entities["cnr"][:3]:  # Limit to 3 CNRs
                    try:
                        case_data = await self._ecourts_client.get_case(cnr)
                        case_payload = case_data.model_dump() if hasattr(case_data, "model_dump") else case_data
                        results.append({
                            "source": "ecourts_cnr", "cnr": cnr,
                            "filename": f"eCourts case record {cnr}",
                            "text": str(case_payload), "verified": True,
                        })
                    except Exception as exc:
                        logger.debug("CNR lookup failed for %s: %s", cnr, exc)
            
            # Search for precedents if query suggests it
            if self._ecourts_client is not None and any(kw in query.lower() for kw in ("precedent", "judgment", "binding", "authority", "case law")):
                try:
                    search_resp = await self._ecourts_client.search_cases(
                        query=query,
                        page_size=top_k,
                    )
                    results.extend({
                        "source": "ecourts_search",
                        "filename": f"eCourts record: {case.get('court_name') or case.get('case_type') or 'case'}",
                        "text": str(case), "verified": True,
                    } for case in map(self._serialize_case_record, search_resp.cases))
                except Exception as exc:
                    logger.debug("eCourts search failed: %s", exc)
            
            # Statutory provisions lookup
            if self._ecourts_client is not None and "statutory_provisions" in entities:
                for provision in entities["statutory_provisions"][:5]:
                    try:
                        # Parse act and section from provision string like "BNS 302"
                        parts = provision.split()
                        if len(parts) >= 2:
                            act_key = parts[0].lower()
                            section_num = parts[1]
                            act_resp = await self._ecourts_client.resolve_act(act_key)
                            if act_resp:
                                # Try to get the specific section
                                section_resp = await self._ecourts_client.get_act_section(
                                    act_key, section_num
                                )
                                results.append({
                                    "source": "ecourts_statutory",
                                    "provision": provision,
                                    "act_id": {"bnss": "bnss_2023", "bns": "bns_2023", "bsa": "bsa_2023", "ipc": "ipc_1860", "crpc": "crpc_1973", "iea": "iea_1872"}.get(act_key),
                                    "section_number": section_num,
                                    "filename": provision,
                                    "text": str({"act": act_resp, "section": section_resp}),
                                    "verified": True,
                                })
                    except Exception as exc:
                        logger.debug("Statutory lookup failed for %s: %s", provision, exc)
            
            # Fallback to Indian Kanoon API whenever eCourts returns no data or fails (e.g. 402 credits)
            if not results:
                try:
                    from backend.web_research.connectors.indian_kanoon import (
                        fetch_kanoon_doc_api,
                        resolve_kanoon_api_key,
                        search_kanoon_api,
                    )

                    if resolve_kanoon_api_key():
                        kanoon_res = await search_kanoon_api(query, top_k=min(max(1, top_k), 5))
                        docs = kanoon_res.get("docs") or []
                        for doc in docs[:2]:
                            try:
                                full = await fetch_kanoon_doc_api(doc["tid"])
                                text_body = full.get("text") or doc.get("headline") or full.get("title") or ""
                            except Exception:
                                text_body = doc.get("headline") or doc.get("title") or ""
                            results.append({
                                "source": "indian_kanoon_api",
                                "filename": doc["title"],
                                "label": doc["title"],
                                "court": doc.get("court"),
                                "publishdate": doc.get("publishdate"),
                                "source_url": doc["url"],
                                "text": text_body[:8000],
                                "verified": True,
                            })
                        for doc in docs[2:]:
                            results.append({
                                "source": "indian_kanoon_api",
                                "filename": doc["title"],
                                "label": doc["title"],
                                "court": doc.get("court"),
                                "publishdate": doc.get("publishdate"),
                                "source_url": doc["url"],
                                "text": doc.get("headline") or doc["title"],
                                "verified": True,
                            })
                except Exception as kanoon_exc:
                    logger.debug("Indian Kanoon API fallback failed: %s", kanoon_exc)

            latency_ms = (time.perf_counter() - start) * 1000
            return ToolResult(
                tool=ToolType.ECOURTS_API,
                success=bool(results),
                data=results,
                latency_ms=latency_ms,
            )
        except Exception as exc:
            latency_ms = (time.perf_counter() - start) * 1000
            logger.warning("eCourts API failed: %s", exc)
            return ToolResult(
                tool=ToolType.ECOURTS_API,
                success=False,
                error=str(exc),
                latency_ms=latency_ms,
            )
    
    def _serialize_case_record(self, record: CaseRecord) -> dict[str, Any]:
        """Serialize CaseRecord for inclusion in results."""
        return {
            "cnr": record.cnr,
            "case_type": record.case_type,
            "case_status": record.case_status,
            "court_name": record.court_name,
            "court_code": record.court_code,
            "filing_date": record.filing_date,
            "decision_date": record.decision_date,
            "judges": record.judges,
            "petitioners": record.petitioners,
            "respondents": record.respondents,
            "acts_and_sections": record.acts_and_sections,
            "order_count": record.order_count,
            "judgment_count": record.judgment_count,
            "has_orders": record.has_orders,
            "has_judgments": record.has_judgments,
            "source_provider": record.source_provider,
        }
    
    async def _run_web_search(
        self,
        *,
        query: str,
        case_id: str,
        language: str,
        top_k: int,
        request: Any,
        user: Any,
        db: Any,
    ) -> ToolResult:
        """Run web research for broader legal commentary (Tavily + connectors)."""
        start = time.perf_counter()
        effective_top_k = max(top_k, 10)
        sources: list[dict[str, Any]] = []
        try:
            if request is not None and db is not None:
                web_resp = await web_research_case(
                    request=request,
                    case_id=case_id,
                    payload=WebResearchRequest(
                        query=query,
                        language=language if language in {"en", "hi"} else "en",
                        top_k=effective_top_k,
                    ),
                    user=user,
                    db=db,
                )
                sources = [
                    {
                        "source": "web_search",
                        "filename": source.label or "Legal web source",
                        "label": source.label or "Legal web source",
                        "text": source.excerpt or source.label or "",
                        "source_url": source.url,
                        "verified": bool(source.url),
                        "verification_status": "verified" if source.url else "unverified",
                    }
                    for source in web_resp.sources
                    if source.excerpt or source.label
                ]

            if len(sources) < 10:
                from backend.web_research.connectors.tavily_search import TavilySearchConnector

                tavily = TavilySearchConnector(enabled=True)
                tavily_hits, _ = await tavily.search(query, top_k=effective_top_k)
                seen_urls = {s.get("source_url") for s in sources if s.get("source_url")}
                for hit in tavily_hits:
                    if hit.url in seen_urls:
                        continue
                    seen_urls.add(hit.url)
                    sources.append(
                        {
                            "source": "tavily",
                            "filename": hit.title,
                            "label": hit.title,
                            "text": hit.snippet or hit.title,
                            "source_url": hit.url,
                            "verified": True,
                            "verification_status": "verified",
                        }
                    )
                    if len(sources) >= effective_top_k:
                        break

            latency_ms = (time.perf_counter() - start) * 1000
            return ToolResult(
                tool=ToolType.WEB_SEARCH,
                success=bool(sources),
                data=sources,
                latency_ms=latency_ms,
            )
        except Exception as exc:
            latency_ms = (time.perf_counter() - start) * 1000
            logger.debug("Web search failed: %s", exc)
            return ToolResult(
                tool=ToolType.WEB_SEARCH,
                success=False,
                error=str(exc),
                latency_ms=latency_ms,
            )
    
__all__ = ["ToolRouter", "ToolResult"]
