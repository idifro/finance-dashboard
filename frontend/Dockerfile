FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Copy workspace root manifests
COPY pyproject.toml uv.lock ./

# Copy frontend package manifest
COPY frontend/pyproject.toml frontend/

# Install frontend dependencies from lockfile
RUN uv sync --package pfd-frontend --no-dev --frozen

# Copy application source
COPY frontend/ .

EXPOSE 8501

CMD ["uv", "run", "streamlit", "run", "streamlit_app.py", "--server.address", "0.0.0.0", "--server.port", "8501"]
