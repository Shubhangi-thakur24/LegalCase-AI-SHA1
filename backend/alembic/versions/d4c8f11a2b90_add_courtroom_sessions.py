"""add persisted courtroom sessions

Revision ID: d4c8f11a2b90
Revises: b7d3f2a91c45
Create Date: 2026-10-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "d4c8f11a2b90"
down_revision: Union[str, Sequence[str], None] = "b7d3f2a91c45"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "courtroom_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("position", sa.String(length=20), nullable=False),
        sa.Column(
            "status", sa.String(length=30), server_default="setup", nullable=False
        ),
        sa.Column(
            "rounds",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("evaluation", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "position IN ('petitioner', 'respondent')",
            name="ck_courtroom_sessions_position",
        ),
        sa.CheckConstraint(
            "status IN ('setup', 'in_progress', 'completed', 'abandoned')",
            name="ck_courtroom_sessions_status",
        ),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_courtroom_sessions_case_id", "courtroom_sessions", ["case_id"]
    )
    op.create_index(
        "ix_courtroom_sessions_user_id", "courtroom_sessions", ["user_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_courtroom_sessions_user_id", table_name="courtroom_sessions")
    op.drop_index("ix_courtroom_sessions_case_id", table_name="courtroom_sessions")
    op.drop_table("courtroom_sessions")
