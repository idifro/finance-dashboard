from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from app.db.session import get_session
from app.models.staged_transaction import StagedTransaction
from app.models.statement import Statement
from app.services.auth import get_current_user

router = APIRouter(
    prefix="/transactions",
    tags=["transactions"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/")
def list_transactions(
    status: Optional[str] = Query(None, description="Comma-separated statuses, default: annotated,validated"),
    direction: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    category: Optional[str] = None,
    limit: int = Query(500, le=2000),
    offset: int = 0,
    session: Session = Depends(get_session),
):
    statuses = status.split(",") if status else ["annotated", "validated"]

    q = select(StagedTransaction).where(
        StagedTransaction.status.in_(statuses)  # type: ignore[attr-defined]
    )
    if direction:
        q = q.where(StagedTransaction.direction == direction)
    if date_from:
        q = q.where(StagedTransaction.transaction_date >= date_from)
    if date_to:
        q = q.where(StagedTransaction.transaction_date <= date_to)
    if category:
        q = q.where(StagedTransaction.category == category)

    q = q.order_by(StagedTransaction.transaction_date.desc()).offset(offset).limit(limit)  # type: ignore[attr-defined]
    txns = session.exec(q).all()

    return [
        {
            "id": str(t.id),
            "transaction_date": t.transaction_date.isoformat() if t.transaction_date else None,
            "description_raw": t.description_raw,
            "amount": float(t.amount) if t.amount is not None else None,
            "direction": t.direction,
            "balance": float(t.balance) if t.balance is not None else None,
            "currency": t.currency,
            "category": t.category,
            "subcategory": t.subcategory,
            "category_confidence": float(t.category_confidence) if t.category_confidence is not None else None,
            "parser_name": t.parser_name,
            "status": t.status,
        }
        for t in txns
    ]


@router.get("/summary")
def summary(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    session: Session = Depends(get_session),
):
    """Aggregated summary for the dashboard."""
    from decimal import Decimal
    from collections import defaultdict

    statuses = ["annotated", "validated"]
    q = select(StagedTransaction).where(
        StagedTransaction.status.in_(statuses)  # type: ignore[attr-defined]
    )
    if date_from:
        q = q.where(StagedTransaction.transaction_date >= date_from)
    if date_to:
        q = q.where(StagedTransaction.transaction_date <= date_to)

    txns = session.exec(q).all()

    total_debit = Decimal(0)
    total_credit = Decimal(0)
    by_month: dict = defaultdict(lambda: {"debit": Decimal(0), "credit": Decimal(0)})
    by_category: dict = defaultdict(Decimal)

    for t in txns:
        if t.amount is None or t.transaction_date is None:
            continue
        month_key = t.transaction_date.strftime("%Y-%m")
        if t.direction == "debit":
            total_debit += t.amount
            by_month[month_key]["debit"] += t.amount
            by_category[t.category or "Other"] += t.amount
        else:
            total_credit += t.amount
            by_month[month_key]["credit"] += t.amount

    months_sorted = sorted(by_month.items())

    return {
        "total_debit": float(total_debit),
        "total_credit": float(total_credit),
        "net": float(total_credit - total_debit),
        "transaction_count": len(txns),
        "by_month": [
            {"month": m, "debit": float(v["debit"]), "credit": float(v["credit"])}
            for m, v in months_sorted
        ],
        "by_category": [
            {"category": cat, "amount": float(amt)}
            for cat, amt in sorted(by_category.items(), key=lambda x: -x[1])
        ],
    }


@router.post("/validate-and-annotate")
def validate_and_annotate_all(session: Session = Depends(get_session)):
    """
    Run validation + annotation for all statements with parsed or validated transactions.
    """
    from app.services.annotation import annotate_statement
    from app.services.validation import validate_statement

    # Statements with 'parsed' transactions — need validation first, then annotation
    parsed_stmt_ids = session.exec(
        select(StagedTransaction.statement_id)
        .where(
            StagedTransaction.status == "parsed",
            StagedTransaction.statement_id.isnot(None),  # type: ignore[attr-defined]
        )
        .distinct()
    ).all()

    # Statements with 'validated' or 'annotation_failed' — go straight to annotation
    annotatable_stmt_ids = session.exec(
        select(StagedTransaction.statement_id)
        .where(
            StagedTransaction.status.in_(["validated", "annotation_failed"]),  # type: ignore[attr-defined]
            StagedTransaction.statement_id.isnot(None),  # type: ignore[attr-defined]
        )
        .distinct()
    ).all()

    all_ids = {sid for sid in parsed_stmt_ids + annotatable_stmt_ids if sid is not None}

    if not all_ids:
        return {"message": "No transactions to process.", "statements_processed": 0, "validated": 0, "annotated": 0}

    total_val = total_ann = 0
    for sid in all_ids:
        if sid in {s for s in parsed_stmt_ids if s is not None}:
            v = validate_statement(sid, session)
            total_val += v.get("validated", 0)
        a = annotate_statement(sid, session)
        total_ann += a.get("annotated", 0)

    return {
        "statements_processed": len(all_ids),
        "validated": total_val,
        "annotated": total_ann,
    }
