"""
CSVLayoutAnalyzer — detects table structure in bank statement CSV/Excel files.

Returns a CSVLayout describing encoding, delimiter, header row position,
column mapping, date format, and amount convention.
"""

import csv
import io
import re
from pathlib import Path

from app.ingestion.layout import CSVLayout, ColumnMap
from app.ingestion.pdf_analyzer import (
    _AMOUNT_KEYWORDS,
    _BALANCE_KEYWORDS,
    _CREDIT_KEYWORDS,
    _DATE_KEYWORDS,
    _DATE_FORMATS,
    _DEBIT_KEYWORDS,
    _DESC_KEYWORDS,
    _REF_KEYWORDS,
    _VALUE_DATE_KEYWORDS,
    _build_column_map,
    _detect_amount_convention,
    _detect_date_format,
    _normalize_header,
)

# ── Column keyword sets (same vocabulary as PDF analyzer) ─────────────────────

_ALL_KEYWORD_SETS = [
    _DATE_KEYWORDS,
    _VALUE_DATE_KEYWORDS,
    _DESC_KEYWORDS,
    _DEBIT_KEYWORDS,
    _CREDIT_KEYWORDS,
    _AMOUNT_KEYWORDS,
    _BALANCE_KEYWORDS,
    _REF_KEYWORDS,
]

# Excel-style cell escape: ="value" or =value
_EXCEL_ESCAPE_RE = re.compile(r'^="?(.*?)"?\s*$')


def _strip_excel(val: str) -> str:
    val = val.strip()
    m = _EXCEL_ESCAPE_RE.match(val)
    return m.group(1).strip() if m else val.strip('"')


def _detect_encoding(path: str) -> str:
    try:
        import chardet
        with open(path, "rb") as f:
            raw = f.read(32768)
        result = chardet.detect(raw)
        enc = (result.get("encoding") or "utf-8").lower()
        # Normalize common aliases
        if enc in ("ascii", "iso-8859-1", "latin-1"):
            return "latin-1"
        return enc
    except ImportError:
        return "utf-8"
    except Exception:
        return "utf-8"


def _detect_delimiter(sample: str) -> str:
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t|;")
        return dialect.delimiter
    except csv.Error:
        return ","


def _row_keyword_hits(cells: list[str]) -> int:
    """Count how many column keyword sets match any cell in this row."""
    hits = 0
    for kset in _ALL_KEYWORD_SETS:
        for cell in cells:
            h = _normalize_header(cell)
            if not h:
                continue
            for kw in kset:
                if len(kw) <= 3:
                    matched = (h == kw)
                else:
                    matched = (kw in h or h in kw)
                if matched:
                    hits += 1
                    break
            else:
                continue
            break
    return hits


