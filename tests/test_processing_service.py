
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from backend.documents.processing_service import process_stored_document


@pytest.mark.asyncio
async def test_missing_document_raises_error():
    db = MagicMock()
    db.scalar = AsyncMock(return_value=None)

    with pytest.raises(ValueError, match="Document not found"):
        await process_stored_document(uuid4(), db)


@pytest.mark.asyncio
async def test_missing_storage_file_marks_document_failed(
    tmp_path: Path,
):
    document = MagicMock()
    document.id = uuid4()
    document.storage_path = str(tmp_path / "missing.pdf")

    db = MagicMock()
    db.scalar = AsyncMock(return_value=document)
    db.commit = AsyncMock()

    with pytest.raises(FileNotFoundError,match="Stored document file not found"):        await process_stored_document(document.id, db)

    assert document.status == "FAILED"
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_qdrant_upsert_failure_propagates():
    from backend.documents.processing_service import _upsert_qdrant_chunks

    document = MagicMock()
    document.id = uuid4()
    document.case_id = uuid4()
    document.language = "en"
    document.document_type = "judgment"

    chunk = MagicMock()
    chunk.id = uuid4()
    chunk.chunk_index = 0
    chunk.page_number = 1
    chunk.text = "Sample legal text"
    chunk.metadata_ = {}

    embedding_service = MagicMock()
    embedding_service.model_name = "BAAI/bge-m3"

    qdrant_store = MagicMock()
    qdrant_store.initialize = AsyncMock()
    qdrant_store.add_chunk = AsyncMock(
        side_effect=RuntimeError("Simulated Qdrant failure")
    )

    with pytest.raises(RuntimeError, match="Simulated Qdrant failure"):
        await _upsert_qdrant_chunks(
            document=document,
            chunks=[chunk],
            vectors=[[0.1, 0.2, 0.3]],
            embedding_service=embedding_service,
            qdrant_store=qdrant_store,
        )

    qdrant_store.initialize.assert_awaited_once()
    qdrant_store.add_chunk.assert_awaited_once()

