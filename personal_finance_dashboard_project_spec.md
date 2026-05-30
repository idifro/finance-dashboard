# Personal Finance Dashboard — Project Specification

## 1. Project Overview

### 1.1 Objective

Build a local-first personal finance dashboard that can ingest bank, credit card, and investment statements through manual bulk/monthly uploads, normalize them into a clean private database, annotate transactions using LLM-assisted categorization, and provide dashboards, insights, goal tracking, and a finance-focused chat/agent experience.

The application should run locally on the user's Linux PC using Docker, Python, Postgres, FastAPI, Streamlit, OpenAI APIs, LangChain/LangGraph, and Langfuse observability.

### 1.2 Aim

The aim is to create a private, extensible, intelligent personal finance system that answers questions like:

- Where did my money go this month?
- Which spending categories are increasing?
- Where am I financially disciplined?
- Where am I lagging?
- Am I meeting my SIP targets?
- Am I building my emergency fund fast enough?
- Can I afford a materialistic purchase without hurting savings goals?
- What habits should I change next month?

The application should become a personal financial discipline assistant, not merely a charting dashboard.

### 1.3 Current Scope

This version starts simple:

- Manual bulk upload of downloaded statements.
- Monthly manual upload of new statements.
- Bank statement parsing.
- Credit card statement parsing.
- Groww mutual fund statement parsing.
- LLM-assisted transaction annotation.
- Editable categories and tags.
- Dashboards, charts, and summary insights.
- Finance-context chat.
- Optional LangGraph workflows for advanced analysis.
- Langfuse-based observability for LLM calls and workflows.

### 1.4 Future Scope

Possible future expansions:

- Gmail-based automated ingestion.
- Daily transaction alert parsing from email.
- CAMS/KFin/NSDL/CDSL CAS import.
- Account Aggregator integration through a provider.
- Supervised browser automation for statement download.
- Local LLM option.
- Advanced portfolio analytics.
- Tax planning and capital gains analysis.
- Mobile companion app.

---

## 2. Product Principles

### 2.1 Core Principles

1. **Use code for truth.**  
   Calculations, balances, totals, trends, reconciliation, and deduplication must be deterministic and implemented in SQL/Python.

2. **Use LLMs for interpretation.**  
   LLMs should annotate, explain, summarize, and coach. They should not be the source of financial truth.

3. **Keep ingestion deterministic.**  
   Statement parsing should be parser-driven, not agent-driven.

4. **Keep raw data local.**  
   Raw files, parsed rows, database records, and correction history should remain on the local machine.

5. **Minimize what goes to the cloud LLM.**  
   Send only the fields needed for categorization or analysis. Avoid sending full PDFs or unnecessary PII.

6. **Every automatic decision should be auditable.**  
   Store parser version, LLM prompt version, model output, confidence, and whether the result was manually corrected.

7. **Human corrections should improve future behavior.**  
   If the user corrects a merchant/category/tag once, the system should learn a reusable rule.

8. **Prefer workflows over free-form agents.**  
   Use predictable workflows for ingestion and analytics. Use agents only for controlled finance chat or multi-step investigation.

9. **Design for reprocessing.**  
   If parser logic or category taxonomy improves, old statements should be re-runnable without losing raw data.

10. **Never silently delete or overwrite financial data.**  
    All imports, corrections, merges, and deletions should be traceable.

---

## 3. Non-Goals for the First Version

The first version should not attempt to do everything.

Out of scope for v1:

- Fully automated bank login.
- Real-time SMS ingestion.
- Direct bank API integration.
- Account Aggregator integration.
- Tax filing.
- Investment advice requiring regulatory judgment.
- Fully autonomous budget changes.
- Letting the LLM directly mutate database records without validation.
- OCR-heavy scanned PDF support unless needed later.

---

## 4. High-Level Architecture