class CSVLayoutAnalyzer:
    """
    Analyzes a CSV or Excel file and returns a CSVLayout describing its structure.
    """

    def analyze(self, file_path: str) -> CSVLayout:
        suffix = Path(file_path).suffix.lower()
        if suffix in (".xlsx", ".xls"):
            return self._analyze_excel(file_path)
        return self._analyze_csv(file_path)

    # ── CSV ───────────────────────────────────────────────────────────────────

    def _analyze_csv(self, file_path: str) -> CSVLayout:
        encoding = _detect_encoding(file_path)

        try:
            with open(file_path, encoding=encoding, errors="replace") as f:
                raw_text = f.read(65536)
        except Exception:
            return CSVLayout(confidence=0.0)

        delimiter = _detect_delimiter(raw_text[:4096])
        # Detect Excel escaping: ="value" cells appear after commas or at line start.
        # Use re.MULTILINE so ^ matches each line, scan full text (Canara has 26
        # metadata rows before data, pushing escaped cells well past 2048 chars).
        excel_escaped = bool(re.search(r'(?m)(?:^|,)="', raw_text))

        # Parse all lines into cell lists.
        # Always apply _strip_excel — it's a no-op on non-escaped values, so it's
        # safe to run unconditionally and avoids misdetection issues.
        reader = csv.reader(io.StringIO(raw_text), delimiter=delimiter)
        rows: list[list[str]] = []
        for row in reader:
            rows.append([_strip_excel(c) for c in row])

        # Find the header row: row with ≥3 keyword matches
        header_idx = None
        for i, row in enumerate(rows[:40]):
            if _row_keyword_hits(row) >= 3:
                header_idx = i
                break

        if header_idx is None:
            return CSVLayout(
                encoding=encoding,
                delimiter=delimiter,
                excel_escaped=excel_escaped,
                confidence=0.0,
            )

        headers = rows[header_idx]
        col_map = _build_column_map(headers)

        # Build a simple table (header + up to 10 data rows) for convention detection
        data_rows = rows[header_idx: header_idx + 11]

        # Date format
        date_col_idx = None
        if col_map.date:
            for i, h in enumerate(headers):
                if h == col_map.date:
                    date_col_idx = i
                    break

        date_samples = []
        if date_col_idx is not None:
            for row in rows[header_idx + 1: header_idx + 11]:
                if date_col_idx < len(row) and row[date_col_idx]:
                    date_samples.append(row[date_col_idx])

        date_format = _detect_date_format(date_samples)
        amount_convention = _detect_amount_convention(data_rows, col_map, headers)

        # Confidence
        score = 0.0
        if col_map.date:
            score += 0.3
        if col_map.has_amount():
            score += 0.3
        if col_map.description:
            score += 0.2
        if date_format:
            score += 0.1
        if col_map.balance:
            score += 0.1

        total_rows = max(0, len(rows) - header_idx - 1)

        return CSVLayout(
            column_map=col_map,
            date_format=date_format,
            amount_convention=amount_convention,
            header_row=header_idx,
            excel_escaped=excel_escaped,
            confidence=min(score, 1.0),
            encoding=encoding,
            delimiter=delimiter,
            skip_rows=header_idx,
            total_rows=total_rows,
        )

    # ── Excel ─────────────────────────────────────────────────────────────────

    def _analyze_excel(self, file_path: str) -> CSVLayout:
        try:
            import openpyxl
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            ws = wb.active
            rows: list[list[str]] = []
            for row in ws.iter_rows(max_row=50, values_only=True):
                rows.append([str(c).strip() if c is not None else "" for c in row])
        except Exception:
            return CSVLayout(confidence=0.0)

        # Find header row
        header_idx = None
        for i, row in enumerate(rows):
            if _row_keyword_hits(row) >= 3:
                header_idx = i
                break

        if header_idx is None:
            return CSVLayout(confidence=0.0)

        headers = rows[header_idx]
        col_map = _build_column_map(headers)
        data_rows = rows[header_idx: header_idx + 11]

        date_col_idx = None
        if col_map.date:
            for i, h in enumerate(headers):
                if h == col_map.date:
                    date_col_idx = i
                    break

        date_samples = []
        if date_col_idx is not None:
            for row in rows[header_idx + 1: header_idx + 11]:
                if date_col_idx < len(row) and row[date_col_idx]:
                    date_samples.append(row[date_col_idx])

        date_format = _detect_date_format(date_samples)
        amount_convention = _detect_amount_convention(data_rows, col_map, headers)

        score = 0.0
        if col_map.date:
            score += 0.3
        if col_map.has_amount():
            score += 0.3
        if col_map.description:
            score += 0.2
        if date_format:
            score += 0.1
        if col_map.balance:
            score += 0.1

        return CSVLayout(
            column_map=col_map,
            date_format=date_format,
            amount_convention=amount_convention,
            header_row=header_idx,
            excel_escaped=False,
            confidence=min(score, 1.0),
            encoding="utf-8",
            delimiter=",",
            skip_rows=header_idx,
        )
