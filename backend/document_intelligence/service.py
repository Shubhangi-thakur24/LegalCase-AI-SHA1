"""The service that runs the document intelligence pipeline.

The service reads a document and then hands the extracted text to the
agents that own the next step: the classification agent and the entity
agent. Those agents are optional. When one of them is unavailable the
handover says so, and the document is still read.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

from backend.document_intelligence.pipeline import DocumentIntelligencePipeline
from backend.document_intelligence.schemas import (
    DocExtractionRequest,
    DocExtractionResult,
    DocumentHandoff,
    DocumentType,
    Entity,
    Language,
)

logger = logging.getLogger(__name__)


def build_processing_metadata(
    result: DocExtractionResult,
    *,
    mime_type: str | None = None,
) -> dict[str, Any]:
    """Turn the extraction result into the metadata that is stored.

    Only what the extraction actually produced is reported. A value
    that was not measured, such as the confidence of the language
    detection, is left out rather than filled in.
    """

    metadata: dict[str, Any] = dict(result.metadata or {})

    if mime_type:
        metadata["mimeType"] = mime_type

    metadata.update(
        {
            "processingStage": "extraction_complete",
            "extractionSource": result.extraction_method,
            "ocrStatus": (
                "not_required"
                if result.extraction_method == "native"
                else "applied"
            ),
            "detectedLanguage": result.language.value,
            "normalizationStatus": "applied",
            "qualityStatus": result.quality_status,
            "qualityMetrics": result.quality_metrics,
            "qualityIssues": result.quality_issues,
            "processingStatus": result.status.value,
            "needsReview": result.needs_review,
            "warnings": result.warnings,
            "errors": result.errors,
            "pages": [
                {
                    "pageNumber": page.page_number,
                    "extractionMethod": page.extraction_method,
                    "qualityStatus": page.quality_status.value,
                    "language": page.language.value,
                    "characterCount": page.char_count,
                    "wordCount": page.word_count if page.is_ocr else None,
                    "ocrConfidence": page.ocr_confidence,
                    "warnings": page.warnings,
                    "errors": page.errors,
                    "text": page.text,
                    "sourceText": page.source_text,
                }
                for page in result.pages
            ],
        }
    )

    if result.ocr_confidence is not None:
        metadata["ocrConfidence"] = result.ocr_confidence

    if result.page_count is not None:
        metadata["pageCount"] = result.page_count

    if result.total_pages is not None:
        metadata["totalPages"] = result.total_pages

    if result.truncated:
        metadata["truncated"] = True

    return {key: value for key, value in metadata.items() if value is not None}


class DocumentIntelligenceService:
    """Read documents and hand the result to the agents that own it."""

    def __init__(
        self,
        pipeline: Optional[DocumentIntelligencePipeline] = None,
        *,
        entity_service: Any = None,
        classification_service: Any = None,
    ) -> None:
        self.pipeline = pipeline or DocumentIntelligencePipeline()
        self.entity_service = entity_service
        self.classification_service = classification_service

    def extract(
        self,
        request: DocExtractionRequest,
    ) -> DocExtractionResult:
        """Read one document and report what was found."""

        return self.pipeline.process_file(request)

    def handoff(
        self,
        result: DocExtractionResult,
        *,
        entity_service: Any = None,
        classification_service: Any = None,
    ) -> DocumentHandoff:
        """Pass the extracted text to the entity and the classification agent.

        A missing answer is reported as a missing answer. The handover
        never carries a label, an entity or a confidence that an agent
        did not return.
        """

        entities = (
            entity_service if entity_service is not None else self.entity_service
        )
        classifier = (
            classification_service
            if classification_service is not None
            else self.classification_service
        )

        handoff = DocumentHandoff(document_id=result.document_id)

        text = result.normalized_text or result.text

        if not text.strip():
            handoff.warnings.append("The document has no text to hand over.")
            return handoff

        if classifier is None:
            handoff.warnings.append("No classification agent is available.")
        else:
            self._classify(handoff, text, result, classifier)

        if entities is None:
            handoff.warnings.append("No entity agent is available.")
        else:
            self._extract_entities(handoff, text, result, entities)

        return handoff

    @staticmethod
    def _language(result: DocExtractionResult) -> Optional[str]:
        if result.language == Language.UNKNOWN:
            return None

        return result.language.value

    def _classify(
        self,
        handoff: DocumentHandoff,
        text: str,
        result: DocExtractionResult,
        classifier: Any,
    ) -> None:
        from backend.ml.classification.src.schemas import ClassificationRequest

        filename = (
            result.metadata.get("filename") if result.metadata else None
        )

        try:
            classification = classifier.classify(
                ClassificationRequest(
                    text=text,
                    filename=filename,
                    language=self._language(result),
                )
            )
        except Exception:  # noqa: BLE001 - the document is still read
            logger.warning(
                "The document could not be classified.",
                extra={"document_id": result.document_id},
            )
            handoff.warnings.append("The document could not be classified.")
            return

        handoff.document_label = classification.label
        handoff.classification_confidence = classification.confidence
        handoff.classification_model_version = classification.model_version
        handoff.classification_needs_review = classification.needs_review

        try:
            handoff.document_type = DocumentType(
                classification.label.strip().lower()
            )
        except (AttributeError, ValueError):
            # The label does not name a document type. It is kept as the
            # label it is. An unknown type is not reported as another
            # type.
            handoff.document_type = None

    def _extract_entities(
        self,
        handoff: DocumentHandoff,
        text: str,
        result: DocExtractionResult,
        entities: Any,
    ) -> None:
        from backend.ml.ner.src.schemas import NERRequest

        # The legal entity agent reads a document page by page, so
        # that every mention knows the page it was found on. An agent
        # that does not read page by page is still called the way it
        # always was.
        pages_reader = getattr(entities, "extract_pages", None)

        if callable(pages_reader):
            self._extract_entities_by_page(handoff, result, pages_reader)
            return

        try:
            extracted = entities.extract_entities(
                NERRequest(text=text, language=self._language(result))
            )
        except ValueError:
            logger.warning(
                "The document was too long for the entity agent.",
                extra={"document_id": result.document_id},
            )
            handoff.warnings.append(
                "The document was too long for the entity agent."
            )
            return
        except Exception:  # noqa: BLE001 - the document is still read
            logger.warning(
                "The legal entities could not be extracted.",
                extra={"document_id": result.document_id},
            )
            handoff.warnings.append(
                "The legal entities could not be extracted."
            )
            return

        handoff.entity_model_version = extracted.model_version
        handoff.entities = [
            Entity(
                text=entity.text,
                label=entity.label,
                start=entity.start,
                end=entity.end,
                confidence=entity.confidence,
            )
            for entity in extracted.entities
        ]

    def _extract_entities_by_page(
        self,
        handoff: DocumentHandoff,
        result: DocExtractionResult,
        reader: Any,
    ) -> None:
        """Read the entities of a document page by page."""

        try:
            extraction = reader(
                result.pages,
                document_id=result.document_id,
                language=self._language(result),
            )
        except Exception:  # noqa: BLE001 - the document is still read
            logger.warning(
                "The legal entities could not be extracted.",
                extra={"document_id": result.document_id},
            )
            handoff.warnings.append(
                "The legal entities could not be extracted."
            )
            return

        handoff.entity_model_version = extraction.processing_metadata.get(
            "model_version"
        )
        handoff.entities = [
            Entity(
                text=entity.mention,
                label=entity.category.value,
                start=entity.start,
                end=entity.end,
                confidence=entity.confidence,
            )
            for entity in extraction.entities
        ]
        handoff.warnings.extend(extraction.warnings)
        handoff.warnings.extend(extraction.errors)
        handoff.extra["legal_entity"] = extraction.model_dump(mode="json")


__all__ = ["DocumentIntelligenceService", "build_processing_metadata"]