```text
Localhost Web App
│
├── Streamlit UI
│   ├── Upload statements
│   ├── Review parsed transactions
│   ├── Category/tag editor
│   ├── Dashboard and charts
│   ├── Goals
│   └── Finance chat
│
├── FastAPI Backend
│   ├── File upload APIs
│   ├── Transaction APIs
│   ├── Category/rule APIs
│   ├── Insight APIs
│   ├── Goal APIs
│   └── Chat/agent APIs
│
├── Ingestion Worker
│   ├── File classifier
│   ├── PDF/XLS/CSV parser
│   ├── Password unlock
│   ├── Normalization
│   ├── Validation
│   └── Deduplication
│
├── LLM Annotation Worker
│   ├── Merchant cleanup
│   ├── Category prediction
│   ├── Tag generation
│   ├── Recurring spend detection
│   ├── Need/want classification
│   └── Confidence scoring
│
├── Analytics Engine
│   ├── Monthly spend analysis
│   ├── Budget comparison
│   ├── Trend detection
│   ├── Goal progress
│   ├── SIP tracking
│   └── Net worth snapshots
│
├── LangChain / LangGraph Layer
│   ├── Structured LLM calls
│   ├── Finance chat tools
│   ├── Multi-step analysis workflows
│   └── Human-in-the-loop approvals
│
├── Langfuse Observability
│   ├── Prompt traces
│   ├── Model outputs
│   ├── Token/cost tracking
│   ├── Workflow traces
│   └── Error/debug logs
│
└── Postgres Database
    ├── Raw files
    ├── Statements
    ├── Parsed transactions
    ├── Final transactions
    ├── Categories
    ├── Tags
    ├── Rules
    ├── Budgets
    ├── Goals
    ├── Holdings
    └── Insights
```

---

## 5. Recommended Technology Stack

### 5.1 Backend

- Python 3.11+
- FastAPI
- SQLAlchemy or SQLModel
- Alembic
- Pydantic
- Postgres
- Redis, optional for job queue

### 5.2 Frontend

- Streamlit for v1
- Optional later migration to React/Next.js

### 5.3 Ingestion and Parsing

- pandas
- openpyxl
- pdfplumber
- Camelot
- pypdf
- pikepdf or qpdf
- python-dateutil
- rapidfuzz

### 5.4 LLM and Agent Layer

- OpenAI API
- Structured Outputs / JSON schema responses
- LangChain for simple LLM chains and structured annotation
- LangGraph for multi-step finance workflows
- Langfuse for observability

### 5.5 Deployment

- Docker Compose
- Local filesystem storage for raw files
- Postgres volume for persistent DB
- `.env` or Docker secrets for credentials

---

## 6. Main Application Modules

## 6.1 Upload Module

### Purpose

Allow the user to upload downloaded bank, credit card, and investment statements.

### Supported Inputs

Initial support:

- Bank statement PDF
- Bank statement CSV/XLS/XLSX
- Credit card statement PDF
- Groww mutual fund statement/report

Future support:

- CAMS consolidated account statement
- KFin consolidated account statement
- NSDL/CDSL CAS
- Broker P&L report

### Required Behaviors

- Accept multiple files at once.
- Compute file hash.
- Detect duplicate file upload.
- Store raw file locally.
- Detect institution and statement type.
- Ask for or infer password rule if needed.
- Show parse status.
- Show row counts and errors.
- Do not finalize transactions until validation passes.

---

## 6.2 Ingestion Pipeline

### Objective

Convert raw uploaded files into a canonical transaction format.

### Pipeline

```text
Upload file
  → compute file hash
  → store raw file
  → classify file type
  → unlock PDF if needed
  → extract text/tables
  → select parser
  → parse rows
  → normalize rows
  → validate rows
  → detect duplicates
  → write staging records
  → run annotation
  → approve or review
  → write final transactions
```

### Design Rule

The ingestion pipeline should be deterministic. LLMs should not be used as the primary parser for known statement formats.

### Parser Interface

```python
class StatementParser:
    name: str
    version: str
    supported_sources: list[str]

    def detect(self, file_path: str) -> float:
        """Return confidence that this parser can parse the file."""
        ...

    def parse(self, file_path: str) -> list[dict]:
        """Return canonical transaction rows."""
        ...
```

### Parser Detection Rules

Each parser should inspect:

- Bank name or issuer name.
- Statement header.
- Account/card masking pattern.
- Column names.
- Known phrases.
- Date formats.
- Debit/credit markers.
- Statement period.

### Parser Versioning

Each parser must have a version, for example:

```text
hdfc_bank_pdf_v1
hdfc_card_pdf_v1
axis_airtel_card_pdf_v1
canara_bank_pdf_v1
groww_mf_xlsx_v1
```

Every parsed row should store `parser_name` and `parser_version`.

---

## 6.3 Password Handling

### Objective

Support password-protected statements without repeatedly asking the user.

### Rule Types

Supported password rule examples:

```text
PAN uppercase
PAN lowercase
DOB DDMMYYYY
DOB DDMMYY
Customer ID
Mobile number
First four letters of name + DOB
Last four digits of card + DOB
Custom static password
```

