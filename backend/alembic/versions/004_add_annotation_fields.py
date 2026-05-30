"""Migration 005: add LLM annotation fields to staged_transactions

Revision ID: 005
Revises: 004
Create Date: 2026-05-30
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("staged_transactions", sa.Column("category", sa.Text(), nullable=True))
    op.add_column("staged_transactions", sa.Column("subcategory", sa.Text(), nullable=True))
    op.add_column("staged_transactions", sa.Column("category_confidence", sa.Numeric(), nullable=True))
    op.add_column("staged_transactions", sa.Column("annotated_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_staged_transactions_category", "staged_transactions", ["category"])


def downgrade() -> None:
    op.drop_index("ix_staged_transactions_category", table_name="staged_transactions")
    op.drop_column("staged_transactions", "annotated_at")
    op.drop_column("staged_transactions", "category_confidence")
    op.drop_column("staged_transactions", "subcategory")
    op.drop_column("staged_transactions", "category")
