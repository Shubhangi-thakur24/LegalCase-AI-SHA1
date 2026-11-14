
import asyncio
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from backend.documents.validator import (
    ALLOWED_TYPES,
    validate_upload_file,
)


STORAGE_DIR = Path(__file__).resolve().parents[2] / "private_storage"


@dataclass(frozen=True)
class StoredUpload:
    storage_name: str
    original_filename: str
    content_type: str
    size_bytes: int
    storage_path: Path


async def store_bytes(
    filename: str,
    content: bytes,
    *,
    content_type: str,
) -> StoredUpload:
    """Store a document body that was obtained outside an upload.

    The legal content explorer uses this when it brings a document back
    from a registered source. The file is written with the same rules
    the upload path uses and is validated by the same checks, so a
    document that arrived from a source is held to the same standard as
    one a user dragged into the application.
    """

    if not content:
        raise ValueError("The document is empty.")

    original_filename = Path(filename or "document").name

    extension = original_filename.rsplit(".", 1)[-1].lower() if "." in original_filename else ""

    if f".{extension}" not in ALLOWED_TYPES:
        raise ValueError("The document type is not supported.")

    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    storage_name = f"{uuid.uuid4().hex}.{extension}"
    storage_path = STORAGE_DIR / storage_name

    try:
        with storage_path.open("xb") as destination:
            destination.write(content)
    except Exception:
        storage_path.unlink(missing_ok=True)
        raise

    return StoredUpload(
        storage_name=storage_name,
        original_filename=original_filename,
        content_type=content_type or "application/octet-stream",
        size_bytes=len(content),
        storage_path=storage_path,
    )


async def store_upload(file: UploadFile) -> StoredUpload:
    extension, size = await validate_upload_file(file)

    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    storage_name = f"{uuid.uuid4().hex}{extension}"
    storage_path = STORAGE_DIR / storage_name
    original_filename = Path(file.filename or "document").name

    written = 0

    try:
        with storage_path.open("xb") as destination:
            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                written += len(chunk)

                if written > size:
                    raise ValueError("Upload size changed during storage")

                await asyncio.to_thread(destination.write, chunk)

        if written != size:
            raise ValueError("Stored file size does not match validated size")

    except Exception:
        storage_path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    return StoredUpload(
        storage_name=storage_name,
        original_filename=original_filename,
        content_type=file.content_type or "application/octet-stream",
        size_bytes=written,
        storage_path=storage_path,
    )
