#!/usr/bin/env bash
# Starts the API and the frontend dev server together; Ctrl+C stops both.
set -euo pipefail
cd "$(dirname "$0")/.."

API_PORT="${API_PORT:-8000}"
HEALTH="http://127.0.0.1:${API_PORT}/api/health"

[ -x .venv/bin/python ] || { echo "No .venv found. Run: make setup" >&2; exit 1; }
command -v npm >/dev/null || { echo "npm not found. Install Node.js first." >&2; exit 1; }
[ -d frontend/node_modules ] || npm --prefix frontend install

.venv/bin/python -m sustaincheck serve --port "$API_PORT" &
api_pid=$!
trap 'kill $(jobs -p) 2>/dev/null; wait 2>/dev/null' EXIT
trap 'exit 130' INT TERM

echo "Waiting for the API (loading the embedding model)..."
for _ in $(seq 180); do
  curl -sf "$HEALTH" >/dev/null && break
  kill -0 "$api_pid" 2>/dev/null || { echo "The API exited during startup." >&2; exit 1; }
  sleep 1
done
curl -sf "$HEALTH" >/dev/null || { echo "The API didn't answer within 180 s." >&2; exit 1; }

echo "API ready on :${API_PORT}. Starting the frontend..."
VITE_API_TARGET="http://127.0.0.1:${API_PORT}" npm --prefix frontend run dev
