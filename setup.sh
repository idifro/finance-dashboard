#!/usr/bin/env bash
# setup.sh — First-time setup for Personal Finance Dashboard
set -e

echo "=== Personal Finance Dashboard Setup ==="

# 1. Check uv
if ! command -v uv &>/dev/null; then
  echo "Installing uv..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

echo "uv: $(uv --version)"

# 2. Copy env file
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env — edit it to add your OPENAI_API_KEY and other secrets."
fi

# 3. Sync Python dependencies
echo "Installing backend dependencies..."
cd backend && uv sync && cd ..

echo "Installing frontend dependencies..."
cd frontend && uv sync && cd ..

echo ""
echo "=== Setup complete ==="
echo ""
echo "Next steps:"
echo "  1. Edit .env with your OPENAI_API_KEY"
echo "  2. Start services:  docker compose up --build"
echo "  3. Open frontend:   http://localhost:8501"
echo "  4. Open API docs:   http://localhost:8000/docs"
echo ""
echo "  Optional (Langfuse observability):"
echo "  docker compose --profile observability up"
echo "  Open Langfuse: http://localhost:3000"
