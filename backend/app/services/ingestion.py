"""
Ingestion service — orchestrates layout analysis, extraction, and staging.

Called by the ARQ worker task `process_file`.
"""

import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlmodel import Session, select

from app.ingestion.classifier import classify
from app.ingestion.unlock import NeedsPasswordError, unlock_pdf
from app.models.holdings_snapshot import HoldingsSnapshot
from app.models.raw_file import RawFile
from app.models.staged_transaction import StagedTransaction
from app.models.statement import Statement


def process_file(raw_file_id: uuid.UUID, session: Session) -> dict:
    """
    Analyze layout, extract, and stage a raw file. Returns a summary dict.
    Updates RawFile.status throughout.
    """
    raw_file = session.get(RawFile, raw_file_id)
    if not raw_file:
        return {"error": "File not found"}

    _update_status(raw_file, "classifying", session)

    # ── Pre-process: unlock PDF if needed ────────────────────────────────────
    working_path = raw_file.local_path
    tmp_path = None
    if raw_file.file_type == "pdf":
        try:
            unlocked = unlock_pdf(raw_file.local_path, raw_file_id, session)
            if unlocked != raw_file.local_path:
                tmp_path = unlocked
            working_path = unlocked
        except NeedsPasswordError as e:
            _update_status(raw_file, "needs_password", session, str(e))
            return {"error": str(e), "status": "needs_password"}
        except ValueError as e:
            _update_status(raw_file, "parse_failed", session, str(e))
            return {"error": str(e)}

    # ── Classify (institution / account-type detection) ───────────────────────
    import app.parsers  # noqa: F401 — ensures all parsers are registered

    parser, confidence = classify(working_path)

    # ── Layout analysis ───────────────────────────────────────────────────────
    suffix = Path(working_path).suffix.lower()
    layout = None
    rows = []

    # Holdings parsers (e.g. Groww) still use their own parse() method
    if parser and getattr(parser, "parser_type", "transaction") == "holdings":
        raw_file.detected_source = parser.name
        _update_status(raw_file, "parsing", session)
        rows = parser.parse(working_path)
        _cleanup_tmp(tmp_path)
        if not rows:
            _update_status(raw_file, "parse_failed", session, "Parser returned 0 rows.")
            return {"error": "Parser returned 0 rows"}
        return _store_holdings(raw_file, parser, confidence, rows, session)

    # Generic pipeline
    if suffix == ".pdf":
        from app.ingestion.pdf_analyzer import PDFLayoutAnalyzer
        from app.ingestion.extractor import GenericPDFExtractor
        layout = PDFLayoutAnalyzer().analyze(working_path)
        if layout.confidence < 0.4:
            _cleanup_tmp(tmp_path)
            msg = "PDF layout confidence too low (%.2f). Cannot detect transaction table." % layout.confidence
            _update_status(raw_file, "parse_failed", session, msg)
            return {"error": msg}
        raw_file.detected_source = parser.name if parser else "generic_pdf"
        _update_status(raw_file, "parsing", session)
        rows = GenericPDFExtractor().extract(working_path, layout)
    else:
        from app.ingestion.csv_analyzer import CSVLayoutAnalyzer
        from app.ingestion.extractor import GenericCSVExtractor
        layout = CSVLayoutAnalyzer().analyze(working_path)
        if layout.confidence < 0.4:
            _cleanup_tmp(tmp_path)
            msg = "CSV layout confidence too low (%.2f). Cannot detect transaction table." % layout.confidence
            _update_status(raw_file, "parse_failed", session, msg)
            return {"error": msg}
        raw_file.detected_source = parser.name if parser else "generic_csv"
        _update_status(raw_file, "parsing", session)
        rows = GenericCSVExtractor().extract(working_path, layout)

    _cleanup_tmp(tmp_path)

    if not rows:
        _update_status(raw_file, "parse_failed", session, "Extractor returned 0 rows.")
        return {"error": "Extractor returned 0 rows"}

    # Resolve institution and account_type from classifier or layout hints
    institution = _resolve_institution(parser, layout)
    account_type = _resolve_account_type(parser, layout)

    # ── Create Statement record ───────────────────────────────────────────────
    statement = Statement(
        raw_file_id=raw_file_id,
        institution=institution,
        account_type=account_type,
        parser_name=raw_file.detected_source,
        parser_version=parser.version if parser else "v0",
        parse_confidence=max(confidence, layout.confidence if layout else 0.0),
    )
    session.add(statement)
    session.flush()

    # ── Deduplicate and write staged rows ─────────────────────────────────────
    existing_hashes = set(
        session.exec(
            select(StagedTransaction.source_row_hash).where(
                StagedTransaction.raw_file_id == raw_file_id
            )
        ).all()
    )

    new_rows = 0
    skipped = 0
    for row in rows:
        row_hash = row.get("source_row_hash")
        if row_hash and row_hash in existing_hashes:
            skipped += 1
            continue

        staged = StagedTransaction(
            statement_id=statement.id,
            raw_file_id=raw_file_id,
            transaction_date=row.get("transaction_date"),
            description_raw=row.get("description_raw", ""),
            amount=row.get("amount"),
            direction=row.get("direction"),
            balance=row.get("balance"),
            currency=row.get("currency", "INR"),
            reference_id=row.get("reference_id"),
            source_row_hash=row_hash,
            parser_name=raw_file.detected_source,
            parser_version=parser.version if parser else "v0",
            status="parsed",
        )
        session.add(staged)
        new_rows += 1

    _update_status(raw_file, "parsed", session)
    session.commit()

    # ── Validate then annotate ────────────────────────────────────────────────
    from app.services.validation import validate_statement
    from app.services.annotation import annotate_statement

    val_result = validate_statement(statement.id, session)
    ann_result = annotate_statement(statement.id, session)

    # Update raw_file status to reflect final state
    if ann_result.get("annotated", 0) > 0:
        _update_status(raw_file, "annotated", session)
    elif val_result.get("validated", 0) > 0:
        _update_status(raw_file, "validated", session)

    return {
        "raw_file_id": str(raw_file_id),
        "parser": raw_file.detected_source,
        "confidence": layout.confidence if layout else confidence,
        "rows_parsed": new_rows,
        "rows_skipped_duplicate": skipped,
        "validation": val_result,
        "annotation": ann_result,
    }


