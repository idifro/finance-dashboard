"""
PDFLayoutAnalyzer — detects table structure in bank statement PDFs.

Returns a PDFTableLayout describing column positions, date format, and
amount convention so GenericPDFExtractor can pull rows without any
bank-specific hardcoding.
"""

import re
from datetime import datetime
from pathlib import Path

import pdfplumber

from app.ingestion.layout import ColumnMap, PDFTableLayout

# ── Keyword sets for fuzzy column mapping ─────────────────────────────────────

_DATE_KEYWORDS = {"date", "txn date", "transaction date", "posting date", "value date", "trans date"}
_VALUE_DATE_KEYWORDS = {"value date", "val date", "settlement date"}
_DESC_KEYWORDS = {"description", "particulars", "narration", "details", "transaction details", "remarks", "reference"}
_DEBIT_KEYWORDS = {"debit", "dr", "withdrawal", "withdrawals", "debit amount", "dr amount"}
_CREDIT_KEYWORDS = {"credit", "cr", "deposit", "deposits", "credit amount", "cr amount"}
_AMOUNT_KEYWORDS = {"amount", "amount (inr)", "txn amount", "transaction amount"}
_BALANCE_KEYWORDS = {"balance", "running balance", "closing balance", "available balance"}
_REF_KEYWORDS = {"cheque no", "chq no", "ref", "reference", "utr", "transaction id", "txn id"}

# ── Date format candidates (most common Indian bank formats first) ─────────────

