#!/usr/bin/env bash
# Start Metashelf on 0.0.0.0:$PORT (default 8000). Foreground process.
set -euo pipefail
cd "$(dirname "$0")"

HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-8000}"

# Self-heal on a warm container: create + seed the database if it is missing.
python3 -c "from app import db, seed; db.init_schema(); seed.ensure_seed()"

echo "Metashelf listening on http://${HOST}:${PORT}"
exec python3 -m uvicorn app.main:app --host "$HOST" --port "$PORT"
