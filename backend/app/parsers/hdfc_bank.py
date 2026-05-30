"""
HDFC Bank statement detector — PDF and CSV variants.

Parser ID: hdfc_bank_pdf_v1 / hdfc_bank_csv_v1
"""

from pathlib import Path

import pdfplumber

from app.parsers.base import StatementParser, register

_HDFC_SIGNALS = ["hdfc bank", "hdfcbank", "hdfc ltd"]


class HdfcBankPdfParser(StatementParser):
    name = "hdfc_bank_pdf"
    version = "v1"
    institution = "HDFC Bank"
    account_type = "bank"

    def detect(self, file_path: str) -> float:
        if Path(file_path).suffix.lower() != ".pdf":
            return 0.0
        try:
            with pdfplumber.open(file_path) as pdf:
                text = "\n".join(
                    page.extract_text() or "" for page in pdf.pages[:3]
                ).lower()
        except Exception:
            return 0.0

        if any(sig in text for sig in _HDFC_SIGNALS):
            # Distinguish from credit card: savings/current account signals
            if any(w in text for w in ["savings account", "current account", "s.b. account", "a/c no", "acct no"]):
                return 0.92
            # Could still be HDFC bank (not credit card) — lower confidence
            return 0.75
        return 0.0


class HdfcBankCsvParser(StatementParser):
    name = "hdfc_bank_csv"
    version = "v1"
    institution = "HDFC Bank"
    account_type = "bank"

    def detect(self, file_path: str) -> float:
        if Path(file_path).suffix.lower() != ".csv":
            return 0.0
        try:
            with open(file_path, encoding="utf-8", errors="ignore") as f:
                header = f.read(1024).lower()
        except Exception:
            return 0.0

        if any(sig in header for sig in _HDFC_SIGNALS):
            return 0.92
        if "withdrawal amt" in header and "deposit amt" in header:
            return 0.75
        return 0.0


register(HdfcBankPdfParser())
register(HdfcBankCsvParser())
