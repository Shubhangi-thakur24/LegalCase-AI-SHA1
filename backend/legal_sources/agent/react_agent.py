"""ReAct Agent for Multi-Round Statutory Research.

Implements the 3-round iterative tool-calling loop:
1. Round 1: search_statutes() -> identify relevant sections
2. Round 2: Parallel read_statute_section() + lookup_statutory_crosswalk() for each section
3. Round 3: Synthesize grounded answer with verified citations
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, AsyncIterator, Optional

from backend.legal_sources.agent.schemas import (
    Step,
    StepStatus,
    Thought,
    Action,
    Observation,
    ReActState,
)
from backend.legal_sources.tools import (
    TOOL_REGISTRY,
    search_statutes,
    read_statute_section,
    lookup_statutory_crosswalk,
    StatuteHit,
    StatuteSection,
    TruncatedResponse,
    CrosswalkEntry,
)

logger = logging.getLogger(__name__)


# Step labels for the 3-round loop
STEP_LABELS = {
    1: "Reading your question",
    2: "Analyzing your question",
    3: "Looking up relevant statutes",
    4: "Reading the sections",
    5: "Looking up crosswalk mappings",
    6: "Reviewing retrieved text",
    7: "Preparing cited response",
    8: "Writing answer",
}


def _format_sse(event: str, data: dict[str, Any]) -> str:
    """Format a server-sent event."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def emit_step(state: ReActState, step_id: str, label: str, status: StepStatus, 
                   elapsed_ms: int = 0, tool_name: str = None, tool_args: dict = None,
                   tool_result: Any = None, error: str = None) -> str:
    """Emit a step event and update state."""
    step = next((s for s in state.steps if s.id == step_id), None)
    if not step:
        step = Step(id=step_id, label=label)
        state.steps.append(step)
    
    step.status = status
    if status == StepStatus.RUNNING:
        step.started_at = step.started_at or datetime.now()
    elif status == StepStatus.DONE:
        step.completed_at = datetime.now()
        if step.started_at:
            step.elapsed_ms = int((step.completed_at - step.started_at).total_seconds() * 1000)
        else:
            step.elapsed_ms = elapsed_ms
    step.tool_name = tool_name
    step.tool_args = tool_args or {}
    step.tool_result = tool_result
    step.error = error
    
    return _format_sse("step", {
        "id": step.id,
        "label": step.label,
        "status": step.status.value,
        "elapsed_ms": step.elapsed_ms,
    })


async def run_react_loop(
    query: str,
    max_rounds: int = 3,
    token_budget: int = 8000,
) -> AsyncIterator[str]:
    """Run the 3-round ReAct loop for statutory research.
    
    Yields SSE events: step, source, delta, suggestions, done
    """
    from datetime import datetime
    
    state = ReActState(query=query, max_rounds=max_rounds)
    t0 = time.perf_counter()
    
    # ============================================================
    # ROUND 1: Search for relevant statutes
    # ============================================================
    state.current_round = 1
    
    # Step 1: Reading question
    yield await emit_step(state, "step_1", STEP_LABELS[1], StepStatus.RUNNING)
    await asyncio.sleep(0.01)
    yield await emit_step(state, "step_1", STEP_LABELS[1], StepStatus.DONE, 
                         elapsed_ms=int((time.perf_counter() - t0) * 1000))
    
    # Step 2: Thinking
    yield await emit_step(state, "step_2", STEP_LABELS[2], StepStatus.RUNNING)
    state.thoughts.append(Thought(content=f"Identifying key legal concepts in: {query}"))
    await asyncio.sleep(0.01)
    yield await emit_step(state, "step_2", STEP_LABELS[2], StepStatus.DONE,
                         elapsed_ms=int((time.perf_counter() - t0) * 1000))
    
    # Step 3: Search statutes
    yield await emit_step(state, "step_3", STEP_LABELS[3], StepStatus.RUNNING, 
                         tool_name="search_statutes", tool_args={"query": query})
    
    try:
        statute_hits = await search_statutes(query)
    except Exception as e:
        logger.exception("search_statutes failed")
        yield await emit_step(state, "step_3", STEP_LABELS[3], StepStatus.ERROR,
                            error=str(e))
        yield _format_sse("error", {"code": "SEARCH_FAILED", "message": str(e)})
        return
    
    yield await emit_step(state, "step_3", STEP_LABELS[3], StepStatus.DONE,
                         elapsed_ms=int((time.perf_counter() - t0) * 1000),
                         tool_name="search_statutes", tool_args={"query": query},
                         tool_result={"hits_count": len(statute_hits)})
    
    # Emit source events for each hit
    for idx, hit in enumerate(statute_hits[:10]):
        source_event = {
            "doc_id": hit.source_document_id,
            "code": f"{hit.act_id.upper()} s.{hit.section}",
            "title": f"{hit.act_title} — Section {hit.section}" + (f": {hit.section_title}" if hit.section_title else ""),
            "kind": "Statute",
            "corpus": "Open India Law (India Code)",
            "url": f"/laws/{hit.act_id}/{hit.section}",
        }
        state.sources_emitted.append(source_event)
        yield _format_sse("source", source_event)
    
    if not statute_hits:
        yield _format_sse("done", {
            "status": "complete",
            "message": "No relevant statutes were found. This workflow searches statutory sources only; no judgments were searched.",
            "judgment_scope": "not_searched",
            "citations": [],
        })
        return
    
    # ============================================================
    # ROUND 2: Read sections + Crosswalk lookups (parallel)
    # ============================================================
    state.current_round = 2
    
    # Step 4: Reading sections
    yield await emit_step(state, "step_4", STEP_LABELS[4], StepStatus.RUNNING)
    
    # Read top 5 sections in parallel
    read_tasks = []
    for hit in statute_hits[:5]:
        read_tasks.append(read_statute_section(hit.act_id, hit.section))
    
    section_results = await asyncio.gather(*read_tasks, return_exceptions=True)
    
    sections: list[StatuteSection] = []
    truncated_sections: list[TruncatedResponse] = []
    
    for hit, result in zip(statute_hits[:5], section_results):
        if isinstance(result, Exception):
            logger.warning("read_statute_section failed for %s s.%s: %s", hit.act_id, hit.section, result)
            continue
        if isinstance(result, StatuteSection):
            sections.append(result)
        elif isinstance(result, TruncatedResponse):
            truncated_sections.append(result)
    
    yield await emit_step(state, "step_4", STEP_LABELS[4], StepStatus.DONE,
                         elapsed_ms=int((time.perf_counter() - t0) * 1000),
                         tool_name="read_statute_section", 
                         tool_result={
                             "sections_read": len(sections),
                             "truncated_sections": [{
                                 "act_id": item.act_id,
                                 "section": item.section,
                                 "retrieved_up_to": item.retrieved_up_to,
                                 "remaining_subsections": item.remaining_subsections,
                             } for item in truncated_sections],
                         })
    
    # Step 5: Crosswalk lookups
    yield await emit_step(state, "step_5", STEP_LABELS[5], StepStatus.RUNNING)
    
    # Run crosswalk lookups concurrently using asyncio.to_thread for sync function
    crosswalk_tasks = []
    for hit in statute_hits[:5]:
        act_key = hit.act_id.upper().replace("-", "")
        crosswalk_tasks.append(asyncio.to_thread(lookup_statutory_crosswalk, act_key, hit.section))
    
    crosswalk_results = await asyncio.gather(*crosswalk_tasks, return_exceptions=True)
    
    crosswalks: list[CrosswalkEntry] = []
    for hit, result in zip(statute_hits[:5], crosswalk_results):
        if isinstance(result, Exception):
            logger.warning("lookup_statutory_crosswalk failed for %s s.%s: %s", hit.act_id, hit.section, result)
            continue
        if result:
            crosswalks.append(result)
    
    yield await emit_step(state, "step_5", STEP_LABELS[5], StepStatus.DONE,
                         elapsed_ms=int((time.perf_counter() - t0) * 1000),
                         tool_name="lookup_statutory_crosswalk",
                         tool_result={"mappings_found": len(crosswalks)})
    
    # ============================================================
    # ROUND 3: Synthesize answer
    # ============================================================
    state.current_round = 3
    
    # Step 6: Thinking (round 2)
    yield await emit_step(state, "step_6", STEP_LABELS[6], StepStatus.RUNNING)
    state.thoughts.append(Thought(content="Analyzing statute text and crosswalk mappings"))
    await asyncio.sleep(0.01)
    yield await emit_step(state, "step_6", STEP_LABELS[6], StepStatus.DONE,
                         elapsed_ms=int((time.perf_counter() - t0) * 1000))
    
    # Step 7: Thinking (round 3)  
    yield await emit_step(state, "step_7", STEP_LABELS[7], StepStatus.RUNNING)
    state.thoughts.append(Thought(content="Synthesizing grounded answer with citations"))
    await asyncio.sleep(0.01)
    yield await emit_step(state, "step_7", STEP_LABELS[7], StepStatus.DONE,
                         elapsed_ms=int((time.perf_counter() - t0) * 1000))
    
    # Step 8: Synthesize answer
    yield await emit_step(state, "step_8", STEP_LABELS[8], StepStatus.RUNNING)
    
    # Build grounded answer
    answer_parts = []
    citations_used = []
    citation_counter = 0
    
    for section in sections:
        citation_counter += 1
        cite_id = f"cite:statute:{section.act_id}_s{section.section}"
        citations_used.append({
            "source_ref": f"S{citation_counter}",
            "cite_id": cite_id,
            "doc_id": f"statute:{section.act_id}_s{section.section}",
            "code": f"{section.act_id.upper()} s.{section.section}",
            "title": f"{section.act_title} — Section {section.section}",
            "truncated": False,
        })
        
        answer_parts.append(
            f"**{section.act_title} — Section {section.section}**"
            f"({section.section_title})\n\n"
            f"{section.text}\n\n"
            f"[{cite_id}]"
        )
    
    # Add crosswalk information
    if crosswalks:
        answer_parts.append("\n**Statutory Crosswalk:**")
        for cw in crosswalks:
            answer_parts.append(
                f"- {cw.source_statute} s.{cw.source_section} → "
                f"{cw.target_statute} s.{cw.target_section} "
                f"({cw.equivalence}) — {cw.offense_title}"
            )
    
    # Include each retrieved partial text and disclose exactly what remains unread.
    for truncated in truncated_sections:
        citation_counter += 1
        cite_id = f"cite:statute:{truncated.act_id}_s{truncated.section}"
        citations_used.append({
            "source_ref": f"S{citation_counter}",
            "cite_id": cite_id,
            "doc_id": f"statute:{truncated.act_id}_s{truncated.section}",
            "code": f"{truncated.act_id.upper()} s.{truncated.section}",
            "title": f"{truncated.act_title} — Section {truncated.section}",
            "truncated": True,
            "retrieved_up_to": truncated.retrieved_up_to,
            "remaining_subsections": truncated.remaining_subsections,
        })
        answer_parts.append(
            f"**{truncated.act_title} — Section {truncated.section}** "
            f"({truncated.section_title})\n\n{truncated.partial_text}\n\n[{cite_id}]\n\n"
            f"> **Truncation disclosure:** The retrieved text cuts off after "
            f"{truncated.retrieved_up_to}. I have not reviewed the remaining "
            f"sub-sections: {truncated.remaining_subsections}. Consult the linked source for the complete section."
        )

    if not sections and not truncated_sections:
        answer_parts.append("Matching statutes were found, but their full text could not be retrieved, so I cannot summarize their provisions.")
    answer_parts.append(
        "**Research scope:** This workflow searched statutory sources only. "
        "It did not retrieve or verify judgments, so I cannot identify or summarize case-law authorities from this result. "
        "Use a judgments-enabled research workflow or provide a case citation for case-law research."
    )
    
    final_answer = "\n\n".join(answer_parts)
    state.final_answer = final_answer
    
    # Generate follow-up suggestions
    suggestions = []
    if sections:
        first = sections[0]
        suggestions.append(f"Explain the conditions under {first.act_id.upper()} s.{first.section}")
        if crosswalks:
            cw = crosswalks[0]
            suggestions.append(f"Compare {cw.source_statute} s.{cw.source_section} with {cw.target_statute} s.{cw.target_section}")
        suggestions.append(f"What other statutory sections relate to {first.act_id.upper()} s.{first.section}?")
    state.suggestions = suggestions[:5]
    
    yield await emit_step(state, "step_8", STEP_LABELS[8], StepStatus.DONE,
                         elapsed_ms=int((time.perf_counter() - t0) * 1000))
    
    # Emit delta events (stream the answer)
    chunk_size = 500
    for i in range(0, len(final_answer), chunk_size):
        chunk = final_answer[i:i + chunk_size]
        yield _format_sse("delta", {"text": chunk})
        await asyncio.sleep(0.01)
    
    # Emit suggestions
    yield _format_sse("suggestions", {"items": suggestions})
    
    # Emit done
    total_ms = int((time.perf_counter() - t0) * 1000)
    yield _format_sse("done", {
        "status": "complete",
        "total_steps": len(state.steps),
        "total_duration_ms": total_ms,
        "citations": citations_used,
        "suggestions": suggestions,
        "judgment_scope": "not_searched",
    })


# Import datetime at module level for step emission
from datetime import datetime

