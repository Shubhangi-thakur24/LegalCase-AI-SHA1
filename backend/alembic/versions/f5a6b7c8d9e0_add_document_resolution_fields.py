"""Add document resolution, storage, and classification fields to library_catalog_documents."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "f5a6b7c8d9e0"
down_revision = "e4f5a6b7c8d9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("library_catalog_documents", sa.Column("case_number", sa.String(255), nullable=True))
    op.add_column("library_catalog_documents", sa.Column("bench", sa.String(500), nullable=True))
    op.add_column("library_catalog_documents", sa.Column("source_domain", sa.String(255), nullable=True))
    op.add_column("library_catalog_documents", sa.Column("original_url", sa.String(1000), nullable=True))
    op.add_column("library_catalog_documents", sa.Column("resolved_document_url", sa.String(1000), nullable=True))
    op.add_column(
        "library_catalog_documents",
        sa.Column("source_classification", sa.String(40), server_default="UNVERIFIED", nullable=False),
    )
    op.add_column(
        "library_catalog_documents",
        sa.Column("retrieval_status", sa.String(40), server_default="DISCOVERED", nullable=False),
    )
    op.add_column("library_catalog_documents", sa.Column("mime_type", sa.String(100), nullable=True))
    op.add_column("library_catalog_documents", sa.Column("storage_path", sa.String(1000), nullable=True))
    op.add_column("library_catalog_documents", sa.Column("page_count", sa.Integer(), nullable=True))
    op.add_column("library_catalog_documents", sa.Column("retrieval_timestamp", sa.DateTime(timezone=True), nullable=True))
    op.add_column("library_catalog_documents", sa.Column("processing_errors", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.create_index("ix_lib_catalog_content_hash", "library_catalog_documents", ["content_hash"])
    op.create_index("ix_lib_catalog_retrieval_status", "library_catalog_documents", ["retrieval_status"])
    op.create_index("ix_lib_catalog_source_class", "library_catalog_documents", ["source_classification"])


def downgrade() -> None:
    op.drop_index("ix_lib_catalog_source_class", table_name="library_catalog_documents")
    op.drop_index("ix_lib_catalog_retrieval_status", table_name="library_catalog_documents")
    op.drop_index("ix_lib_catalog_content_hash", table_name="library_catalog_documents")
    for col in (
        "processing_errors",
        "retrieval_timestamp",
        "page_count",
        "storage_path",
        "mime_type",
        "retrieval_status",
        "source_classification",
        "resolved_document_url",
        "original_url",
        "source_domain",
        "bench",
        "case_number",
    ):
        op.drop_column("library_catalog_documents", col)
