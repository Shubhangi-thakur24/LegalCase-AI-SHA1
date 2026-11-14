"""Pehchaan — the legal entity extraction agent.

Pehchaan reads the text that Dox has extracted and hands it back as
structured entities and as the relations the text states. It never
decides what the document means, never takes the role of a person from
a name, and never records a relation because two names happen to be
near each other. Every mention keeps the page it was found on, the
offsets inside that page, and the confidence the model gave it.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from pydantic import ValidationError

from backend.agent_orchestration.base import BaseAgent
from backend.agent_orchestration.context import AgentContext
from backend.agent_orchestration.enums import (
    AgentStatus,
    SourceType,
    VerificationStatus,
)
from backend.agent_orchestration.schemas import (
    AgentInput,
    AgentResult,
    EvidenceItem,
)
from backend.document_intelligence.schemas import (
    DocExtractionRequest,
    DocExtractionResult,
    DocumentReference,
)
from backend.legal_entity.schemas import (
    EntityExtractionResult,
    ExtractionStatus,
    LegalEntityRecord,
    LegalRelationshipRecord,
)
from backend.legal_entity.service import PehchaanService

logger = logging.getLogger(__name__)

PEHCHAAN_ID = "pehchaan"

_EXTRACTION_STAGE = "legal_entity.extract"

_DOCUMENTS_KEY = "documents"
_EXTRACTION_RESULTS_KEY = "extraction_results"


class PehchaanInputError(Exception):
    """The request to the agent is not usable.

    The message is safe to return to the caller. It says what is
    wrong with the request and never what the document holds.
    """


class PehchaanAgent(BaseAgent):
    """Read the legal entities and the relations of a document."""

    agent_id = PEHCHAAN_ID

    def __init__(self, service: Optional[PehchaanService] = None) -> None:
        self._service = service

    @property
    def service(self) -> PehchaanService:
        if self._service is None:
            self._service = PehchaanService()

        return self._service

    async def execute(
        self,
        agent_input: AgentInput,
        trace_id: str,
        context: AgentContext,
    ) -> AgentResult:
        """Read every document the request is allowed to read."""

        started = time.perf_counter()

        try:
            documents = self._resolve_documents(agent_input, context)
        except PehchaanInputError as exc:
            return AgentResult(
                status=AgentStatus.FAILED,
                errors=[str(exc)],
                duration_ms=int((time.perf_counter() - started) * 1000),
            )

        results: list[EntityExtractionResult] = []
        warnings: list[str] = []
        errors: list[str] = []
        evidence: list[EvidenceItem] = []

        for document in documents:
            try:
                extraction = self._read(document)
            except PehchaanInputError as exc:
                errors.append(f"{document.document_id}: {exc}")
                continue
            except Exception:  # noqa: BLE001 - reported, never swallowed
                logger.exception(
                    "A document could not be read for entity extraction.",
                    extra={
                        "document_id": document.document_id,
                        "trace_id": trace_id,
                    },
                )
                errors.append(
                    f"{document.document_id}: The document could not be read."
                )
                continue

            result = self.service.extract_pages(
                extraction.pages,
                document_id=document.document_id,
                language=self._language(extraction),
            )

            results.append(result)
            warnings.extend(
                f"{document.document_id}: {warning}"
                for warning in result.warnings
            )
            errors.extend(
                f"{document.document_id}: {error}" for error in result.errors
            )
            evidence.extend(self._evidence(result))

        status = self._status(results)

        return AgentResult(
            status=status,
            structured_data=self._structured_data(results),
            evidence=evidence,
            completed_stages=(
                [_EXTRACTION_STAGE] if results else []
            ),
            warnings=warnings,
            errors=errors,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    # -- helpers ------------------------------------------------------------

    def _read(self, document: DocumentReference) -> DocExtractionResult:
        """Return the extracted text of a document.

        The text that Dox has already read is used when it is at
        hand. A document that was not read yet is read through the
        document intelligence pipeline, so that the agent can be run
        on its own.
        """

        cached = self._cached_extractions.get(document.document_id)

        if cached is not None:
            return cached

        from backend.document_intelligence.service import (
            DocumentIntelligenceService,
        )

        return DocumentIntelligenceService().extract(
            DocExtractionRequest(
                document_id=document.document_id,
                storage_path=document.storage_path,
                filename=document.filename,
                mime_type=document.mime_type,
                file_size=document.file_size,
            )
        )

    @property
    def _cached_extractions(self) -> dict[str, DocExtractionResult]:
        if not hasattr(self, "_extractions"):
            self._extractions: dict[str, DocExtractionResult] = {}

        return self._extractions

    @staticmethod
    def _language(extraction: DocExtractionResult) -> Optional[str]:
        language = extraction.language

        value = getattr(language, "value", language)

        if not isinstance(value, str) or value in {"unknown", ""}:
            return None

        return value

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
            raise PehchaanInputError("No document reference was supplied.")

        available: dict[str, DocumentReference] = {}

        for item in supplied:
            try:
                reference = DocumentReference.model_validate(item)
            except ValidationError:
                continue

            available[reference.document_id] = reference

        if not available:
            raise PehchaanInputError("No document reference was supplied.")

        requested = [str(item) for item in agent_input.document_ids]

        if requested:
            missing = [
                document_id
                for document_id in requested
                if document_id not in available
            ]

            if missing:
                raise PehchaanInputError(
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
            raise PehchaanInputError(
                "A document is outside the authorized scope of this case."
            )

        self._load_extractions(agent_input)

        return documents

    def _load_extractions(self, agent_input: AgentInput) -> None:
        """Keep the extractions Dox has already made, when there are any."""

        supplied = agent_input.authorized_context.get(
            _EXTRACTION_RESULTS_KEY
        )

        if not isinstance(supplied, list):
            return

        for item in supplied:
            try:
                extraction = DocExtractionResult.model_validate(item)
            except ValidationError:
                continue

            self._cached_extractions[extraction.document_id] = extraction

    @staticmethod
    def _status(results: list[EntityExtractionResult]) -> AgentStatus:
        if not results:
            return AgentStatus.FAILED

        if any(
            result.status == ExtractionStatus.FAILED for result in results
        ):
            return AgentStatus.FAILED

        if any(
            result.status == ExtractionStatus.PARTIAL for result in results
        ):
            return AgentStatus.PARTIAL

        return AgentStatus.SUCCESS

    @staticmethod
    def _evidence(result: EntityExtractionResult) -> list[EvidenceItem]:
        """Give every mention the passage it was read from."""

        items: list[EvidenceItem] = []

        for entity in result.entities:
            source_id = f"{result.document_id}:p{entity.page_number}"

            items.append(
                EvidenceItem(
                    evidence_id=entity.mention_id,
                    source_id=source_id,
                    passage_text=entity.mention,
                    source_type=SourceType.EXTRACTED_PASSAGE,
                    document_id=entity.document_id,
                    page_number=entity.page_number,
                    retrieval_method=entity.extraction_method,
                    verification_status=VerificationStatus.NOT_APPLICABLE,
                    provenance={
                        "entity_id": entity.entity_id,
                        "category": entity.category.value,
                        "role": entity.role,
                        "start": entity.start,
                        "end": entity.end,
                        "offset_reference": entity.offset_reference,
                        "confidence": entity.confidence,
                        "confidence_kind": entity.confidence_kind.value,
                    },
                )
            )

        return items

    @staticmethod
    def _structured_data(
        results: list[EntityExtractionResult],
    ) -> dict[str, Any]:
        return {
            "documents": [
                {
                    "document_id": result.document_id,
                    "status": result.status.value,
                    "language": result.language,
                    "entity_count": len(result.entities),
                    "relationship_count": len(result.relationships),
                    "entities": [
                        PehchaanAgent._entity(entity)
                        for entity in result.entities
                    ],
                    "relationships": [
                        PehchaanAgent._relationship(relation)
                        for relation in result.relationships
                    ],
                    "warnings": list(result.warnings),
                    "errors": list(result.errors),
                    "processing_metadata": dict(result.processing_metadata),
                }
                for result in results
            ]
        }

    @staticmethod
    def _entity(entity: LegalEntityRecord) -> dict[str, Any]:
        return entity.model_dump(mode="json")

    @staticmethod
    def _relationship(relation: LegalRelationshipRecord) -> dict[str, Any]:
        return relation.model_dump(mode="json")


__all__ = [
    "PEHCHAAN_ID",
    "PehchaanAgent",
    "PehchaanInputError",
]
