"""Add legal_documents and legal_document_shares tables for the Legal Editor workspace."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, Sequence[str], None] = "c9e4a1f8b203"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "legal_documents" not in existing_tables:
        op.create_table(
            "legal_documents",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("case_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cases.id", ondelete="SET NULL"), nullable=True),
            sa.Column("title", sa.String(length=255), nullable=False, server_default="Untitled Document"),
            sa.Column("document_type", sa.String(length=64), nullable=False, server_default="blank"),
            sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
            sa.Column("content", sa.Text(), nullable=False, server_default=""),
            sa.Column("content_html", sa.Text(), nullable=True),
            sa.Column("editor_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("page_settings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
            sa.Column("header_config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
            sa.Column("footer_config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
            sa.Column("page_count", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("autosave_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("last_saved_status", sa.String(length=32), nullable=False, server_default="SAVED"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("last_opened_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_legal_documents_user_id", "legal_documents", ["user_id"])
        op.create_index("ix_legal_documents_user_updated", "legal_documents", ["user_id", "updated_at"])
        op.create_index("ix_legal_documents_user_opened", "legal_documents", ["user_id", "last_opened_at"])
        op.create_index("ix_legal_documents_case_id", "legal_documents", ["case_id"])
        op.create_index("ix_legal_documents_deleted_at", "legal_documents", ["deleted_at"])

    if "legal_document_shares" not in existing_tables:
        op.create_table(
            "legal_document_shares",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "document_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("legal_documents.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("role", sa.String(length=20), nullable=False, server_default="VIEWER"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("document_id", "user_id", name="uq_legal_document_shares_doc_user"),
        )
        op.create_index("ix_legal_document_shares_user_id", "legal_document_shares", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_legal_document_shares_user_id", table_name="legal_document_shares")
    op.drop_table("legal_document_shares")
    op.drop_index("ix_legal_documents_deleted_at", table_name="legal_documents")
    op.drop_index("ix_legal_documents_case_id", table_name="legal_documents")
    op.drop_index("ix_legal_documents_user_opened", table_name="legal_documents")
    op.drop_index("ix_legal_documents_user_updated", table_name="legal_documents")
    op.drop_index("ix_legal_documents_user_id", table_name="legal_documents")
    op.drop_table("legal_documents")
