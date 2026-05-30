"""Migration 002: file_passwords table

Revision ID: 002
Revises: 001
Create Date: 2026-05-30
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "file_passwords",
        sa.Column("raw_file_id", sa.UUID(), nullable=False),
        sa.Column("encrypted_password", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["raw_file_id"], ["raw_files.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("raw_file_id"),
    )


def downgrade() -> None:
    op.drop_table("file_passwords")
