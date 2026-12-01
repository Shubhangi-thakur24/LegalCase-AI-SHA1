"""persist detected case description language

Revision ID: 19a4d2f67c10
Revises: e913ac7b2f40
Create Date: 2026-10-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "19a4d2f67c10"
down_revision: Union[str, Sequence[str], None] = "e913ac7b2f40"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("cases", sa.Column("language", sa.String(length=10), nullable=True))
    op.add_column("cases", sa.Column("intake_request_id", sa.UUID(), nullable=True))
    op.create_index("uq_cases_intake_request_id", "cases", ["intake_request_id"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_cases_intake_request_id", table_name="cases")
    op.drop_column("cases", "intake_request_id")
    op.drop_column("cases", "language")
