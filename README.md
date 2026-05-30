# Personal Finance Dashboard

A local-first personal finance intelligence system. Ingest bank, credit card, and investment statements, auto-categorize transactions with LLM assistance, track budgets and goals, and chat with your financial data.

**Principle:** *Code for truth. LLMs for interpretation.*

---

## Quickstart

### Prerequisites

- [uv](https://docs.astral.sh/uv/getting-started/installation/) — Python package manager
- [Docker](https://docs.docker.com/get-docker/) + [Docker Compose](https://docs.docker.com/compose/)

### 1. Clone and configure

```bash
cp .env.example .env
# Edit .env — set OPENAI_API_KEY at minimum
```

### 2. Generate the lockfile

```bash
uv sync
```

This creates `uv.lock` at the repo root. Required before building Docker images.

### 3. Start the stack

```bash
docker compose up --build
```

| Service | URL |
|---|---|
| Streamlit UI | http://localhost:8501 |
| FastAPI backend | http://localhost:8000 |
| API docs | http://localhost:8000/docs |
| Postgres | localhost:5432 |

### 4. (Optional) Start Langfuse observability

```bash
docker compose --profile observability up langfuse
```

Langfuse UI: http://localhost:3000

---

## Development

Run services individually without Docker:

```bash
# Backend
cd backend
uv run alembic upgrade head
uv run uvicorn app.main:app --reload

# Frontend (separate terminal)
cd frontend
uv run streamlit run streamlit_app.py

# Worker (separate terminal)
cd worker
uv run arq tasks.WorkerSettings
```

### Run tests

```bash
uv run pytest backend/tests/
```

---

## Project structure

```
.
├── backend/          FastAPI app, parsers, ingestion, annotation, analytics
├── frontend/         Streamlit UI (6 pages)
├── worker/           ARQ background task workers
├── prompts/          Versioned LLM prompt templates
├── data/
│   ├── raw/          Uploaded statement files (never committed)
│   ├── processed/    Intermediate artifacts
│   └── exports/      User exports
└── docs/             Architecture and schema docs
```

---

## Milestone status

| # | Milestone | Status |
|---|---|---|
| 1 | Project skeleton — upload, dedup, DB | ✅ Done |
| 2 | Parser framework — CSV/XLS/PDF parsers | 🔲 Next |
| 3 | Validation and deduplication | 🔲 |
| 4 | LLM annotation pipeline | 🔲 |
| 5 | Spending dashboard | 🔲 |
| 6 | Goals tracking | 🔲 |
| 7 | Finance chat | 🔲 |
| 8 | LangGraph coaching workflows | 🔲 |
