import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, ForeignKey, Index, JSON, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database.base import Base

if TYPE_CHECKING:
    from backend.database.models.document import Document
    from backend.database.models.user import User


class Case(Base):
    __tablename__ = "cases"
    __table_args__ = (
        Index("ix_cases_status_updated_at", "status", "updated_at"),
        Index("ix_cases_owner_updated_at", "owner_id", "updated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Existing fields
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    intake_request_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), unique=True, nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), default="ACTIVE", nullable=False
    )
    security_level: Mapped[str] = mapped_column(
        String(20), default="PRIVATE", server_default="PRIVATE", nullable=False
    )

    # Phase C: case metadata
    case_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    court_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    case_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    parties: Mapped[str | None] = mapped_column(Text, nullable=True)
    facts: Mapped[str | None] = mapped_column(Text, nullable=True)
    legal_issues: Mapped[str | None] = mapped_column(Text, nullable=True)
    filing_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    incident_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # Rich metadata
    citation: Mapped[str | None] = mapped_column(String(255), nullable=True)
    bench: Mapped[str | None] = mapped_column(String(255), nullable=True)
    judges: Mapped[str | None] = mapped_column(Text, nullable=True)
    judgment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    legal_provisions: Mapped[list | None] = mapped_column(JSON, nullable=True, default=list)
    procedural_history: Mapped[str | None] = mapped_column(Text, nullable=True)
    outcome: Mapped[str | None] = mapped_column(Text, nullable=True)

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

    documents: Mapped[list["Document"]] = relationship(
        "Document",
        back_populates="case",
        passive_deletes=True,
    )
    owner: Mapped["User"] = relationship("User", back_populates="cases")
