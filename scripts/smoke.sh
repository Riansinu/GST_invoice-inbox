#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"
mkdir -p data
export APP_ENV=dev
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export DATA_DIR="$ROOT/data/smoke-data"
export DATABASE_URL="sqlite:///$ROOT/data/smoke.sqlite3"
export WATCH_DIR="$ROOT/watch"
python -m scripts.migrate
seed_output=$(python -m scripts.seed --smoke)
printf '%s\n' "$seed_output"
export SMOKE_USERNAME=admin
export SMOKE_PASSWORD=$(printf '%s' "$seed_output" | sed -n 's/^Generated admin password .*: //p')
export SMOKE_BASE_URL=http://127.0.0.1:8123
python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8123 >/tmp/gst-invoice-inbox-smoke.log 2>&1 &
pid=$!
cleanup() { kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
python -c 'import time,urllib.request; u="http://127.0.0.1:8123/health"; exec("for _ in range(45):\n try: urllib.request.urlopen(u,timeout=1); break\n except Exception: time.sleep(1)\nelse: raise SystemExit(1)")'
python -m scripts.smoke_client
