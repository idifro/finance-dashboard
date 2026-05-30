"""
Canara Bank statement detector — CSV.

Detection signal: IFSC code starting with CNRB, or "CANARA" in document text.
Parser ID: canara_bank_csv_v1
"""

from pathlib import Path

from app.parsers.base import StatementParser, register

_CANARA_SIGNALS = ["cnrb", "canara bank", "canara sb", "canara savings"]


class CanaraBankCsvParser(StatementParser):
    name = "canara_bank_csv"
    version = "v1"
    institution = "Canara Bank"
    account_type = "bank"

    def detect(self, file_path: str) -> float:
        if Path(file_path).suffix.lower() != ".csv":
            return 0.0
        try:
            with open(file_path, encoding="utf-8", errors="ignore") as f:
                sample = f.read(3000).lower()
        except Exception:
            return 0.0

        if any(sig in sample for sig in _CANARA_SIGNALS):
            return 0.95
        return 0.0


register(CanaraBankCsvParser())
