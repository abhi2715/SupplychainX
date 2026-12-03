#!/bin/sh
# Container entrypoint: migrate, optionally seed an empty database, then serve.
set -e
cd "$(dirname "$0")"
alembic upgrade head
if [ "${SEED_DEMO_DATA:-true}" = "true" ]; then
    python ../data/load_data.py --if-empty
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers
