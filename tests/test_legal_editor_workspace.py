from __future__ import annotations

import io
import os
import uuid
from urllib.parse import urlparse

import docx
import pymupdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from backend.core.config import get_settings
from backend.core.jwt_service import create_access_token
from backend.core.security import hash_password
from backend.database.models import LegalDocument, User
from backend.database.session import get_db
from backend.main import app


@pytest.fixture
def pg_test_env():
    settings = get_settings()
    db_url = os.getenv("TEST_DATABASE_URL") or settings.test_database_url or settings.database_url
    if db_url.startswith("postgresql://"):
        db_url = db_url.replace("postgresql://", "postgresql+asyncpg://", 1)
    parsed = urlparse(db_url)
    connect_args = {}
    if parsed.hostname not in ("localhost", "127.0.0.1", None):
        connect_args["ssl"] = "require"

    test_engine = create_async_engine(db_url, connect_args=connect_args, poolclass=NullPool)
    TestSession = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with TestSession() as session:
            yield session

    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client, TestSession
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)
        import asyncio
        try:
            asyncio.run(test_engine.dispose())
        except RuntimeError:
            pass


@pytest.fixture
async def verified_users(pg_test_env):
    _, TestSession = pg_test_env
    async with TestSession() as session:
        u1 = User(
            email=f"editor_u1_{uuid.uuid4().hex}@example.com",
            password_hash=hash_password("Password123!"),
            full_name="Advocate One",
            role="USER",
            is_active=True,
            is_verified=True,
        )
        u2 = User(
            email=f"editor_u2_{uuid.uuid4().hex}@example.com",
            password_hash=hash_password("Password456!"),
            full_name="Advocate Two",
            role="USER",
            is_active=True,
            is_verified=True,
        )
        session.add_all([u1, u2])
        await session.commit()
        await session.refresh(u1)
        await session.refresh(u2)
        h1 = {"Authorization": f"Bearer {create_access_token(u1.id, u1.role)}"}
        h2 = {"Authorization": f"Bearer {create_access_token(u2.id, u2.role)}"}
        yield (u1, h1), (u2, h2)

        # Clean up test documents and users
        from sqlalchemy import delete
        await session.execute(delete(LegalDocument).where(LegalDocument.user_id.in_([u1.id, u2.id])))
        await session.execute(delete(User).where(User.id.in_([u1.id, u2.id])))
        await session.commit()


def _sample_editor_json() -> dict:
    return {
        "type": "doc",
        "content": [
            {
                "type": "heading",
                "attrs": {"level": 1, "textAlign": "center"},
                "content": [{"type": "text", "text": "IN THE HIGH COURT OF JUDICATURE"}],
            },
            {
                "type": "paragraph",
                "attrs": {"lineHeight": "1.5", "spaceAfter": 8, "firstLineIndent": 18},
                "content": [
                    {"type": "text", "marks": [{"type": "bold"}], "text": "1. Petitioner submits "},
                    {"type": "text", "text": "that the facts are true and correct."},
                    {"type": "footnote", "attrs": {"noteId": "n1", "noteKind": "footnote", "content": "See Annexure P-1."}},
                ],
            },
            {
                "type": "table",
                "content": [
                    {
                        "type": "tableRow",
                        "content": [
                            {"type": "tableHeader", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Date"}]}]},
                            {"type": "tableHeader", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Event"}]}]},
                        ],
                    },
                    {
                        "type": "tableRow",
                        "content": [
                            {"type": "tableCell", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "01/05/2026"}]}]},
                            {"type": "tableCell", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Notice issued"}]}]},
                        ],
                    },
                ],
            },
            {"type": "pageBreak"},
            {
                "type": "paragraph",
                "attrs": {"pageBreakBefore": False},
                "content": [{"type": "text", "text": "Page 2 prayer clause content."}],
            },
        ],
    }


