"""add document verification fields

Revision ID: 002_document_verification
Revises: 001_last_synced_at
Create Date: 2026-11-22 16:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "002_document_verification"
down_revision: Union[str, Sequence[str], None] = "001_last_synced_at"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add verification_status column
    op.add_column(
        "documents",
        sa.Column(
            "verification_status",
            sa.String(50),
            nullable=False,
            server_default="unverified",
        ),
    )
    op.create_index("ix_documents_verification_status", "documents", ["verification_status"])

    # Add full_text_status column
    op.add_column(
        "documents",
        sa.Column(
            "full_text_status",
            sa.String(30),
            nullable=False,
            server_default="metadata_only",
        ),
    )
    op.create_index("ix_documents_full_text_status", "documents", ["full_text_status"])

    # Add content_hash column
    op.add_column(
        "documents",
        sa.Column("content_hash", sa.String(64), nullable=True),
    )
    op.create_index("ix_documents_content_hash", "documents", ["content_hash"])

    # Add last_verified_at column
    op.add_column(
        "documents",
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_documents_last_verified_at", "documents", ["last_verified_at"])

    # Composite index for dashboard queries
    op.create_index(
        "ix_documents_verification_full_text",
        "documents",
        ["verification_status", "full_text_status"],
    )


def downgrade() -> None:
    op.drop_index("ix_documents_verification_full_text", table_name="documents")
    op.drop_index("ix_documents_last_verified_at", table_name="documents")
    op.drop_index("ix_documents_content_hash", table_name="documents")
    op.drop_index("ix_documents_full_text_status", table_name="documents")
    op.drop_index("ix_documents_verification_status", table_name="documents")
    op.drop_column("documents", "last_verified_at")
    op.drop_column("documents", "content_hash")
    op.drop_column("documents", "full_text_status")
    op.drop_column("documents", "verification_status")
