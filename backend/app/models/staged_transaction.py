import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlmodel import Field, SQLModel

# Staging states — a transaction moves through these before becoming final
STAGING_STATES = [
    "uploaded",
    "classified",
    "parsed",
    "parse_failed",
    "validated",
    "validation_failed",
    "annotated",
    "annotation_failed",
    "needs_review",
    "approved",
    "rejected",
    "finalized",
]


class StagedTransaction(SQLModel, table=True):
    __tablename__ = "staged_transactions"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    statement_id: uuid.UUID | None = Field(default=None, foreign_key="statements.id", index=True)
    raw_file_id: uuid.UUID = Field(foreign_key="raw_files.id", index=True)

    # Core transaction fields
    transaction_date: date | None = None
    posting_date: date | None = None
    description_raw: str = ""
    description_clean: str | None = None
    merchant: str | None = None
    amount: Decimal | None = None
    direction: str | None = None        # debit | credit
    balance: Decimal | None = None
    currency: str = "INR"
    reference_id: str | None = None
    source_row_hash: str | None = Field(default=None, index=True)

    # Parser provenance
    parser_name: str | None = None
    parser_version: str | None = None

    # LLM annotation
    category: str | None = None
    subcategory: str | None = None
    category_confidence: float | None = None
    annotated_at: datetime | None = None

    # Staging lifecycle
    status: str = "parsed"
    error_message: str | None = None

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
