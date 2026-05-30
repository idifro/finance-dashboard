"""
File classifier — selects the best parser for an uploaded file.

Calls detect() on every registered parser and picks the one with highest confidence.
Falls back to the generic CSV/XLS parser for tabular files.
"""

from app.parsers.base import all_parsers


def classify(file_path: str) -> tuple[object | None, float]:
    """
    Return (best_parser, confidence).
    Returns (None, 0.0) if no parser has confidence > 0.
    """
    best_parser = None
    best_score = 0.0

    for parser in all_parsers():
        try:
            score = parser.detect(file_path)
        except Exception:
            score = 0.0

        if score > best_score:
            best_score = score
            best_parser = parser

    return best_parser, best_score
