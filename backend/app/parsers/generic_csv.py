"""
Generic CSV / XLS / XLSX parser.

Handles tabular statement files that follow a common pattern:
- Date column
- Description / narration column
- Debit / credit or amount column
- Optional balance column

Column name matching is fuzzy (case-insensitive, stripped).
"""

import hashlib
from pathlib import Path

import pandas as pd

from app.parsers.base import StatementParser, register

# Fuzzy column name sets
_DATE_COLS = {"date", "txn date", "transaction date", "value date", "posting date", "trans date"}
_DESC_COLS = {"description", "narration", "particulars", "details", "remarks", "transaction details"}
_DEBIT_COLS = {"debit", "debit amount", "withdrawal", "withdrawal amt", "dr"}
_CREDIT_COLS = {"credit", "credit amount", "deposit", "deposit amt", "cr"}
_AMOUNT_COLS = {"amount", "transaction amount", "txn amount"}
_BALANCE_COLS = {"balance", "running balance", "closing balance", "available balance"}


def _fuzzy_match(col: str, candidates: set[str]) -> bool:
    return col.strip().lower() in candidates


def _find_col(columns: list[str], candidates: set[str]) -> str | None:
    for c in columns:
        if _fuzzy_match(c, candidates):
            return c
    return None


class GenericCSVParser(StatementParser):
    name = "generic_csv"
    version = "v1"

    def detect(self, file_path: str) -> float:
        ext = Path(file_path).suffix.lower()
        if ext not in (".csv", ".xls", ".xlsx"):
            return 0.0
        try:
            df = _read_file(file_path)
        except Exception:
            return 0.0

        cols = list(df.columns)
        has_date = _find_col(cols, _DATE_COLS) is not None
        has_desc = _find_col(cols, _DESC_COLS) is not None
        has_amount = (
            _find_col(cols, _AMOUNT_COLS) is not None
            or (_find_col(cols, _DEBIT_COLS) is not None and _find_col(cols, _CREDIT_COLS) is not None)
        )

        if has_date and has_desc and has_amount:
            return 0.6  # generic match — institution-specific parsers should score higher
        if has_date and has_amount:
            return 0.3
        return 0.0

    def parse(self, file_path: str) -> list[dict]:
        try:
            df = _read_file(file_path)
        except Exception as e:
            return []

        cols = list(df.columns)
        date_col = _find_col(cols, _DATE_COLS)
        desc_col = _find_col(cols, _DESC_COLS)
        amount_col = _find_col(cols, _AMOUNT_COLS)
        debit_col = _find_col(cols, _DEBIT_COLS)
        credit_col = _find_col(cols, _CREDIT_COLS)
        balance_col = _find_col(cols, _BALANCE_COLS)

        if not date_col:
            return []

        rows = []
        for _, row in df.iterrows():
            raw_date = str(row.get(date_col, "")).strip()
            if not raw_date or raw_date.lower() in ("nan", "none", ""):
                continue

            try:
                from dateutil import parser as dp
                txn_date = dp.parse(raw_date, dayfirst=True).date().isoformat()
            except Exception:
                continue

            description = str(row.get(desc_col, "")).strip() if desc_col else ""
            balance = _safe_decimal(row.get(balance_col)) if balance_col else None

            # Determine amount and direction
            if amount_col:
                amount = _safe_decimal(row.get(amount_col))
                direction = "debit" if (amount is not None and amount < 0) else "credit"
                if amount is not None:
                    amount = abs(amount)
            elif debit_col and credit_col:
                debit = _safe_decimal(row.get(debit_col))
                credit = _safe_decimal(row.get(credit_col))
                if debit and debit > 0:
                    amount, direction = debit, "debit"
                elif credit and credit > 0:
                    amount, direction = credit, "credit"
                else:
                    continue
            else:
                continue

            if amount is None:
                continue

            canonical = {
                "transaction_date": txn_date,
                "description_raw": description,
                "amount": str(amount),
                "direction": direction,
                "balance": str(balance) if balance is not None else None,
                "currency": "INR",
            }
            canonical["source_row_hash"] = _row_hash(canonical)
            rows.append(canonical)

        return rows


def _read_file(file_path: str) -> pd.DataFrame:
    ext = Path(file_path).suffix.lower()
    if ext == ".csv":
        return pd.read_csv(file_path, dtype=str, skip_blank_lines=True)
    return pd.read_excel(file_path, dtype=str)


def _safe_decimal(value) -> float | None:
    if value is None:
        return None
    s = str(value).strip().replace(",", "").replace(" ", "")
    if s in ("", "nan", "None", "-"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _row_hash(row: dict) -> str:
    key = f"{row['transaction_date']}|{row['description_raw']}|{row['amount']}|{row['direction']}"
    return hashlib.sha256(key.encode()).hexdigest()[:32]


# Register the parser so the classifier can find it
register(GenericCSVParser())
