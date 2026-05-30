FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Copy workspace root manifests — establishes the workspace and locks dependencies
COPY pyproject.toml uv.lock ./

# Copy backend package manifest
COPY backend/pyproject.toml backend/

# Install backend dependencies from lockfile (frozen = no resolution, fast + deterministic)
RUN uv sync --package pfd-backend --no-dev --frozen

# Copy application source and Alembic config
COPY backend/app ./app
COPY backend/alembic ./alembic
COPY backend/alembic.ini ./

EXPOSE 8000

CMD ["sh", "-c", "uv run alembic upgrade head && uv run uvicorn app.main:app --host 0.0.0.0 --port 8000"]
