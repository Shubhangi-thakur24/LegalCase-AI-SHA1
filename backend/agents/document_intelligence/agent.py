"""Dox — the document intelligence agent.

Dox reads an authorized legal document and reports what was read: the
pages, the language, the confidence of the optical character
recognition when it was needed, and what could not be read. The class
that a workflow calls is ``DocAgent``.

Dox does not interpret the document. It hands the extracted text to the
classification agent and to the entity agent, which own that work, and
it reports the outcome of that handover without inventing a result when
one of them is unavailable.

The extraction is deterministic. The same document always produces the
same text, and no language model is used to read it.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from pydantic import ValidationError

from backend.agents.base import BaseAgent
from backend.agents.context import AgentContext
from backend.agents.enums import (
    AgentStatus,
    SourceType,
    VerificationStatus,
)
from backend.agents.schemas import (
    AgentInput,
    AgentResult,
    EvidenceItem,
)
from backend.document_intelligence.schemas import (
    DocExtractionRequest,
    DocExtractionResult,
    DocumentHandoff,
    DocumentReference,
    ProcessingStatus,
)
from backend.document_intelligence.service import DocumentIntelligenceService

logger = logging.getLogger(__name__)

DOC_AGENT_ID = "doc"

# A page is reported as a short excerpt. The full text stays with the
# document it came from.
EVIDENCE_EXCERPT_CHARS = 600

_DOCUMENTS_KEY = "documents"

_EXTRACTION_STAGE = "doc.extract"
_CLASSIFICATION_STAGE = "doc.classify"
_ENTITY_STAGE = "doc.entities"


class DocAgentInputError(Exception):
    """Raised when the request to the agent is not usable.

    The message is safe to return to the caller. It says what is wrong
    with the request and never what the document holds.
    """


class DocAgent(BaseAgent):
    """Read the documents a workflow is allowed to use."""

    agent_id = DOC_AGENT_ID

    def __init__(
        self,
        service: Optional[DocumentIntelligenceService] = None,
    ) -> None:
        self._service = service

    @property
    def service(self) -> DocumentIntelligenceService:
        if self._service is None:
            self._service = DocumentIntelligenceService()

        return self._service

    def extract(
        self,
        request: DocExtractionRequest,
    ) -> DocExtractionResult:
        """Read one document and report what was found."""

        return self.service.extract(request)

    def handoff(
        self,
        result: DocExtractionResult,
        *,
        entity_service: Any = None,
        classification_service: Any = None,
    ) -> DocumentHandoff:
        """Pass the extracted text to the agents that own the next step."""

        return self.service.handoff(
            result,
            entity_service=entity_service,
            classification_service=classification_service,
        )

    async def execute(
        self,
        agent_input: AgentInput,
        trace_id: str,
        context: AgentContext,
    ) -> AgentResult:
        """Read every requested document and report what was read."""

        started = time.perf_counter()

        try:
            documents = self._resolve_documents(agent_input, context)
        except DocAgentInputError as exc:
            return AgentResult(
                status=AgentStatus.FAILED,
                errors=[str(exc)],
                duration_ms=int((time.perf_counter() - started) * 1000),
            )

        results: list[DocExtractionResult] = []
        errors: list[str] = []
        warnings: list[str] = []
        evidence: list[EvidenceItem] = []
        handoffs: list[DocumentHandoff] = []
        completed_stages: list[str] = []

        for document in documents:
            request = self._build_request(document)

            try:
                result = self.extract(request)
            except (ValueError, FileNotFoundError) as exc:
                # These messages describe the file, not its content.
                errors.append(f"{document.document_id}: {exc}")
                continue
            except Exception:  # noqa: BLE001 - reported, never swallowed
                logger.exception(
                    "A document could not be read.",
                    extra={
                        "document_id": document.document_id,
                        "trace_id": trace_id,
                    },
                )
                errors.append(
                    f"{document.document_id}: The document could not be read."
                )
                continue

            results.append(result)
            evidence.extend(self._build_evidence(result))
            warnings.extend(result.warnings)
            errors.extend(
                f"{result.document_id}: {error}" for error in result.errors
            )

        if results:
            completed_stages.append(_EXTRACTION_STAGE)

            # Every document that was read is handed to the agents that
            # own the next step. A document that was not read is not
            # handed over, because there is nothing to hand over.
            for result in results:
                handoff = self.handoff(
                    result,
                    entity_service=context.entity_service,
                    classification_service=context.classification_service,
                )

                handoffs.append(handoff)
                warnings.extend(handoff.warnings)

                if handoff.document_label is not None:
                    completed_stages.append(_CLASSIFICATION_STAGE)

                if handoff.entities:
                    completed_stages.append(_ENTITY_STAGE)

        status = self._status(results, len(documents))

        return AgentResult(
            status=status,
            structured_data=self._structured_data(results, handoffs),
            evidence=evidence,
            completed_stages=completed_stages,
            warnings=warnings,
            errors=errors,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    @staticmethod
    def _status(
        results: list[DocExtractionResult],
        requested: int,
    ) -> AgentStatus:
        """Say how much of the work was done.

        A document that was only read in part did not succeed, even
        though some of it was read.
        """

        if not results:
            return AgentStatus.FAILED

        complete = [
            result
            for result in results
            if result.status == ProcessingStatus.COMPLETED
        ]

        partly_read = [
            result
            for result in results
            if result.status
            in {ProcessingStatus.PARTIAL, ProcessingStatus.LOW_QUALITY}
        ]

        if not complete:
            # Something was read, but nothing was read completely.
            if partly_read:
                return AgentStatus.PARTIAL

            return AgentStatus.FAILED

        if len(complete) < requested:
            return AgentStatus.PARTIAL

        return AgentStatus.SUCCESS

    @staticmethod
    def _build_request(document: DocumentReference) -> DocExtractionRequest:
        return DocExtractionRequest(
            document_id=document.document_id,
            storage_path=document.storage_path,
            filename=document.filename,
            mime_type=document.mime_type,
            file_size=document.file_size,
        )

    def _resolve_documents(
        self,
        agent_input: AgentInput,
        context: AgentContext,
    ) -> list[DocumentReference]:
        """Return the documents the request may read.

        A document that is not in the authorized scope is refused. The
        agent does not decide what may be seen.
        """

        supplied = agent_input.authorized_context.get(_DOCUMENTS_KEY)

        if not isinstance(supplied, list) or not supplied:
            raise DocAgentInputError("No document reference was supplied.")

        available: dict[str, DocumentReference] = {}

        for item in supplied:
            try:
                reference = DocumentReference.model_validate(item)
            except ValidationError:
                continue

            available[reference.document_id] = reference

        if not available:
            raise DocAgentInputError("No document reference was supplied.")

        requested = [str(item) for item in agent_input.document_ids]

        if requested:
            missing = [
                document_id
                for document_id in requested
                if document_id not in available
            ]

            if missing:
                raise DocAgentInputError(
                    "A requested document was not supplied."
                )

            documents = [available[document_id] for document_id in requested]
        else:
            documents = list(available.values())

        unauthorized = [
            document.document_id
            for document in documents
            if not context.is_document_authorized(document.document_id)
        ]

        if unauthorized:
            raise DocAgentInputError(
                "A document is outside the authorized scope of this case."
            )

        return documents

    @staticmethod
    def _build_evidence(result: DocExtractionResult) -> list[EvidenceItem]:
        items: list[EvidenceItem] = []

        for page in result.pages:
            excerpt = page.text[:EVIDENCE_EXCERPT_CHARS]

            if not excerpt.strip():
                continue

            source_id = f"{result.document_id}:p{page.page_number}"

            items.append(
                EvidenceItem(
                    evidence_id=source_id,
                    source_id=source_id,
                    passage_text=excerpt,
                    source_type=SourceType.EXTRACTED_PASSAGE,
                    document_id=result.document_id,
                    page_number=page.page_number,
                    retrieval_method=page.extraction_method,
                    verification_status=VerificationStatus.NOT_APPLICABLE,
                    provenance={
                        "extraction_method": page.extraction_method,
                        "is_ocr": page.is_ocr,
                        "language": page.language.value,
                        "quality_status": page.quality_status.value,
                        "ocr_confidence": page.ocr_confidence,
                        "document_language": result.language.value,
                    },
                )
            )

        return items

    @staticmethod
    def _structured_data(
        results: list[DocExtractionResult],
        handoffs: list[DocumentHandoff],
    ) -> dict[str, Any]:
        documents = [
            {
                "document_id": result.document_id,
                "status": result.status.value,
                "language": result.language.value,
                "extraction_method": result.extraction_method,
                "page_count": result.page_count,
                "total_pages": result.total_pages,
                "ocr_confidence": result.ocr_confidence,
                "needs_review": result.needs_review,
                "truncated": result.truncated,
                "quality_status": result.quality_status,
                "quality_metrics": result.quality_metrics,
                "quality_issues": list(result.quality_issues),
                "processing_time_ms": result.processing_time_ms,
                "warnings": list(result.warnings),
                "errors": list(result.errors),
                "pages": [
                    {
                        "page_number": page.page_number,
                        "extraction_method": page.extraction_method,
                        "ocr_confidence": page.ocr_confidence,
                        "quality_status": page.quality_status.value,
                        "language": page.language.value,
                        "char_count": page.char_count,
                        "warnings": list(page.warnings),
                        "errors": list(page.errors),
                    }
                    for page in result.pages
                ],
            }
            for result in results
        ]

        structured: dict[str, Any] = {"documents": documents}

        if handoffs:
            summaries = [
                {
                    "document_id": handoff.document_id,
                    "document_type": (
                        handoff.document_type.value
                        if handoff.document_type is not None
                        else None
                    ),
                    "document_label": handoff.document_label,
                    "classification_confidence": (
                        handoff.classification_confidence
                    ),
                    "entity_count": len(handoff.entities),
                }
                for handoff in handoffs
            ]

            # The first handover is kept under the name it has always
            # had, so that a reader of the result is not broken.
            structured["handoff"] = summaries[0]
            structured["handoffs"] = summaries

        return structured


DocumentIntelligenceAgent = DocAgent

__all__ = ["DOC_AGENT_ID", "DocAgent", "DocAgentInputError", "DocumentIntelligenceAgent"]

