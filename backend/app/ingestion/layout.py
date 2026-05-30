"""
Layout dataclasses — output of PDFLayoutAnalyzer and CSVLayoutAnalyzer.

These are passed to the generic extractors so they know how to read each file
without any bank-specific hardcoding.
"""

from dataclasses import dataclass, field
from datetime import date


@dataclass
class ColumnMap:
    """Maps logical column roles to the actual header strings (or positional indices) found in the file."""

    date: str | None = None           # transaction date
    value_date: str | None = None     # settlement/value date
    description: str | None = None
    debit: str | None = None
    credit: str | None = None
    amount: str | None = None         # single-column amount (may be signed or have Dr/Cr suffix)
    balance: str | None = None
    reference: str | None = None

    def has_amount(self) -> bool:
        return self.amount is not None or (self.debit is not None and self.credit is not None)

    def has_required(self) -> bool:
        """Minimum viable: date column + at least one amount column."""
        return self.date is not None and self.has_amount()


@dataclass
class TableLayout:
    """Base layout information shared by both PDF and CSV layouts."""

    column_map: ColumnMap = field(default_factory=ColumnMap)
    date_format: str | None = None          # strptime format, e.g. "%d/%m/%Y"
    amount_convention: str = "debit_credit" # "debit_credit" | "signed" | "amount_with_dr_cr"
    header_row: int = 0                     # 0-indexed row where column headers were found
    excel_escaped: bool = False             # Canara-style ="value" cell encoding
    institution_hint: str | None = None     # e.g. "HDFC Bank", "Canara Bank"
    account_type_hint: str | None = None    # "bank" | "credit_card" | "investment"
    statement_period: tuple[date, date] | None = None
    confidence: float = 0.0                # 0.0–1.0


@dataclass
class PDFTableLayout(TableLayout):
    """PDF-specific layout: tracks which (page, table) pairs contain transaction data."""

    # List of (page_index, table_index) tuples pointing to transaction tables
    page_table_map: list[tuple[int, int]] = field(default_factory=list)


@dataclass
class CSVLayout(TableLayout):
    """CSV/Excel-specific layout."""

    encoding: str = "utf-8"
    delimiter: str = ","
    skip_rows: int = 0       # metadata rows above the header
    total_rows: int = 0
