"""add role-specific profile onboarding fields

Revision ID: a7b8c9d0e1f2
Revises: f1e2d3c4b5a6, 91422e54113e
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a7b8c9d0e1f2"
down_revision: Union[str, Sequence[str], None] = ("f1e2d3c4b5a6", "91422e54113e")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("professional_role", sa.String(30), nullable=True))
    op.add_column("users", sa.Column("role_detail", sa.String(255), nullable=True))
    op.add_column("users", sa.Column("linkedin_url", sa.String(500), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "linkedin_url")
    op.drop_column("users", "role_detail")
    op.drop_column("users", "professional_role")
