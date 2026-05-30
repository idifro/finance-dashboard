"""
Validation service — validates and deduplicates staged transactions.

Moves status: parsed → validated | validation_failed
"""

import uuid

from sqlmodel import Session, select

from app.models.staged_transaction import StagedTransaction


def validate_statement(statement_id: uuid.UUID, session: Session) -> dict:
    """
    Validate all 'parsed' transactions for a statement.
    Also flags cross-statement hash duplicates (same hash already validated
    from a different file).

    Returns summary dict.
    """
    txns = session.exec(
        select(StagedTransaction).where(
            StagedTransaction.statement_id == statement_id,
            StagedTransaction.status == "parsed",
        )
    ).all()

    if not txns:
        return {"validated": 0, "failed": 0, "duplicates": 0}

    # Collect all hashes that already exist in *other* files (already validated)
    hashes_in_file = {t.source_row_hash for t in txns if t.source_row_hash}
    existing = session.exec(
        select(StagedTransaction.source_row_hash).where(
            StagedTransaction.source_row_hash.in_(hashes_in_file),  # type: ignore[attr-defined]
            StagedTransaction.statement_id != statement_id,
            StagedTransaction.status.in_(("validated", "annotated", "approved", "finalized")),  # type: ignore[attr-defined]
        )
    ).all()
    cross_dupes = set(existing)

    validated = failed = duplicates = 0

    for t in txns:
        errors = _validate(t)

        if errors:
            t.status = "validation_failed"
            t.error_message = "; ".join(errors)
            failed += 1
        elif t.source_row_hash and t.source_row_hash in cross_dupes:
            t.status = "validation_failed"
            t.error_message = "Duplicate: same transaction already exists from another statement"
            duplicates += 1
        else:
            t.status = "validated"
            validated += 1

        session.add(t)

    session.commit()
    return {"validated": validated, "failed": failed, "duplicates": duplicates}


def _validate(t: StagedTransaction) -> list[str]:
    errors: list[str] = []
    if not t.transaction_date:
        errors.append("missing transaction_date")
    if t.amount is None:
        errors.append("missing amount")
    elif t.amount <= 0:
        errors.append("amount must be positive")
    if t.direction not in ("debit", "credit"):
        errors.append(f"invalid direction: {t.direction!r}")
    return errors
