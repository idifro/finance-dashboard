"""
Generic extractors — use a pre-computed layout to pull transaction rows from
PDF or CSV/Excel files without any bank-specific hardcoding.
"""

import csv
import hashlib
import io
import re
from datetime import datetime
from pathlib import Path

import pdfplumber

from app.ingestion.csv_analyzer import _strip_excel
from app.ingestion.layout import CSVLayout, ColumnMap, PDFTableLayout

_DATE_FORMATS_FALLBACK = [
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d %b %Y",
    "%d-%b-%Y",
    "%d/%m/%y",
    "%d-%m-%y",
    "%d %B %Y",
    "%Y-%m-%d",
    "%d-%m-%Y %H:%M:%S",
    "%d/%m/%Y %H:%M:%S",
]


# ── Shared helpers ─────────────────────────────────────────────────────────────

def _parse_date(raw: str, fmt: str | None) -> str | None:
    """Return ISO date string or None. Tries the provided format first, then fallbacks."""
    s = raw.strip()
    if not s:
        return None
    # Take date part only for datetime strings
    date_part = s.split(" ")[0] if " " in s else s

    fmts = [fmt] if fmt else []
    for f in fmts + _DATE_FORMATS_FALLBACK:
        if not f:
            continue
        try:
            # For formats that include time, use the full string
            target = s if "%H" in f or "%M" in f else date_part
            return datetime.strptime(target, f).date().isoformat()
        except ValueError:
            continue

    # Last resort: dateutil
    try:
        from dateutil import parser as dp
        return dp.parse(date_part, dayfirst=True).date().isoformat()
    except Exception:
        return None


def _to_float(s: str | None) -> float | None:
    if not s:
        return None
    clean = re.sub(r"[,\s]", "", str(s).strip())
    clean = re.sub(r"(?i)(?:cr|dr)$", "", clean).strip()
    if clean in ("", "-", "nan", "None", "N/A"):
        return None
    try:
        return float(clean)
    except ValueError:
        return None


def _parse_amount(debit_raw: str, credit_raw: str, amount_raw: str,
                  convention: str) -> tuple[float | None, str | None]:
    """Return (amount, direction) or (None, None) if unparseable."""
    if convention == "debit_credit":
        d = _to_float(debit_raw)
        c = _to_float(credit_raw)
        if d and d > 0:
            return d, "debit"
        if c and c > 0:
            return c, "credit"
        return None, None

    if convention == "amount_with_dr_cr":
        s = str(amount_raw).strip()
        is_credit = bool(re.search(r"(?i)cr$", s))
        val = _to_float(s)
        if val and val > 0:
            return val, "credit" if is_credit else "debit"
        return None, None

    # "signed"
    val = _to_float(amount_raw)
    if val is None:
        return None, None
    if val < 0:
        return abs(val), "debit"
    if val > 0:
        return val, "credit"
    return None, None


def _row_hash(txn_date: str, description: str, amount: str, direction: str) -> str:
    key = f"{txn_date}|{description}|{amount}|{direction}"
    return hashlib.sha256(key.encode()).hexdigest()[:32]


def _normalize_row(
    raw_cells: dict[str, str],
    col_map: ColumnMap,
    date_format: str | None,
    amount_convention: str,
) -> dict | None:
    """
    Convert a {header: value} dict to a canonical transaction dict.
    Returns None for rows that don't have a valid date and amount.
    """
    date_raw = raw_cells.get(col_map.date or "", "")
    txn_date = _parse_date(date_raw, date_format)
    if not txn_date:
        return None

    description = raw_cells.get(col_map.description or "", "").strip()
    if not description or description.lower() in ("nan", "none", ""):
        return None

    debit_raw = raw_cells.get(col_map.debit or "", "")
    credit_raw = raw_cells.get(col_map.credit or "", "")
    amount_raw = raw_cells.get(col_map.amount or "", "")

    amount, direction = _parse_amount(debit_raw, credit_raw, amount_raw, amount_convention)
    if amount is None:
        return None

    balance = _to_float(raw_cells.get(col_map.balance or "", ""))
    reference = raw_cells.get(col_map.reference or "", "").strip() or None

    canonical = {
        "transaction_date": txn_date,
        "description_raw": description,
        "amount": str(amount),
        "direction": direction,
        "balance": str(balance) if balance is not None else None,
        "reference_id": reference,
        "currency": "INR",
    }
    canonical["source_row_hash"] = _row_hash(txn_date, description, str(amount), direction)
    return canonical


