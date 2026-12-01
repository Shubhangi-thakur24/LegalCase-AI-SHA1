import uuid
from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.base import Base


class LibraryCatalogDocument(Base):
    __tablename__ = "library_catalog_documents"
    __table_args__ = (
        Index("ix_lib_catalog_doc_id", "doc_id"),
        Index("ix_lib_catalog_title", "title"),
        Index("ix_lib_catalog_cat", "category"),
        Index("ix_lib_catalog_cat_sub", "category", "sub_category"),
        Index("ix_lib_catalog_court", "court_or_authority"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    doc_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    sub_category: Mapped[str | None] = mapped_column(String(150), nullable=True)
    court_or_authority: Mapped[str | None] = mapped_column(String(255), nullable=True)
    citation_or_number: Mapped[str | None] = mapped_column(String(255), nullable=True)
    publication_date: Mapped[str | None] = mapped_column(String(50), nullable=True)
    author_publisher: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    source_identifier: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    edition_version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    copyright_license: Mapped[str | None] = mapped_column(String(255), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(50), default="VERIFIED_OFFICIAL", nullable=False
    )
    completeness_status: Mapped[str] = mapped_column(
        String(50), default="COMPLETE_FULL_TEXT", nullable=False
    )
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    case_number: Mapped[str | None] = mapped_column(String(255), nullable=True)
    bench: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    original_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    resolved_document_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    source_classification: Mapped[str] = mapped_column(String(40), default="UNVERIFIED", nullable=False)
    retrieval_status: Mapped[str] = mapped_column(String(40), default="DISCOVERED", nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    storage_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    retrieval_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    processing_errors: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    full_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    last_verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
