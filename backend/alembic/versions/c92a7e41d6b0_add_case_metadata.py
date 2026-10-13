

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c92a7e41d6b0"
down_revision: Union[str, Sequence[str], None] = "fa716de371ad"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "cases", sa.Column("case_type", sa.String(50), nullable=True)
    )
    op.add_column(
        "cases", sa.Column("court_name", sa.String(255), nullable=True)
    )
    op.add_column(
        "cases", sa.Column("case_number", sa.String(100), nullable=True)
    )
    op.add_column(
        "cases", sa.Column("parties", sa.Text(), nullable=True)
    )
    op.add_column(
        "cases", sa.Column("facts", sa.Text(), nullable=True)
    )
    op.add_column(
        "cases", sa.Column("legal_issues", sa.Text(), nullable=True)
    )
    op.add_column(
        "cases", sa.Column("filing_date", sa.Date(), nullable=True)
    )
    op.add_column(
        "cases", sa.Column("incident_date", sa.Date(), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("cases", "incident_date")
    op.drop_column("cases", "filing_date")
    op.drop_column("cases", "legal_issues")
    op.drop_column("cases", "facts")
    op.drop_column("cases", "parties")
    op.drop_column("cases", "case_number")
    op.drop_column("cases", "court_name")
    op.drop_column("cases", "case_type")