"""persist document extraction quality and page provenance

Revision ID: e913ac7b2f40
Revises: d4c8f11a2b90
Create Date: 2026-10-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "e913ac7b2f40"
down_revision: Union[str, Sequence[str], None] = "d4c8f11a2b90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("processing_metadata", postgresql.JSONB(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("documents", "processing_metadata")