### Security Rules

- Do not store raw passwords in plain text.
- Store password rules encrypted or in a local secrets file.
- Keep password attempts rate-limited.
- Store only which rule worked, not necessarily the raw password.
- Never send PDF passwords to the LLM.

---

## 6.4 Staging and Review Module

### Purpose

Avoid polluting final transaction data with parser or annotation mistakes.

### Staging States

```text
uploaded
classified
parsed
parse_failed
validated
validation_failed
annotated
annotation_failed
needs_review
approved
rejected
finalized
```

### Review Screen Should Allow

- Edit transaction date.
- Edit description.
- Edit merchant.
- Edit category.
- Edit subcategory.
- Add/remove tags.
- Mark transfer/refund/reimbursement.
- Approve transaction.
- Reject transaction.
- Create rule from correction.

---

## 7. Canonical Data Model

## 7.1 Raw File

```sql
raw_files (
    id UUID PRIMARY KEY,
    original_filename TEXT NOT NULL,
    file_hash TEXT UNIQUE NOT NULL,
    file_type TEXT,
    mime_type TEXT,
    local_path TEXT NOT NULL,
    uploaded_at TIMESTAMP NOT NULL,
    detected_source TEXT,
    detected_account_type TEXT,
    status TEXT NOT NULL,
    error_message TEXT
)
```

## 7.2 Statement

```sql
statements (
    id UUID PRIMARY KEY,
    raw_file_id UUID REFERENCES raw_files(id),
    institution TEXT NOT NULL,
    account_type TEXT NOT NULL,
    account_name TEXT,
    masked_account TEXT,
    period_start DATE,
    period_end DATE,
    opening_balance NUMERIC,
    closing_balance NUMERIC,
    parser_name TEXT,
    parser_version TEXT,
    parse_confidence NUMERIC,
    created_at TIMESTAMP NOT NULL
)
```

## 7.3 Transaction

```sql
transactions (
    id UUID PRIMARY KEY,
    statement_id UUID REFERENCES statements(id),
    raw_file_id UUID REFERENCES raw_files(id),
    institution TEXT NOT NULL,
    account_type TEXT NOT NULL,
    account_name TEXT,
    masked_account TEXT,

    transaction_date DATE NOT NULL,
    posting_date DATE,
    description_raw TEXT NOT NULL,
    description_clean TEXT,
    merchant TEXT,

    amount NUMERIC NOT NULL,
    direction TEXT NOT NULL,
    balance NUMERIC,
    currency TEXT DEFAULT 'INR',
    reference_id TEXT,
    source_row_hash TEXT NOT NULL,

    category_id UUID REFERENCES categories(id),
    subcategory TEXT,
    need_or_want TEXT,
    recurring BOOLEAN DEFAULT FALSE,
    confidence NUMERIC,
    auto_approved BOOLEAN DEFAULT FALSE,

    parser_name TEXT,
    parser_version TEXT,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
)
```

## 7.4 Category

```sql
categories (
    id UUID PRIMARY KEY,
    name TEXT NOT NULL,
    parent_id UUID REFERENCES categories(id),
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL
)
```

## 7.5 Tags

```sql
tags (
    id UUID PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    description TEXT,
    created_at TIMESTAMP NOT NULL
)

transaction_tags (
    transaction_id UUID REFERENCES transactions(id),
    tag_id UUID REFERENCES tags(id),
    PRIMARY KEY (transaction_id, tag_id)
)
```

## 7.6 Rules

```sql
categorization_rules (
    id UUID PRIMARY KEY,
    rule_type TEXT NOT NULL,
    pattern TEXT NOT NULL,
    merchant TEXT,
    category_id UUID REFERENCES categories(id),
    subcategory TEXT,
    tags JSONB,
    priority INT DEFAULT 100,
    is_active BOOLEAN DEFAULT TRUE,
    created_from_transaction_id UUID,
    created_at TIMESTAMP NOT NULL
)
```

## 7.7 LLM Annotation Log

```sql
llm_annotation_logs (
    id UUID PRIMARY KEY,
    transaction_id UUID REFERENCES transactions(id),
    prompt_version TEXT NOT NULL,
    model_name TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    sanitized_input JSONB NOT NULL,
    output JSONB NOT NULL,
    confidence NUMERIC,
    latency_ms INT,
    token_input INT,
    token_output INT,
    cost_estimate NUMERIC,
    langfuse_trace_id TEXT,
    created_at TIMESTAMP NOT NULL
)
```

