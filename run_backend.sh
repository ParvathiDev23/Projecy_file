#!/bin/bash
set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

echo "========================================================================="
echo "  Starting Disaster Relief Backend (FastAPI + YOLOv8 + Routing Engine)"
echo "========================================================================="
echo ""

# Pick Python 3 interpreter (prefer active virtualenv if any)
if [ -n "$VIRTUAL_ENV" ] && [ -x "$VIRTUAL_ENV/bin/python" ]; then
  PY_BIN="$VIRTUAL_ENV/bin/python"
elif [ -x "$ROOT_DIR/.venv/bin/python" ]; then
  PY_BIN="$ROOT_DIR/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PY_BIN="python3"
else
  echo "Error: python3 was not found. Please install Python 3.10+."
  exit 1
fi

# Create .env files from templates if missing (e.g. fresh GitHub clone)
if [ ! -f "$ROOT_DIR/.env" ] && [ -f "$ROOT_DIR/.env.example" ]; then
  cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
  echo "Created .env from .env.example"
fi
if [ ! -f "$ROOT_DIR/backend/.env" ] && [ -f "$ROOT_DIR/backend/.env.example" ]; then
  cp "$ROOT_DIR/backend/.env.example" "$ROOT_DIR/backend/.env"
  echo "Created backend/.env from backend/.env.example (add your LLM_API_KEY if using Gemini/OpenAI)"
fi

# Install dependencies automatically if uvicorn is missing
if ! "$PY_BIN" -c "import uvicorn" >/dev/null 2>&1; then
  echo "Installing backend dependencies from backend/requirements.txt..."
  "$PY_BIN" -m pip install -r "$ROOT_DIR/backend/requirements.txt"
fi

echo "Using Python: $("$PY_BIN" --version)"
echo "Starting FastAPI Backend on http://127.0.0.1:8000 ..."
echo "API Documentation: http://127.0.0.1:8000/docs"
echo ""

exec "$PY_BIN" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
