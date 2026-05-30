import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlmodel import Field, SQLModel


class Statement(SQLModel, table=True):
    __tablename__ = "statements"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    raw_file_id: uuid.UUID = Field(foreign_key="raw_files.id", index=True)
    institution: str
    account_type: str                   # bank | credit_card | investment
    account_name: str | None = None
    masked_account: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    opening_balance: Decimal | None = None
    closing_balance: Decimal | None = None
    parser_name: str | None = None
    parser_version: str | None = None
    parse_confidence: Decimal | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StatementRead(SQLModel):
    id: uuid.UUID
    raw_file_id: uuid.UUID
    institution: str
    account_type: str
    account_name: str | None
    masked_account: str | None
    period_start: date | None
    period_end: date | None
    parser_name: str | None
    parser_version: str | None
    parse_confidence: Decimal | None
    created_at: datetime
