from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Dict, List, Optional

from backend.agents.base import BaseAgent
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.registry import AgentRegistry, get_registry
from backend.agents.schemas import AgentInput, AgentResult, WorkflowResult

logger = logging.getLogger(__name__)

SUTRADHAR_AGENT_ID = "orchestrator"
CITATION_VERIFY_LIMIT = 20
CITATION_VERIFY_CONCURRENCY = 5


class SutradharAgent(BaseAgent):
    agent_id = SUTRADHAR_AGENT_ID

    def __init__(self, registry: Optional[AgentRegistry] = None) -> None:
        self.registry = registry or get_registry()

    async def _run_stage(
        self,
        agent_id: str,
        agent_input: AgentInput,
        trace_id: str,
        context: AgentContext,
    ) -> AgentResult:
        agent = self.registry.get(agent_id)
        return await agent.execute(agent_input, trace_id, context)

    async def _verify_single_citation(
        self,
        citation: Any,
        base_input: AgentInput,
        trace_id: str,
        context: AgentContext,
        sem: asyncio.Semaphore,
    ) -> Dict[str, Any]:
        async with sem:
            try:
                verify_input = base_input.model_copy(
                    update={
                        "query": citation.source_ref or citation.citation_id,
                        "authorized_context": {
                            **(base_input.authorized_context or {}),
                            "source_id": citation.source_ref,
                            "passage": citation.passage or "",
                        },
                    }
                )
                checked = await self._run_stage("citation_verification", verify_input, trace_id, context)
                return checked.structured_data
            except Exception as exc:
                logger.warning(
                    "Citation verification failed for '%s': %s",
                    getattr(citation, "citation_id", "unknown"),
                    exc,
                )
                return {
                    "citation_id": getattr(citation, "citation_id", None),
                    "source_ref": getattr(citation, "source_ref", None),
                    "verified": False,
                    "error": type(exc).__name__,
                }

    async def _execute_ingestion_pipeline(
        self,
        agent_input: AgentInput,
        trace_id: str,
        context: AgentContext,
        started: float,
    ) -> WorkflowResult:
        """Runs Document Intelligence -> Classification -> Legal NER & Graph sequentially."""
        stages: List[str] = []
        warnings: List[str] = []
        errors: List[str] = []
        evidence: List[Any] = []
        citations: List[Any] = []
        agent_results: Dict[str, Any] = {}
        current_input = agent_input

        pipeline_order = ["document_intelligence", "document_classification", "legal_entity"]
        for stage_id in pipeline_order:
            if not self.registry.has(stage_id):
                warnings.append(f"Stage '{stage_id}' skipped (not registered).")
                continue
            try:
                res = await self._run_stage(stage_id, current_input, trace_id, context)
                agent_results[stage_id] = res.structured_data
                stages.extend(res.completed_stages)
                warnings.extend(res.warnings)
                errors.extend(res.errors)
                evidence.extend(res.evidence)
                citations.extend(res.citations)

                # Forward extracted structured output to the next stage in authorized_context
                updated_ctx = dict(current_input.authorized_context or {})
                updated_ctx[stage_id] = res.structured_data
                current_input = current_input.model_copy(update={"authorized_context": updated_ctx})
            except Exception as exc:
                logger.exception("Ingestion stage '%s' failed.", stage_id)
                errors.append(f"{stage_id} failed: {type(exc).__name__}")
                break

        status = (
            AgentStatus.SUCCESS
            if not errors and stages
            else AgentStatus.PARTIAL
            if stages
            else AgentStatus.FAILED
        )
        return WorkflowResult(
            status=status,
            structured_data={
                "workflow": "document_ingestion",
                "stages": stages,
                "agent_results": agent_results,
                "model": getattr(getattr(context, "llm", None), "model", None),
            },
            evidence=evidence,
            citations=citations,
            answer=None,
            completed_stages=stages,
            warnings=warnings,
            errors=errors,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    async def execute(self, agent_input: AgentInput, trace_id: str, context: AgentContext) -> WorkflowResult:
        started = time.perf_counter()
        auth_ctx = agent_input.authorized_context or {}
        workflow_type = str(auth_ctx.get("workflow", "research_and_verify")).lower()

        if workflow_type == "document_ingestion":
            return await self._execute_ingestion_pipeline(agent_input, trace_id, context, started)

        stages: List[str] = []
        warnings: List[str] = []
        errors: List[str] = []
        evidence: List[Any] = []
        citations: List[Any] = []
        agent_results: Dict[str, Any] = {}
        research: Optional[AgentResult] = None

        # 1. Run Legal Research (Khoj) and Court Registry Lookup (MilaanAgent) concurrently
        tasks: Dict[str, asyncio.Task[AgentResult]] = {}
        if self.registry.has("legal_research"):
            tasks["legal_research"] = asyncio.create_task(
                self._run_stage("legal_research", agent_input, trace_id, context)
            )

        if getattr(context, "ecourts_service", None) is not None and self.registry.has("case_retrieval"):
            registry_context = dict(auth_ctx)
            registry_context.pop("query", None)
            registry_input = agent_input.model_copy(
                update={"query": None, "authorized_context": registry_context}
            )
            tasks["case_retrieval"] = asyncio.create_task(
                self._run_stage("case_retrieval", registry_input, trace_id, context)
            )

        if tasks:
            gathered = await asyncio.gather(*tasks.values(), return_exceptions=True)
            for stage_key, outcome in zip(tasks.keys(), gathered):
                if isinstance(outcome, Exception):
                    logger.exception("Workflow stage '%s' failed.", stage_key, exc_info=outcome)
                    if stage_key == "legal_research":
                        errors.append(f"Legal research failed: {type(outcome).__name__}")
                    else:
                        warnings.append(f"Court register results unavailable ({type(outcome).__name__}).")
                    continue

                agent_results[stage_key] = outcome.structured_data
                stages.extend(outcome.completed_stages)
                warnings.extend(outcome.warnings)
                errors.extend(outcome.errors)
                evidence.extend(outcome.evidence)
                citations.extend(outcome.citations)
                if stage_key == "legal_research":
                    research = outcome

        # 2. Verify all citations concurrently with bounded semaphore
        checks: List[Dict[str, Any]] = []
        if citations and self.registry.has("citation_verification"):
            sem = asyncio.Semaphore(CITATION_VERIFY_CONCURRENCY)
            verify_tasks = [
                self._verify_single_citation(c, agent_input, trace_id, context, sem)
                for c in citations[:CITATION_VERIFY_LIMIT]
            ]
            checks = list(await asyncio.gather(*verify_tasks))
            if checks:
                stages.append("citation_verification.verify")
        agent_results["citation_verification"] = checks

        # 3. Executive Summarization (SaarAgent)
        answer = research.answer if research is not None else None
        if answer and self.registry.has("summarization"):
            try:
                summary_input = agent_input.model_copy(
                    update={
                        "query": answer,
                        "authorized_context": {
                            **auth_ctx,
                            "summary_type": "executive",
                            "detail_level": "brief",
                        },
                    }
                )
                summary = await self._run_stage("summarization", summary_input, trace_id, context)
                agent_results["summarization"] = summary.structured_data
                stages.extend(summary.completed_stages)
                warnings.extend(summary.warnings)
                errors.extend(summary.errors)
                if summary.status != AgentStatus.FAILED:
                    answer = summary.structured_data.get("overview") or answer
            except Exception as exc:
                logger.exception("Case summary workflow stage failed.")
                warnings.append(f"Summary unavailable ({type(exc).__name__}).")

        research_status = research.status if research is not None else AgentStatus.FAILED
        if research_status == AgentStatus.SUCCESS and not errors:
            status = AgentStatus.SUCCESS
        elif stages or answer:
            status = AgentStatus.PARTIAL
        else:
            status = AgentStatus.FAILED

        return WorkflowResult(
            status=status,
            structured_data={
                "workflow": workflow_type,
                "stages": stages,
                "agent_results": agent_results,
                "explainability": {
                    "total_citations": len(citations),
                    "verified_citations": sum(1 for c in checks if c.get("verified", True)),
                    "stages_executed": stages,
                },
                "model": getattr(getattr(context, "llm", None), "model", None),
            },
            evidence=evidence,
            citations=citations,
            answer=answer,
            completed_stages=stages,
            warnings=warnings,
            errors=errors,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )