from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from backend.agents.document_classification.agent import DocumentClassificationAgent
from backend.agents.document_intelligence.agent import DocumentIntelligenceAgent
from backend.agents.enums import WorkflowIntent
from backend.agents.schemas import AgentRequest


class DocAgentPipelineAdapter:
    """Adapts DocAgent + DocumentIntelligenceOrchestrator to DocumentIntelligenceAgent."""

    def __init__(self, doc_agent: Any, orchestrator: Any = None) -> None:
        self.doc_agent = doc_agent
        self.orchestrator = orchestrator

    async def process_document(
        self,
        doc_id: str,
        file_path: str,
        mime_type: Optional[str] = None,
        **_: Any,
    ) -> List[Dict[str, Any]]:
        extraction = await asyncio.to_thread(
            self.doc_agent.extract, Path(file_path), mime_type=mime_type
        )

        raw_pages = getattr(extraction, "pages", None)
        if raw_pages:
            pages = [
                {
                    "page_no": getattr(p, "page_number", idx),
                    "text": getattr(p, "text", ""),
                    "language": getattr(p, "language", None),
                    "confidence": getattr(p, "confidence", 0.92),
                    "unclear_spans": getattr(p, "unclear_spans", []),
                }
                for idx, p in enumerate(raw_pages, start=1)
            ]
        else:
            pages = [
                {
                    "page_no": 1,
                    "text": getattr(extraction, "normalized_text", "")
                    or getattr(extraction, "raw_text", ""),
                    "language": getattr(extraction, "language", None),
                    "confidence": getattr(extraction, "confidence", 0.92),
                    "unclear_spans": [],
                }
            ]

        if self.orchestrator is not None:
            intel = await asyncio.to_thread(
                self.orchestrator.process,
                file_path=file_path,
                languages="eng+hin",
                dpi=200,
            )
            if getattr(intel, "pages", None):
                for p_out, p_intel in zip(pages, intel.pages):
                    p_out["confidence"] = getattr(p_intel, "ocr_confidence", p_out["confidence"])
                    p_out["unclear_spans"] = getattr(p_intel, "unclear_spans", [])

        return pages


async def run_ingestion_agents(
    *,
    document_id: str,
    case_id: str,
    filename: str,
    file_path: str,
    mime_type: Optional[str],
    doc_agent: Any,
    intel_orchestrator: Any = None,
    translator: Any = None,
    llm_client: Any = None,
) -> Dict[str, Any]:
    """Executes DocumentIntelligenceAgent -> DocumentClassificationAgent with shared context."""
    adapter = DocAgentPipelineAdapter(doc_agent=doc_agent, orchestrator=intel_orchestrator)
    doc_intel_agent = DocumentIntelligenceAgent(pipeline_service=adapter, translator=translator)
    doc_class_agent = DocumentClassificationAgent(llm_client=llm_client)

    request = AgentRequest(
        request_id=str(uuid4()),
        intent=WorkflowIntent.INGEST_DOCUMENT,
        case_id=case_id,
        document_ids=[document_id],
        payload={
            "document_id": document_id,
            "filename": filename,
            "file_path": file_path,
            "mime_type": mime_type,
        },
    )

    context: Dict[str, Any] = {"prior_results": {}}

    intel_response = await doc_intel_agent.run(request, context)
    if not intel_response.success:
        raise RuntimeError(f"DocumentIntelligenceAgent failed: {intel_response.error}")

    context["prior_results"]["document_intelligence"] = intel_response.data

    class_response = await doc_class_agent.run(request, context)
    if not class_response.success:
        raise RuntimeError(f"DocumentClassificationAgent failed: {class_response.error}")

    return {
        "intelligence": intel_response.data,
        "classification": class_response.data,
        "traces": [
            intel_response.trace.model_dump(),
            class_response.trace.model_dump(),
        ],
        "citations": [c.model_dump() for c in intel_response.trace.citations],
    }