# ── Holdings branch ────────────────────────────────────────────────────────────

def _store_holdings(raw_file: RawFile, parser, confidence: float, rows: list[dict], session: Session) -> dict:
    from datetime import date as date_type

    saved = 0
    for row in rows:
        as_of_raw = row.get("as_of_date")
        try:
            as_of = date_type.fromisoformat(as_of_raw) if as_of_raw else date_type.today()
        except Exception:
            as_of = date_type.today()

        snapshot = HoldingsSnapshot(
            raw_file_id=raw_file.id,
            asset_type=row.get("asset_type", "mutual_fund"),
            source=row.get("source"),
            isin=row.get("isin"),
            folio_no=row.get("folio_no"),
            symbol_or_scheme=row.get("symbol_or_scheme", ""),
            amc=row.get("amc"),
            category=row.get("category"),
            subcategory=row.get("subcategory"),
            units=row.get("units"),
            invested_value=row.get("invested_value"),
            current_value=row.get("current_value"),
            returns_pct=row.get("returns_pct"),
            as_of_date=as_of,
            parser_name=parser.name,
            parser_version=parser.version,
        )
        session.add(snapshot)
        saved += 1

    _update_status(raw_file, "parsed", session)
    session.commit()

    return {
        "raw_file_id": str(raw_file.id),
        "parser": f"{parser.name}@{parser.version}",
        "confidence": confidence,
        "holdings_saved": saved,
        "type": "holdings",
    }


# ── Helpers ────────────────────────────────────────────────────────────────────

def _resolve_institution(parser, layout) -> str:
    if parser and parser.institution:
        return parser.institution
    if layout and layout.institution_hint:
        return layout.institution_hint
    return "Unknown"


def _resolve_account_type(parser, layout) -> str:
    if parser and parser.account_type:
        return parser.account_type
    if layout and layout.account_type_hint:
        return layout.account_type_hint
    return "bank"


def _cleanup_tmp(tmp_path: str | None) -> None:
    if tmp_path:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def _update_status(raw_file: RawFile, status: str, session: Session, error: str | None = None) -> None:
    raw_file.status = status
    if error:
        raw_file.error_message = error
    session.add(raw_file)
    session.commit()
