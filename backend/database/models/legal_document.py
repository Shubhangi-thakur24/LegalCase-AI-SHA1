from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database.base import Base

if TYPE_CHECKING:
    from backend.database.models.case import Case
    from backend.database.models.user import User

JSONType = JSONB().with_variant(JSON(), "sqlite")


def default_page_settings() -> dict:
    return {
        "size": "A4",
        "widthMm": 210,
        "heightMm": 297,
        "orientation": "portrait",
        "marginPreset": "normal",
        "marginsMm": {"top": 25.4, "bottom": 25.4, "left": 25.4, "right": 25.4},
        "background": "#ffffff",
        "border": {"enabled": False, "color": "#cbd5e1", "widthPx": 1, "style": "solid"},
        "pageGapPx": 28,
    }


def default_header_config() -> dict:
    return {
        "enabled": False,
        "contentHtml": "",
        "align": "center",
        "logoDataUrl": None,
        "documentTitleText": "",
        "courtOrOrgName": "",
        "differentFirstPage": False,
        "differentOddEven": False,
        "firstPageHtml": "",
        "evenPageHtml": "",
        "heightPx": 48,
    }


def default_footer_config() -> dict:
    return {
        "enabled": True,
        "contentHtml": "",
        "align": "right",
        "documentReference": "",
        "dateText": "",
        "showPageNumber": True,
        "pageNumberPosition": "bottom",
        "pageNumberAlign": "right",
        "pageNumberFormat": "decimal",
        "startNumber": 1,
        "hideFirstPageNumber": False,
        "differentFirstPage": False,
        "differentOddEven": False,
        "firstPageHtml": "",
        "evenPageHtml": "",
        "heightPx": 44,
    }


class LegalDocument(Base):
    __tablename__ = "legal_documents"
    __table_args__ = (
        Index("ix_legal_documents_user_updated", "user_id", "updated_at"),
        Index("ix_legal_documents_user_opened", "user_id", "last_opened_at"),
        Index("ix_legal_documents_case_id", "case_id"),
        Index("ix_legal_documents_deleted_at", "deleted_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cases.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="Untitled Document")
    document_type: Mapped[str] = mapped_column(String(64), nullable=False, default="blank")
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    content_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    editor_json: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    page_settings: Mapped[dict] = mapped_column(JSONType, nullable=False, default=default_page_settings)
    header_config: Mapped[dict] = mapped_column(JSONType, nullable=False, default=default_header_config)
    footer_config: Mapped[dict] = mapped_column(JSONType, nullable=False, default=default_footer_config)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    autosave_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_saved_status: Mapped[str] = mapped_column(String(32), nullable=False, default="SAVED")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    last_opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    owner: Mapped["User"] = relationship("User", foreign_keys=[user_id])
    case: Mapped["Case | None"] = relationship("Case", foreign_keys=[case_id])
    shares: Mapped[list["LegalDocumentShare"]] = relationship(
        "LegalDocumentShare", back_populates="document", cascade="all, delete-orphan"
    )


class LegalDocumentShare(Base):
    __tablename__ = "legal_document_shares"
    __table_args__ = (
        UniqueConstraint("document_id", "user_id", name="uq_legal_document_shares_doc_user"),
        Index("ix_legal_document_shares_user_id", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_documents.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="VIEWER")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    document: Mapped["LegalDocument"] = relationship("LegalDocument", back_populates="shares")
    user: Mapped["User"] = relationship("User", foreign_keys=[user_id])
