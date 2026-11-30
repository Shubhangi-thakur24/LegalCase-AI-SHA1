"""merge_library_and_document_verification_heads

Revision ID: 91422e54113e
Revises: 002_document_verification, b2c3d4e5f6a7
Create Date: 2026-11-25 13:15:50.083120
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '91422e54113e'
down_revision: Union[str, Sequence[str], None] = ('002_document_verification', 'b2c3d4e5f6a7')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass