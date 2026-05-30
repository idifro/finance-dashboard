"""Migration 004: holdings_snapshots table

Revision ID: 004
Revises: 003
Create Date: 2026-05-30
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "holdings_snapshots",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("raw_file_id", sa.UUID(), nullable=False),
        sa.Column("asset_type", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=True),
        sa.Column("isin", sa.Text(), nullable=True),
        sa.Column("folio_no", sa.Text(), nullable=True),
        sa.Column("symbol_or_scheme", sa.Text(), nullable=False),
        sa.Column("amc", sa.Text(), nullable=True),
        sa.Column("category", sa.Text(), nullable=True),
        sa.Column("subcategory", sa.Text(), nullable=True),
        sa.Column("units", sa.Numeric(), nullable=True),
        sa.Column("invested_value", sa.Numeric(), nullable=True),
        sa.Column("current_value", sa.Numeric(), nullable=True),
        sa.Column("returns_pct", sa.Text(), nullable=True),
        sa.Column("as_of_date", sa.Date(), nullable=False),
        sa.Column("parser_name", sa.Text(), nullable=True),
        sa.Column("parser_version", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["raw_file_id"], ["raw_files.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_holdings_snapshots_raw_file_id", "holdings_snapshots", ["raw_file_id"])
    op.create_index("ix_holdings_snapshots_as_of_date", "holdings_snapshots", ["as_of_date"])


def downgrade() -> None:
    op.drop_index("ix_holdings_snapshots_as_of_date", table_name="holdings_snapshots")
    op.drop_index("ix_holdings_snapshots_raw_file_id", table_name="holdings_snapshots")
    op.drop_table("holdings_snapshots")
