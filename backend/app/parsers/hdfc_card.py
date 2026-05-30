"""
HDFC Credit Card statement detector — PDF.

Parser ID: hdfc_card_pdf_v1
"""

from pathlib import Path

import pdfplumber

from app.parsers.base import StatementParser, register

_HDFC_SIGNALS = ["hdfc bank", "hdfcbank", "hdfc ltd"]
_CARD_SIGNALS = ["credit card", "card statement", "card no", "card number", "statement of account"]


class HdfcCardPdfParser(StatementParser):
    name = "hdfc_card_pdf"
    version = "v1"
    institution = "HDFC Bank"
    account_type = "credit_card"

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

        has_hdfc = any(sig in text for sig in _HDFC_SIGNALS)
        has_card = any(sig in text for sig in _CARD_SIGNALS)
        if has_hdfc and has_card:
            return 0.93
        return 0.0


register(HdfcCardPdfParser())