## 7.8 Budgets

```sql
budgets (
    id UUID PRIMARY KEY,
    month DATE NOT NULL,
    category_id UUID REFERENCES categories(id),
    amount_limit NUMERIC NOT NULL,
    alert_threshold_percent NUMERIC DEFAULT 80,
    created_at TIMESTAMP NOT NULL
)
```

## 7.9 Goals

```sql
goals (
    id UUID PRIMARY KEY,
    goal_type TEXT NOT NULL,
    name TEXT NOT NULL,
    target_amount NUMERIC NOT NULL,
    current_amount NUMERIC DEFAULT 0,
    target_date DATE,
    priority INT DEFAULT 100,
    status TEXT DEFAULT 'active',
    metadata JSONB,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
)
```

## 7.10 Investment Transactions

```sql
investment_transactions (
    id UUID PRIMARY KEY,
    raw_file_id UUID REFERENCES raw_files(id),
    platform TEXT,
    folio TEXT,
    isin TEXT,
    scheme_name TEXT NOT NULL,
    transaction_date DATE NOT NULL,
    transaction_type TEXT NOT NULL,
    amount NUMERIC NOT NULL,
    units NUMERIC,
    nav NUMERIC,
    balance_units NUMERIC,
    created_at TIMESTAMP NOT NULL
)
```

## 7.11 Holdings Snapshot

```sql
holdings_snapshots (
    id UUID PRIMARY KEY,
    asset_type TEXT NOT NULL,
    source TEXT,
    isin TEXT,
    symbol_or_scheme TEXT NOT NULL,
    units NUMERIC,
    avg_cost NUMERIC,
    current_value NUMERIC,
    as_of_date DATE NOT NULL,
    created_at TIMESTAMP NOT NULL
)
```

---

## 8. Transaction Categorization System

## 8.1 Categories

Categories should be mutually exclusive where possible.

Suggested base taxonomy:

```text
Income
Housing
Groceries
Food Delivery
Dining Out
Transport
Fuel
Utilities
Mobile & Internet
Shopping
Entertainment
Healthcare
Insurance
Education
Travel
Subscriptions
Investments
SIP
EMI / Loans
Fees & Charges
Taxes
Transfers
Refunds
Reimbursements
Cash Withdrawal
Materialistic Purchase
Uncategorized
```

## 8.2 Tags

Tags can overlap.

Suggested tags:

```text
essential
discretionary
recurring
subscription
upi
credit_card
cash
online
family
office
tax_related
investment
sip
materialistic
reimbursement
refund
cashflow_neutral
high_value
suspicious
needs_review
```

## 8.3 Need vs Want Classification

Possible values:

```text
need
want
investment
transfer
income
refund
unknown
```

### Rules

- Rent, utilities, groceries, insurance, fuel, and healthcare are usually `need`.
- Food delivery, entertainment, shopping, and material purchases are usually `want`.
- SIP, mutual fund, demat investment, and deposits are `investment`.
- Self-transfer and account movement are `transfer`.
- Salary and interest are `income`.
- Merchant refunds are `refund`.

---

## 9. LLM Annotation Pipeline

## 9.1 Objective

Use an LLM to enrich transactions with merchant names, categories, tags, recurring labels, need/want labels, confidence scores, and short reasoning.

## 9.2 Annotation Order

```text
Raw transaction
  → rule-based categorization
  → previous correction lookup
  → LLM annotation for unknown/ambiguous cases
  → confidence thresholding
  → auto-approval or review queue
```

## 9.3 LLM Input Contract

Only send sanitized fields.

Example input:

```json
{
  "transaction_id": "internal-id",
  "description_raw": "UPI-ZOMATO-ZOMATO@YBL",
  "amount": 482.00,
  "direction": "debit",
  "transaction_date": "2026-05-01",
  "account_type": "bank",
  "known_categories": [
    "Food Delivery",
    "Groceries",
    "Shopping",
    "Transport",
    "Investments"
  ],
  "known_tags": [
    "essential",
    "discretionary",
    "upi",
    "recurring",
    "materialistic"
  ]
}
```

## 9.4 LLM Output Contract

The LLM must return structured JSON.

