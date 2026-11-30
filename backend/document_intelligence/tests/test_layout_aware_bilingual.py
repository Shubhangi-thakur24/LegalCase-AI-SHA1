"""Unit tests for layout-aware bilingual document intelligence.

Uses only synthetic fixtures and mocks the LLM and visual-model calls.
No confidential legal documents are used.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from backend.document_intelligence.canonical_schema import (
    Block,
    BlockType,
    BoundingBox,
    CanonicalDocument,
    DocumentMetadata,
    DocumentSource,
    ExtractionSource,
    Language,
    Page,
    Table,
    TableCell,
)
from backend.document_intelligence.llm_classifier import (
    ClassificationResult,
    LLMClassifier,
    SUPPORTED_DOCUMENT_TYPES,
)
from backend.document_intelligence.llm_ner import (
    LegalEntity,
    LegalNERResult,
    LLMNERClient,
    SUPPORTED_ENTITY_TYPES,
)
from backend.document_intelligence.roi_service import ROIService, ROICrop


# ---------------------------------------------------------------------------
# Canonical schema
# ---------------------------------------------------------------------------


def test_canonical_document_round_trip():
    doc = CanonicalDocument(
        document_id="doc-1",
        source=DocumentSource(filename="example.pdf", mime_type="application/pdf"),
        document_metadata=DocumentMetadata(language=Language.MIXED, jurisdiction="India"),
        pages=[
            Page(
                page_number=1,
                width=595.0,
                height=842.0,
                blocks=[
                    Block(
                        block_type=BlockType.HEADING,
                        reading_order=0,
                        text_original="SECTION 302 IPC",
                        text_normalized="SECTION 302 IPC",
                        language=Language.MIXED,
                        bbox=BoundingBox(x0=72.0, y0=72.0, x1=200.0, y1=90.0),
                        page_number=1,
                        source=ExtractionSource.NATIVE_PDF_TEXT,
                        confidence=1.0,
                    )
                ],
            )
        ],
        tables=[
            Table(
                table_id="t-1",
                reading_order=0,
                page_number=1,
                row_count=2,
                column_count=2,
                cells=[
                    TableCell(
                        cell_id="c-1",
                        row_index=0,
                        column_index=0,
                        text_original="Header",
                        text_normalized="Header",
                        language=Language.ENGLISH,
                        is_header=True,
                    ),
                    TableCell(
                        cell_id="c-2",
                        row_index=0,
                        column_index=1,
                        text_original="Value",
                        text_normalized="Value",
                        language=Language.ENGLISH,
                    ),
                    TableCell(
                        cell_id="c-3",
                        row_index=1,
                        column_index=0,
                        text_original="302",
                        text_normalized="302",
                        language=Language.ENGLISH,
                    ),
                    TableCell(
                        cell_id="c-4",
                        row_index=1,
                        column_index=1,
                        text_original="Offence",
                        text_normalized="Offence",
                        language=Language.ENGLISH,
                    ),
                ],
            )
        ],
    )
    problems = doc.validate()
    assert problems == []
    data = doc.to_storage_dict()
    assert data["schema_version"] == "1.0"
    assert data["document_id"] == "doc-1"
    restored = CanonicalDocument.from_storage_dict(data)
    assert restored.document_id == "doc-1"
    assert restored.pages[0].blocks[0].bbox.x0 == 72.0


def test_page_rejects_block_bbox_outside_page():
    page = Page(
        page_number=1,
        width=100.0,
        height=100.0,
        blocks=[
            Block(
                block_type=BlockType.PARAGRAPH,
                reading_order=0,
                text_original="text",
                text_normalized="text",
                language=Language.ENGLISH,
                bbox=BoundingBox(x0=90.0, y0=90.0, x1=200.0, y1=200.0),
                page_number=1,
            )
        ],
    )
    problems = page.validate_block_bboxes()
    assert len(problems) == 1


def test_bounding_box_requires_x1_gt_x0():
    with pytest.raises(ValidationError):
        BoundingBox(x0=100.0, y0=72.0, x1=50.0, y1=90.0)


def test_bounding_box_requires_y1_gt_y0():
    with pytest.raises(ValidationError):
        BoundingBox(x0=72.0, y0=100.0, x1=200.0, y1=50.0)


def test_table_cell_grid_must_match_dimensions():
    with pytest.raises(ValidationError):
        Table(
            table_id="t-1",
            reading_order=0,
            page_number=1,
            row_count=2,
            column_count=2,
            cells=[TableCell(cell_id="c-1", row_index=0, column_index=0)],
        )


# ---------------------------------------------------------------------------
# Legal NER schema
# ---------------------------------------------------------------------------


def test_legal_entity_supported_types_only():
    with pytest.raises(ValidationError):
        LegalEntity(
            entity_type="UNSUPPORTED",
            source_text="High Court",
            page_number=1,
            evidence_text="High Court",
        )


def test_legal_entity_source_text_must_be_in_evidence():
    with pytest.raises(ValidationError):
        LegalEntity(
            entity_type="COURT",
            source_text="Supreme Court",
            page_number=1,
            evidence_text="High Court only",
        )


def test_supported_entity_types_nonempty():
    assert "PERSON" in SUPPORTED_ENTITY_TYPES
    assert "SECTION" in SUPPORTED_ENTITY_TYPES
    assert "ACT" in SUPPORTED_ENTITY_TYPES


def test_ner_result_to_summary():
    entity = LegalEntity(
        entity_type="COURT",
        source_text="High Court",
        page_number=1,
        block_id="b-1",
        char_start=0,
        char_end=10,
        evidence_text="High Court",
        confidence=0.9,
    )
    summary = entity.to_summary()
    assert summary["entity_type"] == "COURT"
    assert summary["source_text"] == "High Court"
    assert summary["confidence"] == 0.9


# ---------------------------------------------------------------------------
# LLM NER client with mocked LLM
# ---------------------------------------------------------------------------


class _FakeLLM:
    def __init__(self, payload: dict):
        self._payload = payload

    async def generate_with_messages(self, messages, *, max_tokens, temperature, response_format=None):
        import json

        return json.dumps(self._payload)


class _FakeClassifierLLM:
    def __init__(self, payload: dict):
        self._payload = payload

    async def generate_with_messages(self, messages, *, max_tokens, temperature, response_format=None):
        import json

        return json.dumps(self._payload)


def test_llm_ner_extracts_and_aligns_entities():
    from backend.document_intelligence import llm_ner

    payload = {
        "entities": [
            {
                "entity_type": "COURT",
                "source_text": "High Court",
                "language": "en",
                "page_number": 1,
                "block_id": "b-1",
                "char_start": 0,
                "char_end": 10,
                "evidence_text": "High Court",
                "confidence": 0.9,
            }
        ]
    }
    client = LLMNERClient(llm=_FakeLLM(payload))
    blocks = [
        {
            "block_id": "b-1",
            "page_number": 1,
            "block_type": "heading",
            "language": "en",
            "text_original": "High Court",
        }
    ]
    result = client.extract_entities(
        document_id="doc-1",
        blocks=blocks,
        document_language=Language.ENGLISH,
    )
    assert result.model_provider == "llm_factory_openai_compatible"
    assert len(result.entities) == 1
    assert result.entities[0].entity_type == "COURT"
    assert result.entities[0].page_number == 1
    assert result.errors == []


def test_llm_ner_rejects_entity_not_in_any_block():
    from backend.document_intelligence import llm_ner

    payload = {
        "entities": [
            {
                "entity_type": "COURT",
                "source_text": "Nonexistent Entity",
                "language": "en",
                "page_number": 1,
                "block_id": "nonexistent",
                "evidence_text": "Nonexistent Entity",
            }
        ]
    }
    client = LLMNERClient(llm=_FakeLLM(payload))
    blocks = [
        {
            "block_id": "b-1",
            "page_number": 1,
            "block_type": "heading",
            "language": "en",
            "text_original": "High Court",
        }
    ]
    result = client.extract_entities(
        document_id="doc-1",
        blocks=blocks,
        document_language=Language.ENGLISH,
    )
    assert result.entities == []
    assert len(result.errors) >= 1
    assert result.needs_review is True


def test_llm_ner_invalid_json_is_error_state():
    from backend.document_intelligence import llm_ner

    class _BadLLM:
        async def generate_with_messages(self, messages, *, max_tokens, temperature, response_format=None):
            return "{ not json }"

    client = LLMNERClient(llm=_BadLLM())
    blocks = [
        {
            "block_id": "b-1",
            "page_number": 1,
            "block_type": "heading",
            "language": "en",
            "text_original": "High Court",
        }
    ]
    result = client.extract_entities(
        document_id="doc-1",
        blocks=blocks,
        document_language=Language.ENGLISH,
    )
    assert result.entities == []
    assert len(result.errors) >= 1
    assert result.needs_review is True


# ---------------------------------------------------------------------------
# LLM classifier with mocked LLM
# ---------------------------------------------------------------------------


def test_llm_classifier_output_validated():
    from backend.document_intelligence import llm_classifier

    payload = {
        "primary_type": "judgment",
        "secondary_type": "order",
        "legal_categories": ["criminal"],
        "detected_language": "mixed",
        "evidence_spans": ["HIGH COURT", "SECTION 302"],
        "confidence": 0.88,
        "needs_review": False,
    }
    classifier = LLMClassifier(llm=_FakeClassifierLLM(payload))
    result = classifier.classify(
        document_id="doc-1",
        text="HIGH COURT SECTION 302 IPC judgment",
        document_language=Language.MIXED,
    )
    assert result.primary_type == "judgment"
    assert result.secondary_type == "order"
    assert result.legal_categories == ["criminal"]
    assert result.detected_language == Language.MIXED
    assert result.confidence == 0.88


def test_llm_classifier_drops_hallucinated_evidence():
    from backend.document_intelligence import llm_classifier

    payload = {
        "primary_type": "judgment",
        "legal_categories": ["criminal"],
        "detected_language": "en",
        "evidence_spans": ["NOT IN SOURCE TEXT", "HIGH COURT"],
        "confidence": 0.8,
    }
    classifier = LLMClassifier(llm=_FakeClassifierLLM(payload))
    result = classifier.classify(
        document_id="doc-1",
        text="HIGH COURT judgment",
        document_language=Language.ENGLISH,
    )
    assert "NOT IN SOURCE TEXT" not in result.evidence_spans
    assert "HIGH COURT" in result.evidence_spans


def test_supported_document_types_nonempty():
    assert "judgment" in SUPPORTED_DOCUMENT_TYPES
    assert "fir" in SUPPORTED_DOCUMENT_TYPES
    assert "contract" in SUPPORTED_DOCUMENT_TYPES


# ---------------------------------------------------------------------------
# ROI service
# ---------------------------------------------------------------------------


def test_roi_zero_area_box_construction_rejected():
    with pytest.raises(ValidationError):
        BoundingBox(x0=10.0, y0=10.0, x1=10.0, y1=20.0)


def test_roi_clamp_and_crop():
    service = ROIService()
    from PIL import Image

    image = Image.new("RGB", (200, 200), "white")
    crop = service.crop_region(
        document_id="doc-1",
        page_image=image,
        page_number=1,
        page_width=595.0,
        page_height=842.0,
        box=BoundingBox(x0=72.0, y0=72.0, x1=144.0, y1=144.0),
        crop_type="heading",
        parent_block_id="b-1",
        dpi=96,
    )
    assert crop is not None
    assert crop.crop_type == "heading"
    assert crop.page_number == 1
    assert crop.crop_width_px > 0
    assert crop.crop_height_px > 0
    assert crop.sha256 is not None
    assert crop.clamped is False
    storage = service.to_storage_dict(crop)
    assert storage["crop_id"] == crop.crop_id


def test_roi_box_beyond_page_is_clamped():
    service = ROIService()
    from PIL import Image

    image = Image.new("RGB", (800, 1200), "white")
    # box extends beyond page width; at 96 dpi the page is 793x1123 px
    crop = service.crop_region(
        document_id="doc-1",
        page_image=image,
        page_number=1,
        page_width=595.0,
        page_height=842.0,
        box=BoundingBox(x0=500.0, y0=72.0, x1=700.0, y1=144.0),
        crop_type="heading",
        dpi=96,
    )
    assert crop is not None
    assert crop.clamped is True
    assert crop.crop_width_px > 0


def test_roi_deduplicates_via_crop_entities():
    service = ROIService()
    from PIL import Image

    image = Image.new("RGB", (200, 200), "white")
    box = {"x0": 72.0, "y0": 72.0, "x1": 144.0, "y1": 144.0}
    entities = [
        {"bbox": dict(box), "entity_id": "e-1", "block_id": "b-1"},
        {"bbox": dict(box), "entity_id": "e-2", "block_id": "b-1"},
    ]
    crops = service.crop_entities(
        document_id="doc-1",
        page_image=image,
        page_number=1,
        page_width=595.0,
        page_height=842.0,
        entities=entities,
    )
    assert len(crops) == 1


def test_roi_service_disabled():
    from backend.core.config import get_settings

    settings = get_settings()
    settings.roi_enabled = False
    service = ROIService(settings=settings)
    from PIL import Image

    image = Image.new("RGB", (100, 100), "white")
    crop = service.crop_region(
        document_id="doc-1",
        page_image=image,
        page_number=1,
        page_width=595.0,
        page_height=842.0,
        box=BoundingBox(x0=10.0, y0=10.0, x1=50.0, y1=50.0),
    )
    assert crop is None


# ---------------------------------------------------------------------------
# LayoutLMv3 disabled when no checkpoint
# ---------------------------------------------------------------------------


def test_layoutlmv3_not_available_without_checkpoint():
    from backend.document_intelligence.layoutlmv3 import LayoutLMv3Model

    model = LayoutLMv3Model()
    assert model.is_available() is False
    result = model.classify_tokens(
        document_id="doc-1",
        page_number=1,
        words=["High", "Court"],
        boxes=[[72, 72, 200, 90], [72, 72, 200, 90]],
    )
    assert result.errors
    assert result.tokens == []


# ---------------------------------------------------------------------------
# ColPali disabled when no checkpoint
# ---------------------------------------------------------------------------


def test_colpali_not_available_without_checkpoint():
    from backend.document_intelligence.colpali import ColPaliModel

    model = ColPaliModel()
    assert model.is_available() is False
    embedding = model.embed_page(
        document_id="doc-1",
        page_number=1,
        page_image_bytes=b"fake-image-bytes",
    )
    assert embedding.errors
    assert embedding.vectors == []
    assert embedding.persisted is False


__all__ = [
    "LegalEntity",
    "LegalNERResult",
    "ClassificationResult",
    "ROICrop",
]

