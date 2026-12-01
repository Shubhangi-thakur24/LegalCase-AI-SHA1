"""Module 02 schema and index alignment

Revision ID: f1e2d3c4b5a6
Revises: e2f3a4b5c6d7
Create Date: 2026-11-11

Covers:
- M2-02: users.password_hash nullability
- M2-03: users.firebase_uid width & unique index
- M2-04: users.phone unique index
- M2-10: case_access.granted_by nullable & ON DELETE SET NULL
- M2-18: align server_defaults across users and legal_source_settings
- M2-19: performance indexes on audit_logs, courtroom_sessions, refresh_sessions,
         document_chunks, cases, documents, phone_verifications, and analysis
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "f1e2d3c4b5a6"
down_revision: Union[str, Sequence[str], None] = "e2f3a4b5c6d7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # -----------------------------------------------------------------
    # M2-02: users.password_hash nullability
    # -----------------------------------------------------------------
    op.alter_column(
        "users",
        "password_hash",
        existing_type=sa.String(255),
        nullable=True,
    )

    # -----------------------------------------------------------------
    # M2-03: users.firebase_uid length (128 -> 255) and unique index
    # -----------------------------------------------------------------
    op.alter_column(
        "users",
        "firebase_uid",
        existing_type=sa.String(128),
        type_=sa.String(255),
        nullable=True,
    )
    op.create_index(
        "ix_users_firebase_uid",
        "users",
        ["firebase_uid"],
        unique=True,
        if_not_exists=True,
    )

    # -----------------------------------------------------------------
    # M2-04: users.phone unique index
    # -----------------------------------------------------------------
    op.create_index(
        "ix_users_phone",
        "users",
        ["phone"],
        unique=True,
        if_not_exists=True,
    )

    # -----------------------------------------------------------------
    # M2-10: case_access.granted_by nullable with ON DELETE SET NULL
    # -----------------------------------------------------------------
    op.drop_constraint("fk_case_access_granted_by_users", "case_access", type_="foreignkey")
    op.alter_column(
        "case_access",
        "granted_by",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=True,
    )
    op.create_foreign_key(
        "fk_case_access_granted_by_users",
        "case_access",
        "users",
        ["granted_by"],
        ["id"],
        ondelete="SET NULL",
    )

    # -----------------------------------------------------------------
    # M2-18: Align server_default definitions
    # -----------------------------------------------------------------
    op.alter_column(
        "users",
        "role",
        existing_type=sa.String(20),
        server_default="USER",
        nullable=False,
    )
    op.alter_column(
        "users",
        "is_active",
        existing_type=sa.Boolean(),
        server_default="true",
        nullable=False,
    )
    op.alter_column(
        "legal_source_settings",
        "enabled",
        existing_type=sa.Boolean(),
        server_default="true",
        nullable=False,
    )

    # -----------------------------------------------------------------
    # M2-19: Performance and query indexes
    # -----------------------------------------------------------------
    op.create_index(
        "ix_audit_logs_resource_type_resource_id",
        "audit_logs",
        ["resource_type", "resource_id"],
    )
    op.create_index(
        "ix_audit_logs_created_at",
        "audit_logs",
        ["created_at"],
    )
    op.create_index(
        "ix_courtroom_sessions_case_id_user_id",
        "courtroom_sessions",
        ["case_id", "user_id"],
    )
    op.create_index(
        "ix_refresh_sessions_user_id_revoked_at",
        "refresh_sessions",
        ["user_id", "revoked_at"],
    )
    op.create_index(
        "ix_document_chunks_doc_page_chunk",
        "document_chunks",
        ["document_id", "page_number", "chunk_index"],
    )
    op.create_index(
        "ix_cases_status_updated_at",
        "cases",
        ["status", "updated_at"],
    )
    op.create_index(
        "ix_documents_case_id_status",
        "documents",
        ["case_id", "status"],
    )
    op.create_index(
        "ix_documents_status_updated_at",
        "documents",
        ["status", "updated_at"],
    )
    op.create_index(
        "ix_phone_verifications_phone_expires_at",
        "phone_verifications",
        ["phone", "expires_at"],
    )
    op.create_index(
        "ix_analysis_status_created_at",
        "analyses",
        ["status", "created_at"],
    )


def downgrade() -> None:
    # Drop M2-19 indexes
    op.drop_index("ix_analysis_status_created_at", table_name="analyses")
    op.drop_index("ix_phone_verifications_phone_expires_at", table_name="phone_verifications")
    op.drop_index("ix_documents_status_updated_at", table_name="documents")
    op.drop_index("ix_documents_case_id_status", table_name="documents")
    op.drop_index("ix_cases_status_updated_at", table_name="cases")
    op.drop_index("ix_document_chunks_doc_page_chunk", table_name="document_chunks")
    op.drop_index("ix_refresh_sessions_user_id_revoked_at", table_name="refresh_sessions")
    op.drop_index("ix_courtroom_sessions_case_id_user_id", table_name="courtroom_sessions")
    op.drop_index("ix_audit_logs_created_at", table_name="audit_logs")
    op.drop_index("ix_audit_logs_resource_type_resource_id", table_name="audit_logs")

    # Revert M2-18 server defaults
    op.alter_column("legal_source_settings", "enabled", existing_type=sa.Boolean(), server_default=None)
    op.alter_column("users", "is_active", existing_type=sa.Boolean(), server_default=None)
    op.alter_column("users", "role", existing_type=sa.String(20), server_default=None)

    # Revert M2-10
    op.drop_constraint("fk_case_access_granted_by_users", "case_access", type_="foreignkey")
    op.alter_column(
        "case_access",
        "granted_by",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
    )
    op.create_foreign_key(
        "fk_case_access_granted_by_users",
        "case_access",
        "users",
        ["granted_by"],
        ["id"],
        ondelete="RESTRICT",
    )

    # Revert M2-04
    op.drop_index("ix_users_phone", table_name="users")

    # Revert M2-03
    op.drop_index("ix_users_firebase_uid", table_name="users")
    op.alter_column(
        "users",
        "firebase_uid",
        existing_type=sa.String(255),
        type_=sa.String(128),
        nullable=True,
    )

    # Revert M2-02
    op.alter_column(
        "users",
        "password_hash",
        existing_type=sa.String(255),
        nullable=False,
    )