```json
{
  "merchant": "Zomato",
  "description_clean": "Zomato food delivery",
  "category": "Food Delivery",
  "subcategory": "Online Food Delivery",
  "tags": ["discretionary", "upi", "online"],
  "need_or_want": "want",
  "recurring": false,
  "budget_bucket": "Lifestyle",
  "confidence": 0.94,
  "reason": "The transaction description contains ZOMATO, which is commonly a food delivery merchant."
}
```

## 9.5 Auto-Approval Rules

Auto approve annotation if:

- Exact user-created rule matched.
- Merchant was previously corrected by user.
- LLM confidence is greater than or equal to `0.90`.
- Transaction amount is within normal range for that merchant/category.
- Parser confidence is high.

Send to review if:

- LLM confidence is below `0.90`.
- Parser confidence is low.
- Category is new.
- Amount is unusually high.
- Transaction looks like refund, transfer, EMI, tax, or reimbursement.
- The LLM returns invalid schema.

## 9.6 Prompt Versioning

Every prompt must have a version:

```text
categorize_transaction_v1
monthly_summary_v1
overspending_diagnosis_v1
budget_coach_v1
piggy_bank_affordability_v1
```

Store prompt version in `llm_annotation_logs`.

---

## 10. Analytics and Insight Engine

## 10.1 Objective

Generate deterministic financial metrics and use LLMs to explain them in a personalized way.

## 10.2 Core Metrics

Spending:

- Total monthly spend.
- Category-wise spend.
- Merchant-wise spend.
- Credit card spend vs bank account spend.
- Needs vs wants ratio.
- Discretionary spend percentage.
- Recurring subscription total.
- Unusual transactions.
- Refunds and reimbursements.

Trends:

- Month-over-month category changes.
- Rolling 3-month averages.
- Highest growth categories.
- Seasonal spikes.
- Merchant frequency changes.

Budgets:

- Budget vs actual.
- Budget consumption percentage.
- Projected month-end spend.
- Category breach alerts.

Goals:

- Emergency fund progress.
- SIP target progress.
- Piggy bank goal progress.
- Net worth trend.
- Materialistic purchase affordability.

Investments:

- Monthly SIP amount.
- Missed SIP detection.
- Fund-wise investment amount.
- Total investment inflow.
- Mutual fund current value if NAV data is added later.

## 10.3 Insight Generation Pattern

```text
SQL/Python calculates metrics
  → anomaly detector finds patterns
  → summary object is created
  → LLM explains the findings
  → UI shows charts + natural language explanation
```

## 10.4 Important Rule

The LLM should not calculate totals from raw transaction rows. Totals must come from SQL or Python.

---

## 11. Dashboard Design

## 11.1 Page: Upload

Features:

- Upload multiple statements.
- Show detected source.
- Show parser status.
- Show parse errors.
- Show duplicate warnings.
- Trigger annotation pipeline.

## 11.2 Page: Review

Features:

- Filter by month, account, category, confidence, and source file.
- Edit merchant/category/tags.
- Approve/reject rows.
- Create categorization rule from correction.
- Bulk approve high-confidence rows.

## 11.3 Page: Spending Dashboard

Charts:

- Monthly spend line chart.
- Category bar chart.
- Merchant leaderboard.
- Needs vs wants chart.
- Credit card vs bank spend.
- Budget vs actual chart.

## 11.4 Page: Goals

Goal types:

- Monthly budget cap.
- Emergency fund.
- SIP target.
- Net worth tracking.
- Piggy bank for materialistic purchases.

## 11.5 Page: Investments

Features:

- SIP trend.
- Monthly investment amount.
- Scheme-wise investment table.
- Fund contribution summary.
- Missed SIP detector.

## 11.6 Page: Finance Chat

Example questions:

```text
Where did I overspend this month?
What are my top unnecessary spends?
Compare this month with last month.
How much did I spend on food delivery in the last 6 months?
Am I meeting my SIP target?
Can I buy a phone worth ₹80,000 in 4 months?
What budget should I set for next month?
Which expenses should I reduce first?
```

---

## 12. Finance Chat and Agent Design

## 12.1 Chat Objective

Provide a conversational assistant that understands the user's finance database and helps improve financial discipline.

## 12.2 Tool-Based Chat

The chat should use read-only tools first:

```text
get_monthly_spend
get_category_breakdown
get_top_merchants
get_budget_status
get_goal_status
get_sip_status
get_net_worth_snapshot
get_transactions_by_filter
compare_months
find_recurring_transactions
find_unusual_spends
```

## 12.3 Write Actions Require Approval

The assistant may suggest changes but must not directly apply them without confirmation.

