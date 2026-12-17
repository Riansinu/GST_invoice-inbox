#!/bin/sh
set -eu
mkdir -p "$DATA_DIR"
if [ -z "${SECRET_KEY:-}" ]; then
  key_file="$DATA_DIR/.secret_key"
  if [ -s "$key_file" ]; then SECRET_KEY=$(cat "$key_file")
  else
    SECRET_KEY=$(python -c 'import secrets; print(secrets.token_urlsafe(48))')
    (umask 077; printf '%s' "$SECRET_KEY" > "$key_file")
  fi
  export SECRET_KEY
fi
python -m scripts.migrate
if [ "${SEED_SAMPLE_DATA:-false}" = "true" ] && [ ! -f "$DATA_DIR/.sample_seeded" ]; then
  python -m scripts.seed
  touch "$DATA_DIR/.sample_seeded"
fi
exec python -m uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000
