import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlmodel import Field, SQLModel


class HoldingsSnapshot(SQLModel, table=True):
    __tablename__ = "holdings_snapshots"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    raw_file_id: uuid.UUID = Field(foreign_key="raw_files.id")
    asset_type: str                          # mutual_fund, equity, etf, etc.
    source: str | None = None               # Groww, CAMS, KFin, etc.
    isin: str | None = None
    folio_no: str | None = None
    symbol_or_scheme: str
    amc: str | None = None
    category: str | None = None
    subcategory: str | None = None
    units: Decimal | None = None
    invested_value: Decimal | None = None
    current_value: Decimal | None = None
    returns_pct: str | None = None          # stored as string e.g. "14.25%"
    as_of_date: date
    parser_name: str | None = None
    parser_version: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
