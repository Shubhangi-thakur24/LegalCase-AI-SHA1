"""Classifier — the document classification agent.

Classifier decides what a legal document is. It takes the text of a
document and reports the kind of document that text belongs to, the
confidence of that answer, and whether the answer is certain enough to
be used without a human looking at it.

The decision is made by the classification service the platform already
runs for the classification endpoint. The agent adds the parts a
workflow needs around that service:

* the authorized scope is checked before a document is read, so a
  document outside the case is refused instead of being classified;
* a service that is missing or that fails is reported as missing or
  failed, never replaced by a label that was never produced;
* the label, the confidence, the model that produced them and the text
  they came from stay attached to the result.

The agent does not invent a document type. The classifier answers with
its own vocabulary, which is not always the vocabulary of a document
type. A label that is not a known document type is reported as the
service returned it and is flagged, so a category label is never
presented as a document type.

Reading a document is the work of the document intelligence agent. The
classifier reads a file only when it was handed a file and no text, and
it then uses the same document intelligence service.
"""

from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path
from typing import Any, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    ValidationError,
    field_validator,
    model_validator,
)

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
from backend.document_intelligence.schemas import DocumentType
from backend.ml.classification.inference.predictor import (
    ModelNotAvailableError,
)
from backend.ml.classification.inference.remote_predictor import (
    RemoteInferenceError,
    RemoteInferenceTimeoutError,
)
from backend.ml.classification.src.schemas import (
    ClassificationRequest,
    ClassificationResult,
)
from backend.ml.classification.src.service import ClassificationService

logger = logging.getLogger(__name__)

CLASSIFICATION_AGENT_ID = "classification"

# The classification step of the document pipeline is reported under the
# same stage name the document agent uses for it.
CLASSIFICATION_STAGE = "doc.classify"

# The documents to classify are supplied by the workflow that calls the
# agent, under this key.
_DOCUMENTS_KEY = "documents"

# A provider that times out is retried a small number of times. A
# provider that is not configured is not retried, because a second
# attempt cannot fix a missing configuration.
DEFAULT_MAX_ATTEMPTS = 2
DEFAULT_RETRY_DELAY_SECONDS = 0.25

# A result below this confidence is marked for a human to look at.
DEFAULT_CONFIDENCE_THRESHOLD = 0.6

# The classifier is given the beginning of the document. A document that
# is longer is cut short and the cut is reported.
DEFAULT_MAX_CHARS = 50_000

# The text that was classified is attached to the result as an excerpt.
EVIDENCE_EXCERPT_CHARS = 600

# The failure kinds the workflow reports.
ERROR_KIND_INVALID_REQUEST = "invalid_request"
ERROR_KIND_UNAUTHORIZED_DOCUMENT = "unauthorized_document"
ERROR_KIND_MODEL_NOT_AVAILABLE = "model_not_available"
ERROR_KIND_PROVIDER_TIMEOUT = "provider_timeout"
ERROR_KIND_PROVIDER_UNAVAILABLE = "provider_unavailable"
ERROR_KIND_PROVIDER_ERROR = "provider_error"

ERROR_MESSAGES = {
    ERROR_KIND_INVALID_REQUEST: "The request could not be accepted.",
    ERROR_KIND_UNAUTHORIZED_DOCUMENT: (
        "A document is outside the authorized scope of this case."
    ),
    ERROR_KIND_MODEL_NOT_AVAILABLE: (
        "The classification model is not available on this server."
    ),
    ERROR_KIND_PROVIDER_TIMEOUT: (
        "The classification provider did not answer in time."
    ),
    ERROR_KIND_PROVIDER_UNAVAILABLE: (
        "The classification provider could not be reached."
    ),
    ERROR_KIND_PROVIDER_ERROR: "The document could not be classified.",
}

RETRIEVAL_METHOD = "classification_input"

TEXT_SOURCE_SUPPLIED = "supplied_text"
TEXT_SOURCE_EXTRACTED = "extracted_document"


