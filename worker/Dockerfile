FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Copy workspace root manifests
COPY pyproject.toml uv.lock ./

# Copy package manifests for worker and its backend dependency
COPY backend/pyproject.toml backend/
COPY worker/pyproject.toml worker/

# Install worker + backend dependencies from lockfile
RUN uv sync --package pfd-worker --no-dev --frozen

# Copy application source
COPY backend/app ./app
COPY worker/ ./worker

CMD ["uv", "run", "arq", "worker.tasks.WorkerSettings"]