# ── PDF Extractor ──────────────────────────────────────────────────────────────

class GenericPDFExtractor:
    def extract(self, file_path: str, layout: PDFTableLayout) -> list[dict]:
        if not layout.column_map.has_required():
            return []

        rows: list[dict] = []
        try:
            with pdfplumber.open(file_path) as pdf:
                for page_idx, table_idx in layout.page_table_map:
                    if page_idx >= len(pdf.pages):
                        continue
                    page = pdf.pages[page_idx]
                    tables = page.extract_tables() or []
                    if table_idx >= len(tables):
                        continue
                    table = tables[table_idx]
                    rows.extend(self._extract_table(table, layout))
        except Exception:
            return []
        return rows

    def _extract_table(self, table: list[list], layout: PDFTableLayout) -> list[dict]:
        if not table:
            return []
        headers = [str(h or "").strip() for h in table[0]]
        rows = []
        for raw_row in table[1:]:
            cells = {headers[i]: str(raw_row[i] or "").strip()
                     for i in range(min(len(headers), len(raw_row)))}
            normalized = _normalize_row(
                cells, layout.column_map, layout.date_format, layout.amount_convention
            )
            if normalized:
                rows.append(normalized)
        return rows


# ── CSV Extractor ──────────────────────────────────────────────────────────────

class GenericCSVExtractor:
    def extract(self, file_path: str, layout: CSVLayout) -> list[dict]:
        if not layout.column_map.has_required():
            return []

        suffix = Path(file_path).suffix.lower()
        if suffix in (".xlsx", ".xls"):
            return self._extract_excel(file_path, layout)
        return self._extract_csv(file_path, layout)

    def _extract_csv(self, file_path: str, layout: CSVLayout) -> list[dict]:
        try:
            with open(file_path, encoding=layout.encoding, errors="replace") as f:
                text = f.read()
        except Exception:
            return []

        reader = csv.reader(io.StringIO(text), delimiter=layout.delimiter)
        all_rows = list(reader)

        if layout.header_row >= len(all_rows):
            return []

        raw_headers = all_rows[layout.header_row]
        if layout.excel_escaped:
            raw_headers = [_strip_excel(h) for h in raw_headers]
        else:
            raw_headers = [h.strip() for h in raw_headers]

        rows = []
        for raw_row in all_rows[layout.header_row + 1:]:
            if not any(c.strip() for c in raw_row):
                continue  # skip blank lines
            if layout.excel_escaped:
                raw_row = [_strip_excel(c) for c in raw_row]
            cells = {raw_headers[i]: raw_row[i].strip()
                     for i in range(min(len(raw_headers), len(raw_row)))}
            normalized = _normalize_row(
                cells, layout.column_map, layout.date_format, layout.amount_convention
            )
            if normalized:
                rows.append(normalized)
        return rows

    def _extract_excel(self, file_path: str, layout: CSVLayout) -> list[dict]:
        try:
            import openpyxl
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            ws = wb.active
            all_rows = [
                [str(c).strip() if c is not None else "" for c in row]
                for row in ws.iter_rows(values_only=True)
            ]
        except Exception:
            return []

        if layout.header_row >= len(all_rows):
            return []

        raw_headers = all_rows[layout.header_row]
        rows = []
        for raw_row in all_rows[layout.header_row + 1:]:
            if not any(c for c in raw_row):
                continue
            cells = {raw_headers[i]: raw_row[i]
                     for i in range(min(len(raw_headers), len(raw_row)))}
            normalized = _normalize_row(
                cells, layout.column_map, layout.date_format, layout.amount_convention
            )
            if normalized:
                rows.append(normalized)
        return rows
