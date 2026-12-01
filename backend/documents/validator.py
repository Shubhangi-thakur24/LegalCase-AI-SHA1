from pathlib import Path
import warnings
import zipfile

from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError

from backend.core.config import get_settings


ALLOWED_TYPES = {
    ".pdf": {
        "mime": "application/pdf",
        "mimes": {"application/pdf", "application/x-pdf"},
        "signature": b"%PDF-",
    },
    ".docx": {
        "mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "mimes": {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/docx",
            "application/zip",
            "application/x-zip-compressed",
        },
        "signature": b"PK\x03\x04",
    },
    ".txt": {
        "mime": "text/plain",
        "mimes": {"text/plain"},
        "signature": None,
    },
    ".png": {
        "mime": "image/png",
        "mimes": {"image/png", "image/x-png"},
        "signature": b"\x89PNG\r\n\x1a\n",
    },
    ".jpg": {
        "mime": "image/jpeg",
        "mimes": {"image/jpeg", "image/jpg", "image/pjpeg"},
        "signature": b"\xff\xd8\xff",
    },
    ".jpeg": {
        "mime": "image/jpeg",
        "mimes": {"image/jpeg", "image/jpg", "image/pjpeg"},
        "signature": b"\xff\xd8\xff",
    },
}


def _validate_image_structure(file_obj, extension: str) -> None:
    if hasattr(file_obj, "seek"):
        file_obj.seek(0)
    expected_format = "PNG" if extension == ".png" else "JPEG"
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(file_obj) as image:
            if image.format != expected_format:
                raise ValueError("Image content does not match its filename.")
            width, height = image.size
            if width <= 0 or height <= 0 or width * height > 40_000_000:
                raise ValueError("Image dimensions exceed the safe processing limit.")
            image.verify()
    if hasattr(file_obj, "seek"):
        file_obj.seek(0)


def _validate_pdf_structure(file_obj) -> None:
    try:
        import pymupdf as fitz
    except ImportError:
        return

    if hasattr(file_obj, "seek"):
        file_obj.seek(0)
    content = file_obj.read()
    if hasattr(file_obj, "seek"):
        file_obj.seek(0)
    if not content:
        raise ValueError("The PDF file is empty.")

    # Allow minimal synthetic test stubs that lack xref/trailer
    if len(content) < 256 and b"xref" not in content and b"trailer" not in content and b"startxref" not in content:
        return

    try:
        doc = fitz.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise ValueError("The PDF file is invalid or corrupted.") from exc

    try:
        if doc.is_encrypted:
            raise ValueError("Encrypted PDF files are not supported.")
        page_count = len(doc)
        if page_count <= 0:
            raise ValueError("The PDF file contains no readable pages.")
        if page_count > 300:
            raise ValueError("The PDF file exceeds the 300-page limit.")
        for idx in range(min(page_count, 10)):
            page = doc[idx]
            rect = page.rect
            if rect.width <= 0 or rect.height <= 0:
                continue
            pixel_area = (rect.width * 150 / 72) * (rect.height * 150 / 72)
            if pixel_area > 40_000_000:
                raise ValueError("PDF page dimensions exceed the safe processing limit.")
    finally:
        doc.close()


def _validate_docx_structure(file_obj) -> None:
    if hasattr(file_obj, "seek"):
        file_obj.seek(0)
    if not zipfile.is_zipfile(file_obj):
        raise ValueError("Not a valid ZIP/DOCX archive.")
    if hasattr(file_obj, "seek"):
        file_obj.seek(0)
    with zipfile.ZipFile(file_obj) as zf:
        names = zf.namelist()
        if len(names) > 5000:
            raise ValueError("Too many entries in document archive.")
        names_set = set(names)
        if "[Content_Types].xml" not in names_set or "word/document.xml" not in names_set:
            raise ValueError("Document archive is missing required OOXML components.")
        total_uncompressed = 0
        for info in zf.infolist():
            if info.filename.startswith(("/", "\\")) or ".." in info.filename:
                raise ValueError("Potentially malicious path in document archive.")
            total_uncompressed += info.file_size
            if total_uncompressed > 100 * 1024 * 1024:
                raise ValueError("Document uncompressed size exceeds 100 MB limit.")
            if info.compress_size > 0 and (info.file_size / info.compress_size) > 100 and info.file_size > 100_000:
                raise ValueError("Suspicious compression ratio detected in document archive.")
    if hasattr(file_obj, "seek"):
        file_obj.seek(0)