def test_document_lifecycle_recent_search_sort_duplicate_delete(pg_test_env, verified_users):
    client, _ = pg_test_env
    (_, h1), (_, h2) = verified_users

    # 1. Create blank document without an active case
    create_resp = client.post(
        "/api/v1/editor/documents",
        json={"title": "Bail Draft Alpha", "document_type": "bail"},
        headers=h1,
    )
    assert create_resp.status_code == 201, create_resp.text
    doc = create_resp.json()
    doc_id = doc["id"]
    assert doc["title"] == "Bail Draft Alpha"
    assert doc["case_id"] is None
    assert doc["version"] == 1
    assert doc["autosave_enabled"] is True

    # 2. Immediately visible in Recent Documents for owner, NOT for another user
    recent_u1 = client.get("/api/v1/editor/documents/recent", headers=h1)
    assert recent_u1.status_code == 200
    assert any(item["id"] == doc_id for item in recent_u1.json()["items"])

    recent_u2 = client.get("/api/v1/editor/documents/recent", headers=h2)
    assert recent_u2.status_code == 200
    assert all(item["id"] != doc_id for item in recent_u2.json()["items"])

    # Unauthorized user cannot read, save, export, or delete
    assert client.get(f"/api/v1/editor/documents/{doc_id}", headers=h2).status_code == 404
    assert client.post(
        f"/api/v1/editor/documents/{doc_id}/save",
        json={"content": "hacked", "content_html": "<p>hacked</p>"},
        headers=h2,
    ).status_code == 404

    # 3. Save document with rich JSON, page settings, header/footer, XSS payload sanitized
    save_resp = client.post(
        f"/api/v1/editor/documents/{doc_id}/save",
        json={
            "title": "Bail Draft Alpha v2",
            "content": "IN THE HIGH COURT OF JUDICATURE\n1. Petitioner submits that the facts are true and correct.",
            "content_html": '<p onclick="alert(1)">Safe</p><script>evil()</script>',
            "editor_json": _sample_editor_json(),
            "page_settings": {
                "size": "A4",
                "widthMm": 210,
                "heightMm": 297,
                "orientation": "portrait",
                "marginPreset": "normal",
                "marginsMm": {"top": 25.4, "bottom": 25.4, "left": 25.4, "right": 25.4},
                "background": "#ffffff",
                "border": {"enabled": True, "color": "#94a3b8", "widthPx": 1, "style": "solid"},
                "pageGapPx": 28,
            },
            "header_config": {
                "enabled": True,
                "contentHtml": "High Court Filing",
                "align": "center",
                "courtOrOrgName": "HIGH COURT OF DELHI",
                "documentTitleText": "Bail Application",
                "differentFirstPage": False,
                "differentOddEven": False,
            },
            "footer_config": {
                "enabled": True,
                "contentHtml": "Confidential",
                "align": "left",
                "showPageNumber": True,
                "pageNumberPosition": "bottom",
                "pageNumberAlign": "right",
                "pageNumberFormat": "roman_lower",
                "startNumber": 1,
                "hideFirstPageNumber": False,
            },
            "page_count": 2,
            "autosave_enabled": False,
            "expected_version": 1,
        },
        headers=h1,
    )
    assert save_resp.status_code == 200, save_resp.text
    saved = save_resp.json()
    assert saved["version"] == 2
    assert saved["autosave_enabled"] is False
    assert "<script>" not in (saved["content_html"] or "")
    assert "onclick" not in (saved["content_html"] or "")

    # 4. Optimistic concurrency conflict check (stale expected_version=1 must return 409)
    conflict_resp = client.post(
        f"/api/v1/editor/documents/{doc_id}/save",
        json={"content": "stale overwrite", "expected_version": 1},
        headers=h1,
    )
    assert conflict_resp.status_code == 409

    # 5. Reopen persisted document & verify page settings, header/footer, and content
    reopened = client.get(f"/api/v1/editor/documents/{doc_id}", headers=h1)
    assert reopened.status_code == 200
    reopened_data = reopened.json()
    assert reopened_data["title"] == "Bail Draft Alpha v2"
    assert reopened_data["page_count"] == 2
    assert reopened_data["header_config"]["courtOrOrgName"] == "HIGH COURT OF DELHI"
    assert reopened_data["footer_config"]["pageNumberFormat"] == "roman_lower"

    # 6. Duplicate document
    dup_resp = client.post(f"/api/v1/editor/documents/{doc_id}/duplicate", headers=h1)
    assert dup_resp.status_code == 201
    dup_id = dup_resp.json()["id"]
    assert dup_resp.json()["title"].startswith("Copy of ")

    # 7. Search, filter, and alphabetical sort
    search_resp = client.get("/api/v1/editor/documents?q=Copy&sort=alphabetical&document_type=bail", headers=h1)
    assert search_resp.status_code == 200
    assert any(item["id"] == dup_id for item in search_resp.json()["items"])

    # 8. Export DOCX and PDF and validate real binary outputs
    docx_resp = client.post(
        f"/api/v1/editor/documents/{doc_id}/export",
        json={"format": "docx", "include_authorities_index": True},
        headers=h1,
    )
    assert docx_resp.status_code == 200
    assert docx_resp.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    parsed_docx = docx.Document(io.BytesIO(docx_resp.content))
    docx_text = "\n".join(p.text for p in parsed_docx.paragraphs)
    assert "IN THE HIGH COURT OF JUDICATURE" in docx_text
    assert len(parsed_docx.tables) == 1
    assert parsed_docx.tables[0].cell(0, 0).text == "Date"

    pdf_resp = client.post(
        f"/api/v1/editor/documents/{doc_id}/export",
        json={"format": "pdf", "include_authorities_index": False},
        headers=h1,
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    parsed_pdf = pymupdf.open("pdf", pdf_resp.content)
    assert len(parsed_pdf) >= 2
    pdf_all_text = "\n".join(p.get_text() for p in parsed_pdf)
    assert "IN THE HIGH COURT OF JUDICATURE" in pdf_all_text
    assert "Page 2 prayer clause content." in pdf_all_text
    assert "Page i" in pdf_all_text
    parsed_pdf.close()

    # 9. Delete document (soft delete)
    del_resp = client.delete(f"/api/v1/editor/documents/{doc_id}", headers=h1)
    assert del_resp.status_code == 200
    assert client.get(f"/api/v1/editor/documents/{doc_id}", headers=h1).status_code == 404


def test_document_sharing_and_asset_upload_and_standalone_ai(pg_test_env, verified_users):
    client, _ = pg_test_env
    (_, h1), (u2, h2) = verified_users

    doc_resp = client.post(
        "/api/v1/editor/documents",
        json={"title": "Shared Pleadings"},
        headers=h1,
    )
    assert doc_resp.status_code == 201
    doc_id = doc_resp.json()["id"]

    # Share as VIEWER with u2
    share_resp = client.post(
        f"/api/v1/editor/documents/{doc_id}/share",
        json={"email": u2.email, "role": "VIEWER"},
        headers=h1,
    )
    assert share_resp.status_code == 200

    # u2 can read, cannot edit or delete
    assert client.get(f"/api/v1/editor/documents/{doc_id}", headers=h2).status_code == 200
    assert (
        client.post(
            f"/api/v1/editor/documents/{doc_id}/save",
            json={"content": "edit attempt"},
            headers=h2,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/editor/documents/{doc_id}", headers=h2).status_code == 403

    # Upload valid PNG image asset
    img_buf = io.BytesIO()
    Image.new("RGB", (60, 30), color=(30, 60, 90)).save(img_buf, format="PNG")
    img_buf.seek(0)
    asset_resp = client.post(
        "/api/v1/editor/assets",
        files={"file": ("sig.png", img_buf, "image/png")},
        headers=h1,
    )
    assert asset_resp.status_code == 200, asset_resp.text
    asset_data = asset_resp.json()
    assert asset_data["mime_type"] == "image/png"
    assert asset_data["data_url"].startswith("data:image/png;base64,")

    # Reject non-image upload
    bad_resp = client.post(
        "/api/v1/editor/assets",
        files={"file": ("evil.html", io.BytesIO(b"<script>alert(1)</script>"), "text/html")},
        headers=h1,
    )
    assert bad_resp.status_code == 400

    # Standalone AI transform without case_id
    ai_resp = client.post(
        "/api/v1/editor/ai/transform",
        json={
            "selected_text": "the accused seeks bail on medical grounds",
            "transform_type": "improve_legal_language",
            "language": "en",
        },
        headers=h1,
    )
    assert ai_resp.status_code == 200
    assert len(ai_resp.json()["transformed_text"]) > 10
