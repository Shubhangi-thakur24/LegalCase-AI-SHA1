
import pytest
from pydantic import ValidationError

from backend.knowledge_graph.schemas import (
    LegalChunkInput,
    LegalDocumentInput,
    LegalEntityInput,
)


def test_valid_document():
    document = LegalDocumentInput(
        document_id="doc-001",
        case_id="case-001",
        filename="complaint.txt",
        language="en",
    )
    assert document.document_id == "doc-001"


def test_document_requires_case_id():
    with pytest.raises(ValidationError):
        LegalDocumentInput.model_validate(
            {
                "document_id": "doc-001",
                "filename": "complaint.txt",
            }
        )


def test_valid_entity():
    entity = LegalEntityInput(
        entity_id="entity-001",
        name="Example Court",
        entity_type="COURT",
    )
    assert entity.entity_type == "COURT"


def test_invalid_entity_type():
    with pytest.raises(ValidationError):
        LegalEntityInput.model_validate(
            {
                "entity_id": "entity-001",
                "name": "Example",
                "entity_type": "UNKNOWN_TYPE",
            }
        )


def test_chunk_requires_document_and_case_ids():
    with pytest.raises(ValidationError):
        LegalChunkInput.model_validate(
            {
                "chunk_id": "chunk-001",
                "text": "Evidence text",
            }
        )