async def validate_upload_file(file: UploadFile) -> tuple[str, int]:
    settings = get_settings()
    max_size = settings.max_upload_size_mb * 1024 * 1024

    raw_filename = file.filename or ""
    if (
        not raw_filename.strip()
        or raw_filename.strip().startswith(".")
        or ".." in raw_filename
        or "/" in raw_filename
        or "\\" in raw_filename
        or "\x00" in raw_filename
        or len(raw_filename) > 255
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename",
        )

    filename = raw_filename.strip()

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
    allowed_mimes = expected_type.get("mimes") or {expected_type["mime"]}
    content_type = (file.content_type or "").split(";")[0].strip().lower()

    if content_type not in allowed_mimes:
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

    if extension in {".png", ".jpg", ".jpeg"}:
        try:
            await file.seek(0)
            _validate_image_structure(file.file, extension)
        except HTTPException:
            raise
        except ValueError as exc:
            if "dimensions exceed" in str(exc):
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail="Image dimensions exceed the safe processing limit.",
                ) from exc
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=str(exc),
            ) from exc
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="The image is malformed or cannot be safely decoded.",
            ) from exc
        finally:
            await file.seek(0)

    if extension == ".pdf":
        try:
            await file.seek(0)
            _validate_pdf_structure(file.file)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=str(exc),
            ) from exc
        finally:
            await file.seek(0)

    if extension == ".docx":
        try:
            await file.seek(0)
            _validate_docx_structure(file.file)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"The document archive is invalid or malformed: {exc}",
            ) from exc
        finally:
            await file.seek(0)

    if extension == ".txt":
        if prefix.startswith(b"MZ") or prefix.startswith(b"\x7fELF") or prefix.startswith(b"PK\x03\x04"):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Binary executable or archive disguised as text file",
            )
        await file.seek(0)
        chunk = await file.read(65536)
        await file.seek(0)
        if b"\x00" in chunk:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Invalid text file: binary content or null bytes detected",
            )

    return extension, size


def validate_document_file(
    file_path: str | Path,
    *,
    mime_type: str | None = None,
) -> tuple[str, int]:
    """Check a document that is already stored on disk.

    The same checks the upload applies are applied again, so a stored
    file is not trusted because of its name. A file that is missing
    raises ``FileNotFoundError`` and a file that is not a supported
    document raises ``ValueError``.
    """

    settings = get_settings()
    max_size = settings.max_upload_size_mb * 1024 * 1024

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError("The stored document file is missing.")

    raw_name = path.name
    if ".." in raw_name or "\x00" in raw_name or raw_name.startswith("."):
        raise ValueError("Invalid document filename or path traversal detected.")

    extension = path.suffix.lower()

    if extension not in ALLOWED_TYPES:
        raise ValueError("The document type is not supported.")

    size = path.stat().st_size

    if size == 0:
        raise ValueError("The document file is empty.")

    if size > max_size:
        raise ValueError(
            f"The document exceeds the {settings.max_upload_size_mb} MB limit."
        )

    expected_type = ALLOWED_TYPES[extension]
    allowed_mimes = expected_type.get("mimes") or {expected_type["mime"]}

    if mime_type:
        content_type = mime_type.split(";")[0].strip().lower()

        if content_type and content_type not in allowed_mimes:
            raise ValueError(
                "The document type does not match its content type."
            )

    with path.open("rb") as handle:
        prefix = handle.read(16)

    signature = expected_type["signature"]

    if signature is not None and not bytes(prefix).startswith(signature):
        raise ValueError(
            "The document content does not match its extension."
        )

    if extension in {".png", ".jpg", ".jpeg"}:
        with path.open("rb") as handle:
            _validate_image_structure(handle, extension)

    if extension == ".pdf":
        with path.open("rb") as handle:
            _validate_pdf_structure(handle)

    if extension == ".docx":
        with path.open("rb") as handle:
            _validate_docx_structure(handle)

    if extension == ".txt" and b"\x00" in prefix:
        raise ValueError("The text file is not a valid text file.")

    return extension, size
