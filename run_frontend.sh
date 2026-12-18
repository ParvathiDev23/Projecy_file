#!/bin/bash
set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
FRONTEND_DIR="$ROOT_DIR/frontend"

echo "========================================================================="
echo "  Starting Disaster Relief Frontend (Vite + React)"
echo "========================================================================="
echo ""

if ! command -v npm >/dev/null 2>&1; then
  echo "Error: npm was not found. Please install Node.js 18+."
  exit 1
fi

# Create frontend/.env if missing (e.g. fresh GitHub clone)
if [ ! -f "$FRONTEND_DIR/.env" ]; then
  cat > "$FRONTEND_DIR/.env" <<EOF
VITE_API_BASE_URL=http://localhost:8000
VITE_MAP_TILE_URL=https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}
EOF
  echo "Created frontend/.env"
fi

# Install frontend dependencies if missing
if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
  echo "Installing frontend dependencies..."
  npm --prefix "$FRONTEND_DIR" install
fi

# Ensure local CLI binaries are executable on macOS
if [ -d "$FRONTEND_DIR/node_modules/.bin" ]; then
  chmod +x "$FRONTEND_DIR/node_modules/.bin/"* 2>/dev/null || true
fi

echo "Starting Vite Frontend on http://localhost:5173 ..."
echo ""

exec npm --prefix "$FRONTEND_DIR" run dev
