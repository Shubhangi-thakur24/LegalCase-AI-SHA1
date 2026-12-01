"""Pipeline orchestration for layout-aware bilingual document intelligence.

Integrates the extraction, canonical-JSON, language detection, optional
LayoutLMv3, bilingual NER/classification, ROI cropping, and ColPali
stages into the existing document-processing flow. Tracks stage-level
status, errors, and durations; supports idempotent retries without
corrupting completed stages.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from backend.core.config import get_settings
from backend.document_intelligence.canonical_schema import CanonicalDocument
from backend.document_intelligence.colpali import ColPaliModel
from backend.document_intelligence.docling_extractor import DoclingExtractor
from backend.document_intelligence.llm_classifier import LLMClassifier
from backend.document_intelligence.llm_ner import LLMNERClient
from backend.document_intelligence.layoutlmv3 import LayoutLMv3Model
from backend.document_intelligence.precedent_analyzer import analyze_precedents_and_summary
from backend.document_intelligence.roi_service import ROIService

logger = logging.getLogger(__name__)


class StageStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"


class PipelineStage(str, Enum):
    VALIDATION = "validation"
    NATIVE_EXTRACTION = "native_extraction"
    OCR_FALLBACK = "ocr_fallback"
    DOCLING_PARSING = "docling_parsing"
    CANONICAL_JSON = "canonical_json"
    LANGUAGE_DETECTION = "language_detection"
    LAYOUTLMV3 = "layoutlmv3"
    LEGAL_NER = "legal_ner"
    DOCUMENT_CLASSIFICATION = "document_classification"
    PRECEDENT_ANALYSIS = "precedent_analysis"
    EVIDENCE_ALIGNMENT = "evidence_alignment"
    ROI_CROPPING = "roi_cropping"
    COLPOALI_EMBEDDING = "colpali_embedding"
    PERSISTENCE = "persistence"


@dataclass
class StageResult:
    stage: PipelineStage
    status: StageStatus = StageStatus.PENDING
    duration_ms: int = 0
    error: str | None = None
    warnings: list[str] = None
    details: dict[str, Any] = None

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []
        if self.details is None:
            self.details = {}

    def mark_completed(self, duration_ms: int, details: dict[str, Any] | None = None) -> None:
        self.status = StageStatus.COMPLETED
        self.duration_ms = duration_ms
        if details:
            self.details.update(details)

    def mark_failed(self, duration_ms: int, error: str) -> None:
        self.status = StageStatus.FAILED
        self.duration_ms = duration_ms
        self.error = error

    def mark_skipped(self, reason: str) -> None:
        self.status = StageStatus.SKIPPED
        self.details["skip_reason"] = reason


@dataclass
class OrchestrationResult:
    document_id: str
    stages: list[StageResult] = None
    canonical_document: CanonicalDocument | None = None
    ner_result: Any = None
    classification_result: Any = None
    precedent_analysis: dict[str, Any] | None = None
    roi_crops: list[Any] = None
    colpali_embeddings: list[Any] = None
    overall_status: StageStatus = StageStatus.PENDING
    total_duration_ms: int = 0

    def __post_init__(self):
        if self.stages is None:
            self.stages = []
        if self.roi_crops is None:
            self.roi_crops = []
        if self.colpali_embeddings is None:
            self.colpali_embeddings = []

    def stage(self, name: PipelineStage) -> StageResult:
        for s in self.stages:
            if s.stage == name:
                return s
        s = StageResult(stage=name)
        self.stages.append(s)
        return s


class DocumentIntelligenceOrchestrator:
    """Runs the full document-intelligence pipeline stage by stage."""

    def __init__(self, settings: Any | None = None) -> None:
        self.settings = settings or get_settings()
        self.docling = DoclingExtractor(settings=self.settings)
        self.layoutlmv3 = LayoutLMv3Model(settings=self.settings)
        self.colpali = ColPaliModel(settings=self.settings)
        self.roi = ROIService(settings=self.settings)
        self.llm_ner: Any = None
        self.llm_classifier: Any = None
        try:
            self.llm_ner = LLMNERClient()
        except Exception as exc:
            logger.warning("LLM NER client unavailable: %s", exc)
        try:
            self.llm_classifier = LLMClassifier()
        except Exception as exc:
            logger.warning("LLM classifier client unavailable: %s", exc)

    def _stage_timer(self, result: OrchestrationResult, stage: PipelineStage):
        return _StageContext(result, stage)

    def run(
        self,
        *,
        document_id: str,
        file_path: str,
        filename: str,
        mime_type: str,
        language_preference: str = "eng+hin",
        ocr_dpi: int = 200,
        extraction_result: Any = None,
    ) -> OrchestrationResult:
        result = OrchestrationResult(document_id=document_id)
        started = time.perf_counter()

        # Stage 1: validation
        with self._stage_timer(result, PipelineStage.VALIDATION):
            try:
                from backend.documents.storage import STORAGE_DIR, check_storage_containment
                try:
                    check_storage_containment(file_path, STORAGE_DIR)
                except ValueError:
                    import tempfile
                    check_storage_containment(file_path, Path(tempfile.gettempdir()))

                from backend.documents.validator import validate_document_file
                validate_document_file(file_path, mime_type=mime_type)
                result.stage(PipelineStage.VALIDATION).mark_completed(0)
            except Exception as exc:
                result.stage(PipelineStage.VALIDATION).mark_failed(0, str(exc))
                result.overall_status = StageStatus.FAILED
                return result

        # Stage 2 & 3: native extraction + OCR fallback (existing pipeline)
        if extraction_result is None:
            from backend.document_intelligence.pipeline import DocumentIntelligencePipeline
            from backend.document_intelligence.schemas import DocExtractionRequest
            pipeline = DocumentIntelligencePipeline()
            request = DocExtractionRequest(
                document_id=document_id,
                storage_path=file_path,
                filename=filename,
                mime_type=mime_type,
                language_preference=language_preference,
                ocr_dpi=ocr_dpi,
            )
            with self._stage_timer(result, PipelineStage.NATIVE_EXTRACTION):
                t0 = time.perf_counter()
                try:
                    extraction_result = pipeline.process_file(request)
                    result.stage(PipelineStage.NATIVE_EXTRACTION).mark_completed(
                        int((time.perf_counter() - t0) * 1000),
                        details={"method": extraction_result.extraction_method},
                    )
                except Exception as exc:
                    result.stage(PipelineStage.NATIVE_EXTRACTION).mark_failed(
                        int((time.perf_counter() - t0) * 1000), str(exc)
                    )
                    result.overall_status = StageStatus.FAILED
                    return result

        # OCR fallback is already inside the existing pipeline; record it.
        ocr_pages = [
            p for p in (extraction_result.pages or [])
            if getattr(p, "is_ocr", False)
        ]
        ocr_stage = result.stage(PipelineStage.OCR_FALLBACK)
        if ocr_pages:
            ocr_stage.mark_completed(0, details={"ocr_page_count": len(ocr_pages)})
        else:
            ocr_stage.mark_skipped("no pages required OCR")

        # Stage 4: optional Docling parsing (layout-aware blocks)
        docling_stage = result.stage(PipelineStage.DOCLING_PARSING)
        docling_result = None
        if self.docling.enabled:
            t0 = time.perf_counter()
            try:
                docling_result = self.docling.extract(
                    file_path,
                    document_id=document_id,
                    filename=filename,
                    mime_type=mime_type,
                    language_preference=language_preference,
                    ocr_dpi=ocr_dpi,
                )
                if docling_result.docling_used:
                    docling_stage.mark_completed(
                        int((time.perf_counter() - t0) * 1000),
                        details={"pages_attempted": docling_result.pages_attempted, "pages_failed": docling_result.pages_failed},
                    )
                else:
                    docling_stage.mark_skipped(docling_result.disabled_reason or "docling not used")
            except Exception as exc:
                docling_stage.mark_failed(int((time.perf_counter() - t0) * 1000), str(exc))
        else:
            docling_stage.mark_skipped("Docling disabled by configuration")

        # Stage 5: canonical JSON
        canon_stage = result.stage(PipelineStage.CANONICAL_JSON)
        canonical = None
        t0 = time.perf_counter()
        try:
            canonical = self._build_canonical(
                extraction_result, docling_result, document_id, filename, mime_type, file_path=file_path
            )
            problems = canonical.validate()
            if problems:
                canon_stage.mark_completed(
                    int((time.perf_counter() - t0) * 1000),
                    details={"validation_problems": problems},
                )
                align_s = result.stage(PipelineStage.EVIDENCE_ALIGNMENT)
                if align_s is not None and hasattr(align_s, "warnings"):
                    align_s.warnings.extend(problems)
            else:
                canon_stage.mark_completed(int((time.perf_counter() - t0) * 1000))
            result.canonical_document = canonical
        except Exception as exc:
            canon_stage.mark_failed(int((time.perf_counter() - t0) * 1000), str(exc))

        # Stage 6: language detection
        lang_stage = result.stage(PipelineStage.LANGUAGE_DETECTION)
        doc_language = None
        t0 = time.perf_counter()
        try:
            from backend.documents.language_detector import detect_language
            text = getattr(extraction_result, "normalized_text", None) or getattr(extraction_result, "text", "") or ""
            detected = detect_language(text)
            from backend.document_intelligence.canonical_schema import Language as CanonicalLanguage
            mapping = {"en": CanonicalLanguage.ENGLISH, "hi": CanonicalLanguage.HINDI, "mixed": CanonicalLanguage.MIXED, "unknown": CanonicalLanguage.UNKNOWN}
            doc_language = mapping.get(detected or "unknown", CanonicalLanguage.UNKNOWN) if detected else CanonicalLanguage.UNKNOWN
            lang_stage.mark_completed(int((time.perf_counter() - t0) * 1000), details={"language": doc_language.value})
        except Exception as exc:
            lang_stage.mark_failed(int((time.perf_counter() - t0) * 1000), str(exc))
            doc_language = None

        # Stage 7: optional LayoutLMv3
        layout_stage = result.stage(PipelineStage.LAYOUTLMV3)
        if self.layoutlmv3.is_available() and canonical:
            t0 = time.perf_counter()
            try:
                blocks_for_page = {}
                for page in canonical.pages:
                    blocks_for_page.setdefault(page.page_number, []).extend(page.blocks)
                layout_results = []
                for page_number, blocks in blocks_for_page.items():
                    layout_results.extend(
                        self.layoutlmv3.block_labels(
                            document_id=document_id,
                            page_number=page_number,
                            blocks=blocks,
                        )
                    )
                layout_stage.mark_completed(
                    int((time.perf_counter() - t0) * 1000),
                    details={"block_results": len(layout_results)},
                )
            except Exception as exc:
                layout_stage.mark_failed(int((time.perf_counter() - t0) * 1000), str(exc))
        else:
            layout_stage.mark_skipped("LayoutLMv3 not available or no canonical document")

        # Stages 8, 9 & Precedent/AI Analysis run concurrently for faster response
        from backend.document_intelligence.canonical_schema import Language as CanonicalLanguage

        ner_stage = result.stage(PipelineStage.LEGAL_NER)
        class_stage = result.stage(PipelineStage.DOCUMENT_CLASSIFICATION)
        prec_stage = result.stage(PipelineStage.PRECEDENT_ANALYSIS)

        blocks = []
        if canonical:
            for page in canonical.pages:
                for block in page.blocks:
                    blocks.append({
                        "block_id": block.block_id,
                        "page_number": page.page_number,
                        "block_type": block.block_type.value,
                        "language": block.language.value,
                        "text_original": block.text_original,
                    })
        doc_text = getattr(extraction_result, "normalized_text", None) or getattr(extraction_result, "text", "") or ""
        effective_lang = doc_language or CanonicalLanguage.UNKNOWN

        def _run_ner():
            started_at = time.perf_counter()
            if self.llm_ner is None or not blocks:
                return ("skipped", "LLM NER client unavailable" if self.llm_ner is None else "no blocks to analyze", 0)
            res = self.llm_ner.extract_entities(document_id=document_id, blocks=blocks, document_language=effective_lang)
            return ("ok", res, int((time.perf_counter() - started_at) * 1000))

        def _run_cls():
            started_at = time.perf_counter()
            if self.llm_classifier is None or not doc_text.strip():
                return ("skipped", "LLM classifier client unavailable" if self.llm_classifier is None else "no text to classify", 0)
            res = self.llm_classifier.classify(document_id=document_id, text=doc_text, document_language=effective_lang)
            return ("ok", res, int((time.perf_counter() - started_at) * 1000))

        def _run_prec():
            started_at = time.perf_counter()
            if not doc_text.strip():
                return ("skipped", "no text for precedent analysis", 0)
            res = analyze_precedents_and_summary(text=doc_text, language=effective_lang.value)
            return ("ok", res, int((time.perf_counter() - started_at) * 1000))

        with ThreadPoolExecutor(max_workers=3) as pool:
            f_ner = pool.submit(_run_ner)
            f_cls = pool.submit(_run_cls)
            f_prec = pool.submit(_run_prec)

            ner_result = None
            try:
                st, val, dur = f_ner.result()
                if st == "ok":
                    ner_result = val
                    ner_stage.mark_completed(dur, details={"entity_count": len(val.entities)})
                else:
                    ner_stage.mark_skipped(val)
            except Exception as exc:
                ner_stage.mark_failed(0, str(exc))
            result.ner_result = ner_result

            classification_result = None
            try:
                st, val, dur = f_cls.result()
                if st == "ok":
                    classification_result = val
                    class_stage.mark_completed(dur)
                else:
                    class_stage.mark_skipped(val)
            except Exception as exc:
                class_stage.mark_failed(0, str(exc))
            result.classification_result = classification_result

            precedent_analysis = None
            try:
                st, val, dur = f_prec.result()
                if st == "ok":
                    precedent_analysis = val
                    prec_stage.mark_completed(dur, details={"precedent_count": len(val.get("precedents", []))})
                else:
                    prec_stage.mark_skipped(val)
            except Exception as exc:
                prec_stage.mark_failed(0, str(exc))
            result.precedent_analysis = precedent_analysis

        # Stage 10: evidence alignment (already done in NER/classification; record)
        align_stage = result.stage(PipelineStage.EVIDENCE_ALIGNMENT)
        align_stage.mark_completed(0, details={"aligned_entities": len(ner_result.entities) if ner_result else 0})

        # Pre-render PDF pages once for ROI cropping and ColPali visual embeddings
        page_images: dict[int, Any] = {}
        is_pdf = filename.lower().endswith(".pdf") or mime_type == "application/pdf"
        if is_pdf and canonical and (self.roi.enabled or self.colpali.is_available()):
            for page in canonical.pages:
                if page.page_number not in page_images:
                    rendered = self.roi.render_page_image(file_path, page.page_number)
                    if rendered:
                        page_images[page.page_number] = rendered

        # Stage 11: ROI cropping (optional, from verified boxes)
        roi_stage = result.stage(PipelineStage.ROI_CROPPING)
        roi_crops = []
        if self.roi.enabled and canonical and extraction_result:
            t0 = time.perf_counter()
            try:
                for page in canonical.pages:
                    rendered = page_images.get(page.page_number)
                    if not rendered:
                        continue
                    image, width, height = rendered
                    roi_crops.extend(
                        self.roi.crop_blocks(
                            document_id=document_id,
                            page_image=image,
                            page_number=page.page_number,
                            page_width=width,
                            page_height=height,
                            blocks=page.blocks,
                        )
                    )
                roi_stage.mark_completed(
                    int((time.perf_counter() - t0) * 1000),
                    details={"crop_count": len(roi_crops)},
                )
            except Exception as exc:
                roi_stage.mark_failed(int((time.perf_counter() - t0) * 1000), str(exc))
        else:
            roi_stage.mark_skipped("ROI disabled or no canonical document")
        result.roi_crops = roi_crops

        # Stage 12: ColPali visual embeddings (disabled by default)
        colpali_stage = result.stage(PipelineStage.COLPOALI_EMBEDDING)
        colpali_embeddings = []
        if self.colpali.is_available() and canonical:
            t0 = time.perf_counter()
            try:
                for page in canonical.pages:
                    rendered = page_images.get(page.page_number)
                    if not rendered:
                        continue
                    image, width, height = rendered
                    import io
                    buf = io.BytesIO()
                    image.save(buf, format="PNG")
                    embedding = self.colpali.embed_page(
                        document_id=document_id,
                        page_number=page.page_number,
                        page_image_bytes=buf.getvalue(),
                    )
                    if embedding.errors:
                        colpali_stage.warnings.extend(embedding.errors)
                    else:
                        colpali_embeddings.append(embedding)
                colpali_stage.mark_completed(
                    int((time.perf_counter() - t0) * 1000),
                    details={"embedding_count": len(colpali_embeddings)},
                )
            except Exception as exc:
                colpali_stage.mark_failed(int((time.perf_counter() - t0) * 1000), str(exc))
        else:
            colpali_stage.mark_skipped("ColPali disabled or unavailable")
        result.colpali_embeddings = colpali_embeddings

        # Stage 13: persistence handled by caller (processing_service)
        persist_stage = result.stage(PipelineStage.PERSISTENCE)
        persist_stage.mark_skipped("persistence delegated to processing_service")

        total = int((time.perf_counter() - started) * 1000)
        result.total_duration_ms = total
        failed = [s for s in result.stages if s.status == StageStatus.FAILED]
        if failed:
            result.overall_status = StageStatus.FAILED
        elif all(s.status in {StageStatus.COMPLETED, StageStatus.SKIPPED} for s in result.stages):
            result.overall_status = StageStatus.COMPLETED
        else:
            result.overall_status = StageStatus.PARTIAL

        return result

    def _build_canonical(
        self,
        extraction_result: Any,
        docling_result: Any,
        document_id: str,
        filename: str,
        mime_type: str,
        file_path: str | None = None,
    ) -> CanonicalDocument:
        if getattr(docling_result, "canonical_document", None) is not None:
            return docling_result.canonical_document

        from backend.document_intelligence.canonical_schema import (
            Block, BlockType, BoundingBox, CanonicalDocument, DocumentMetadata,
            DocumentSource, ExtractionSource, Language, Page, Table, TableCell,
        )
        from backend.document_intelligence.schemas import Language as PipelineLanguage

        page_dims = {}
        if file_path and (filename.lower().endswith(".pdf") or mime_type == "application/pdf"):
            try:
                import fitz
                with fitz.open(str(file_path)) as doc:
                    for idx, p in enumerate(doc):
                        rect = p.rect
                        if rect.width > 0 and rect.height > 0:
                            page_dims[idx + 1] = (float(rect.width), float(rect.height))
            except Exception:
                pass

        pages = []
        for page in getattr(extraction_result, "pages", []) or []:
            blocks = []
            page_text = (getattr(page, "text", "") or "").strip()
            if page_text:
                blocks.append(
                    Block(
                        block_type=BlockType.PARAGRAPH,
                        reading_order=0,
                        text_original=page_text,
                        text_normalized=page_text,
                        language=page.language if isinstance(getattr(page, "language", None), Language) else Language.UNKNOWN,
                        page_number=page.page_number,
                        source=ExtractionSource.NATIVE_PDF_TEXT if getattr(page, "extraction_method", "") == "native" else ExtractionSource.OCR,
                        confidence=(page.ocr_confidence / 100.0 if getattr(page, "ocr_confidence", None) is not None else None),
                    )
                )

            w, h = page_dims.get(page.page_number, (595.0, 842.0))
            pages.append(
                Page(
                    page_number=page.page_number,
                    width=w,
                    height=h,
                    blocks=blocks,
                    extraction_method=getattr(page, "extraction_method", "native") or "native",
                    ocr_confidence=getattr(page, "ocr_confidence", None),
                    warnings=list(getattr(page, "warnings", []) or []),
                    errors=list(getattr(page, "errors", []) or []),
                )
            )

        if not pages:
            raw_text = (getattr(extraction_result, "text", "") or "").strip()
            if raw_text:
                blocks = [
                    Block(
                        block_type=BlockType.PARAGRAPH,
                        reading_order=0,
                        text_original=raw_text,
                        text_normalized=raw_text,
                        language=Language.UNKNOWN,
                        page_number=1,
                        source=ExtractionSource.NATIVE_PDF_TEXT,
                    )
                ]
                pages.append(
                    Page(
                        page_number=1,
                        width=595.0,
                        height=842.0,
                        blocks=blocks,
                        extraction_method="native",
                    )
                )

        canonical = CanonicalDocument(
            document_id=document_id,
            source=DocumentSource(filename=filename, mime_type=mime_type),
            document_metadata=DocumentMetadata(),
            pages=pages,
            tables=[],
            extraction_warnings=list(getattr(extraction_result, "warnings", []) or []),
        )
        return canonical


class _StageContext:
    def __init__(self, result: OrchestrationResult, stage: PipelineStage):
        self.result = result
        self.stage = stage
        self.started = None

    def __enter__(self):
        s = self.result.stage(self.stage)
        if s is None:
            s = StageResult(stage=self.stage)
            self.result.stages.append(s)
        s.status = StageStatus.RUNNING
        self.started = time.perf_counter()
        return s

    def __exit__(self, exc_type, exc, tb):
        duration = int((time.perf_counter() - self.started) * 1000) if self.started else 0
        s = self.result.stage(self.stage)
        if exc_type is not None:
            s.mark_failed(duration, str(exc))
        return False


__all__ = [
    "DocumentIntelligenceOrchestrator",
    "OrchestrationResult",
    "PipelineStage",
    "StageResult",
    "StageStatus",
]