class ClassificationInputError(Exception):
    """Raised when the request to the agent is not usable.

    The message is safe to return to the caller. It says what is wrong
    with the request and never what the document holds.
    """


class ClassificationProviderError(Exception):
    """Raised when the classification service could not answer.

    The kind says what went wrong, so a caller can tell a missing
    configuration apart from a provider that could not be reached.
    """

    def __init__(self, error_kind: str) -> None:
        message = ERROR_MESSAGES.get(
            error_kind, ERROR_MESSAGES[ERROR_KIND_PROVIDER_ERROR]
        )

        super().__init__(message)

        self.error_kind = error_kind
        self.message = message


class ClassificationTarget(BaseModel):
    """One document the agent is asked to classify.

    A target carries either the text of the document or the path of the
    file the text was read from. It never carries both, because the
    text is what is classified.
    """

    model_config = ConfigDict(extra="forbid")

    document_id: str
    text: Optional[str] = None
    storage_path: Optional[str] = None
    filename: Optional[str] = None
    language: Optional[str] = None

    @field_validator("document_id")
    @classmethod
    def validate_document_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A document id must not be empty.")

        return value

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not value.strip():
            raise ValueError("A document text must not be empty.")

        return value

    @field_validator("storage_path", "filename", "language")
    @classmethod
    def validate_optional(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not value.strip():
            raise ValueError("A value must not be empty.")

        return value

    @model_validator(mode="after")
    def validate_source(self) -> "ClassificationTarget":
        if self.text is None and self.storage_path is None:
            raise ValueError(
                "A document must carry its text or the path of the file it "
                "was read from."
            )

        return self


class ClassificationAgent(BaseAgent):
    """Decide what kind of legal document a text is."""

    agent_id = CLASSIFICATION_AGENT_ID

    def __init__(self, service: Any = None) -> None:
        self._service = service
        self._default_service: Optional[ClassificationService] = None

    # The service the platform already runs. The agent never builds a
    # second model client of its own.

    def _resolve_service(self, context: Optional[AgentContext] = None) -> Any:
        if self._service is not None:
            return self._service

        if context is not None and context.classification_service is not None:
            return context.classification_service

        if self._default_service is None:
            from backend.ml.classification.inference.remote_predictor import (
                RemoteClassificationPredictor,
            )

            # The remote predictor holds no model weights, so nothing is
            # loaded and nothing is downloaded.
            self._default_service = ClassificationService(
                RemoteClassificationPredictor()
            )

        return self._default_service

    def classify(
        self,
        request: ClassificationRequest,
        context: Optional[AgentContext] = None,
    ) -> ClassificationResult:
        """Classify text with the service the platform already runs.

        The document intelligence agent uses this method to hand the text
        it read to the classification step.
        """

        return self._resolve_service(context).classify(request)

    async def execute(
        self,
        agent_input: AgentInput,
        trace_id: str,
        context: AgentContext,
    ) -> AgentResult:
        """Classify every requested document and report what was found."""

        started = time.perf_counter()

        try:
            targets = self._resolve_targets(agent_input, context)
        except ClassificationInputError as exc:
            return self._failure(
                exc,
                error_kind=ERROR_KIND_INVALID_REQUEST,
                started=started,
            )

        options = context.options or {}

        max_attempts = _option_int(
            options,
            "classification_max_attempts",
            DEFAULT_MAX_ATTEMPTS,
        )
        retry_delay = _option_float(
            options,
            "classification_retry_delay_seconds",
            DEFAULT_RETRY_DELAY_SECONDS,
        )
        threshold = _option_threshold(
            options,
            "classification_confidence_threshold",
            DEFAULT_CONFIDENCE_THRESHOLD,
        )
        max_chars = _option_int(
            options,
            "classification_max_chars",
            DEFAULT_MAX_CHARS,
        )

        documents: list[dict[str, Any]] = []
        evidence: list[EvidenceItem] = []
        warnings: list[str] = []
        errors: list[str] = []
        failures: list[tuple[str, str, str]] = []

        for target in targets:
            try:
                text, language, text_source, page_count = await asyncio.to_thread(
                    self._read_text,
                    target,
                    agent_input,
                )
            except ClassificationInputError as exc:
                errors.append(f"{target.document_id}: {exc}")
                failures.append(
                    (target.document_id, ERROR_KIND_INVALID_REQUEST, str(exc))
                )
                continue
            except (ValueError, FileNotFoundError) as exc:
                # These messages describe the file, not its content.
                errors.append(f"{target.document_id}: {exc}")
                failures.append(
                    (target.document_id, ERROR_KIND_INVALID_REQUEST, str(exc))
                )
                continue
            except Exception:  # noqa: BLE001 - reported, never swallowed
                logger.exception(
                    "A document could not be read for classification.",
                    extra={
                        "document_id": target.document_id,
                        "trace_id": trace_id,
                    },
                )
                errors.append(
                    f"{target.document_id}: The document could not be read."
                )
                failures.append(
                    (
                        target.document_id,
                        ERROR_KIND_PROVIDER_ERROR,
                        "The document could not be read.",
                    )
                )
                continue

            truncated = len(text) > max_chars

            if truncated:
                text = text[:max_chars]
                warnings.append(
                    f"{target.document_id}: The document is longer than "
                    f"{max_chars} characters. Only the beginning of the "
                    "document was classified."
                )

            request = ClassificationRequest(
                text=text,
                filename=target.filename,
                language=language,
            )

            try:
                result = await self._classify_with_retry(
                    request,
                    max_attempts=max_attempts,
                    retry_delay=retry_delay,
                    context=context,
                    trace_id=trace_id,
                )
            except ClassificationProviderError as exc:
                errors.append(f"{target.document_id}: {exc.message}")
                failures.append(
                    (target.document_id, exc.error_kind, exc.message)
                )
                continue

            document, item_warnings, item = self._describe(
                target,
                result,
                text=text,
                text_source=text_source,
                page_count=page_count,
                threshold=threshold,
                case_id=context.case_id,
            )

            documents.append(document)
            evidence.append(item)
            warnings.extend(item_warnings)

        status = self._status(len(documents), len(failures))

        structured: dict[str, Any] = {"documents": documents}

        if len(documents) == 1:
            first = documents[0]

            structured.update(
                {
                    "document_id": first["document_id"],
                    "label": first["label"],
                    "document_type": first["document_type"],
                    "confidence": first["confidence"],
                    "needs_review": first["needs_review"],
                }
            )

        if failures:
            structured["error_kind"] = failures[0][1]
            structured["error"] = failures[0][2]

        return AgentResult(
            status=status,
            structured_data=structured,
            evidence=evidence,
            completed_stages=(
                [CLASSIFICATION_STAGE] if documents else []
            ),
            warnings=warnings,
            errors=errors,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    # The request

    def _resolve_targets(
        self,
        agent_input: AgentInput,
        context: AgentContext,
    ) -> list[ClassificationTarget]:
        """Return the documents the request may classify.

        A document that is not in the authorized scope is refused. The
        agent does not decide what may be seen.
        """

        supplied = agent_input.authorized_context.get(_DOCUMENTS_KEY)

        if not isinstance(supplied, list) or not supplied:
            raise ClassificationInputError(
                "No document was supplied for classification."
            )

        available: dict[str, ClassificationTarget] = {}

        for item in supplied:
            try:
                target = ClassificationTarget.model_validate(item)
            except ValidationError:
                continue

            available[target.document_id] = target

        if not available:
            raise ClassificationInputError(
                "No document was supplied for classification."
            )

        requested = [str(item) for item in agent_input.document_ids]

        if requested:
            missing = [
                document_id
                for document_id in requested
                if document_id not in available
            ]

            if missing:
                raise ClassificationInputError(
                    "A requested document was not supplied."
                )

            targets = [available[document_id] for document_id in requested]
        else:
            targets = list(available.values())

        unauthorized = [
            target.document_id
            for target in targets
            if not context.is_document_authorized(target.document_id)
        ]

        if unauthorized:
            raise ClassificationInputError(
                "A document is outside the authorized scope of this case."
            )

        return targets

    # The text that is classified

    def _read_text(
        self,
        target: ClassificationTarget,
        agent_input: AgentInput,
    ) -> tuple[str, Optional[str], str, Optional[int]]:
        """Return the text to classify, where it came from and its language."""

        if target.text is not None:
            language = target.language or _normalize_language(
                agent_input.language
            )

            return target.text, language, TEXT_SOURCE_SUPPLIED, None

        # The document was not read yet. The document intelligence
        # service reads it; the classifier does not read files itself.
        from backend.document_intelligence.schemas import DocExtractionRequest
        from backend.document_intelligence.service import (
            DocumentIntelligenceService,
        )

        if target.storage_path is None:
            raise ClassificationInputError(
                "The document carries neither text nor a file to read."
            )

        request = DocExtractionRequest(
            document_id=target.document_id,
            storage_path=target.storage_path,
            filename=target.filename or Path(target.storage_path).name,
        )

        result = DocumentIntelligenceService().extract(request)

        text = result.normalized_text or result.text

        if not text.strip():
            raise ClassificationInputError(
                "The document has no text to classify."
            )

        language = target.language or _normalize_language(result.language.value)

        return text, language, TEXT_SOURCE_EXTRACTED, result.page_count

    # The call to the service

    async def _classify_with_retry(
        self,
        request: ClassificationRequest,
        *,
        max_attempts: int,
        retry_delay: float,
        context: Optional[AgentContext],
        trace_id: str,
    ) -> ClassificationResult:
        """Ask the service to classify, a bounded number of times.

        A provider that times out or cannot be reached is tried again.
        A provider that is not configured is not tried again, because a
        second attempt cannot change the configuration.
        """

        error_kind = ERROR_KIND_PROVIDER_ERROR

        for attempt in range(max_attempts):
            try:
                return await asyncio.to_thread(
                    self.classify,
                    request,
                    context,
                )
            except ModelNotAvailableError as exc:
                raise ClassificationProviderError(
                    ERROR_KIND_MODEL_NOT_AVAILABLE,
                ) from exc
            except RemoteInferenceTimeoutError:
                error_kind = ERROR_KIND_PROVIDER_TIMEOUT
            except RemoteInferenceError:
                error_kind = ERROR_KIND_PROVIDER_UNAVAILABLE
            except Exception:  # noqa: BLE001 - reported as a failure
                logger.exception(
                    "The classification service failed.",
                    extra={"trace_id": trace_id},
                )
                error_kind = ERROR_KIND_PROVIDER_ERROR

            if attempt + 1 < max_attempts:
                await asyncio.sleep(retry_delay * (attempt + 1))

        raise ClassificationProviderError(error_kind)

    # The answer

    @staticmethod
    def _status(succeeded: int, failed: int) -> AgentStatus:
        if succeeded == 0:
            return AgentStatus.FAILED

        if failed:
            return AgentStatus.PARTIAL

        return AgentStatus.SUCCESS

    @staticmethod
    def _document_type(label: str) -> Optional[DocumentType]:
        """Return the document type the label names, if it names one.

        A label that is not a document type is not one. It is returned
        as it was given and it is flagged.
        """

        candidate = label.strip().lower()

        if not candidate:
            return None

        try:
            return DocumentType(candidate)
        except ValueError:
            return None

    def _describe(
        self,
        target: ClassificationTarget,
        result: ClassificationResult,
        *,
        text: str,
        text_source: str,
        page_count: Optional[int],
        threshold: float,
        case_id: Optional[str],
    ) -> tuple[dict[str, Any], list[str], EvidenceItem]:
        """Turn the answer of the service into a result that can be used."""

        warnings: list[str] = []

        document_type = self._document_type(result.label)

        if document_type is None:
            warnings.append(
                f"{target.document_id}: The label '{result.label}' is not one "
                "of the known document types. The label is reported as the "
                "service returned it."
            )

        needs_review = bool(result.needs_review)

        if result.confidence < threshold:
            needs_review = True

            warnings.append(
                f"{target.document_id}: The classification confidence is "
                f"{result.confidence:.2f}, which is below the review "
                f"threshold of {threshold:.2f}. The label needs a human to "
                "look at it."
            )

        document = {
            "document_id": target.document_id,
            "label": result.label,
            "document_type": (
                document_type.value if document_type is not None else None
            ),
            "confidence": result.confidence,
            "needs_review": needs_review,
            "model_version": result.model_version,
            "explanation": result.explanation,
            "text_source": text_source,
            "text_length": len(text),
            "page_count": page_count,
        }

        evidence_id = f"{target.document_id}:classification"

        item = EvidenceItem(
            evidence_id=evidence_id,
            source_id=evidence_id,
            passage_text=text[:EVIDENCE_EXCERPT_CHARS],
            source_type=SourceType.UPLOADED_DOCUMENT,
            document_id=target.document_id,
            retrieval_method=RETRIEVAL_METHOD,
            verification_status=VerificationStatus.NOT_APPLICABLE,
            case_id=case_id,
            provenance={
                "kind": RETRIEVAL_METHOD,
                "text_source": text_source,
                "label": result.label,
                "document_type": (
                    document_type.value if document_type is not None else None
                ),
                "confidence": result.confidence,
                "model_version": result.model_version,
                "needs_review": needs_review,
            },
        )

        return document, warnings, item

    @staticmethod
    def _failure(
        exc: Exception,
        *,
        error_kind: str,
        started: float,
    ) -> AgentResult:
        """Report a failure without a label."""

        message = str(exc)

        logger.warning(
            "The classification did not run.",
            extra={"error_kind": error_kind},
        )

        return AgentResult(
            status=AgentStatus.FAILED,
            structured_data={
                "error_kind": error_kind,
                "error": message,
            },
            errors=[message],
            duration_ms=int((time.perf_counter() - started) * 1000),
        )


def _normalize_language(language: Optional[str]) -> Optional[str]:
    """Return the language code to report, or nothing when it is unknown."""

    if not isinstance(language, str):
        return None

    value = language.strip().lower()

    if not value or value == "unknown":
        return None

    return value


def _option_int(
    options: dict[str, Any],
    name: str,
    default: int,
) -> int:
    value = options.get(name)

    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return default

    return value


def _option_float(
    options: dict[str, Any],
    name: str,
    default: float,
) -> float:
    value = options.get(name)

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default

    number = float(value)

    if number != number or number in (float("inf"), float("-inf")):
        return default

    if number < 0:
        return default

    return number


def _option_threshold(
    options: dict[str, Any],
    name: str,
    default: float,
) -> float:
    value = options.get(name)

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default

    number = float(value)

    if number != number or number in (float("inf"), float("-inf")):
        return default

    if not 0.0 <= number <= 1.0:
        return default

    return number


__all__ = [
    "CLASSIFICATION_AGENT_ID",
    "CLASSIFICATION_STAGE",
    "ERROR_KIND_INVALID_REQUEST",
    "ERROR_KIND_MODEL_NOT_AVAILABLE",
    "ERROR_KIND_PROVIDER_ERROR",
    "ERROR_KIND_PROVIDER_TIMEOUT",
    "ERROR_KIND_PROVIDER_UNAVAILABLE",
    "ERROR_KIND_UNAUTHORIZED_DOCUMENT",
    "ERROR_MESSAGES",
    "RETRIEVAL_METHOD",
    "ClassificationAgent",
    "ClassificationInputError",
    "ClassificationProviderError",
    "ClassificationTarget",
]