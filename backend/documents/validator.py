
from fastapi import HTTPException, UploadFile, status

from backend.core.config import get_settings


ALLOWED_TYPES = {
    ".pdf": {
        "mime": "application/pdf",
        "signature": b"%PDF-",
    },
    ".docx": {
        "mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "signature": b"PK\x03\x04",
    },
    ".txt": {
        "mime": "text/plain",
        "signature": None,
    },
    ".png": {
        "mime": "image/png",
        "signature": b"\x89PNG\r\n\x1a\n",
    },
    ".jpg": {
        "mime": "image/jpeg",
        "signature": b"\xff\xd8\xff",
    },
    ".jpeg": {
        "mime": "image/jpeg",
        "signature": b"\xff\xd8\xff",
    },
}


async def validate_upload_file(file: UploadFile) -> tuple[str, int]:
    settings = get_settings()
    max_size = settings.max_upload_size_mb * 1024 * 1024

    filename = (file.filename or "").strip()

    if not filename or filename.startswith("."):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename",
        )

    extension = filename.rsplit(".", 1)[-1].lower()

    if "." not in filename:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="File extension is missing",
        )

    extension = f".{extension}"

    if extension not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="File type is not supported",
        )

    expected_type = ALLOWED_TYPES[extension]
    content_type = (file.content_type or "").split(";")[0].strip().lower()

    if content_type != expected_type["mime"]:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="File MIME type does not match the allowed type",
        )

    size = 0
    prefix = bytearray()

    try:
        while True:
            chunk = await file.read(1024 * 1024)

            if not chunk:
                break

            size += len(chunk)

            if size > max_size:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail=f"File exceeds the {settings.max_upload_size_mb} MB limit",
                )

            if len(prefix) < 16:
                prefix.extend(chunk[: 16 - len(prefix)])

    finally:
        await file.seek(0)

    if size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty files are not allowed",
        )

    signature = expected_type["signature"]

    if signature is not None and not bytes(prefix).startswith(signature):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="File signature does not match its extension",
        )

    if extension == ".txt" and b"\x00" in prefix:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Invalid text file",
        )

    return extension, size
