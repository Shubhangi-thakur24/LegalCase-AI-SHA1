"""Add fields required by current case and document services.

Revision ID: c7d8e9f0a1b2
Revises: b8c9d0e1f2a3
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c7d8e9f0a1b2"
down_revision = "b8c9d0e1f2a3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    case_cols = {c["name"] for c in inspector.get_columns("cases")}
    doc_cols = {c["name"] for c in inspector.get_columns("documents")}

    for name, kind in (
        ("language", sa.String(10)),
        ("intake_request_id", postgresql.UUID(as_uuid=True)),
        ("citation", sa.String(255)),
        ("bench", sa.String(255)),
        ("judges", sa.Text()),
        ("judgment_date", sa.Date()),
        ("legal_provisions", postgresql.JSONB()),
        ("procedural_history", sa.Text()),
        ("outcome", sa.Text()),
    ):
        if name not in case_cols:
            op.add_column("cases", sa.Column(name, kind, nullable=True))
    if "security_level" not in case_cols:
        op.add_column("cases", sa.Column("security_level", sa.String(20), nullable=False, server_default="PRIVATE"))
    op.create_index("ix_cases_intake_request_id", "cases", ["intake_request_id"], unique=True, if_not_exists=True)

    for name, kind in (
        ("original_filename", sa.String(512)),
        ("page_count", sa.Integer()),
        ("title", sa.String(512)),
        ("author", sa.String(255)),
        ("subject", sa.String(255)),
        ("creator_tool", sa.String(100)),
        ("producer", sa.String(100)),
        ("creation_date", sa.DateTime(timezone=True)),
        ("modification_date", sa.DateTime(timezone=True)),
        ("content_hash", sa.String(64)),
        ("verified_at", sa.DateTime(timezone=True)),
        ("verified_by", postgresql.UUID(as_uuid=True)),
        ("page_quality_status", sa.String(30)),
        ("page_extraction_method", sa.String(50)),
        ("page_ocr_confidence", sa.Float()),
    ):
        if name not in doc_cols:
            op.add_column("documents", sa.Column(name, kind, nullable=True))
    if "processing_metadata" not in doc_cols:
        op.add_column("documents", sa.Column("processing_metadata", postgresql.JSONB(), nullable=True))
    if "verification_status" not in doc_cols:
        op.add_column("documents", sa.Column("verification_status", sa.String(30), nullable=False, server_default="UNVERIFIED"))
    if "full_text_status" not in doc_cols:
        op.add_column("documents", sa.Column("full_text_status", sa.String(30), nullable=False, server_default="NOT_AVAILABLE"))

    for name, kind in (
        ("token_count", sa.Integer()),
        ("embedding", postgresql.JSONB()),
        ("char_start", sa.Integer()),
        ("char_end", sa.Integer()),
        ("section_title", sa.String(512)),
    ):
        op.add_column("document_chunks", sa.Column(name, kind, nullable=False, server_default="0") if name == "token_count" else sa.Column(name, kind, nullable=True))


def downgrade() -> None:
    pass
