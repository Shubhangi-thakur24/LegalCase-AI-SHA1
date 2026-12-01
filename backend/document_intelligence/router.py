"""Internal routes for document intelligence.

The route that serves a case is the one in ``backend.api.documents``. It
checks the case access before a document is read. This module holds the
module level route, which is not registered on the application and only
reads a file that was handed to it.
"""

import asyncio
import os
import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from backend.core.dependencies import get_current_user
from backend.database.models import User
from backend.documents.validator import validate_upload_file

from .schemas import DocExtractionRequest, DocExtractionResult
from .service import DocumentIntelligenceService

router = APIRouter(prefix="/document-intelligence", tags=["document-intelligence"])

service = DocumentIntelligenceService()


@router.post("/process", response_model=DocExtractionResult)
async def process_document(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
):
    """Read a document and report what was found."""
    extension, size = await validate_upload_file(file)
    tmp_path = ""

    try:
        # The uploaded file is written to a temporary location safely in bounded chunks.
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                tmp.write(chunk)
            tmp_path = tmp.name

        request = DocExtractionRequest(
            document_id=uuid.uuid4().hex,
            storage_path=tmp_path,
            filename=Path(file.filename or "document").name,
            mime_type=file.content_type,
        )

        result = await asyncio.to_thread(service.extract, request)

        return result

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="The document could not be processed.",
        ) from exc

    finally:
        if tmp_path:
            os.unlink(tmp_path)


@router.get("/health")
async def health():
    return {"status": "ok", "module": "document_intelligence"}