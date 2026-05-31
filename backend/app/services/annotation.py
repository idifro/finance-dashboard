"""
Annotation service — LLM-based transaction categorization.

Moves status: validated → annotated | annotation_failed

Supports both standard OpenAI and Azure OpenAI endpoints.
"""

import json
import uuid
from datetime import datetime, timezone

from sqlmodel import Session, select

from app.core.config import settings
from app.models.staged_transaction import StagedTransaction

_CATEGORIES = [
    "Food & Dining",
    "Transport & Commute",
    "Shopping & Retail",
    "Utilities & Bills",
    "Healthcare & Medical",
    "Entertainment & Leisure",
    "Education",
    "Housing & Rent",
    "Income & Salary",
    "Transfer",
    "Investments & Savings",
    "Fees & Charges",
    "Travel",
    "Taxes",
    "Other",
]

_SYSTEM_PROMPT = """\
You are a financial transaction classifier for Indian bank statements.
Classify each transaction into exactly one category from this list:
{categories}

Rules:
- UPI/NEFT/IMPS credits from employer names or regular large credits → Income & Salary
- UPI credits from known payment apps for small amounts → Transfer
- ATM withdrawals → Other (unless clear purpose)
- EMI, loan repayments → Fees & Charges
- SIP, mutual fund, stock purchases → Investments & Savings
- Swiggy, Zomato, restaurants → Food & Dining
- Uber, Ola, petrol, metro, bus → Transport & Commute
- Amazon, Flipkart, retail → Shopping & Retail
- Electricity, water, internet, phone recharge → Utilities & Bills
- Hospital, pharmacy, health apps → Healthcare & Medical
- Netflix, Spotify, cinema → Entertainment & Leisure
- School, college, online courses → Education
- Rent, maintenance charges → Housing & Rent
- Airlines, hotels, travel agencies → Travel
- Income tax, GST → Taxes

Respond with a JSON object:
{{"transactions": [{{"id": "<id>", "category": "<cat>", "subcategory": "<subcat>", "confidence": <0-1>}}, ...]}}

subcategory should be a short specific label (e.g. "UPI Transfer", "Grocery", "Petrol", "Salary Credit").
confidence: 0.95 if very clear, 0.7 if inferred, 0.5 if uncertain.
""".format(categories="\n".join(f"- {c}" for c in _CATEGORIES))

_BATCH_SIZE = 25


def annotate_statement(statement_id: uuid.UUID, session: Session) -> dict:
    """
    Annotate all 'validated' transactions for a statement.
    Returns summary dict.
    """
    txns = session.exec(
        select(StagedTransaction).where(
            StagedTransaction.statement_id == statement_id,
            StagedTransaction.status.in_(["validated", "annotation_failed"]),  # type: ignore[attr-defined]
        )
    ).all()

    if not txns:
        return {"annotated": 0, "failed": 0}

    client = _make_client()
    if client is None:
        # No API key configured — skip annotation, mark as annotated with no category
        for t in txns:
            t.status = "annotated"
            session.add(t)
        session.commit()
        return {"annotated": len(txns), "failed": 0, "skipped": True}

    annotated = failed = 0
    for batch_start in range(0, len(txns), _BATCH_SIZE):
        batch = txns[batch_start: batch_start + _BATCH_SIZE]
        results = _call_llm(client, batch)
        for t in batch:
            r = results.get(str(t.id))
            if r:
                t.category = r.get("category")
                t.subcategory = r.get("subcategory")
                t.category_confidence = r.get("confidence")
                t.annotated_at = datetime.now(timezone.utc)
                t.status = "annotated"
                annotated += 1
            else:
                t.status = "annotation_failed"
                t.error_message = "LLM did not return result for this transaction"
                failed += 1
            session.add(t)
        session.commit()

    return {"annotated": annotated, "failed": failed}


def _make_client():
    from openai import OpenAI
    # Azure / Foundry endpoint (cognitiveservices) — use OpenAI client with base_url
    if settings.azure_openai_api_key and settings.azure_openai_endpoint:
        return OpenAI(
            api_key=settings.azure_openai_api_key,
            base_url=settings.azure_openai_endpoint,
        )
    # Standard OpenAI fallback
    if settings.openai_api_key:
        return OpenAI(api_key=settings.openai_api_key)
    return None


def _annotation_model() -> str:
    if settings.azure_openai_api_key and settings.azure_openai_endpoint:
        return settings.azure_openai_annotation_model
    return settings.openai_annotation_model


def _call_llm(client, batch: list[StagedTransaction]) -> dict[str, dict]:
    """Call the LLM for a batch, return {id: {category, subcategory, confidence}}."""
    lines = []
    for t in batch:
        amount_str = f"{'DR' if t.direction == 'debit' else 'CR'} ₹{t.amount}"
        lines.append(f'  {{"id": "{t.id}", "date": "{t.transaction_date}", "amount": "{amount_str}", "description": {json.dumps(t.description_raw[:120])}}}')

    user_msg = "Classify these transactions:\n[\n" + ",\n".join(lines) + "\n]"

    try:
        resp = client.chat.completions.create(
            model=_annotation_model(),
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            response_format={"type": "json_object"},
        )
        raw = resp.choices[0].message.content or "{}"
        data = json.loads(raw)
        return {item["id"]: item for item in data.get("transactions", [])}
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Annotation LLM error: {e}")
        return {}
