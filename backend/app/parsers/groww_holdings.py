"""
Groww portfolio holdings parser — XLSX.

Parses the Groww "Holdings Summary" export (xlsx).

Structure:
  - Personal Details section (Name, Mobile, PAN)
  - HOLDING SUMMARY section (totals)
  - HOLDINGS AS ON <date> table:
      Scheme Name | AMC | Category | Sub-category | Folio No. | Source |
      Units | Invested Value | Current Value | Returns

parser_type = "holdings" — stored in holdings_snapshots, not staged_transactions.

Parser ID: groww_holdings_xlsx_v1
"""

import re
import zipfile
from pathlib import Path

from app.parsers.base import StatementParser, register

_GROWW_SIGNALS = ["groww", "holding summary", "holdings as on"]


class GrowwHoldingsParser(StatementParser):
    name = "groww_holdings_xlsx"
    version = "v1"
    parser_type = "holdings"

    def detect(self, file_path: str) -> float:
        if Path(file_path).suffix.lower() != ".xlsx":
            return 0.0
        try:
            with zipfile.ZipFile(file_path) as z:
                if "xl/sharedStrings.xml" not in z.namelist():
                    return 0.0
                ss = z.read("xl/sharedStrings.xml").decode("utf-8", errors="ignore").lower()
        except Exception:
            return 0.0

        hits = sum(1 for sig in _GROWW_SIGNALS if sig in ss)
        if hits >= 2:
            return 0.95
        if hits == 1 and "scheme name" in ss:
            return 0.80
        return 0.0

    def parse(self, file_path: str) -> list[dict]:
        try:
            import pandas as pd
        except ImportError:
            return []

        try:
            df_raw = pd.read_excel(file_path, header=None, dtype=str)
        except Exception:
            return []

        # ── Find "HOLDINGS AS ON <date>" row and column header row ─────────────
        as_of_date = None
        header_row_idx = None

        for i, row in df_raw.iterrows():
            vals = [str(v).strip() for v in row if str(v).strip() not in ("", "nan")]
            joined = " ".join(vals).lower()

            if "holdings as on" in joined and as_of_date is None:
                m = re.search(r"(\d{4}-\d{2}-\d{2})", joined)
                if m:
                    as_of_date = m.group(1)

            if "scheme name" in joined and "amc" in joined and "units" in joined:
                header_row_idx = i
                break

        if header_row_idx is None:
            return []

        # ── Re-read with proper header ─────────────────────────────────────────
        try:
            df = pd.read_excel(file_path, header=header_row_idx, dtype=str)
        except Exception:
            return []

        df.columns = [str(c).strip() for c in df.columns]

        # Normalise column names to handle minor variations
        col_map = {c.lower(): c for c in df.columns}

        def get_col(key: str) -> str | None:
            return col_map.get(key.lower())

        scheme_col = get_col("scheme name")
        amc_col = get_col("amc")
        cat_col = get_col("category")
        subcat_col = get_col("sub-category")
        folio_col = get_col("folio no.")
        source_col = get_col("source")
        units_col = get_col("units")
        invested_col = get_col("invested value")
        current_col = get_col("current value")
        returns_col = get_col("returns")

        if not scheme_col:
            return []

        rows = []
        for _, row in df.iterrows():
            scheme = str(row.get(scheme_col, "")).strip()
            if not scheme or scheme.lower() in ("nan", "", "scheme name"):
                continue

            def v(col):
                if col is None:
                    return ""
                return str(row.get(col, "")).strip()

            rows.append({
                "symbol_or_scheme": scheme,
                "amc": v(amc_col) or None,
                "category": v(cat_col) or None,
                "subcategory": v(subcat_col) or None,
                "folio_no": v(folio_col) or None,
                "source": v(source_col) or None,
                "units": _to_float(v(units_col)),
                "invested_value": _to_float(v(invested_col)),
                "current_value": _to_float(v(current_col)),
                "returns_pct": v(returns_col) or None,
                "as_of_date": as_of_date,
                "asset_type": "mutual_fund",
            })

        return rows


def _to_float(value: str) -> float | None:
    s = str(value).strip().replace(",", "").replace(" ", "").rstrip("%")
    if s in ("", "nan", "None", "-"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


register(GrowwHoldingsParser())