Approval-required actions:

```text
create_category
edit_category
create_budget
update_budget
create_goal
update_goal
bulk_update_transaction_category
create_categorization_rule
```

## 12.4 LangChain Usage

Use LangChain/simple chains for:

- Structured transaction annotation.
- Merchant cleanup.
- One-shot monthly summaries.
- Simple chat with tool calls.

## 12.5 LangGraph Usage

Use LangGraph for multi-step workflows:

- Monthly financial review.
- Overspending diagnosis.
- Budget recommendation.
- SIP discipline review.
- Piggy bank affordability planning.
- Emergency fund planning.

### Example LangGraph Workflow: Overspending Diagnosis

```text
Node 1: Load month metrics
Node 2: Compare actuals to budget
Node 3: Identify overspent categories
Node 4: Find top merchants in those categories
Node 5: Compare with previous 3 months
Node 6: Identify recurring or avoidable expenses
Node 7: Generate explanation
Node 8: Suggest action plan
Node 9: Ask user approval before saving actions
```

---

## 13. Langfuse Observability

## 13.1 Objective

Track and debug LLM behavior, cost, latency, failures, and prompt quality.

## 13.2 What to Trace

Trace:

- Prompt version.
- Model name.
- Sanitized input.
- Structured output.
- Confidence score.
- Validation success/failure.
- Latency.
- Token usage.
- Estimated cost.
- Workflow step.
- User correction outcome.

## 13.3 What Not to Trace

Do not trace:

- Full bank statements.
- PDF passwords.
- PAN.
- Full account numbers.
- Raw unredacted emails.
- Sensitive IDs.
- API keys.

## 13.4 Redaction Rule

Before sending data to Langfuse or OpenAI, pass it through a redaction layer.

Example redacted trace:

```json
{
  "description": "UPI-ZOMATO-xxxx",
  "amount_bucket": "500-1000",
  "direction": "debit",
  "category_output": "Food Delivery",
  "confidence": 0.94
}
```

---

## 14. Security and Privacy Rules

1. Raw statements stay local.
2. The database runs locally.
3. OpenAI receives only minimized, sanitized payloads.
4. Passwords and secrets are never logged.
5. API keys are stored in `.env` or Docker secrets.
6. OAuth tokens, when added later, must be encrypted at rest.
7. Langfuse traces must be sanitized.
8. User corrections should be stored locally.
9. No financial transaction should be deleted without soft-delete/audit trail.
10. Any write action suggested by LLM requires user approval.
11. The app should expose only localhost ports by default.
12. Docker volumes should be backed up periodically.

---

## 15. Repository Structure

```text
personal-finance-dashboard/
│
├── docker-compose.yml
├── .env.example
├── README.md
├── pyproject.toml
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   │   ├── uploads.py
│   │   │   ├── transactions.py
│   │   │   ├── categories.py
│   │   │   ├── budgets.py
│   │   │   ├── goals.py
│   │   │   ├── insights.py
│   │   │   └── chat.py
│   │   ├── db/
│   │   │   ├── session.py
│   │   │   └── migrations.py
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── parsers/
│   │   │   ├── base.py
│   │   │   ├── generic_csv.py
│   │   │   ├── hdfc_bank.py
│   │   │   ├── hdfc_card.py
│   │   │   ├── axis_card.py
│   │   │   ├── canara_bank.py
│   │   │   └── groww_mf.py
│   │   ├── ingestion/
│   │   │   ├── classifier.py
│   │   │   ├── unlock.py
│   │   │   ├── normalize.py
│   │   │   ├── validate.py
│   │   │   └── dedupe.py
│   │   ├── annotation/
│   │   │   ├── rules.py
│   │   │   ├── llm.py
│   │   │   └── schemas.py
│   │   ├── analytics/
│   │   │   ├── spend.py
│   │   │   ├── budgets.py
│   │   │   ├── goals.py
│   │   │   └── investments.py
│   │   ├── agents/
│   │   │   ├── tools.py
│   │   │   ├── chat_agent.py
│   │   │   └── workflows.py
│   │   └── observability/
│   │       ├── langfuse.py
│   │       └── redaction.py
│   └── tests/
│
├── frontend/
│   ├── streamlit_app.py
│   └── pages/
│       ├── 1_Upload.py
│       ├── 2_Review.py
│       ├── 3_Dashboard.py
│       ├── 4_Goals.py
│       ├── 5_Investments.py
│       └── 6_Chat.py
│
├── worker/
│   ├── run_ingestion.py
│   ├── run_annotation.py
│   └── run_recompute_insights.py
│
├── prompts/
│   ├── categorize_transaction_v1.md
│   ├── monthly_summary_v1.md
│   ├── overspending_diagnosis_v1.md
│   ├── budget_coach_v1.md
│   └── piggy_bank_affordability_v1.md
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── exports/
│
└── docs/
    ├── architecture.md
    ├── parser_contract.md
    ├── database_schema.md
    └── prompt_guidelines.md
```

