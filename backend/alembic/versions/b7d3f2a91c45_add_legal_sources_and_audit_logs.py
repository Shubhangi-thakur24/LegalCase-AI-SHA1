
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "b7d3f2a91c45"
down_revision: Union[str, Sequence[str], None] = "c92a7e41d6b0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "legal_source_imports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("imported_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("source_document_id", sa.String(length=500), nullable=False),
        sa.Column("source_type", sa.String(length=50), nullable=True),
        sa.Column("provider_class", sa.String(length=40), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=False, server_default=""),
        sa.Column(
            "state",
            sa.String(length=40),
            nullable=False,
            server_default="METADATA_AVAILABLE",
        ),
        sa.Column("steps", postgresql.JSONB(), nullable=True),
        sa.Column("warnings", postgresql.JSONB(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("content_access", sa.String(length=40), nullable=True),
        sa.Column("legal_status", sa.String(length=40), nullable=True),
        sa.Column("checksum", sa.String(length=64), nullable=True),
        sa.Column("provenance", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["case_id"], ["cases.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], ["documents.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["imported_by"], ["users.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "case_id",
            "source_id",
            "source_document_id",
            name="uq_legal_source_imports_identity",
        ),
    )

    op.create_index(
        "ix_legal_source_imports_case_id",
        "legal_source_imports",
        ["case_id"],
    )
    op.create_index(
        "ix_legal_source_imports_document_id",
        "legal_source_imports",
        ["document_id"],
    )
    op.create_index(
        "ix_legal_source_imports_imported_by",
        "legal_source_imports",
        ["imported_by"],
    )
    op.create_index(
        "ix_legal_source_imports_source_id",
        "legal_source_imports",
        ["source_id"],
    )

    op.create_table(
        "legal_source_settings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column(
            "enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_id"),
    )
    op.create_index(
        "ix_legal_source_settings_source_id",
        "legal_source_settings",
        ["source_id"],
        unique=True,
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("resource_type", sa.String(length=60), nullable=True),
        sa.Column("resource_id", sa.String(length=200), nullable=True),
        sa.Column("detail", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])


def downgrade() -> None:
    op.drop_index("ix_audit_logs_action", table_name="audit_logs")
    op.drop_index("ix_audit_logs_user_id", table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_index(
        "ix_legal_source_settings_source_id",
        table_name="legal_source_settings",
    )
    op.drop_table("legal_source_settings")

    op.drop_index(
        "ix_legal_source_imports_source_id",
        table_name="legal_source_imports",
    )
    op.drop_index(
        "ix_legal_source_imports_imported_by",
        table_name="legal_source_imports",
    )
    op.drop_index(
        "ix_legal_source_imports_document_id",
        table_name="legal_source_imports",
    )
    op.drop_index(
        "ix_legal_source_imports_case_id",
        table_name="legal_source_imports",
    )
    op.drop_table("legal_source_imports")
