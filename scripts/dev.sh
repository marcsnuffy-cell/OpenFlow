#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "Starting OpenFlow backend (127.0.0.1:8000) and frontend (127.0.0.1:5173)..."

(
  cd "$ROOT_DIR/apps/api"
  uv sync
  uv run alembic upgrade head
  exec uv run uvicorn openflow.main:app --host 127.0.0.1 --port 8000 --reload
) &
API_PID=$!

cleanup() {
  kill "$API_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

cd "$ROOT_DIR/apps/web"
if [ ! -d "node_modules" ]; then
  npm install
fi
npm run dev