---

## 16. Milestone Plan

## Milestone 1: Project Skeleton

### Build

- Docker Compose.
- Postgres.
- FastAPI app.
- Streamlit app.
- Alembic migrations.
- Basic upload endpoint.
- Raw file metadata table.

### Success Criteria

- User can upload a file.
- File is stored locally.
- File metadata is stored in Postgres.
- Duplicate upload is detected by hash.

---

## Milestone 2: Parser Framework

### Build

- Parser base interface.
- File classifier.
- Generic CSV/XLS parser.
- One bank parser.
- One credit card parser.
- Parser status tracking.

### Success Criteria

- Uploaded statement is classified.
- Parser extracts rows.
- Rows are normalized into staging schema.

---

## Milestone 3: Validation and Deduplication

### Build

- Transaction row hash.
- Duplicate transaction detection.
- Date/amount validation.
- Failed-row storage.
- Parser confidence scoring.

### Success Criteria

- Re-uploading the same statement does not duplicate data.
- Invalid rows are shown in review.
- Valid rows enter staging.

---

## Milestone 4: LLM Annotation

### Build

- Category taxonomy.
- Tag taxonomy.
- Structured output schema.
- OpenAI annotation call.
- Rule-based pre-matching.
- Confidence threshold.
- Review queue.
- Langfuse trace logging.

### Success Criteria

- Transactions are categorized automatically.
- Low-confidence rows are marked for review.
- Manual corrections can create reusable rules.

---

## Milestone 5: Dashboard

### Build

- Monthly spend trend.
- Category breakdown.
- Merchant leaderboard.
- Needs vs wants chart.
- Credit card vs bank spend.
- Budget vs actual.

### Success Criteria

- User can understand one month of spending.
- User can compare current month with previous months.

---

## Milestone 6: Goals

### Build

- Monthly budget caps.
- Emergency fund goal.
- SIP target goal.
- Net worth tracker.
- Piggy bank goal.

### Success Criteria

- User can create and track goals.
- Dashboard shows progress and gaps.

---

## Milestone 7: Finance Chat

### Build

- Read-only finance tools.
- Chat UI.
- LLM tool-calling layer.
- Grounded answers from DB metrics.

### Success Criteria

- User can ask finance questions.
- Assistant answers using database-backed metrics.
- Assistant does not invent numbers.

---

## Milestone 8: LangGraph Workflows

### Build

- Monthly review workflow.
- Overspending diagnosis workflow.
- Budget recommendation workflow.
- SIP discipline workflow.
- Piggy bank affordability workflow.

### Success Criteria

- User can run repeatable financial coaching workflows.
- Workflow results are traceable in Langfuse.
- Suggested actions require approval.

---

## 17. Implementation Rules

### 17.1 Parser Rules

- Every parser must have tests.
- Every parser must output canonical schema.
- Parser should fail gracefully.
- Unknown rows should be saved, not discarded.
- Parser versions must be stored.
- Raw extracted text/table should be optionally retained for debugging.

### 17.2 Database Rules

- Use migrations for all schema changes.
- Use UUID primary keys.
- Store timestamps on all major tables.
- Use soft-delete for user-visible records.
- Never hard-delete transactions without an explicit maintenance command.
- Store source file and source row hash.

### 17.3 LLM Rules

- Use structured output.
- Validate output with Pydantic.
- Retry only a limited number of times.
- Never let the LLM directly write to the DB.
- Store prompt version.
- Store model name.
- Store sanitized input hash.
- Log annotation failures.

### 17.4 UI Rules

- Always show import status.
- Always show confidence for auto-categorized rows.
- Allow manual override.
- Allow bulk approval.
- Show source statement for traceability.
- Make charts explainable.

### 17.5 Agent Rules

- Agents should use tools, not raw SQL generated directly by the LLM.
- Read-only tools are allowed freely.
- Write tools require confirmation.
- Every agent workflow should be traceable.
- Every agent recommendation should cite the computed metrics it used.

