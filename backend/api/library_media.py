from __future__ import annotations

import io
import logging
import os
from pathlib import Path
import re
import shutil
import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, Response
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.dependencies import get_current_user
from backend.database.models import User
from backend.database.models.library_catalog import LibraryCatalogDocument
from backend.database.session import get_db

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/library",
    tags=["Legal Library Media & Images"],
)

ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/webp"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB
_SAFE_FILENAME_RE = re.compile(r"^[a-f0-9-]{32,36}\.webp$")


def get_library_media_root() -> Path:
    root = Path(os.getenv("LIBRARY_MEDIA_DIR", "storage/library_media"))
    root.mkdir(parents=True, exist_ok=True)
    return root


def delete_user_library_media(user_id: str) -> None:
    users_root = (get_library_media_root() / "users").resolve()
    user_dir = users_root / user_id
    if user_dir.name == user_id and user_dir.parent.resolve() == users_root and user_dir.is_dir() and not user_dir.is_symlink():
        shutil.rmtree(user_dir)


def sanitize_and_encode_webp(
    raw_bytes: bytes,
    *,
    max_dimension: int = 2048,
    quality: int = 85,
) -> tuple[bytes, int, int]:
    """Validate image bytes, strip EXIF/GPS metadata, resize if huge, and encode as WebP."""
    try:
        with Image.open(io.BytesIO(raw_bytes)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
            if max(img.width, img.height) > max_dimension:
                img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            img.save(out, format="WEBP", quality=quality, method=4)
            return out.getvalue(), img.width, img.height
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image file.",
        ) from exc


@router.post("/notes/upload-image")
async def upload_library_note_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Upload a brief photo, diagram, or exhibit screenshot for attachment to a LibraryNote."""
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported image format. Allowed: PNG, JPEG, WebP.",
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )
    if len(raw_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image exceeds maximum allowed size of 10 MB.",
        )

    webp_bytes, width, height = sanitize_and_encode_webp(raw_bytes)
    user_dir = get_library_media_root() / "users" / str(current_user.id)
    user_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid.uuid4()}.webp"
    target_path = user_dir / filename
    target_path.write_bytes(webp_bytes)

    url = f"/api/v1/library/media/users/{current_user.id}/{filename}"
    alt_label = Path(file.filename or "exhibit").stem[:80] or "exhibit"
    return {
        "url": url,
        "filename": filename,
        "width": width,
        "height": height,
        "size_bytes": len(webp_bytes),
        "markdown": f"![{alt_label}]({url})",
    }


@router.get("/media/users/{user_id}/{filename}")
async def get_library_note_image(
    user_id: str,
    filename: str,
    current_user: User = Depends(get_current_user),
) -> FileResponse:
    """Serve a user-uploaded note image strictly scoped to the owning user."""
    if str(current_user.id) != str(user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to another user's library media.",
        )
    if not _SAFE_FILENAME_RE.match(filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid media filename.",
        )

    file_path = get_library_media_root() / "users" / str(user_id) / filename
    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Media file not found.",
        )

    return FileResponse(path=str(file_path), media_type="image/webp")


@router.get("/catalog/{doc_id:path}/pages/{page_num}/image")
async def render_catalog_pdf_page_image(
    doc_id: str,
    page_num: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Render a local PDF page (statutory form, schedule, or court order) as a WebP image."""
    if page_num < 1 or page_num > 500:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="page_num must be between 1 and 500.",
        )

    stmt = select(LibraryCatalogDocument).where(LibraryCatalogDocument.doc_id == doc_id)
    doc = (await db.execute(stmt)).scalar_one_or_none()
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Catalog document not found.",
        )

    meta = doc.metadata_json or {}
    local_pdf = meta.get("local_pdf_path")
    if not local_pdf or not Path(local_pdf).is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No local PDF file cached for page rendering; open official source_url.",
        )

    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="PyMuPDF (fitz) is not installed for server-side PDF page rendering.",
        ) from exc

    pdf_doc = fitz.open(str(local_pdf))
    try:
        if page_num > len(pdf_doc):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Page {page_num} exceeds document page count ({len(pdf_doc)}).",
            )
        page = pdf_doc.load_page(page_num - 1)
        pix = page.get_pixmap(dpi=150)
        webp_bytes, _, _ = sanitize_and_encode_webp(pix.tobytes("png"), max_dimension=1800)
        return Response(content=webp_bytes, media_type="image/webp")
    finally:
        pdf_doc.close()
