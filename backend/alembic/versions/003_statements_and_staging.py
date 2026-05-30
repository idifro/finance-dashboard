"""Migration 003: statements and staged_transactions tables

Revision ID: 003
Revises: 002
Create Date: 2026-05-30
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "statements",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("raw_file_id", sa.UUID(), nullable=False),
        sa.Column("institution", sa.Text(), nullable=False),
        sa.Column("account_type", sa.Text(), nullable=False),
        sa.Column("account_name", sa.Text(), nullable=True),
        sa.Column("masked_account", sa.Text(), nullable=True),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("opening_balance", sa.Numeric(), nullable=True),
        sa.Column("closing_balance", sa.Numeric(), nullable=True),
        sa.Column("parser_name", sa.Text(), nullable=True),
        sa.Column("parser_version", sa.Text(), nullable=True),
        sa.Column("parse_confidence", sa.Numeric(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["raw_file_id"], ["raw_files.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_statements_raw_file_id", "statements", ["raw_file_id"])

    op.create_table(
        "staged_transactions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("statement_id", sa.UUID(), nullable=True),
        sa.Column("raw_file_id", sa.UUID(), nullable=False),
        sa.Column("transaction_date", sa.Date(), nullable=True),
        sa.Column("posting_date", sa.Date(), nullable=True),
        sa.Column("description_raw", sa.Text(), nullable=False, server_default=""),
        sa.Column("description_clean", sa.Text(), nullable=True),
        sa.Column("merchant", sa.Text(), nullable=True),
        sa.Column("amount", sa.Numeric(), nullable=True),
        sa.Column("direction", sa.Text(), nullable=True),
        sa.Column("balance", sa.Numeric(), nullable=True),
        sa.Column("currency", sa.Text(), nullable=False, server_default="INR"),
        sa.Column("reference_id", sa.Text(), nullable=True),
        sa.Column("source_row_hash", sa.Text(), nullable=True),
        sa.Column("parser_name", sa.Text(), nullable=True),
        sa.Column("parser_version", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default="parsed"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["raw_file_id"], ["raw_files.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["statement_id"], ["statements.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_staged_transactions_raw_file_id", "staged_transactions", ["raw_file_id"])
    op.create_index("ix_staged_transactions_statement_id", "staged_transactions", ["statement_id"])
    op.create_index("ix_staged_transactions_source_row_hash", "staged_transactions", ["source_row_hash"])


def downgrade() -> None:
    op.drop_index("ix_staged_transactions_source_row_hash", table_name="staged_transactions")
    op.drop_index("ix_staged_transactions_statement_id", table_name="staged_transactions")
    op.drop_index("ix_staged_transactions_raw_file_id", table_name="staged_transactions")
    op.drop_table("staged_transactions")
    op.drop_index("ix_statements_raw_file_id", table_name="statements")
    op.drop_table("statements")