---

## 18. Risk Register

| Risk | Severity | Mitigation |
|---|---:|---|
| PDF format changes | High | Parser versioning, test fixtures, review queue |
| Duplicate transactions | High | File hash, row hash, fuzzy dedupe, statement period checks |
| LLM miscategorization | Medium | Rules first, confidence threshold, manual correction loop |
| Raw data leakage | High | Redaction, minimized LLM payloads, local storage |
| Langfuse logs sensitive data | Medium | Sanitized tracing only |
| Wrong financial calculations | High | SQL/Python calculations, unit tests |
| Bad investment parsing | Medium | Separate investment schema and validation |
| Overcomplex agent design | Medium | Workflow-first approach |
| User stops reviewing low-confidence rows | Medium | Bulk approval plus exception-focused UI |
| Parser fails on scanned PDFs | Medium | Mark unsupported first; OCR later |

---

## 19. Initial Backlog

### Backend

- Set up FastAPI project.
- Set up Postgres connection.
- Add Alembic.
- Create raw file upload API.
- Create transaction API.
- Create categories API.
- Create budgets API.
- Create goals API.

### Frontend

- Streamlit app shell.
- Upload page.
- Review page.
- Dashboard page.
- Goals page.
- Chat page.

### Ingestion

- File hash service.
- File classifier.
- Password unlock service.
- Generic CSV parser.
- Generic XLS/XLSX parser.
- HDFC parser.
- Axis Airtel card parser.
- Canara parser.
- Groww mutual fund parser.

### Annotation

- Define category taxonomy.
- Define tag taxonomy.
- Implement rules engine.
- Implement OpenAI structured output annotation.
- Implement annotation batch worker.
- Implement manual correction-to-rule logic.

### Analytics

- Monthly spend query.
- Category breakdown query.
- Merchant leaderboard query.
- Budget comparison query.
- Goal progress query.
- SIP tracking query.

### Observability

- Langfuse setup.
- Trace wrapper.
- Redaction utility.
- Cost tracking.
- Annotation error dashboard.

---

## 20. First MVP Build Target

The first MVP should focus on this exact flow:

```text
Upload one bank statement
  → parse rows
  → normalize transactions
  → annotate categories with LLM
  → show review table
  → allow edits
  → save correction rules
  → show monthly dashboard
```

### Recommended First Parser Order

1. Generic CSV/XLS parser.
2. HDFC bank/card parser.
3. Axis Airtel credit card parser.
4. Canara bank parser.
5. Groww mutual fund statement parser.
6. CAMS/KFin/NSDL CAS later.

---

## 21. Definition of Done

The project reaches a useful v1 when:

- User can upload last 3 years of statements.
- Most transactions are parsed into a canonical schema.
- Duplicate uploads do not create duplicate transactions.
- Transactions are auto-categorized with confidence.
- User can edit categories/tags.
- Corrections become reusable rules.
- Dashboard shows monthly trends and category spend.
- User can track budgets, SIP target, emergency fund, and piggy bank.
- Finance chat answers using database-backed metrics.
- LLM calls are observable in Langfuse.
- Sensitive data is redacted before LLM/trace calls.

---

## 22. External References

The following official or primary references are useful while implementing this project:

- [FastAPI SQL Databases](https://fastapi.tiangolo.com/tutorial/sql-databases/)
- [Streamlit Multipage Apps](https://docs.streamlit.io/develop/concepts/multipage-apps)
- [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [LangGraph Workflows and Agents](https://docs.langchain.com/oss/python/langgraph/workflows-agents)
- [LangGraph Overview](https://docs.langchain.com/oss/python/langgraph/overview)
- [Langfuse Docker Compose Self-Hosting](https://langfuse.com/self-hosting/deployment/docker-compose)
- [pdfplumber GitHub](https://github.com/jsvine/pdfplumber)
- [Camelot PDF Table Extraction](https://camelot-py.readthedocs.io/)

---

## 23. Guiding Summary

This project should be built as a local-first financial intelligence system:

```text
Deterministic ingestion
+ Canonical finance database
+ LLM annotation
+ Human correction loop
+ SQL/Python analytics
+ Streamlit visualization
+ LangGraph coaching workflows
+ Langfuse observability
```

The most important rule:

```text
Use code for truth.
Use LLMs for interpretation.
Use LangGraph for repeatable multi-step reasoning.
Use Langfuse to debug and improve the LLM layer.
```
