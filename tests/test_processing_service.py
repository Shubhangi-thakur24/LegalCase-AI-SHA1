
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
