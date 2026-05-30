"""
StatementParser base class and parser registry.

Every parser must:
- Set `name`, `version`, `institution`, and `account_type` as class attributes.
- Implement `detect(file_path) -> float` returning confidence 0.0–1.0.
- `parse()` is no longer required — extraction is done by the generic extractors.

Canonical row dict keys:
    transaction_date: str (YYYY-MM-DD) — required
    description_raw: str               — required
    amount: str | float                — required (always positive)
    direction: str                     — "debit" | "credit"
    posting_date: str (YYYY-MM-DD)     — optional
    balance: str | float               — optional
    reference_id: str                  — optional
    currency: str                      — optional, default "INR"
"""

from abc import ABC, abstractmethod


class StatementParser(ABC):
    name: str = ""
    version: str = ""
    institution: str = ""      # e.g. "HDFC Bank", "Canara Bank"
    account_type: str = "bank" # "bank" | "credit_card" | "investment"
    parser_type: str = "transaction"  # "transaction" | "holdings"

    @abstractmethod
    def detect(self, file_path: str) -> float:
        """Return confidence 0.0–1.0 that this parser can handle the file."""
        ...

    def parse(self, file_path: str) -> list[dict]:
        """Legacy parse hook — not used by the generic pipeline. Returns empty list."""
        return []


# ─── Registry ─────────────────────────────────────────────────────────────────

_registry: list[StatementParser] = []


def register(parser: StatementParser) -> StatementParser:
    """Register a parser instance. Returns the parser (allows use as a decorator on instances)."""
    _registry.append(parser)
    return parser


def all_parsers() -> list[StatementParser]:
    return list(_registry)