_DATE_FORMATS = [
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

# ── Institution / account-type hints ─────────────────────────────────────────

_INSTITUTION_PATTERNS = [
    (re.compile(r"hdfc\s*bank", re.I), "HDFC Bank"),
    (re.compile(r"hdfcbank", re.I), "HDFC Bank"),
    (re.compile(r"canara\s*bank", re.I), "Canara Bank"),
    (re.compile(r"axis\s*bank", re.I), "Axis Bank"),
    (re.compile(r"state\s*bank\s*of\s*india|sbi", re.I), "State Bank of India"),
    (re.compile(r"icici\s*bank", re.I), "ICICI Bank"),
    (re.compile(r"kotak\s*(mahindra)?\s*bank", re.I), "Kotak Bank"),
    (re.compile(r"yes\s*bank", re.I), "Yes Bank"),
    (re.compile(r"groww", re.I), "Groww"),
]

_ACCOUNT_TYPE_PATTERNS = [
    (re.compile(r"credit\s*card|card\s*statement", re.I), "credit_card"),
    (re.compile(r"savings|sb\s*account", re.I), "bank"),
    (re.compile(r"current\s*account", re.I), "bank"),
    (re.compile(r"mutual\s*fund|portfolio|holdings", re.I), "investment"),
]


def _normalize_header(s: str | None) -> str:
    if not s:
        return ""
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def _best_keyword_match(header: str, keyword_sets: list[set[str]]) -> bool:
    for kset in keyword_sets:
        if header in kset:
            return True
        for kw in kset:
            # Short keywords (≤3 chars like "cr", "dr"): exact match only to avoid
            # false positives e.g. "cr" matching "description"
            if len(kw) <= 3:
                if header == kw:
                    return True
            else:
                if kw in header or header in kw:
                    return True
    return False


def _build_column_map(headers: list[str | None]) -> ColumnMap:
    cm = ColumnMap()
    for raw in headers:
        h = _normalize_header(raw)
        if not h:
            continue
        # Priority: value_date before date (it's also a date keyword subset)
        if cm.value_date is None and _best_keyword_match(h, [_VALUE_DATE_KEYWORDS]):
            cm.value_date = raw
        elif cm.date is None and _best_keyword_match(h, [_DATE_KEYWORDS]):
            cm.date = raw
        if cm.description is None and _best_keyword_match(h, [_DESC_KEYWORDS]):
            cm.description = raw
        if cm.debit is None and _best_keyword_match(h, [_DEBIT_KEYWORDS]):
            cm.debit = raw
        if cm.credit is None and _best_keyword_match(h, [_CREDIT_KEYWORDS]):
            cm.credit = raw
        if cm.amount is None and _best_keyword_match(h, [_AMOUNT_KEYWORDS]):
            cm.amount = raw
        if cm.balance is None and _best_keyword_match(h, [_BALANCE_KEYWORDS]):
            cm.balance = raw
        if cm.reference is None and _best_keyword_match(h, [_REF_KEYWORDS]):
            cm.reference = raw
    return cm


def _try_parse_date(s: str, fmt: str) -> bool:
    try:
        # Date-only format: strip the time portion from the sample value.
        # Datetime format (contains space): use the full string.
        target = s.strip() if " " in fmt else s.strip().split(" ")[0]
        datetime.strptime(target, fmt)
        return True
    except ValueError:
        return False


def _detect_date_format(samples: list[str]) -> str | None:
    clean = [s.strip() for s in samples if s and s.strip()]
    if not clean:
        return None
    for fmt in _DATE_FORMATS:
        hits = sum(1 for s in clean if _try_parse_date(s, fmt))
        if hits >= min(3, len(clean)):
            return fmt
    return None


def _to_float(s: str) -> float | None:
    try:
        return float(re.sub(r"[,\s]", "", str(s).strip()))
    except (ValueError, TypeError):
        return None


def _looks_like_date(s: str) -> bool:
    s = s.strip()
    return any(_try_parse_date(s, fmt) for fmt in _DATE_FORMATS)


def _looks_like_number(s: str) -> bool:
    s = re.sub(r"[,\s]", "", str(s).strip())
    s = re.sub(r"(?i)cr$", "", s).strip()
    return bool(s) and _to_float(s) is not None


def _is_transaction_table(table: list[list]) -> bool:
    """
    A table looks like a transaction table if:
    - It has at least 3 columns
    - At least one column has ≥3 of the first 5 non-null values looking like dates
    - At least one column has ≥3 of the first 5 non-null values looking like numbers
    """
    if not table or len(table) < 2:
        return False
    # Skip header row — look at data rows
    data_rows = table[1:6]  # first 5 data rows
    if not data_rows:
        return False

    n_cols = max(len(r) for r in data_rows)
    if n_cols < 3:
        return False

    has_date_col = False
    has_num_col = False

    for col_idx in range(n_cols):
        vals = [r[col_idx] for r in data_rows if col_idx < len(r) and r[col_idx]]
        if not vals:
            continue
        date_hits = sum(1 for v in vals if _looks_like_date(str(v)))
        num_hits = sum(1 for v in vals if _looks_like_number(str(v)))
        if date_hits >= min(2, len(vals)):
            has_date_col = True
        if num_hits >= min(2, len(vals)):
            has_num_col = True

    return has_date_col and has_num_col


def _detect_amount_convention(table: list[list], col_map: ColumnMap, headers: list[str | None]) -> str:
    """Determine whether amounts use debit/credit columns, signed values, or Dr/Cr suffix."""
    if col_map.debit is not None and col_map.credit is not None:
        return "debit_credit"

    # Find the amount column index
    amount_col_idx = None
    if col_map.amount:
        for i, h in enumerate(headers):
            if h == col_map.amount:
                amount_col_idx = i
                break

    if amount_col_idx is None:
        return "debit_credit"

    # Sample the amount column values
    samples = []
    for row in table[1:10]:
        if amount_col_idx < len(row) and row[amount_col_idx]:
            samples.append(str(row[amount_col_idx]).strip())

    if not samples:
        return "signed"

    cr_hits = sum(1 for s in samples if re.search(r"(?i)cr$", s.strip()))
    neg_hits = sum(1 for s in samples if s.startswith("-"))

    if cr_hits >= 1:
        return "amount_with_dr_cr"
    if neg_hits >= 1:
        return "signed"
    return "signed"


class PDFLayoutAnalyzer:
    """
    Analyzes a PDF bank statement and returns a PDFTableLayout describing
    its structure — without extracting the actual transaction data.
    """

    def analyze(self, file_path: str) -> PDFTableLayout:
        layout = PDFTableLayout()
        try:
            with pdfplumber.open(file_path) as pdf:
                layout = self._analyze_pdf(pdf)
        except Exception as exc:
            layout.confidence = 0.0
            layout.institution_hint = None
        return layout

    def _analyze_pdf(self, pdf) -> PDFTableLayout:
        # ── Extract text for hints ────────────────────────────────────────────
        full_text = ""
        for page in pdf.pages[:3]:
            full_text += (page.extract_text() or "") + "\n"

        institution = self._detect_institution(full_text)
        account_type = self._detect_account_type(full_text)

        # ── Find transaction tables ───────────────────────────────────────────
        page_table_map: list[tuple[int, int]] = []
        all_transaction_tables: list[tuple[int, int, list[list]]] = []  # (page_idx, table_idx, table)

        for page_idx, page in enumerate(pdf.pages):
            tables = page.extract_tables() or []
            for table_idx, table in enumerate(tables):
                if _is_transaction_table(table):
                    page_table_map.append((page_idx, table_idx))
                    all_transaction_tables.append((page_idx, table_idx, table))

        if not all_transaction_tables:
            return PDFTableLayout(
                institution_hint=institution,
                account_type_hint=account_type,
                confidence=0.0,
            )

        # Use the first transaction table to build the column map
        _, _, first_table = all_transaction_tables[0]
        headers = first_table[0] if first_table else []
        col_map = _build_column_map(headers)

        # ── Detect date format ────────────────────────────────────────────────
        date_col_idx = None
        if col_map.date:
            for i, h in enumerate(headers):
                if h == col_map.date:
                    date_col_idx = i
                    break

        date_samples = []
        if date_col_idx is not None:
            for row in first_table[1:10]:
                if date_col_idx < len(row) and row[date_col_idx]:
                    date_samples.append(str(row[date_col_idx]))

        date_format = _detect_date_format(date_samples)

        # ── Detect amount convention ──────────────────────────────────────────
        amount_convention = _detect_amount_convention(first_table, col_map, headers)

        # ── Compute confidence ────────────────────────────────────────────────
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

        return PDFTableLayout(
            column_map=col_map,
            date_format=date_format,
            amount_convention=amount_convention,
            page_table_map=page_table_map,
            institution_hint=institution,
            account_type_hint=account_type,
            confidence=min(score, 1.0),
        )

    def _detect_institution(self, text: str) -> str | None:
        for pattern, name in _INSTITUTION_PATTERNS:
            if pattern.search(text):
                return name
        return None

    def _detect_account_type(self, text: str) -> str | None:
        for pattern, atype in _ACCOUNT_TYPE_PATTERNS:
            if pattern.search(text):
                return atype
        return None
