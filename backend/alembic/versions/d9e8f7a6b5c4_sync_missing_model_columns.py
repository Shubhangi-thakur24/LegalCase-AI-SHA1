"""Sync missing model columns and collection_documents table.

Revision ID: d9e8f7a6b5c4
Revises: c7d8e9f0a1b2
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "d9e8f7a6b5c4"
down_revision = "c7d8e9f0a1b2"
branch_labels = None
depends_on = None


def _add_if_missing(inspector: sa.Inspector, table: str, cols: list[tuple[str, sa.types.TypeEngine]]) -> None:
    existing = {c["name"] for c in inspector.get_columns(table)}
    for name, kind in cols:
        if name not in existing:
            op.add_column(table, sa.Column(name, kind, nullable=True))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "collection_documents" not in tables:
        op.create_table(
            "collection_documents",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("collection_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("library_collections.id", ondelete="CASCADE"), nullable=False),
            sa.Column("document_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
            sa.Column("added_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    _add_if_missing(inspector, "refresh_sessions", [
        ("user_agent", sa.String(512)),
        ("ip_address", sa.String(45)),
    ])
    _add_if_missing(inspector, "case_access", [
        ("granted_at", sa.DateTime(timezone=True)),
        ("expires_at", sa.DateTime(timezone=True)),
    ])
    _add_if_missing(inspector, "legal_source_imports", [
        ("user_id", postgresql.UUID(as_uuid=True)),
        ("source_name", sa.String(100)),
        ("external_id", sa.String(255)),
        ("status", sa.String(30)),
        ("error_message", sa.Text()),
        ("metadata_json", postgresql.JSONB()),
    ])


def downgrade() -> None:
    pass
