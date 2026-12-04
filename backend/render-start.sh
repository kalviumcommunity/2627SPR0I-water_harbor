#!/bin/sh
# Render free-tier startup script for Water Harbor backend.
# Runs Alembic migrations before launching Uvicorn so schema updates apply
# safely without requiring Render's paid-only preDeployCommand feature.
set -eu

alembic upgrade head

if [ "${ENABLE_PRESENTATION_DEMO_SEED:-false}" = "true" ]; then
  python -m app.cli.seed_presentation_demo
fi

exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-${UVICORN_WORKERS:-1}}"
