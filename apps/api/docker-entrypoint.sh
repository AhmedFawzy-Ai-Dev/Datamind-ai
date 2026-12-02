#!/bin/sh
# Apply migrations on Postgres before serving; SQLite dev auto-creates tables.
set -e

case "${DATABASE_URL:-}" in
  postgres*|postgresql*)
    echo "[entrypoint] running database migrations (alembic upgrade head)..."
    alembic upgrade head
    ;;
  *)
    echo "[entrypoint] non-postgres DATABASE_URL; skipping alembic (tables auto-create)."
    ;;
esac

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
