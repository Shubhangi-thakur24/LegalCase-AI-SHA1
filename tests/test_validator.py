import io
from pathlib import Path

import pytest
from fastapi import UploadFile, HTTPException
from starlette.datastructures import Headers
from backend.documents.validator import validate_upload_file


def make_upload(filename: str, content: bytes, mime_type: str) -> UploadFile:
    return UploadFile(filename=filename, file=io.BytesIO(content), headers=Headers({"content-type": mime_type}))


@pytest.mark.asyncio
async def test_accepts_valid_pdf():
    content = b"%PDF-1.7\nsample content"
    file = make_upload("judgment.pdf", content, "application/pdf")

    extension, size = await validate_upload_file(file)
    assert extension == ".pdf"
    assert size == len(content)



@pytest.mark.asyncio
async def test_rejects_unsupported_file_type():
    file = make_upload(
        "notes.exe",
        b"sample content",
        "application/octet-stream",
    )

    

    with pytest.raises(HTTPException) as exc_info:
        await validate_upload_file(file)

    assert exc_info.value.status_code == 415
    assert exc_info.value.detail == "File type is not supported"



@pytest.mark.asyncio
async def test_rejects_oversized_file():
    from backend.core.config import get_settings
    max_size = get_settings().max_upload_size_mb * 1024 * 1024
    content = b"x" * (max_size + 1)
    file = make_upload("big.pdf", content, "application/pdf")

    with pytest.raises(Exception):
        await validate_upload_file(file)


@pytest.mark.asyncio
async def test_rejects_invalid_magic_bytes():
    content = b"not a pdf" + b"\x00" * 10
    file = make_upload("fake.pdf", content, "application/pdf")

    with pytest.raises(Exception):
        await validate_upload_file(file)


@pytest.mark.asyncio
async def test_rejects_unsupported_mime():
    file = make_upload("image.png", b"\x89PNG", "image/png")

    with pytest.raises(Exception):
        await validate_upload_file(file)


@pytest.mark.asyncio
async def test_upload_stream_is_reset_after_validation():
    content = b"%PDF-1.7\nsample content"
    file = make_upload("judgment.pdf", content, "application/pdf")

    await validate_upload_file(file)

    assert await file.read() == content
